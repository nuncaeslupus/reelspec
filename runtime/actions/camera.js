// Camera actions: zoom-to, pan, follow, turn, shake on `target: camera`. The camera state is
// {x, y, scale, rotate, jolt}: the design point at the frame centre, the zoom, the degrees and
// how much of x and y is a shake, which moves near and far alike (canvas.js `planes`). Camera entries apply
// after every element entry of the frame, so `follow` reads its target's final state.
'use strict';
(() => {
  const R = window.reelspec;
  const toward = (cam, p, x, y, scale) => {
    cam.x += (x - cam.x) * p; cam.y += (y - cam.y) * p;
    cam.jolt = cam.jolt.map((j) => j * (1 - p));
    if (scale != null) cam.scale += (scale - cam.scale) * p;
  };

  R.action('zoom-to', {
    dur: 0.9, targets: ['to'],
    apply(cam, p, e, ctx) { const c = ctx.aim(e.to, ctx.point(e, 'to')); toward(cam, p, c.x, c.y, e.scale); },
  });
  R.action('pan', {
    dur: 0.8, targets: ['to'],
    apply(cam, p, e, ctx) {
      // `by` from where the camera was as the pan started (so an earlier follow ends here)
      const at = e.by && ctx.camAt(e);
      const c = e.by ? { x: at.x + e.by[0], y: at.y + e.by[1] } : ctx.aim(e.to, ctx.point(e, 'to'));
      toward(cam, p, c.x, c.y);
    },
  });
  // The target's live rest point (a cursor's tip) moved by its translation this frame; a
  // pointer or region without a state of its own stays where it was laid out.
  R.action('follow', {
    dur: 0.5, targets: ['to'],
    apply(cam, p, e, ctx) {
      const st = ctx.state(e.to);
      const c = ctx.aim(e.to, ctx.piece(e.to) || (st ? { x: st.home[0] + st.tx, y: st.home[1] + st.ty } : ctx.point(e, 'to')));
      toward(cam, p, c.x, c.y, e.scale);
    },
  });
  R.action('turn', { dur: 0.9, apply(cam, p, e) { cam.rotate += (e.rotate - cam.rotate) * p; } });
  // Two seeded sines per axis under a sin(pi p) envelope: 0 at both ends, screen px.
  R.action('shake', {
    dur: 0.4, ease: 'linear',
    apply(cam, p, e) {
      const amp = (e.px || 8) * Math.sin(Math.PI * p) / cam.scale, s = (e.seed || 0) * 16, n = R.util.rnd;
      const wave = (i) => Math.sin(2 * Math.PI * (p * (5 + 4 * n(s + i)) + n(s + i + 8)));
      const [x, y] = [amp * (0.7 * wave(0) + 0.3 * wave(1)), amp * (0.7 * wave(2) + 0.3 * wave(3))];
      cam.x += x; cam.y += y;
      cam.jolt = [cam.jolt[0] + x, cam.jolt[1] + y];
    },
  });
})();
