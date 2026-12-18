// window { items: [{result, caption?}], title?, w?, h?, width?, height?, scale? }: screenshots in turn, slowly drifting (promo.cjs "screens").
'use strict';
(() => {
  const { pr, res, node, read, heading } = reelspec.util;
  reelspec.define('window', {
    anim: (s) => s.items.length * 2.0,
    build(s, el, ctx) {
      heading(s, el, ctx);
      const { w, h } = reelspec.scale.box(s, ctx, 860, 500, s.w, s.h), n = s.items.length;
      const box = el.appendChild(document.createElement('div')); box.style.cssText = 'position:relative;width:' + w + 'px;height:' + h + 'px'; reelspec.scale.knob(s, box, ctx, w, h);
      const caps = s.items.map((it, i) => el.appendChild(read(node('div', 'cap', it.caption || '', it.caption ? ctx.ptr + '/items/' + i + '/caption' : null))));
      const shots = s.items.map((it) => { const r = box.appendChild(res(it.result, w, h)); r.style.cssText += ';position:absolute;left:0;top:0'; return r; });
      // paced: reveal, each screen stays while its caption is read (not dur / n, which the
      // reveal's own end would stretch again), at least its 2 s
      const words = (c) => (c || '').split(/\s+/).filter(Boolean).length;
      const seg = ctx.pace === 'reveal' ? Math.max(2.0, ...s.items.map((it) => 1.2 + words(it.caption) * 60 / ctx.wpm)) : ctx.dur / n;
      return (t) => {
        const i = Math.min(n - 1, Math.floor(t / seg)), lt = t - i * seg;
        shots.forEach((r, j) => {
          if (j !== i) { r.style.opacity = 0; return; }
          r.style.opacity = Math.min(pr(lt, 0, 0.35), i === n - 1 ? 1 : 1 - pr(lt, seg - 0.3, seg));
          r.style.transform = 'translateX(' + (24 * (1 - pr(lt, 0, 0.5))) + 'px) scale(' + (1 + 0.025 * Math.min(1, lt / seg)) + ')';
        });
        caps.forEach((c, j) => { c.style.opacity = j === i ? pr(lt, 0.2, 0.6) : 0; });
      };
    },
  });
})();
