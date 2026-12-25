// The pie and the donut of a chart (chart.js calls R.pie each frame): shares clockwise from
// the top, a gap of GAP px between them, each one's name and value beside it. `reveal: sweep`
// opens the whole like a fan; `rise` grows each share from the centre, `stagger` s after the
// one before. `highlight` pulls one share out and dims the rest. Everything comes from the
// props and t. Hooks for tests: [data-share], [data-value].
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const TAU = 2 * Math.PI;
  const GAP = 3, PULL = 14, DIM = 0.3, NAME = 18, VALUE = 20;
  const mix = (a, k, b) => 'color-mix(in oklab, ' + a + ' ' + k + '%, ' + b + ')';
  const COLOURS = ['var(--ac)', 'var(--ac2)', mix('var(--ac)', 50, 'var(--ac2)'), mix('var(--ac)', 45, 'var(--ink)'),
    mix('var(--ac2)', 45, 'var(--ink)'), 'var(--dim)', mix('var(--ac)', 45, 'var(--dim)'), mix('var(--ac2)', 45, 'var(--dim)')];

  // The outline of a share from angle a to b (0 at the top, clockwise) between radii r0 and r1.
  function share(cx, cy, r0, r1, a, b) {
    const at = (r, t) => (cx + r * Math.sin(t)) + ' ' + (cy - r * Math.cos(t));
    if (b - a >= TAU - 1e-6) { // the whole: two circles
      const ring = (r, way) => 'M' + at(r, 0) + 'A' + [r, r, 0, 0, way].join(' ') + ' ' + at(r, Math.PI) + 'A' + [r, r, 0, 0, way].join(' ') + ' ' + at(r, 0) + 'Z';
      return ring(r1, 1) + (r0 > 0 ? ring(r0, 0) : '');
    }
    const half = (b - a) / 2, mid = a + half, trim = (r) => Math.min(half, Math.asin(Math.min(1, GAP / 2 / r)));
    const [t1, t0] = [trim(r1), r0 > 0 ? trim(r0) : 0], wide = (t) => +(b - a - 2 * t > Math.PI);
    const inner = r0 > 0 ? 'L' + at(r0, b - t0) + 'A' + [r0, r0, 0, wide(t0), 0].join(' ') + ' ' + at(r0, a + t0)
      : 'L' + at(Math.min(r1 / 2, half < Math.PI / 2 ? GAP / 2 / Math.sin(half) : GAP / 2), mid);
    return 'M' + at(r1, a + t1) + 'A' + [r1, r1, 0, wide(t1), 1].join(' ') + ' ' + at(r1, b - t1) + inner + 'Z';
  }

  // c: {svgEl, w, h, px, ink, prog, saying, states, hl, ptr}. Returns {index: mark}.
  R.pie = function pie(svg, p, c) {
    const { svgEl, px, ink } = c, data = p.data.map((v) => Math.max(0, v)), n = data.length, total = data.reduce((a, v) => a + v, 0) || 1;
    const percent = p.values === 'percent';
    const texts = (vs) => { const sum = vs.reduce((a, v) => a + v, 0) || 1; return vs.map((v) => (percent ? Math.round(100 * v / sum) + '%' : c.saying(v))); };
    const named = (i) => p.labels && p.labels[i] != null;
    const bold = { ...ink, 'font-size': px(VALUE), 'font-weight': 700, fill: 'var(--ink)' };
    // room for what is written beside the circle, the same in every state
    const width = (attrs, list) => {
      const probe = svgEl(svg, 'text', attrs), most = Math.max(0, ...list.map((x) => { probe.textContent = x; return probe.getComputedTextLength(); }));
      probe.remove();
      return most;
    };
    const beside = Math.max(width(ink, (p.labels || []).slice(0, n)), p.values ? width(bold, c.states.flatMap(texts)) : 0);
    const tall = (p.labels ? px(NAME) * 1.25 : 0) + (p.values ? px(VALUE) * 1.2 : 0), pull = c.hl != null ? PULL : 0;
    const r1 = Math.max(10, Math.min(c.w / 2 - (beside ? beside + px(18) : 4), c.h / 2 - 4) - pull);
    const r0 = p.kind === 'donut' ? r1 * (p.hole != null ? p.hole : 0.6) : 0;
    const cx = c.w / 2, cy = c.h / 2, open = p.reveal === 'sweep' ? c.prog(0) * TAU : TAU, marks = [], notes = [], said = texts(data);
    // the side a name stands on; while the values change to ones that put it on the other, it
    // fades out on the first and in on the second
    const sideOf = (vs) => { let a = 0; const sum = vs.reduce((q, v) => q + v, 0) || 1; return vs.map((v) => { a += v / sum; return a - v / sum / 2 > 0.5 ? -1 : 1; }); };
    const turn = p._turn, k1 = turn ? turn.k : 0, sides = sideOf(turn ? (k1 < 0.5 ? turn.from : turn.to) : data);
    const other = turn ? sideOf(k1 < 0.5 ? turn.to : turn.from) : sides;
    let a = 0;
    data.forEach((v, i) => {
      const b = a + TAU * v / total, mid = (a + b) / 2, out = c.hl === i ? PULL : 0, dim = c.hl != null && c.hl !== i ? DIM : 1;
      const k = p.reveal === 'rise' ? c.prog(i) : 1, end = Math.min(b, open);
      const x = cx + out * Math.sin(mid), y = cy - out * Math.cos(mid);
      marks.push(svgEl(svg, 'circle', { cx: x + r1 * Math.sin(mid), cy: y - r1 * Math.cos(mid), r: 1, fill: 'none', stroke: 'none' }));
      if (end > a && k > 0) {
        const colour = p.colors && p.colors[i] ? R.paint(p.colors[i]) : COLOURS[i % COLOURS.length];
        svgEl(svg, 'path', { 'data-share': i, d: share(x, y, r0 * k, r1 * k, a, end), fill: colour, opacity: dim });
      }
      const shown = p.reveal === 'rise' ? clamp(k) : p.reveal === 'sweep' ? clamp((open - a) / Math.max(1e-6, b - a)) : 1;
      if (tall && shown > 0 && v > 0) notes.push({ i, cx: x, cy: y, y: y - (r1 + px(12)) * Math.cos(mid), side: sides[i],
        opacity: shown * clamp(v / total / 0.005) * (sides[i] === other[i] ? 1 : clamp(Math.abs(2 * k1 - 1))) });
      a = b;
    });
    for (const side of [-1, 1]) { // side by side they would touch: pushed apart, top to bottom, and kept in the box
      const col = notes.filter((q) => q.side === side).sort((q, r) => q.y - r.y || side * (q.i - r.i)), gap = tall + 2;
      col.forEach((q, k) => { q.y = Math.max(q.y, tall / 2, k ? col[k - 1].y + gap : -Infinity); });
      col.reverse().forEach((q, k) => { q.y = Math.min(q.y, c.h - tall / 2, k ? col[k - 1].y - gap : Infinity); });
    }
    for (const q of notes) {
      // beside the circle at the height it stands at, clear of its whole text
      const off = Math.max(0, Math.abs(q.y - q.cy) - tall / 2), reach = off < r1 ? Math.sqrt(r1 * r1 - off * off) : 0;
      q.x = q.cx + q.side * (reach + px(12));
      const at = { x: q.x, 'text-anchor': q.side < 0 ? 'end' : 'start', opacity: q.opacity };
      let y = q.y - tall / 2;
      if (named(q.i)) {
        const e = svgEl(svg, 'text', { ...ink, ...at, y: y + px(NAME) });
        e.textContent = p.labels[q.i];
        e.dataset.pointer = c.ptr + '/labels/' + q.i;
      }
      if (p.labels) y += px(NAME) * 1.25;
      if (p.values) {
        const e = svgEl(svg, 'text', { ...bold, ...at, 'data-value': '', y: y + px(VALUE) });
        e.textContent = said[q.i];
        e.dataset.pointer = c.ptr + '/data/' + q.i;
      }
    }
    return marks;
  };
})();
