// `mask` of any element: it shows only inside a shape or a text (cutout.py). One SVG <mask> for
// each masked element, drawn again when something in it changes, in the element's own px; the
// element's wipes (R.mask) cut what is left.
//   reelspec.cutout(node, state): applies `state.props.mask` to the node, after R.mask
//   reelspec.cutout.of(node): the CSS `mask` of that cut-out alone, for a copy of the node
//   reelspec.cutout.clip(node): the `clip-path` that goes with it
//   reelspec.cutout.tween(from, to, p): the mask's fields on their way (`animate`)
'use strict';
(() => {
  const R = window.reelspec;
  const NS = 'http://www.w3.org/2000/svg';
  const REACH = 4000; // px around the element where an `invert`ed mask still shows it
  const ROOM = 1.02; // a text's edges, smoothed, need a little more than its ink
  const cuts = new Map(); // node -> {id, mask, shape, blur, key}
  let defs = null, count = 0, pen = null;

  const make = (tag, a = {}, up = null) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(a)) n.setAttribute(k, v);
    return up ? up.appendChild(n) : n;
  };
  // a length: px, '40%' or, on its way from one to the other, [share, px]
  const both = (v) => (Array.isArray(v) ? v : typeof v === 'string' ? [parseFloat(v) / 100, 0] : [0, v]);
  const share = (v, all) => { const [k, px] = both(v); return k * all + px; };
  const look = (m) => (typeof m === 'string' ? { kind: m } : m);

  // A text's lines in the middle of a w x h box, as large as fits unless `size` says it.
  function written(g, m, w, h) {
    const lines = String(m.text).split('\n');
    const css = 'font-family:var(--font-' + (m.font || 'heading') + '),sans-serif;font-weight:' + (m.weight || 900) + ';text-anchor:middle;white-space:pre';
    const texts = lines.map((line) => { const t = make('text', { style: css, 'font-size': 100 }, g); t.textContent = line; return t; });
    pen ||= document.createElement('canvas').getContext('2d');
    const cs = getComputedStyle(texts[0]);
    pen.font = cs.fontWeight + ' 100px ' + cs.fontFamily;
    pen.textAlign = 'center';
    pen.letterSpacing = '0px';
    const gap = (m.spacing || 0) / (m.size || 100) * 100; // `spacing` is px at `size`, else at 100
    const ink = lines.map((line) => { const q = pen.measureText(line), wide = gap * [...line].length / 2; return { l: q.actualBoundingBoxLeft + wide, r: q.actualBoundingBoxRight + wide, t: q.actualBoundingBoxAscent, b: q.actualBoundingBoxDescent }; });
    const l = Math.max(...ink.map((q) => q.l)), r = Math.max(...ink.map((q) => q.r));
    const top = ink[0].t, tall = top + 100 * (lines.length - 1) + ink[lines.length - 1].b;
    const k = m.size ? m.size / 100 : Math.min(w / ((l + r) || 1), h / (tall || 1)) / ROOM;
    texts.forEach((t, i) => {
      t.setAttribute('font-size', 100 * k);
      if (gap) t.style.letterSpacing = gap * k + 'px';
      t.setAttribute('x', w / 2 + (l - r) / 2 * k);
      t.setAttribute('y', h / 2 + (top + 100 * i - tall / 2) * k);
    });
  }

  function drawn(g, m, w, h) {
    g.replaceChildren();
    if (m.text != null) { written(g, m, w, h); return; }
    const kind = m.kind || 'rect', c = Math.min(w, h) / 2;
    if (kind === 'rect') make('rect', { width: w, height: h, rx: m.radius || 0 }, g);
    else if (kind === 'ellipse') make('ellipse', { cx: w / 2, cy: h / 2, rx: w / 2, ry: h / 2 }, g);
    else if (kind === 'circle') make('circle', { cx: w / 2, cy: h / 2, r: c }, g);
    else if (kind === 'path') {
      const p = make('path', { d: m.path }, g), b = p.getBBox();
      const k = Math.min(b.width ? w / b.width : Infinity, b.height ? h / b.height : Infinity);
      p.setAttribute('transform', 'translate(' + (w / 2 - (b.x + b.width / 2) * k) + ' ' + (h / 2 - (b.y + b.height / 2) * k) + ') scale(' + k + ')');
    } else make('path', { d: R.pathOf(R.outline(kind, m, w, h).corners) }, g);
  }

  function cut(node) {
    let c = cuts.get(node);
    if (c) return c;
    if (!defs || !defs.isConnected) {
      const svg = make('svg', { 'aria-hidden': 'true', style: 'position:absolute;width:0;height:0' }, document.body);
      defs = make('defs', {}, svg);
    }
    for (const [n, old] of cuts) if (!n.isConnected) { old.mask.remove(); old.blur.parentNode.remove(); cuts.delete(n); } // of a board shown before
    const id = 'rs-cut-' + count++;
    const mask = make('mask', { id, maskUnits: 'userSpaceOnUse' }, defs);
    const blur = make('feGaussianBlur', {}, make('filter', { id: id + '-soft', filterUnits: 'userSpaceOnUse' }, defs));
    c = { id, mask, blur, back: make('rect', {}, mask), soft: make('g', {}, mask), key: null };
    c.turned = make('g', {}, c.soft);
    c.shape = make('g', {}, c.turned);
    cuts.set(node, c);
    return c;
  }

  R.cutout = (node, st) => {
    const m = st.props && st.props.mask != null ? look(st.props.mask) : null;
    if (!m) return;
    const c = cut(node), w = node.offsetWidth, h = node.offsetHeight;
    const key = JSON.stringify([m, w, h, document.fonts.status]);
    if (key !== c.key) {
      c.key = key;
      const [x, y, bw, bh] = m.at ? [share(m.at[0], w), share(m.at[1], h), share(m.at[2], w), share(m.at[3], h)] : [0, 0, w, h];
      const all = { x: -REACH, y: -REACH, width: w + 2 * REACH, height: h + 2 * REACH };
      for (const n of [c.mask, c.back, c.blur.parentNode]) for (const [k, v] of Object.entries(all)) n.setAttribute(k, v);
      c.back.setAttribute('fill', m.invert ? '#fff' : '#000');
      c.shape.setAttribute('fill', m.invert ? '#000' : '#fff');
      c.inside = !m.invert;
      const in1 = Math.min(1.5 * (m.soft || 0), bw / 4, bh / 4); // a soft edge fades inside its box
      drawn(c.shape, m, bw - 2 * in1, bh - 2 * in1);
      c.shape.setAttribute('transform', 'translate(' + in1 + ' ' + in1 + ')');
      const [ox, oy] = m.origin || [0.5, 0.5], [px, py] = [ox * bw, oy * bh], k = m.scale ?? 1;
      c.turned.setAttribute('transform', 'translate(' + (x + px) + ' ' + (y + py) + ') rotate(' + (m.rotate || 0) + ') scale(' + k + ') translate(' + -px + ' ' + -py + ')');
      c.blur.setAttribute('stdDeviation', m.soft || 0);
      if (m.soft) c.soft.setAttribute('filter', 'url(#' + c.id + '-soft)'); else c.soft.removeAttribute('filter');
    }
    const wipe = st.mask ? node.style.mask : '';
    node.style.mask = R.cutout.of(node) + (wipe ? ',' + wipe : '');
    if (wipe) node.style.maskComposite = 'intersect';
    if (!st.clip) node.style.clipPath = R.cutout.clip(node);
  };
  R.cutout.of = (node) => (cuts.has(node) ? 'url("#' + cuts.get(node).id + '")' : '');
  // Chromium leaves what an element draws outside its box unmasked in the tiles of the page that
  // the box does not touch (its overflow, a shadow, a glow), so all of that is cut away.
  R.cutout.clip = (node) => (cuts.has(node) && cuts.get(node).inside ? 'inset(0)' : '');
  R.cutout.tween = (from, to, p) => {
    const a = look(from), out = { ...a }, rest = { scale: 1, rotate: 0, soft: 0, at: [0, 0, '100%', '100%'], origin: [0.5, 0.5] };
    const mix = (u, v) => u + (v - u) * p;
    for (const [k, v] of Object.entries(to)) {
      const u = a[k] ?? rest[k];
      if (k === 'at') out.at = u.map((n, i) => both(n).map((q, j) => mix(q, both(v[i])[j])));
      else if (k === 'origin') out.origin = u.map((n, i) => mix(n, v[i]));
      else out[k] = k === 'scale' && u > 0 && v > 0 ? u * (v / u) ** p : mix(u, v); // a zoom as even to the eye
    }
    return out;
  };
})();
