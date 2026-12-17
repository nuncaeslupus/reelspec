// Actions of the deferred elements: burst (sparkle) and stick (sticker). burst hands its
// progress to the sparkle as props._burst (elements/extra.js draws the stars from it);
// stick scales from `from` with a damped wobble that is exactly at rest at p = 1.
'use strict';
(() => {
  const R = window.reelspec;

  R.action('burst', { dur: 0.9, enter: true, ease: 'linear', apply(st, p) { st.props._burst = p; } });
  R.action('stick', {
    dur: 0.6, enter: true, ease: 'linear',
    apply(st, p, e) {
      if (p >= 1) return;
      const from = e.from != null ? e.from : 1.8, d = Math.pow(1 - p, 2);
      st.scale *= 1 + (from - 1) * d * Math.cos(3 * Math.PI * p);
      st.rotate += 8 * d * Math.sin(3 * Math.PI * p);
      st.opacity *= Math.min(1, 5 * p);
    },
  });
})();
