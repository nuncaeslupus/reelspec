// A drawspec diagram that turns into another (`become`, elements_diagram.py).
//   reelspec.become(A, B, own) -> go: A and B are the `data-id` groups (Map id -> [g]) of two
//     drawings in the same box. go(p) draws the way from A (0) to B (1); go(null) puts back
//     all it wrote. A piece both have is B's, on its way from A's place: each shape goes from
//     the one to the other, words that stay slide, others change halfway. What only A has
//     fades in the first half; what only B has comes in the second, by own(id, g, q).
// Made at layout, before anything is drawn on the way, so a frame depends on p alone.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const SHAPES = 'path, rect, ellipse, circle, polygon, polyline, line';
  // each shape's attributes: [points as x, y pairs, lengths]
  const PARTS = {
    rect: [['x', 'y'], ['width', 'height', 'rx', 'ry']], ellipse: [['cx', 'cy'], ['rx', 'ry']],
    circle: [['cx', 'cy'], ['r']], line: [['x1', 'y1', 'x2', 'y2'], []],
  };
  const TURN = Math.PI * 2;
  const lerp = (a, b, p) => a + (b - a) * p;
  const f = (v) => Math.round(v * 1000) / 1000;
  const numbers = (s) => (s.match(/-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?/gi) || []).map(Number);
  const twos = (list) => Array.from({ length: list.length >> 1 }, (_, i) => [list[2 * i], list[2 * i + 1]]);

  // Where a point of a's own units is in b's, and how many of b's a unit of a's is.
  function map(a, b) {
    const m = b.getCTM().inverse().multiply(a.getCTM());
    return { at: ([x, y]) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f], k: Math.hypot(m.a, m.b) };
  }

  // A pie's share, from its corners: [centre x, y, radius, where it starts, how far it goes],
  // in turns clockwise from the top, so that shares side by side stay so; null for other forms.
  function share([c, ...rim]) {
    if (rim.length < 6) return null;
    const far = rim.map(([x, y]) => Math.hypot(x - c[0], y - c[1])), r = far[0];
    if (!(r > 0) || far.some((v) => Math.abs(v - r) > r * 0.002)) return null;
    const turn = ([x, y]) => (Math.atan2(x - c[0], c[1] - y) / TURN + 1 + 1e-6) % 1 - 1e-6, start = turn(rim[0]);
    const step = (i) => (turn(rim[i]) - turn(rim[i - 1]) + 1.5) % 1 - 0.5;
    return [...c, r, start, rim.slice(1).reduce((v, _, i) => v + step(i + 1), 0)];
  }
  function sector([x, y, r, start, span]) {
    const n = Math.max(2, Math.ceil(Math.abs(span) * 120));
    const rim = Array.from({ length: n + 1 }, (_, i) => { const q = TURN * (start + span * i / n); return [x + r * Math.sin(q), y - r * Math.cos(q)]; });
    return [[x, y], ...rim].map((q) => q.map(f).join(' ')).join(' ');
  }

  // Corners on their way to as many others, turning rather than folding: about the first one
  // for an arrow head (its tip, that stays on the line's end), else about their middle.
  function turned(from, to, tip) {
    const mean = (pts) => (tip ? pts[0] : [0, 1].map((k) => pts.reduce((s, q) => s + q[k], 0) / pts.length));
    const [ca, cb] = [mean(from), mean(to)], off = (pts, c) => pts.map(([x, y]) => [x - c[0], y - c[1]]);
    const [as, bs] = [off(from, ca), off(to, cb)];
    const [re, im] = as.reduce(([r, i], [x, y], k) => [r + x * bs[k][0] + y * bs[k][1], i + x * bs[k][1] - y * bs[k][0]], [0, 0]);
    const angle = Math.atan2(im, re), spin = ([x, y], w) => [x * Math.cos(w) - y * Math.sin(w), x * Math.sin(w) + y * Math.cos(w)];
    const back = bs.map((q) => spin(q, -angle));
    return (p) => as.map((q, k) => {
      const [x, y] = spin([lerp(q[0], back[k][0], p), lerp(q[1], back[k][1], p)], angle * p);
      return [lerp(ca[0], cb[0], p) + x, lerp(ca[1], cb[1], p) + y];
    });
  }

  // What b's attributes are at p on the way from a, or null when the two are not drawn alike.
  function alike(a, b, m) {
    const tag = b.tagName, get = (n, k) => n.getAttribute(k) || '';
    if (a.tagName !== tag) return null;
    if (PARTS[tag]) {
      const ways = twos(PARTS[tag][0]).flatMap((ks) => {
        const from = m.at(ks.map((k) => +get(a, k)));
        return ks.map((k, i) => [k, from[i], +get(b, k), -Infinity]);
      });
      for (const k of PARTS[tag][1]) if (a.hasAttribute(k) || b.hasAttribute(k)) ways.push([k, +get(a, k) * m.k, +get(b, k), 0]);
      return (p) => ways.map(([k, x, y, least]) => [k, String(f(Math.max(least, lerp(x, y, p))))]);
    }
    const key = tag === 'path' ? 'd' : 'points', letters = (n) => get(n, key).replace(/[^a-z]|e(?=-?\d)/gi, '');
    if (key === 'd' && (letters(a) !== letters(b) || /[^MLCQSTZ]/.test(letters(b)))) return null;
    const from = twos(numbers(get(a, key))).map(m.at), to = twos(numbers(get(b, key)));
    if (tag === 'polygon') {
      const [x, y] = [share(from), share(to)];
      if (x && y) return (p) => [[key, sector(x.map((v, i) => lerp(v, y[i], p)))]];
    }
    if (from.length !== to.length) return null;
    if (key === 'points') { const go = turned(from, to, 'head' in b.dataset); return (p) => [[key, go(p).map((q) => q.map(f).join(' ')).join(' ')]]; }
    return (p) => {
      let i = 0;
      const one = () => { const [x, y] = from[i], [u, v] = to[i]; i += 1; return f(lerp(x, u, p)) + ' ' + f(lerp(y, v, p)); };
      const take = { M: 1, L: 1, T: 1, Q: 2, S: 2, C: 3, Z: 0 };
      // one letter may be followed by the points of several
      const said = get(b, key).match(/[MLCQSTZ][^MLCQSTZ]*/g) || [];
      return [[key, said.map((s) => s[0] + Array.from({ length: Math.max(take[s[0]] && 1, numbers(s).length >> 1) }, one).join(' ')).join('')]];
    };
  }

  // b on its way from a: go(p), go(null) to leave it as it was.
  function shape(a, b) {
    const m = map(a, b), ca = getComputedStyle(a), cb = getComputedStyle(b);
    let way = alike(a, b, m), drawn = b;
    if (!way) { // the outline of one, point by point, to the other's
      const la = R.outlines.along(a, m.at), lb = R.outlines.along(b, (q) => q);
      if (!la.length || !lb.length) return fading(b, half);
      const go = R.outlines.between(la, lb);
      drawn = document.createElementNS(b.namespaceURI, 'path');
      for (const { name, value } of b.attributes) if (!/^(d|points|x|y|width|height|rx|ry|cx|cy|r|x1|y1|x2|y2)$/.test(name)) drawn.setAttribute(name, value);
      drawn.style.display = 'none';
      b.after(drawn);
      way = (p) => [['d', go(p).d]];
    }
    const was = drawn === b ? way(1).map(([k]) => [k, b.getAttribute(k)]) : [];
    const look = ['fill', 'stroke'].map((k) => [k, ca[k], cb[k], drawn.style[k]]).filter(([, x, y]) => x !== y && !/url/.test(x + y));
    const [wa, wb] = [parseFloat(ca.strokeWidth) * m.k, parseFloat(cb.strokeWidth)], wide = drawn.style.strokeWidth;
    return (p) => {
      const on = p != null;
      if (drawn !== b) { drawn.style.display = on ? '' : 'none'; b.style.display = on ? 'none' : ''; }
      for (const [k, v] of on ? way(p) : was) { if (v == null) b.removeAttribute(k); else drawn.setAttribute(k, v); }
      for (const [k, x, y, own] of look) drawn.style[k] = on ? R.tween.colour(x, y, clamp(p)) : own;
      drawn.style.strokeWidth = on ? String(Math.max(0, lerp(wa, wb, p))) : wide;
    };
  }

  const half = (p) => clamp(p * 2 - 1);
  const fading = (n, share) => { const own = n.style.opacity; return (p) => { n.style.opacity = p == null ? own : String(share(p)); }; };

  // `ns` between their own place and that of `others`, their boxes on one another: (q) -> at
  // share q of the way out there; `even`: as large in both ways, for words.
  function slide(ns, others, even) {
    const box = (list, to) => {
      const at = list.flatMap((n) => { const q = n.getBBox(), m = map(n, to); return [m.at([q.x, q.y]), m.at([q.x + q.width, q.y + q.height])]; });
      const [l, r, t, b] = [0, 0, 1, 1].map((k, i) => Math[i % 2 ? 'max' : 'min'](...at.map((v) => v[k])));
      return { x: (l + r) / 2, y: (t + b) / 2, w: r - l, h: b - t };
    };
    const all = ns.map((n) => {
      const a = box(ns, n), b = box(others, n), k = even && size(others[0]) * map(others[0], n).k / size(n);
      return { n, own: n.getAttribute('transform'), a, b, kx: k || b.w / a.w || 1, ky: k || b.h / a.h || 1 };
    });
    return (q) => {
      for (const { n, own, a, b, kx, ky } of all) {
        // n's own transform is in its map already, so this one goes inside it
        const go = q == null ? own : (own || '') + ' translate(' + f(lerp(a.x, b.x, q)) + ' ' + f(lerp(a.y, b.y, q)) + ') scale(' + f(lerp(1, kx, q)) + ' ' + f(lerp(1, ky, q)) + ') translate(' + -a.x + ' ' + -a.y + ')';
        if (go == null) n.removeAttribute('transform'); else n.setAttribute('transform', go);
      }
    };
  }
  const size = (n) => parseFloat(getComputedStyle(n).fontSize) || 1;

  // `was` turns into `now` halfway, both on the same way from the one's place to the other's.
  function swap(was, now, even) {
    const [comes, goes] = even ? [half, (p) => half(1 - p)] : [(p) => clamp(p * 2), (p) => clamp(2 - p * 2)]; // words never on words
    const [there, back] = [slide(now, was, even), slide(was, now, even)];
    const fades = [...now.map((n) => fading(n, comes)), ...was.map((n) => fading(n, goes))];
    return (p) => {
      there(p == null ? null : 1 - p); back(p);
      for (const go of fades) go(p);
      for (const n of was) n.style.visibility = p == null ? '' : 'visible';
    };
  }

  function words(a, b) {
    if (a.textContent !== b.textContent) return swap([a], [b], true);
    const go = slide([b], [a], true), [x, y, own] = [getComputedStyle(a).fill, getComputedStyle(b).fill, b.style.fill];
    return (p) => { go(p == null ? null : 1 - p); if (x !== y) b.style.fill = p == null ? own : R.tween.colour(x, y, clamp(p)); };
  }

  // A shape drawn as several lines (a hand's strokes) of another form: line by line they would cross.
  const strokes = (x, y) => {
    const line = (n) => 'line' in n.dataset && n.getTotalLength() > 0;
    const way = (n, m) => { const [a, b] = [0, n.getTotalLength()].map((l) => { const q = n.getPointAtLength(l); return m([q.x, q.y]); }); return Math.atan2(b[1] - a[1], b[0] - a[0]); };
    const apart = (a, b) => Math.abs(Math.sin(way(a, map(a, b).at) - way(b, (q) => q)));
    return y.filter(line).length > 1 && x.length > 0 && y.some((n, i) => line(n) && (!x[i] || !line(x[i]) || apart(x[i], n) > 0.35));
  };

  R.become = (A, B, own) => {
    const all = (gs, sel) => gs.flatMap((g) => [...g.querySelectorAll(sel)]);
    const go = [];
    for (const [id, gs] of A) if (!B.has(id)) go.push(...gs.map((g) => fading(g, (p) => clamp(1 - p * 2))));
    for (const [id, gs] of B) {
      const was = A.get(id);
      if (!was) { go.push((p) => gs.forEach((g) => own(id, g, p == null ? null : clamp(p * 2 - 1)))); continue; }
      go.push((p) => was.forEach((g) => { g.style.visibility = p == null ? '' : 'hidden'; }));
      for (const [sel, pair] of [[SHAPES, shape], ['text, image', words]]) {
        const [x, y] = [all(was, sel), all(gs, sel)];
        if (sel === SHAPES && !/->/.test(id) && strokes(x, y)) { go.push(swap(x, y)); continue; }
        y.forEach((n, i) => go.push(x[i] ? pair(x[i], n) : fading(n, half)));
        for (const n of x.slice(y.length)) go.push(fading(n, (p) => clamp(1 - p * 2)), (p) => { n.style.visibility = p == null ? '' : 'visible'; });
      }
    }
    return (p) => go.forEach((g) => g(p));
  };
})();
