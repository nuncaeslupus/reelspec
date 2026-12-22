// Pictures and clips (v0.7, R48): the `video` element, and `fit`, `focal`, `kenburns` and
// `tint` on `video`, `image` and their backgrounds (backgrounds.js draws those with place()).
// A video's src is {video: {key, count, fps}}, its frames (data URLs) in R.clips[key] (the
// board's `_media`): extracted at the render fps with trim and speed applied, so frame
// floor((t - start) * fps) shows clip time trim[0] + (t - start) * speed, where start is when
// the element comes on screen (its first `enter`, else the scene's start); modulo the clip
// with `loop`, else held on the last frame. Kenburns runs over the element's own time on
// screen (canvas.js's `shown`: that start to its first exit's end, else the scene's end),
// eased in and out.
//
//   reelspec.media.frame(video, t, loop) -> the frame index at t seconds after the start
//   reelspec.media.zoom(kb, focal, p)    -> {s, o: [x, y], d: [x, y]} at progress p: scale s
//                                          about o, then moved by d (fractions of the box)
//   reelspec.media.place(W, H, w, h, fit, focal) -> [x, y, w, h] of the picture in the box
//   reelspec.media.picture(node, el, ctx) -> {update(st, t, actx, shown)}: an image or video
//                                          element; shown = [from, to] seconds on screen
'use strict';
(() => {
  const R = window.reelspec;
  const KB = 1.15; // the named kenburns' zoom
  const SHIFT = (KB - 1) / 2 * 0.8; // left/right travel each way, inside the zoom's overhang
  const smooth = (p) => 0.5 - 0.5 * Math.cos(Math.PI * Math.max(0, Math.min(1, p)));

  function frame(v, t, loop) {
    const k = Math.max(0, Math.floor(t * v.fps + 1e-6));
    return loop ? k % v.count : Math.min(k, v.count - 1);
  }

  function zoom(kb, focal, p) {
    const e = smooth(p), o = focal || [0.5, 0.5];
    if (kb === 'in') return { s: 1 + (KB - 1) * e, o, d: [0, 0] };
    if (kb === 'out') return { s: KB - (KB - 1) * e, o, d: [0, 0] };
    if (kb === 'left' || kb === 'right') {
      const x = SHIFT * (1 - 2 * e) * (kb === 'left' ? 1 : -1);
      return { s: KB, o: [0.5, 0.5], d: [x, 0] };
    }
    if (kb && typeof kb === 'object') {
      const a = kb.from ?? 1, b = kb.to ?? KB;
      return { s: a + (b - a) * e, o: kb.pan || o, d: [0, 0] };
    }
    return { s: 1, o, d: [0, 0] };
  }

  // As CSS object-fit with object-position at focal (0-1): the focal point of the picture
  // lands at the same fraction of the box, so under cover it is always in view.
  function place(W, H, w, h, fit, focal) {
    const [fx, fy] = focal || [0.5, 0.5];
    if (fit === 'fill') return [0, 0, W, H];
    const k = (fit === 'contain' ? Math.min : Math.max)(W / w, H / h), pw = w * k, ph = h * k;
    return [(W - pw) * fx, (H - ph) * fy, pw, ph];
  }

  // A tint's colour as CSS: a role as its theme variable (a palette source as the role it
  // feeds: primary is accent), a ramp step through the bg code.
  const SOURCE = { primary: 'accent', secondary: 'accent2', neutral: 'dim' };
  function colour(c, node) {
    c = SOURCE[c] || c;
    if (Object.hasOwn(R.util.THEME_VARS, c)) return 'var(' + R.util.THEME_VARS[c] + ')';
    return /^(primary|secondary|neutral)\.\d+$/.test(c) ? 'rgb(' + R.bg.rgb(c, node).join(',') + ')' : c;
  }

  function picture(node, el, ctx) {
    const a = el.src || {}, video = a.video;
    if (el.type === 'video' && !video) throw new Error('video src is not resolved to frames');
    const srcs = video ? R.clips[video.key] : [a.src || 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(a.svg || '')];
    const box = document.createElement('div');
    box.style.cssText = 'position:absolute;inset:0;overflow:hidden;border-radius:' + (el.radius || 0) + 'px';
    const pic = document.createElement('div');
    pic.style.cssText = 'position:absolute;inset:0';
    const [fx, fy] = el.focal || [0.5, 0.5];
    const imgs = srcs.map((s) => {
      const i = new Image(); i.src = s; // settle() awaits every img's decode before the first seek
      i.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:none;object-fit:'
        + (el.fit || 'cover') + ';object-position:' + fx * 100 + '% ' + fy * 100 + '%';
      return pic.appendChild(i);
    });
    box.appendChild(pic);
    if (el.tint) {
      const tint = document.createElement('div');
      tint.style.cssText = 'position:absolute;inset:0;opacity:' + (el.tint.alpha ?? 0.3);
      tint.style.backgroundColor = colour(el.tint.color, node);
      box.appendChild(tint);
    }
    node.appendChild(box);
    let shown = null;
    return {
      update(st, t, actx, span) {
        const [from, to] = span || [0, ctx.dur], local = Math.max(0, t - from);
        const k = video ? frame(video, local, el.loop) : 0;
        if (shown !== imgs[k]) { if (shown) shown.style.display = 'none'; shown = imgs[k]; shown.style.display = 'block'; }
        if (video) node.dataset.frame = k;
        if (!el.kenburns) return;
        const z = zoom(el.kenburns, el.focal, to > from ? local / (to - from) : 0);
        pic.style.transformOrigin = z.o[0] * 100 + '% ' + z.o[1] * 100 + '%';
        pic.style.transform = 'translate(' + z.d[0] * 100 + '%,' + z.d[1] * 100 + '%) scale(' + z.s + ')';
      },
    };
  }

  R.media = { frame, zoom, place, picture };

  R.element('video', {
    size: [320, 180],
    build(node, el, ctx) { return picture(node, el, ctx); },
  });
})();
