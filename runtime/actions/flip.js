// Effects on any element: flip (a 3D turn about its middle; `flip` with `text` changes the
// words while it stands edge on) and pixelate (blocks that grow as it fades). They set
// st.flip {axis, deg} and st.pixels (block px); canvas.js draws both.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const NS = 'http://www.w3.org/2000/svg';
  const BLOCK = 28, STEPS = 7; // default largest block, design px; how many sizes on the way

  R.action('flip-in', { dur: 0.6, enter: true, apply(st, p, e) { if (p <= 0) st.opacity = 0; else st.flip = { axis: e.axis, deg: 90 * (1 - p) }; } });
  R.action('flip-out', { dur: 0.6, exit: true, ease: 'in', apply(st, p, e) { if (p >= 1) st.opacity = 0; else st.flip = { axis: e.axis, deg: -90 * p }; } });
  R.action('flip', {
    dur: 0.7, ease: 'in-out',
    apply(st, p, e) {
      if (p >= 0.5 && e.text != null) { st.props.text = e.text; st.props._math = e._math; }
      st.flip = { axis: e.axis, deg: p < 0.5 ? -180 * p : 180 * (1 - p) };
    },
  });

  function look(st, k, e) {
    if (k <= 0) { st.opacity = 0; return; }
    if (k >= 1) return;
    const u = Math.ceil((1 - k) * STEPS) / STEPS; // the blocks grow in steps, as pixels do
    st.pixels = Math.max(2, Math.round((e.size != null ? e.size : BLOCK) * u));
    st.opacity *= clamp(k / 0.5);
  }
  R.action('pixelate-in', { dur: 0.8, enter: true, ease: 'linear', apply: (st, p, e) => look(st, p, e) });
  R.action('pixelate-out', { dur: 0.8, exit: true, ease: 'linear', apply: (st, p, e) => look(st, 1 - p, e) });

  // A CSS filter that draws a node in blocks of n px: one point of each block, of the
  // node softened first, grown to fill it. One <filter> a size, made when first asked for.
  let defs = null;
  R.pixels = (n) => {
    const id = 'rs-pixels-' + n;
    if (!defs) {
      const svg = document.createElementNS(NS, 'svg');
      svg.style.cssText = 'position:absolute;width:0;height:0';
      svg.setAttribute('aria-hidden', 'true');
      defs = svg.appendChild(document.createElementNS(NS, 'defs'));
      document.body.appendChild(svg);
    }
    if (!document.getElementById(id)) {
      const f = defs.appendChild(document.createElementNS(NS, 'filter')), half = Math.floor(n / 2);
      for (const [k, v] of Object.entries({ id, x: '-10%', y: '-10%', width: '120%', height: '120%', 'color-interpolation-filters': 'sRGB' })) f.setAttribute(k, v);
      const add = (tag, a) => { const c = f.appendChild(document.createElementNS(NS, tag)); for (const [k, v] of Object.entries(a)) c.setAttribute(k, v); };
      add('feGaussianBlur', { in: 'SourceGraphic', stdDeviation: n / 4, result: 'soft' });
      add('feFlood', { x: half, y: half, width: 1, height: 1, 'flood-color': '#000' });
      add('feComposite', { width: n, height: n, x: 0, y: 0 });
      add('feTile', { result: 'dots' });
      add('feComposite', { in: 'soft', in2: 'dots', operator: 'in' });
      add('feMorphology', { operator: 'dilate', radius: n / 2 });
    }
    return 'url(#' + id + ')';
  };
})();
