// Camera actions: zoom-to, pan, follow, shake on `target: camera`. The camera state is
// {x, y, scale}: the design point at the frame centre and the zoom. Camera entries apply
// after every element entry of the frame, so `follow` reads its target's final state.
'use strict';
(() => {
  const R = window.reelspec;
  const toward = (cam, p, x, y, scale) => {
    cam.x += (x - cam.x) * p; cam.y += (y - cam.y) * p;
    if (scale != null) cam.scale += (scale - cam.scale) * p;
  };

  R.action('zoom-to', {
    dur: 0.9, targets: ['to'],
    apply(cam, p, e, ctx) { const c = ctx.point(e, 'to'); toward(cam, p, c.x, c.y, e.scale); },
  });
  R.action('pan', {
    dur: 0.8, targets: ['to'],
    apply(cam, p, e, ctx) {
      // `by` from where the camera was as the pan started (so an earlier follow ends here)
      const at = e.by && ctx.camAt(e);
      const c = e.by ? { x: at.x + e.by[0], y: at.y + e.by[1] } : ctx.point(e, 'to');
      toward(cam, p, c.x, c.y);
    },
  });
  // The target's live rest point (a cursor's tip) moved by its translation this frame; a
  // pointer or region without a state of its own stays where it was laid out.
  R.action('follow', {
    dur: 0.5, targets: ['to'],
    apply(cam, p, e, ctx) {
      const st = ctx.state(e.to);
      const c = ctx.piece(e.to) || (st ? { x: st.home[0] + st.tx, y: st.home[1] + st.ty } : ctx.point(e, 'to'));
      toward(cam, p, c.x, c.y, e.scale);
    },
  });
  // Two seeded sines per axis under a sin(pi p) envelope: 0 at both ends, screen px.
  R.action('shake', {
    dur: 0.4, ease: 'linear',
    apply(cam, p, e) {
      const amp = (e.px || 8) * Math.sin(Math.PI * p) / cam.scale, s = (e.seed || 0) * 16, n = R.util.rnd;
      const wave = (i) => Math.sin(2 * Math.PI * (p * (5 + 4 * n(s + i)) + n(s + i + 8)));
      cam.x += amp * (0.7 * wave(0) + 0.3 * wave(1));
      cam.y += amp * (0.7 * wave(2) + 0.3 * wave(3));
    },
  });
})();
