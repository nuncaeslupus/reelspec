// animate (R24): tweens the keys of `to` from their value at the entry's start (the state
// the earlier entries left this frame) at eased progress p. Numbers tween here; fill,
// stroke, color and size become R.tween.mix values that tween.js draws after the element's
// update (colours in OKLab, from the element's own value when nothing tweened it before).
'use strict';
(() => {
  const R = window.reelspec;
  const { mix } = R.tween;
  const lerp = (a, b, p) => a + (b - a) * p;

  // R.animate(st, p, entry, ctx): an animate entry's apply (set's animate keys use it at p = 1)
  R.action('animate', {
    dur: 0.4,
    apply: (R.animate = (st, p, e, ctx) => {
      const to = e.to;
      for (const k of ['opacity', 'rotate', 'scale']) if (to[k] != null) st[k] = lerp(st[k], to[k], p);
      for (const k of ['fill', 'stroke', 'color']) if (to[k] != null) st[k] = mix(st[k], R.paint(to[k]), p);
      if (to.at) {
        const box = ctx.box(e.target); // design space, at rest
        st.tx = lerp(st.tx, to.at[0] - box.x, p);
        st.ty = lerp(st.ty, to.at[1] - box.y, p);
      }
      const size = to.size || (to.at && to.at.length === 4 ? to.at.slice(2) : null);
      if (size) st.size = mix(st.size, size, p);
      if (e.origin) st.origin = e.origin;
    }),
  });
})();
