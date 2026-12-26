// Easing and tweened paint (R24), shared by the canvas engine and actions/motion.js.
//
//   reelspec.tween.ease(spec) -> (x 0..1) -> progress: a name (EASES), a cubic-bezier
//                                [x1, y1, x2, y2], "steps(n)" or a strength {bounce: 0.4}
//   reelspec.tween.mix(a, b, p) -> {a, b, p}: a value tweening from a (undefined: the
//                                element's own value this frame) to b at eased progress p
//   reelspec.tween.paint(node, st, owners): after an element's update, draws st.fill,
//                                st.stroke, st.color (mixed in OKLab), st.size and st.origin
//                                on its node (owners: every element's node, so a nested
//                                element keeps its own paint); a diagram's open lines
//                                (data-line) take no fill, its arrow heads (data-head) the stroke's
//   reelspec.tween.value(v, base, node) -> CSS colour of a tweened one at this frame
//   reelspec.tween.rgba(css, node) -> [r, g, b, a] in 0..1; blend(a, b, p) mixes two of them
//   reelspec.tween.colour(a, b, p) -> CSS colour: from a to b, `none` as transparent
//   reelspec.tween.size(v, [w, h]) -> [w, h]: a tweened st.size at this frame, numerically
//                                (base [w, h]: the element's own size)
//   reelspec.tween.width(st, base) -> px: an element's line width at this frame, st.width
//                                tweened from its own `base`; each element draws its own line
//   reelspec.tween.unpaint(node): before the element's update, puts back every style paint
//                                wrote on the last frame, so a frame depends on t only
'use strict';
(() => {
  const R = window.reelspec;
  const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));

  // cubic-bezier(x1, y1, x2, y2) as a function of x, solved by bisection (deterministic).
  function bezier(x1, y1, x2, y2) {
    const at = (a, b, s) => 3 * a * s * (1 - s) * (1 - s) + 3 * b * s * s * (1 - s) + s * s * s;
    return (x) => {
      let lo = 0, hi = 1;
      for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (at(x1, x2, m) < x) lo = m; else hi = m; }
      return at(y1, y2, (lo + hi) / 2);
    };
  }
  // A swing that passes the end by about `strength` of the way at first, then less each time.
  const swing = (half, strength) => {
    const fall = half * Math.log((1 - 1 / half) / strength);
    return (x) => 1 - Math.exp(-fall * x) * (1 - x) * Math.cos(half * Math.PI * x);
  };
  // A ball dropped on the end: it rebounds to `strength` of the way, then to that share again.
  function bounce(strength) {
    const r = Math.sqrt(strength), total = 1 + 2 * (r + r * r + r * r * r);
    return (x) => {
      let s = x * total, height = 1;
      if (x >= 1 || s < 1) return x >= 1 ? 1 : s * s;
      s -= 1;
      for (let i = 0, half = r; i < 3; i++, half *= r) {
        height *= strength;
        if (s < 2 * half) { const u = s / half - 1; return 1 - height * (1 - u * u); }
        s -= 2 * half;
      }
      return 1;
    };
  }
  const STRENGTHS = { spring: (k) => swing(2.5, k), elastic: (k) => swing(4.5, k), bounce };
  const EASES = {
    linear: (x) => x,
    in: (x) => x * x * x,
    out: (x) => 1 - Math.pow(1 - x, 3),
    'in-out': (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    soft: bezier(0.4, 0, 0.2, 1),
    spring: (x) => 1 - Math.exp(-6 * x) * Math.cos(2.5 * Math.PI * x), // closed form, 1 at x = 1
    bounce: bounce(0.25),
    elastic: swing(4.5, 0.4),
    ease: bezier(0.25, 0.1, 0.25, 1),
    'ease-in': bezier(0.42, 0, 1, 1),
    'ease-out': bezier(0, 0, 0.58, 1),
    'ease-in-out': bezier(0.42, 0, 0.58, 1),
  };
  function ease(spec) {
    if (Array.isArray(spec)) return bezier(...spec);
    if (spec && typeof spec === 'object') { const [[name, k]] = Object.entries(spec); return STRENGTHS[name](k); }
    const steps = /^steps\((\d+)\)$/.exec(spec);
    if (steps) { const n = Math.max(1, Number(steps[1])); return (x) => (x >= 1 ? 1 : Math.floor(x * n) / n); }
    if (!Object.hasOwn(EASES, spec)) throw new Error('unknown ease ' + JSON.stringify(spec));
    return EASES[spec];
  }

  // Colours: any CSS colour (var() included, resolved under node) -> [r, g, b, a] in 0..1.
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  function rgba(css, node) {
    const probe = node.appendChild(document.createElement('i'));
    probe.style.cssText = 'display:none'; probe.style.color = css;  // property setter: no extra declarations
    const c = getComputedStyle(probe).color;
    probe.remove();
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = c;
    pen.fillRect(0, 0, 1, 1);
    const d = pen.getImageData(0, 0, 1, 1).data;
    return [d[0] / 255, d[1] / 255, d[2] / 255, d[3] / 255];
  }
  const lin = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  const enc = (c) => 255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);
  function oklab([r, g, b]) {
    [r, g, b] = [lin(r), lin(g), lin(b)];
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
  }
  function srgb([L, a, b]) {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s].map((c) => Math.round(enc(clamp(c))));
  }
  const lerp = (a, b, p) => a + (b - a) * p;

  const mix = (a, b, p) => ({ a, b, p });
  // A tweened value at this frame: v is undefined (base), a plain value, or mix(a, b, p).
  function value(v, base, blend) {
    if (v === undefined) return base;
    if (!v || typeof v !== 'object' || Array.isArray(v)) return v;
    if (v.p >= 1) return value(v.b, base, blend);
    if (v.p <= 0) return value(v.a, base, blend);
    return blend(value(v.a, base, blend), value(v.b, base, blend), v.p);
  }
  const colour = (node) => (x, y, p) => {
    const [c, d] = [rgba(x, node), rgba(y, node)];
    const [r, g, b] = srgb(oklab(c).map((v, i) => lerp(v, oklab(d)[i], p)));
    return 'rgba(' + r + ', ' + g + ', ' + b + ', ' + clamp(lerp(c[3], d[3], p)) + ')';
  };
  // between two [r, g, b, a] in 0..1, in OKLab
  const blend = (c, d, p) => {
    const [k, m] = [oklab(c), oklab(d)];
    return [...srgb(k.map((v, i) => lerp(v, m[i], p))).map((v) => v / 255), clamp(lerp(c[3], d[3], p))];
  };
  const between = (x, y, p, node = document.body) => colour(node)(x === 'none' ? 'transparent' : x, y === 'none' ? 'transparent' : y, p);
  const sized = ([w0, h0], [w1, h1], p) => [lerp(w0, w1, p), lerp(h0, h1, p)];

  const GEOMETRY = 'rect, ellipse, circle, path, polygon, polyline';
  const ORIGINS = { center: [0.5, 0.5], left: [0, 0.5], right: [1, 0.5], top: [0.5, 0], bottom: [0.5, 1] };
  const written = new Map(); // node -> [[styled node, property, its value before]]

  // Puts back what paint wrote on node's last frame (before the element's own update).
  function unpaint(node) {
    for (const [n, prop, v] of (written.get(node) || []).reverse()) n.style[prop] = v;
    written.delete(node);
  }
  function paint(node, st, owners) {
    if (st.fill === undefined && st.stroke === undefined && st.color === undefined && !st.size && !st.origin) return;
    const log = [];
    written.set(node, log);
    const put = (n, prop, v) => { log.push([n, prop, n.style[prop]]); n.style[prop] = v; };
    const own = (n) => { let o = n; while (!owners.has(o)) o = o.parentElement; return o === node; };
    const under = (sel) => [...node.querySelectorAll(sel)].filter(own);
    const geo = under(GEOMETRY), drawn = geo.length || 'piece' in node.dataset, inked = geo.filter((n) => !('under' in n.dataset)), filled = geo.filter((n) => !('line' in n.dataset)), box = node.firstElementChild || node;
    const tint = (v, targets) => {
      if (v === undefined) return;
      const css = targets.map(([n, prop]) => value(v, getComputedStyle(n)[prop], colour(node)));
      targets.forEach(([n, prop], i) => put(n, prop, css[i]));
    };
    tint(st.fill, drawn ? filled.map((n) => [n, 'fill']) : [[box, 'backgroundColor']]);
    tint(st.stroke, drawn ? inked.flatMap((n) => ('head' in n.dataset ? [[n, 'stroke'], [n, 'fill']] : [[n, 'stroke']])) : [[box, 'borderColor']]);
    tint(st.color, [node, ...under('*')].filter((n) => n === node || (n.style.color && !('word' in n.dataset))).map((n) => [n, 'color']));
    if (st.size) {
      const [w, h] = value(st.size, [node.offsetWidth, node.offsetHeight], sized);
      put(node, 'width', w + 'px');
      put(node, 'height', h + 'px');
    }
    if (st.origin && !('piece' in node.dataset)) put(node, 'transformOrigin', ORIGINS[st.origin].map((f) => f * 100 + '%').join(' ')); // (a diagram's piece sets its own)
  }

  // The CSS scale of a state (f: times more), its one-axis scales (sx, sy) included.
  R.scaled = (st, f = 1) => 'scale(' + st.scale * f * st.sx + (st.sx === st.sy ? '' : ',' + st.scale * f * st.sy) + ')';

  R.tween = { origins: ORIGINS, ease, mix, rgba, blend, value: (v, base, node) => value(v, base, colour(node)), paint, unpaint, eases: EASES, colour: between, size: (v, base) => value(v, base, sized), width: (st, base) => value(st.width, base, lerp) };
})();
