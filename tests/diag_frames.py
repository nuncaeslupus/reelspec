"""Temporary: which way of drawing gives every page the same bytes on this machine."""
import hashlib, io, sys, threading, time
from collections import Counter
from pathlib import Path
from PIL import Image, ImageChops
from reelspec import render, runtime
from reelspec.runtime import Session, _installed_chromium

ARGS = []
def launch(pw):
    try:
        return pw.chromium.launch(args=ARGS)
    except Exception:
        return pw.chromium.launch(args=ARGS, executable_path=_installed_chromium())
runtime.launch = launch
REATTACH = """() => { const s = reelspec.seek, g = document.querySelector('.bgglow');
  reelspec.seek = (t) => { s(t); document.body.insertBefore(g, document.body.firstChild); }; }"""
CONTAIN = "() => { document.querySelector('.bgglow').style.willChange = 'transform'; }"
VARIANTS = {
    "as is": ([], None),
    "re-attach glow": ([], REATTACH),
    "glow own layer": ([], CONTAIN),
    "raster-threads=1": (["--num-raster-threads=1"], None),
    "no skia runtime opts": (["--disable-skia-runtime-opts"], None),
    "no partial raster": (["--disable-partial-raster"], None),
}
FRAMES = [20, 40, 120, 150]
r, p, o = render._open(Path("examples/clean/canvas-ask.yaml"), None, None)
with Session(p.size) as S:
    render._start(S, r, p, o)
print(open("/proc/cpuinfo").read().split("model name")[1].split("\n")[0], flush=True)
for name, (args, js) in VARIANTS.items():
    ARGS[:] = args
    got = {f: [] for f in FRAMES}; t = time.time()
    def work(k):
        for n in range(3):
            with Session(p.size) as S:
                S.load(o.page)
                if js: S.page.evaluate(js)
                S.seek(k + n); S.screenshot("jpeg", 90)
                for f in FRAMES:
                    S.seek(f / p.fps); got[f].append(S.screenshot("png"))
    ts = [threading.Thread(target=work, args=(k,)) for k in range(4)]
    [x.start() for x in ts]; [x.join() for x in ts]
    print(name, round(time.time() - t), {f: list(Counter(hashlib.sha256(x).hexdigest()[:6] for x in v).items()) for f, v in got.items()}, flush=True)
    v = got[120]; odd = [x for x in v if x != v[0]]
    if odd:
        d = ImageChops.difference(*(Image.open(io.BytesIO(x)).convert("RGB") for x in (v[0], odd[0])))
        L = d.convert("L").point(lambda q: 255 if q else 0); print("   px", d.getbbox(), L.histogram()[255], d.getextrema(), flush=True)
