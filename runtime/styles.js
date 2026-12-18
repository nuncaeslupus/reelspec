// Style variety: motion profiles, panel surfaces and the v0.3 transitions (see styles.py).
//
//   reelspec.styles.apply(theme)  -> the motion profile {pr, reveal} or null; sets data-surface
//   reelspec.styles.transitions   -> {kind: (e, incoming, W, H, zoom) -> {opacity, transform, clip, filter}}
//   reelspec.profile              -> the loaded theme's profile (null: the v0.1 easing)
//
// A profile maps a template's entrance window [a, b] to its own curve and speed: x is the
// share of (b - a) * k elapsed since a. Every transition is a function of the eased share e.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const PROFILES = {
    soft: { k: 1, f: (x) => 0.5 - 0.5 * Math.cos(Math.PI * x), reveal: 'line' },
    snappy: { k: 0.6, f: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)), reveal: 'word' },
    bouncy: { k: 1, f: (x) => { const c = 1.9, y = x - 1; return 1 + (c + 1) * y * y * y + c * y * y; }, reveal: 'word' },
    typewriter: { k: 0.8, f: (x) => Math.floor(x * 5) / 5, reveal: 'type' },
    minimal: { k: 0.5, f: (x) => 1 - (1 - x) * (1 - x), reveal: 'line' },
  };

  function apply(theme) {
    const html = document.documentElement;
    if (theme.surface) html.dataset.surface = theme.surface; else delete html.dataset.surface;
    const p = PROFILES[(theme.motion || {}).profile];
    R.profile = p ? { reveal: p.reveal, pr: (t, a, b) => p.f(clamp((t - a) / ((b - a) * p.k))) } : null;
    return R.profile;
  }

  // pixelate: one SVG mosaic filter per block size, made on first use (same output every time)
  let defs = null;
  function pixelFilter(n) {
    const id = 'rs-pix-' + n;
    if (document.getElementById(id)) return 'url(#' + id + ')';
    if (!defs) {
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
      defs = svg.appendChild(document.createElementNS(svg.namespaceURI, 'defs'));
      document.body.appendChild(svg);
    }
    const h = Math.floor(n / 2);
    const f = document.createElementNS(defs.namespaceURI, 'filter');
    f.id = id; f.setAttribute('x', 0); f.setAttribute('y', 0); f.setAttribute('width', 1); f.setAttribute('height', 1);
    f.setAttribute('color-interpolation-filters', 'sRGB');
    f.innerHTML = '<feFlood x="' + h + '" y="' + h + '" width="1" height="1"/><feComposite width="' + n + '" height="' + n + '"/>'
      + '<feTile result="a"/><feComposite in="SourceGraphic" in2="a" operator="in"/><feMorphology operator="dilate" radius="' + h + '"/>';
    defs.appendChild(f);
    return 'url(#' + id + ')';
  }

  const BLINDS = 8;
  const S = (opacity, transform = '', clip = '', filter = '') => ({ opacity, transform, clip, filter });
  const f2 = (x) => x.toFixed(2);
  // The outgoing scene keeps exactly what the incoming one does not cover (scenes share one
  // background, so an uncovered outgoing scene would show through).
  const transitions = {
    push: (e, inc, W, H) => S(1, 'translateY(' + (inc ? (1 - e) * H : -e * H) + 'px)'),
    iris: (e, inc, W, H) => {
      const r = e * Math.hypot(W, H) / 2, cx = W / 2, cy = H / 2;
      const circle = 'M' + f2(cx - r) + ' ' + f2(cy) + 'a' + f2(r) + ' ' + f2(r) + ' 0 1 0 ' + f2(2 * r) + ' 0a' + f2(r) + ' ' + f2(r) + ' 0 1 0 ' + f2(-2 * r) + ' 0Z';
      return inc ? S(1, '', "path('" + circle + "')") : S(1, '', "path(evenodd, 'M0 0H" + W + 'V' + H + "H0Z" + circle + "')");
    },
    // Stripe edges sit on whole page px: a fractional edge is antialiased, and Chromium
    // re-rasters only the invalidated part of the scenes' shared layer, so the blend at that
    // edge depended on the frames seeked before (reverse seek gave other pixels).
    blinds: (e, inc, W, H, z = 1) => {
      const w = W / BLINDS, px = (x) => Math.round(x * z) / z, d = [];
      const rect = (x0, x1) => 'M' + px(x0) + ' 0H' + px(x1) + 'V' + Math.ceil(H) + 'H' + px(x0) + 'Z';
      for (let i = 0; i < BLINDS; i++) d.push(inc ? rect(i * w, i * w + w * e) : rect(i * w + w * e, (i + 1) * w));
      return S(1, '', "path('" + d.join('') + "')");
    },
    flip: (e, inc) => {
      const shown = inc ? e >= 0.5 : e < 0.5, a = inc ? -(1 - e) * 180 : e * 180;
      return S(shown ? 1 : 0, 'perspective(1600px) rotateY(' + a.toFixed(2) + 'deg) scale(' + (1 - 0.12 * Math.sin(Math.PI * e)).toFixed(4) + ')');
    },
    'zoom-blur': (e, inc) => {
      const p = inc ? 1 - e : e;
      return S(inc ? e : 1 - e, 'scale(' + (inc ? 1.25 - 0.25 * e : 1 + 0.25 * e) + ')', '', p > 0.01 ? 'blur(' + (p * 14).toFixed(2) + 'px)' : '');
    },
    pixelate: (e, inc) => {
      const n = 2 * Math.round(1 + 15 * Math.sin(Math.PI * e)); // block px: 2 .. 32 .. 2
      const k = clamp((e - 0.4) / 0.2);
      return S(inc ? k : 1 - k, '', '', n > 2 ? pixelFilter(n) : '');
    },
  };

  R.profile = null;
  R.styles = { apply, transitions, profiles: Object.keys(PROFILES) };
})();
