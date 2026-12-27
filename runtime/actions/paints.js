// Colour filters, blend modes and gradients (R40): what `filter`, `blend` and a gradient `fill`
// or `color` draw (fields: src/reelspec/paints.py).
//
//   reelspec.looks.filter(node, spec) -> CSS filter of an element's `filter` this frame
//   reelspec.looks.tween(a, b, p) -> the `filter` between two, each missing field at rest
//   reelspec.gradient.is(v) -> whether a paint is a gradient
//   reelspec.gradient.between(a, b, base, p) -> the paint between two (either may be a plain
//                                colour; undefined: `base`), a gradient at every p
//   reelspec.gradient.box(node, v, [x, y, w, h]) -> {from, to, stops}: its line across the box,
//                                the way of `angle` (0 to the right, 90 down), and its colours
//   reelspec.gradient.svg(shape, v, box) -> a paint url of the shape's own gradient
//   reelspec.gradient.text(x, v, node) paints the letters of x in it, or (v null) puts them back
//   reelspec.gradient.at(g, x, y) -> [r, g, b, a] (0..255, a 0..1) of a `box` at a point
'use strict';
(() => {
  const R = window.reelspec, NS = 'http://www.w3.org/2000/svg';
  const lerp = (a, b, p) => a + (b - a) * p;
  const svgEl = (tag, attrs) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
  let defs = null, count = 0; // ids, unique on the page
  function shared() {
    if (!defs) {
      const svg = svgEl('svg', { 'aria-hidden': 'true' });
      svg.style.cssText = 'position:absolute;width:0;height:0';
      defs = svg.appendChild(svgEl('defs', {}));
      document.body.appendChild(svg);
    }
    return defs;
  }

  const USUAL = { border: { width: 6 }, volume: { amount: 0.6, from: 225, shine: 0.4 }, shadow: { amount: 0.35, lean: 0.6, length: 0.35, soft: 5 } };
  const REST = { blur: 0, brightness: 1, contrast: 1, saturation: 1, hue: 0 };
  const CSS_OF = { brightness: 'brightness', contrast: 'contrast', saturation: 'saturate' };
  const tints = new WeakMap(); // node -> its tint's colour matrix
  // The tint as a matrix: each point of the picture moved to the colour, as light as it was.
  function tint(node, { color, amount = 1 }) {
    let m = tints.get(node);
    if (!m) {
      const f = shared().appendChild(svgEl('filter', { id: 'rs-tint-' + ++count, x: 0, y: 0, width: 1, height: 1, 'color-interpolation-filters': 'sRGB' }));
      for (const [k, v] of [['x', '-20%'], ['y', '-20%'], ['width', '140%'], ['height', '140%']]) f.setAttribute(k, v);
      tints.set(node, m = f.appendChild(svgEl('feColorMatrix', { type: 'matrix' })));
    }
    const c = R.tween.rgba(R.tween.value(color, '', node), node), light = [0.2126, 0.7152, 0.0722];
    m.setAttribute('values', [0, 1, 2].map((i) => light.map((l, j) => (i === j ? 1 - amount : 0) + amount * l * c[i]).join(' ') + ' 0 0').join(' ') + ' 0 0 0 1 0');
    return 'url(#' + m.parentNode.id + ')';
  }
  function filter(node, f) {
    const out = Object.entries(CSS_OF).filter(([k]) => (f[k] ?? 1) !== 1).map(([k, fn]) => fn + '(' + Math.max(0, f[k]) + ')');
    if (f.hue) out.push('hue-rotate(' + f.hue + 'deg)');
    if (f.tint && (f.tint.amount ?? 1) > 0) out.push(tint(node, f.tint));
    const finish = R.finish.filter(node, f);
    if (finish) out.push(finish);
    if (f.blur > 0) out.push('blur(' + f.blur + 'px)');
    return out.join(' ');
  }
  const tween = (a = {}, b, p) => {
    const out = { ...a };
    for (const [k, rest] of Object.entries(REST)) if (b[k] != null) out[k] = lerp(a[k] ?? rest, b[k], p);
    // a border, a volume or a shadow grows from none
    const lit = (v) => (typeof v === 'number' ? { amount: v } : v);
    for (const [k, none] of [['border', { width: 0 }], ['volume', { amount: 0 }], ['shadow', { amount: 0 }]]) {
      if (b[k] == null) continue;
      const usual = USUAL[k], had = lit(a[k]), to = had ? lit(b[k]) : { ...usual, ...lit(b[k]) }, from = had || { ...to, ...none };
      out[k] = { ...from, ...to };
      for (const n of Object.keys(usual)) if (to[n] != null || from[n] != null) out[k][n] = lerp(from[n] ?? usual[n], to[n] ?? from[n] ?? usual[n], p);
      if (to.color && from.color && to.color !== from.color) out[k].color = R.tween.mix(R.paint(from.color), R.paint(to.color), p);
    }
    if (b.tint) {
      const from = a.tint || { color: b.tint.color ?? 'transparent', amount: 0 }, to = { ...a.tint, ...b.tint };
      out.tint = { color: R.tween.mix(R.paint(from.color), R.paint(to.color ?? from.color), p), amount: lerp(from.amount ?? 1, to.amount ?? 1, p) };
    }
    return out;
  };
  R.looks = { filter, tween };

  const is = (v) => !!v && typeof v === 'object' && Array.isArray(v.gradient);
  const one = (c) => (c === 'none' ? 'transparent' : typeof c === 'string' ? R.paint(c) : c);
  const listOf = (v, base) => (is(v) ? v.gradient.map(one) : [one(v === undefined ? base : v)]);
  // the same gradient in n * m + 1 colours, so that two of them pair up
  const spread = (list, n) => Array.from({ length: n + 1 }, (_, i) => {
    const at = i / n * (list.length - 1), k = Math.min(Math.floor(at), list.length - 2);
    return list.length === 1 ? list[0] : at === k ? list[k] : at === k + 1 ? list[k + 1] : R.tween.mix(list[k], list[k + 1], at - k);
  });
  function between(a, b, base, p) {
    if (p >= 1) return b;
    const [x, y] = [listOf(a, base), listOf(b, base)], n = Math.max(1, x.length - 1) * Math.max(1, y.length - 1);
    const [s, e] = [spread(x, n), spread(y, n)], to = is(b) ? b.angle ?? 0 : a.angle ?? 0, from = is(a) ? a.angle ?? 0 : to;
    return { gradient: s.map((c, i) => R.tween.mix(c, e[i], p)), angle: lerp(from, to, p) };
  }
  const STEPS = 8; // colours drawn between two stops: mixed as `animate` mixes them, with no grey middle
  function box(node, v, [x, y, w, h]) {
    const colours = v.gradient.map((c) => R.tween.rgba(R.tween.value(typeof c === 'string' ? R.paint(c) : c, 'transparent', node), node));
    const stops = colours.flatMap((c, i) => {
      if (!i) return [c];
      const last = colours[i - 1], clear = (q, other) => (q[3] ? q : [...other.slice(0, 3), 0]); // a clear one: of the other's colour
      return Array.from({ length: STEPS }, (_, k) => R.tween.blend(clear(last, c), clear(c, last), (k + 1) / STEPS));
    });
    const q = (v.angle ?? 0) * Math.PI / 180, [cos, sin] = [Math.cos(q), Math.sin(q)], half = (Math.abs(w * cos) + Math.abs(h * sin)) / 2, [cx, cy] = [x + w / 2, y + h / 2];
    return { from: [cx - half * cos, cy - half * sin], to: [cx + half * cos, cy + half * sin], stops: stops.map((s) => [...s.slice(0, 3).map((c) => c * 255), s[3]]) };
  }
  const css = (c) => 'rgba(' + c.slice(0, 3).map((x) => Math.round(x)).join(',') + ',' + c[3] + ')';
  const drawn = new WeakMap(); // a shape -> its <linearGradient>
  function svg(shape, v, b) {
    let g = drawn.get(shape);
    if (!g) {
      const d = shape.parentNode.appendChild(svgEl('defs', {}));
      drawn.set(shape, g = d.appendChild(svgEl('linearGradient', { id: 'rs-gradient-' + ++count, gradientUnits: 'userSpaceOnUse' })));
    }
    const o = shape._gradient = { ...box(shape.parentNode, v, b), of: v };
    for (const [k, n] of [['x1', o.from[0]], ['y1', o.from[1]], ['x2', o.to[0]], ['y2', o.to[1]]]) g.setAttribute(k, n);
    g.replaceChildren(...o.stops.map((c, i) => svgEl('stop', { offset: i / (o.stops.length - 1), 'stop-color': css(c), 'stop-opacity': 1 })));
    return 'url(#' + g.id + ')';
  }
  // The letters stand in the middle colour for what copies them (letters.js) or measures them.
  function text(x, v, node) {
    if (!v) {
      if (x._gradient) Object.assign(x.style, { backgroundImage: '', webkitBackgroundClip: '', webkitTextFillColor: '' });
      x._gradient = null;
      return;
    }
    const w = x.offsetWidth, h = x.offsetHeight, o = x._gradient = box(node, v, [0, 0, w, h]);
    Object.assign(x.style, {
      backgroundImage: 'linear-gradient(' + ((v.angle ?? 0) + 90) + 'deg,' + o.stops.map((c, i) => css(c) + ' ' + i / (o.stops.length - 1) * 100 + '%').join(',') + ')',
      webkitBackgroundClip: 'text', webkitTextFillColor: 'transparent', color: css(at(o, w / 2, h / 2)),
    });
  }
  function at({ from, to, stops }, x, y) {
    const [dx, dy] = [to[0] - from[0], to[1] - from[1]], len = dx * dx + dy * dy;
    const k = len ? Math.max(0, Math.min(1, ((x - from[0]) * dx + (y - from[1]) * dy) / len)) * (stops.length - 1) : 0, i = Math.min(Math.floor(k), stops.length - 2);
    return stops[i].map((c, j) => lerp(c, stops[i + 1][j], k - i));
  }
  R.gradient = { is, between, box, svg, text, at, css };
})();
