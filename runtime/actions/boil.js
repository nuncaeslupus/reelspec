// boil: the element shakes between a few redrawn copies of itself. The action sets st.boil
// {copy, by}; canvas.js draws it with R.boil, an SVG filter that bends the element along
// smooth noise, a different noise for each copy.
'use strict';
(() => {
  const R = window.reelspec;
  const NS = 'http://www.w3.org/2000/svg';
  const RATE = 8, COPIES = 3, BY = 5; // defaults: copies a second, how many, px
  const EDGE = 80; // px drawn past the box: a hand-drawn line, a shadow
  const STEP = 64; // boxes share a filter per this many px

  R.action('boil', {
    dur: 0.1, ease: 'linear',
    apply(st, p, e, ctx, s) {
      if (e.dur != null && p >= 1) return;
      const copy = Math.floor(s * (e.rate || RATE) + 1e-6) % (e.versions || COPIES);
      st.boil = { copy, by: e.by != null ? e.by : BY };
    },
  });

  let defs = null;
  // The CSS filter that draws `node` as copy number `copy`. One <filter> for each copy,
  // distance and size, made when first asked for. Its region is in px, not a share of the
  // box: a thin line has room to move too.
  R.boil = (node, { copy, by }) => {
    const [w, h] = [node.offsetWidth, node.offsetHeight].map((v) => Math.ceil(v / STEP) * STEP);
    const id = ['rs-boil', copy, String(by).replace('.', '_'), w, h].join('-');
    if (!defs) {
      const svg = document.createElementNS(NS, 'svg');
      svg.style.cssText = 'position:absolute;width:0;height:0';
      svg.setAttribute('aria-hidden', 'true');
      defs = svg.appendChild(document.createElementNS(NS, 'defs'));
      document.body.appendChild(svg);
    }
    if (!document.getElementById(id)) {
      const m = EDGE + 2 * by;
      const f = defs.appendChild(document.createElementNS(NS, 'filter'));
      const add = (tag, a) => { const c = f.appendChild(document.createElementNS(NS, tag)); for (const [k, v] of Object.entries(a)) c.setAttribute(k, v); };
      for (const [k, v] of Object.entries({ id, filterUnits: 'userSpaceOnUse', x: -m, y: -m, width: w + 2 * m, height: h + 2 * m, 'color-interpolation-filters': 'sRGB' })) f.setAttribute(k, v);
      add('feTurbulence', { type: 'fractalNoise', baseFrequency: 0.014, numOctaves: 2, seed: 7 + 13 * copy, result: 'noise' });
      add('feDisplacementMap', { in: 'SourceGraphic', in2: 'noise', scale: 4 * by, xChannelSelector: 'R', yChannelSelector: 'G' });
    }
    return 'url(#' + id + ')';
  };
})();
