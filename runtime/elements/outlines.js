// Free shapes and what one outline looks like on its way to another.
//   reelspec.outline(kind, props, w, h) -> {corners, open} | {d, open} | null: a `shape` of a
//     free kind (line, arc, polygon, star) that keeps its form and fits a w x h box, its
//     middle at the box's; corners: straight sides through [x, y] points. A `path` is null:
//     basic.js fits it by its own box.
//   reelspec.outlines.of(node, w, h) -> {loops, paint}: the outline an element draws, in px of
//     its box: its geometry when it is a shape, else its box with rounded corners.
//   reelspec.outlines.along(shape, map) -> loops: a drawn SVG shape's outline, each point mapped
//   reelspec.outlines.between(a, b) -> (p) -> {d, lines: [{d, o}]}: `a` at 0 and `b` at 1 (morph
//     `outline`); lines: the same as strokes, where the side that closes a filled but open path,
//     which has no line there, comes or goes with the opacity o
// Each point goes in a straight line; the start of b is turned to where the points travel least.
'use strict';
(() => {
  const R = window.reelspec;
  const lerp = (a, b, p) => a + (b - a) * p;
  const f = (v) => Math.round(v * 1000) / 1000;
  const TURN = Math.PI * 2;
  const DEFAULTS = { sides: 6, points: 5, inner: 0.5 };
  const isAt = (v) => Array.isArray(v) && v.length === 2;

  R.pathOf = (pts, open) => 'M' + pts.map(([x, y]) => f(x) + ' ' + f(y)).join('L') + (open ? '' : 'Z');

  // As large as fits the box, in its middle, in proportion.
  function fitted(pts, w, h) {
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const k = Math.min(w / (x1 - x0), h / (y1 - y0));
    return pts.map(([x, y]) => [w / 2 + (x - (x0 + x1) / 2) * k, h / 2 + (y - (y0 + y1) / 2) * k]);
  }

  R.outline = (kind, p, w, h) => {
    if (kind === 'line') {
      const [a, b] = [isAt(p.from) ? p.from : [0, 0.5], isAt(p.to) ? p.to : [1, 0.5]];
      return { corners: [a, b].map(([x, y]) => [x * w, y * h]), open: true };
    }
    if (kind === 'arc') { // degrees from the right, clockwise; its box holds the whole circle
      const from = typeof p.from === 'number' ? p.from : 180, to = typeof p.to === 'number' ? p.to : from + 180;
      const slice = p.fill != null && p.fill !== 'none', span = Math.max(-360, Math.min(360, to - from)), whole = Math.abs(span) >= 360;
      const at = (deg) => { const q = deg * Math.PI / 180; return f(w / 2 + w / 2 * Math.cos(q)) + ' ' + f(h / 2 + h / 2 * Math.sin(q)); };
      const part = (to) => 'A' + f(w / 2) + ' ' + f(h / 2) + ' 0 0 ' + (span > 0 ? 1 : 0) + ' ' + at(to);
      const d = 'M' + at(from) + [1, 2, 3].map((i) => part(from + span * i / 3)).join('');
      return { d: d + (whole ? 'Z' : slice ? 'L' + f(w / 2) + ' ' + f(h / 2) + 'Z' : ''), open: !whole && !slice };
    }
    if (kind !== 'polygon' && kind !== 'star') return null;
    const n = kind === 'star' ? 2 * (p.points ?? DEFAULTS.points) : p.sides ?? DEFAULTS.sides;
    const r = (i) => (kind === 'star' && i % 2 ? p.inner ?? DEFAULTS.inner : 1);
    const pts = Array.from({ length: n }, (_, i) => [r(i) * Math.sin(TURN * i / n), -r(i) * Math.cos(TURN * i / n)]);
    return { corners: fitted(pts, w, h), open: false };
  };

  // --- from one outline to another -----------------------------------------------------------

  const STEP = 4, SAMPLES = 1200; // px between points of a straight side; points along a curve
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const area = (pts) => pts.reduce((s, [x, y], i) => { const [u, v] = pts[(i + 1) % pts.length]; return s + x * v - u * y; }, 0) / 2;

  function straight(corners, open) {
    const out = [];
    corners.forEach((a, i) => {
      const b = corners[(i + 1) % corners.length];
      if (open && i === corners.length - 1) { out.push(a); return; }
      const n = Math.max(1, Math.ceil(dist(a, b) / STEP));
      for (let k = 0; k < n; k++) out.push([lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)]);
    });
    return out;
  }
  function boxed(w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    if (!(r > 0)) return straight([[0, 0], [w, 0], [w, h], [0, h]]);
    const turn = [[w - r, r, -1], [w - r, h - r, 0], [r, h - r, 1], [r, r, 2]];
    return straight(turn.flatMap(([x, y, q]) => Array.from({ length: 17 }, (_, i) => {
      const a = (q + i / 16) * Math.PI / 2;
      return [x + r * Math.cos(a), y + r * Math.sin(a)];
    })));
  }
  // Points along a drawn SVG shape, cut where its path lifts the pen; m: its own px -> the box's.
  function along(s, m) {
    const len = s.getTotalLength();
    if (!(len > 0)) return []; // path data with nothing to draw
    const step = len / SAMPLES, loops = [[]];
    let last = null;
    for (let i = 0; i <= SAMPLES; i++) {
      const { x, y } = s.getPointAtLength(step * i), at = [x, y];
      if (last && dist(last, at) > step * 1.5) loops.push([]);
      loops.at(-1).push(at);
      last = at;
    }
    return loops.filter((l) => l.length > 1).map((l) => {
      const open = dist(l[0], l.at(-1)) > step * 1.5;
      return { pts: (open ? l : l.slice(0, -1)).map(m), open };
    });
  }

  function of(node, w, h) {
    const s = node.querySelector(':scope > svg > [data-outline]');
    if (!s) {
      const paint = R.surfaceOf(node, Math.min(w, h));
      const line = paint.width || 0, i = line / 2; // a border lies inside its box
      const pts = boxed(w - line, h - line, paint.radius - i).map(([x, y]) => [x + i, y + i]);
      return { loops: [{ pts, open: false }], paint: { fill: paint.fill, stroke: paint.stroke || 'transparent', width: line }, shape: false };
    }
    const cs = getComputedStyle(s), at = s._outline || {}, k = at.k || 1;
    const solid = (c) => (c === 'none' ? 'transparent' : c);
    let loops = at.corners ? [{ pts: straight(at.corners, at.open), open: at.open }]
      : s.tagName === 'rect' ? [{ pts: boxed(w, h, Number(s.getAttribute('rx')) || 0), open: false }]
        : along(s, ([x, y]) => [x * k + (at.x || 0), y * k + (at.y || 0)]);
    if (!loops.length) loops = [{ pts: [[w / 2, h / 2], [w / 2, h / 2]], open: true }];
    if (cs.fill !== 'none') for (const l of loops) if (l.open) Object.assign(l, { open: false, gap: true }); // SVG fills it as if closed
    const stroke = solid(cs.stroke), dash = s.hasAttribute('pathLength') ? [] : (cs.strokeDasharray.match(/[\d.]+/g) || []).map((v) => v * k); // pathLength: `draw` at work
    return { loops, shape: true, paint: { fill: solid(cs.fill), turning: s._gradient && s._gradient.of, stroke, width: stroke === 'transparent' ? 0 : (parseFloat(cs.strokeWidth) || 0) * k, join: cs.strokeLinejoin, cap: cs.strokeLinecap, dash } };
  }

  // A line that must become a closed form, as one there and back.
  const doubled = (l) => ({ pts: [...l.pts, ...l.pts.slice(1, -1).reverse()], open: false });
  // How far along each point is, 0 to 1.
  function marks({ pts, open }) {
    const at = [0];
    for (let i = 1; i < pts.length + (open ? 0 : 1); i++) at.push(at[i - 1] + dist(pts[i - 1], pts[i % pts.length]));
    const len = at.at(-1) || 1;
    return at.map((v) => v / len);
  }
  // A point at u (0..1) along a loop.
  function walker(l) {
    const u = marks(l), P = l.pts;
    return (q) => {
      let lo = 0, hi = u.length - 1;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (u[mid] <= q) lo = mid; else hi = mid; }
      const k = u[hi] > u[lo] ? (q - u[lo]) / (u[hi] - u[lo]) : 0, a = P[lo], b = P[hi % P.length];
      return [lerp(a[0], b[0], k), lerp(a[1], b[1], k)];
    };
  }
  const mean = (pts) => pts.reduce((s, p) => [s[0] + p[0] / pts.length, s[1] + p[1] / pts.length], [0, 0]);
  const mod = (v) => ((v % 1) + 1) % 1;

  function pair(a, b, flip) {
    const open = a.open && b.open;
    if (!open) { if (a.open) a = doubled(a); if (b.open) b = doubled(b); }
    const back = (l) => ({ ...l, pts: [...l.pts].reverse() });
    const PROBES = Array.from({ length: 48 }, (_, i) => i / 48);
    const A = walker(a), ma = mean(a.pts), mb = mean(b.pts);
    const cost = (B, turn) => PROBES.reduce((s, q) => {
      const [x, y] = A(q), [u, v] = B(open ? q : mod(q + turn));
      return s + (x - ma[0] - u + mb[0]) ** 2 + (y - ma[1] - v + mb[1]) ** 2;
    }, 0);
    let best = null;
    for (const l of open ? [b, back(b)] : [flip ? back(b) : b]) {
      const B = walker(l);
      for (const turn of open ? [0] : Array.from({ length: 144 }, (_, i) => i / 144)) {
        const c = cost(B, turn);
        if (!best || c < best.c - 1e-6) best = { c, B, l, turn };
      }
    }
    // every point of both, so that neither end loses a corner
    const us = [...new Set([...marks(a), ...marks(best.l).map((u) => (open ? u : mod(u - best.turn)))])].filter((u) => open || u < 1).sort((x, y) => x - y);
    const ends = us.map((u) => [A(u), best.B(open ? u : mod(u + best.turn))]);
    const lack = (l) => { const from = l.gap ? marks(l).at(-2) : 1; return (q) => q > from; }; // on the side between its last point and its first
    const [lackA, lackB] = [lack(a), lack(best.l)];
    const sides = us.map((u, i) => { const q = (u + (us[i + 1] ?? 1)) / 2; return [lackA(q), lackB(open ? q : mod(q + best.turn))]; });
    return (p) => {
      const pts = ends.map(([s, t]) => [lerp(s[0], t[0], p), lerp(s[1], t[1], p)]), d = R.pathOf(pts, open);
      if (!a.gap && !best.l.gap) return { d, lines: [{ d, o: 1 }] };
      const lines = [];
      sides.forEach(([x, y], i) => {
        const o = (x ? p : 1) * (y ? 1 - p : 1), last = lines.at(-1), next = pts[(i + 1) % pts.length];
        if (last && last.o === o) last.pts.push(next); else lines.push({ o, pts: [pts[i], next] });
      });
      if (lines.length > 1 && lines[0].o === lines.at(-1).o) lines[0].pts.unshift(...lines.pop().pts.slice(0, -1)); // one line round the start
      return { d, lines: lines.map((l) => ({ o: l.o, d: R.pathOf(l.pts, true) })) };
    };
  }

  function between(a, b) {
    const big = (ls) => [...ls].sort((x, y) => Math.abs(area(y.pts)) - Math.abs(area(x.pts)));
    const [A, B] = [big(a), big(b)], flip = area(A[0].pts) * area(B[0].pts) < 0;
    const [ma, mb] = [mean(A[0].pts), mean(B[0].pts)];
    // a hole or a part that the other lacks opens from a point, as far from the middle as it is
    const dot = (l, own, on) => { const m = mean(l.pts), at = [m[0] - own[0] + on[0], m[1] - own[1] + on[1]]; return { pts: l.pts.map(() => at), open: l.open }; };
    const each = Array.from({ length: Math.max(A.length, B.length) }, (_, i) => pair(A[i] || dot(B[i], mb, ma), B[i] || dot(A[i], ma, mb), flip));
    return (p) => { const now = each.map((go) => go(p)); return { d: now.map((o) => o.d).join(''), lines: now.flatMap((o) => o.lines) }; };
  }

  R.outlines = { of, between, along };
})();
