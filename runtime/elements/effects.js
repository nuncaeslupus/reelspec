// Effects for any video (elements_effects.py): particles, shine, bang, countdown.
//
// Every frame is worked out from the props and t alone. A particle has no memory: its number,
// its turn and the `seed` give its draws (`draw`), and closed formulas give its way, so the
// same t is the same frame in any seek order. Everything is SVG, so it stays sharp at any size.
// Hooks for tests: [data-particle], [data-ray], [data-bang-text], [data-count].
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const TAU = 2 * Math.PI, RAD = Math.PI / 180;
  const svgEl = (parent, tag, attrs) => {
    const e = parent.appendChild(document.createElementNS('http://www.w3.org/2000/svg', tag));
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };
  const div = (parent, css) => {
    const d = parent.appendChild(document.createElement('div'));
    d.style.cssText = css;
    return d;
  };
  const px = (v) => +v.toFixed(2);
  // the k-th draw, in [0, 1), of piece i on its turn n
  function draw(seed, i, n, k) {
    let h = seed | 0; // murmur3: neighbours in any of the four give unlike draws
    for (const v of [i, n, k]) {
      h ^= Math.imul(Math.imul(v, 0xcc9e2d51) << 15 | Math.imul(v, 0xcc9e2d51) >>> 17, 0x1b873593);
      h = (Math.imul(h << 13 | h >>> 19, 5) + 0xe6546b64) | 0;
    }
    h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
    h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }
  const stage = (node) => {
    const s = svgEl(node, 'svg');
    s.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible';
    return s;
  };
  let ids = 0;

  // ---- particles
  // where a piece thrown at speed (vx, vy) is after s seconds, with the air's drag k and a
  // fall that settles at `fall` px/s
  const thrown = (vx, vy, s, k, fall) => { const e = (1 - Math.exp(-k * s)) / k; return [vx * e, fall * s + (vy - fall) * e]; };
  const up = (o) => (o ? 1 : 0);

  // A kind: count, size, colors, `once` (let go over `dur` s, then no more) or not (each piece
  // starts again when its life ends), life(r, W, H) s, node(g) and put(node, c): c has the
  // piece's age `s`, its share of life `q`, `r(k)` its draws, `o` its origin box, W, H, size.
  const toward = (c, angle, spread) => (angle + (c.r(1) - 0.5) * spread) * RAD;
  // a fall across the whole area: a line `far` px long down the piece's own angle, from outside
  // to outside; `side` px off its middle. -> (px along it, px to the side) -> [x, y]
  function fall(c, spread) {
    const a = toward(c, c.angle ?? 90, c.spread ?? spread), [ux, uy] = [Math.cos(a), Math.sin(a)], m = 4 * c.size;
    const far = Math.abs(ux) * c.W + Math.abs(uy) * c.H + 2 * m, wide = Math.abs(uy) * c.W + Math.abs(ux) * c.H + 2 * m;
    return { far, at: (d, off, wrap) => {
      let q = (c.r(2) - 0.5) * wide + off + c.drift * c.s * uy;
      if (wrap) q = ((((q + wide / 2) % wide) + wide) % wide) - wide / 2; // what drifts out comes in on the other side
      d += c.drift * c.s * ux - far / 2;
      return [c.W / 2 + ux * d + uy * q, c.H / 2 + uy * d - ux * q];
    } };
  }
  const inside = (c) => [c.o.x + c.r(2) * c.o.w, c.o.y + c.r(3) * c.o.h];
  const KINDS = {
    confetti: {
      count: 90, size: 14, colors: ['accent', 'accent2', 'ink'], once: true,
      dur: (o) => (o ? 0.15 : 1.6),
      life: () => 7,
      node: (g) => svgEl(g, 'path'),
      put(n, c) {
        const w = c.size * (0.6 + 0.8 * c.r(4)), down = 190 + 130 * c.r(5), sway = Math.sin(c.r(7) * TAU + c.s * (2 + 2 * c.r(8))) * w * 1.2;
        let x, y;
        if (c.o) {
          const a = toward(c, c.angle ?? -90, c.spread ?? 70), v = c.H * (0.8 + 1.7 * c.r(6));
          const [x0, y0] = inside(c), [dx, dy] = thrown(Math.cos(a) * v, Math.sin(a) * v, c.s, 1.9, down * 1.5);
          [x, y] = [x0 + dx, y0 + dy];
          x += sway + c.drift * c.s;
        } else [x, y] = fall(c, 0).at((down + 0.25 * c.H) * c.s, sway);
        // a flat piece that turns over: its height follows the turn, never quite to nothing
        const turn = Math.cos(c.r(9) * TAU + c.s * (4 + 6 * c.r(10))), h = w * 0.62 * (Math.abs(turn) * 0.92 + 0.08);
        const kind = c.r(11);
        n.setAttribute('d', kind < 0.7 ? 'M' + [-w / 2, -h / 2] + 'H' + w / 2 + 'V' + h / 2 + 'H' + -w / 2 + 'Z'
          : 'M' + -w / 2 + ' 0a' + [w / 2, h / 2] + ' 0 1 0 ' + w + ' 0a' + [w / 2, h / 2] + ' 0 1 0 ' + -w + ' 0Z');
        n.setAttribute('transform', 'translate(' + px(x) + ' ' + px(y) + ') rotate(' + px(c.r(12) * 360 + c.s * (c.r(13) - 0.5) * 260) + ')');
        n.style.filter = turn < 0 ? 'brightness(.78)' : ''; // the back is darker
        return 1;
      },
    },
    snow: {
      count: 110, size: 9, colors: ['#ffffff'],
      life: (r, c) => (c.H + 6 * c.size) / (c.H * (0.09 + 0.13 * r(4))),
      node: (g) => svgEl(g, 'circle'),
      put(n, c) {
        const near = c.r(4), way = fall(c, 0), off = Math.sin(c.r(5) * TAU + c.s * (0.5 + 0.7 * c.r(6))) * c.size * 3; // nearer ones: larger and faster
        let [x, y] = way.at(c.q * way.far, off, true);
        if (c.o) {
          const a = toward(c, c.angle ?? 90, c.spread ?? 0), [x0, y0] = inside(c);
          [x, y] = [x0 + Math.cos(a) * c.q * way.far + off * Math.sin(a) + c.drift * c.s, y0 + Math.sin(a) * c.q * way.far - off * Math.cos(a)];
        }
        n.setAttribute('cx', px(x)); n.setAttribute('cy', px(y));
        n.setAttribute('r', px(c.size * (0.22 + 0.5 * near)));
        return 0.45 + 0.5 * near;
      },
    },
    smoke: {
      count: 26, size: 90, colors: ['#9aa3b2', '#c3c9d4'], soft: true,
      life: (r) => 2.4 + 1.6 * r(4),
      node: (g) => svgEl(g, 'circle'),
      put(n, c) {
        const a = toward(c, c.angle ?? -90, c.spread ?? 26), far = c.H * (0.42 + 0.3 * c.r(5)) * (1 - Math.pow(1 - c.q, 1.6));
        const [x0, y0] = c.o ? inside(c) : [c.r(2) * c.W, c.H + c.size * 0.4];
        const sway = Math.sin(c.r(6) * TAU + c.q * 5) * c.size * 0.45 * c.q;
        n.setAttribute('cx', px(x0 + Math.cos(a) * far + sway + c.drift * c.s)); n.setAttribute('cy', px(y0 + Math.sin(a) * far));
        n.setAttribute('r', px(c.size * (0.35 + 1.15 * c.q)));
        return 0.62 * Math.min(1, c.q / 0.12) * Math.pow(1 - c.q, 1.2);
      },
    },
    sparks: {
      count: 70, size: 4, colors: ['#ffd166', '#ff9f43', '#fff3c4'], once: true,
      dur: () => 0.5,
      life: (r) => 0.5 + 0.9 * r(4),
      node: (g) => svgEl(g, 'path', { fill: 'none', 'stroke-linecap': 'round' }),
      put(n, c) {
        const a = toward(c, c.angle ?? (c.o ? -90 : 90), c.spread ?? (c.o ? 360 : 60)), v = c.H * (0.5 + 1.3 * c.r(5));
        const [x0, y0] = c.o ? inside(c) : [c.r(2) * c.W, 0];
        const at = (s) => { const [x, y] = thrown(Math.cos(a) * v, Math.sin(a) * v, Math.max(0, s), 2.6, c.H * 0.9); return px(x0 + x + c.drift * s) + ' ' + px(y0 + y); };
        n.setAttribute('d', 'M' + at(c.s - 0.07) + 'L' + at(c.s - 0.035) + 'L' + at(c.s)); // the tail is where it has just been
        n.setAttribute('stroke-width', px(c.size * (1 - 0.7 * c.q)));
        return Math.min(1, 2.2 * (1 - c.q));
      },
    },
    bubbles: {
      count: 34, size: 30, colors: ['#e9f8ff'],
      life: (r, c) => (c.H + 2 * c.size) / (c.H * (0.13 + 0.12 * r(4))), // the larger, the faster
      node: (g) => svgEl(g, 'path', { fill: 'none', 'stroke-linecap': 'round' }),
      put(n, c) {
        const a = toward(c, c.angle ?? -90, c.spread ?? (c.o ? 24 : 0)), big = c.size * (0.12 + 0.38 * c.r(4) * c.r(5) + 0.12 * c.r(4)) * (0.75 + 0.35 * c.q);
        const sway = Math.sin(c.r(6) * TAU + c.s * (1.6 + 1.4 * c.r(7))) * (4 + big * 0.9);
        const way = fall({ ...c, angle: c.angle ?? -90 }, 0), far = c.q * way.far; // with no origin, in at one side and out at the other
        let [x, y] = c.o ? inside(c) : way.at(far, sway);
        if (c.o) [x, y] = [x + Math.cos(a) * far + sway + c.drift * c.s, y + Math.sin(a) * far];
        const g = big * 0.62; // a rim, and the light on it
        n.setAttribute('d', `M${px(x - big)} ${px(y)}a${px(big)} ${px(big)} 0 1 1 ${px(2 * big)} 0a${px(big)} ${px(big)} 0 1 1 ${px(-2 * big)} 0M${px(x - g)} ${px(y - big * 0.1)}A${px(g)} ${px(g)} 0 0 1 ${px(x - big * 0.15)} ${px(y - big * 0.6)}`);
        n.setAttribute('stroke-width', px(Math.max(1.4, big * 0.13)));
        return 0.8 * Math.min(1, c.q / 0.06) * Math.min(1, (1 - c.q) / 0.08);
      },
    },
    wind: {
      count: 9, size: 5, colors: ['ink'],
      life: (r) => 1.5 + 1.1 * r(4),
      node: (g) => svgEl(g, 'path', { fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', pathLength: 100 }),
      put(n, c) {
        // a gust: a wavy line that runs along its way, some with a curl at the end
        const long = c.W * (0.35 + 0.3 * c.r(5)), amp = c.H * (0.015 + 0.03 * c.r(6)), curl = c.r(7) < 0.55 ? c.H * (0.035 + 0.035 * c.r(8)) : 0, side = c.r(9) < 0.5 ? -1 : 1;
        const [x0, y0] = c.o ? inside(c) : [c.r(2) * (c.W * 1.1 - long), c.H * (0.06 + 0.88 * c.r(3))];
        let d = 'M0 0C' + [long * 0.2, -amp * 2, long * 0.3, -amp * 2, long * 0.5, 0] + 'S' + [long * 0.8, amp * 1.6, long, 0].map(px);
        if (curl) for (const [k, dx, dy] of [[1, 0, 2], [0.62, -0.62, -1.24], [0.5, 0.2, 0.9]]) d += 'a' + [curl * k, curl * k, 0, 0, side < 0 ? 0 : 1, curl * dx, side * curl * dy].map(px);
        n.setAttribute('d', d);
        const a = toward(c, c.angle ?? 0, c.spread ?? 0) / RAD; // from its start, or about its middle when it only crosses
        n.setAttribute('transform', 'translate(' + px(x0 + c.drift * c.s) + ' ' + px(y0) + ')' + (a ? ' rotate(' + px(a) + (c.o ? ')' : ' ' + px(long / 2) + ' 0)') : ''));
        const head = 150 * c.q, tail = Math.max(0, head - 50), end = Math.min(100, head);
        n.setAttribute('stroke-dasharray', '0 ' + px(tail) + ' ' + px(Math.max(0, end - tail)) + ' 300');
        n.setAttribute('stroke-width', px(c.size * (0.5 + 0.6 * c.r(10))));
        return Math.min(1, (end - tail) / 14) * (0.55 + 0.35 * c.r(11)); // a short end is faint, not a dot
      },
    },
  };

  R.element('particles', {
    targets: ['target'],
    build(node, el) {
      const K = KINDS[el.kind], s = stage(node);
      const count = el.count || K.count, colors = (el.colors || K.colors).map((c) => R.paint(c));
      let from = null, W = 0, H = 0;
      const defs = K.soft && svgEl(s, 'defs'), key = 'soft' + ids++;
      const soft = defs && colors.map((c, i) => {
        const g = svgEl(defs, 'radialGradient', { id: key + '-' + i });
        for (const [at, o] of [[0, 0.75], [0.45, 0.42], [1, 0]]) { const stop = svgEl(g, 'stop', { offset: at }); stop.style.stopColor = c; stop.style.stopOpacity = o; }
        return 'url(#' + key + '-' + i + ')';
      });
      const pieces = Array.from({ length: count }, (_, i) => {
        const n = K.node(s), c = (soft || colors)[i % colors.length];
        n.style[n.getAttribute('fill') === 'none' ? 'stroke' : 'fill'] = c;
        n.dataset.particle = '';
        return n;
      });
      node.style.overflow = 'hidden';
      return {
        // over the whole canvas unless `at` gives an area ([x, y]: from there to the far corner);
        // the target only says where from
        fit(a, c) {
          const [x, y] = c.at, b = [x, y, ...(c.room || [c.W - x, c.H - y])];
          [W, H] = [b[2], b[3]];
          from = a.target ? { x: a.target.x - b[0], y: a.target.y - b[1], w: a.target.w, h: a.target.h } : null;
          return b;
        },
        update(st, t) {
          const p = st.props, seed = p.seed || 0, speed = p.speed || 1, start = p.start || 0;
          const now = (t - start) * speed;
          const base = { W, H, o: from, size: p.size || K.size, angle: p.angle, spread: p.spread, drift: p.drift || 0 };
          pieces.forEach((n, i) => {
            let turn = 0, born;
            const own = (k) => draw(seed, i, 0, k), life = K.life(own, base);
            if (K.once) born = (p.dur != null ? p.dur * speed : K.dur(from)) * ((i + own(0)) / count);
            else {
              // each piece comes again and again; before `start` there are none, and with no
              // `start` the air is full of them from the first frame
              const first = own(0) * life;
              turn = Math.floor((now - first) / life);
              born = first + turn * life;
              if ((p.start != null && born < 0) || (p.dur != null && born > p.dur * speed)) born = Infinity;
            }
            const age = now - born, live = age >= 0 && age < life;
            n.style.display = live ? '' : 'none';
            if (!live) return;
            const r = (k) => draw(seed, i, k === 4 ? 0 : turn, k); // draw 4 sets the life: one for all turns
            n.style.opacity = px(K.put(n, { ...base, s: age, q: age / life, r }));
          });
        },
      };
    },
  });

  // ---- shine
  R.element('shine', {
    size: [240, 240],
    targets: ['target'],
    build(node, el) {
      const rays = (el.kind || 'rays') === 'rays', n = el.count || (rays ? 14 : 18), reach = el.reach || (rays ? 140 : 40);
      const s = stage(node), color = R.paint(el.color, 'var(--ac)'), key = 'shine' + ids++;
      if (rays) {
        const g = svgEl(svgEl(s, 'defs'), 'radialGradient', { id: key, gradientUnits: 'userSpaceOnUse', cx: 0, cy: 0, r: 1 });
        for (const [at, o] of [[0, 0.95], [0.55, 0.6], [1, 0]]) { const stop = svgEl(g, 'stop', { offset: at }); stop.style.stopColor = color; stop.style.stopOpacity = o; }
      }
      const marks = Array.from({ length: n }, () => {
        const m = svgEl(s, 'path', rays ? { fill: 'url(#' + key + ')' } : { fill: 'none', 'stroke-linecap': 'round' });
        if (!rays) m.style.stroke = color;
        m.dataset.ray = '';
        return m;
      });
      return {
        after(st, t, ctx) {
          // around its target wherever that is now, else around its own box
          const o = ctx.live(el.target, node) || { x: node.offsetWidth / 2, y: node.offsetHeight / 2, w: node.offsetWidth, h: node.offsetHeight };
          s.style.transform = 'translate(' + px(o.x - o.w / 2) + 'px,' + px(o.y - o.h / 2) + 'px)';
          // the light comes and goes with its target
          s.style.opacity = o.seen ?? 1;
          const full = reach * Math.min(1, Math.max(o.w / (node.offsetWidth || 1), o.h / (node.offsetHeight || 1)));
          const w = o.w / 2, h = o.h / 2, turn = t * (st.props.speed || 1);
          if (rays) {
            const far = Math.hypot(w, h) + full;
            s.querySelector('radialGradient').setAttribute('r', far);
            marks.forEach((m, i) => {
              const a = (i / n) * TAU + turn * 0.35, half = (TAU / n) * (i % 2 ? 0.17 : 0.27), long = far * (0.9 + 0.1 * Math.sin(turn * 2.2 + i * 2.4));
              m.setAttribute('transform', 'translate(' + w + ' ' + h + ')');
              m.setAttribute('d', 'M0 0L' + [px(Math.cos(a - half) * long), px(Math.sin(a - half) * long)] + 'L' + [px(Math.cos(a + half) * long), px(Math.sin(a + half) * long)] + 'Z');
            });
            return;
          }
          // lines stand off the box's own outline, evenly along it, and beat out and back
          const gap = full * 0.35, long = full * 0.65, k = 2 * (w + h);
          marks.forEach((m, i) => {
            let d = ((i + 0.5) / n) * 2 * k; // along the box's edges, from its top left corner
            const [x, y] = d < 2 * w ? [d - w, -h] : (d -= 2 * w) < 2 * h ? [w, d - h] : (d -= 2 * h) < 2 * w ? [w - d, h] : [-w, h - (d - 2 * w)];
            const r = Math.min(w, h), cx = clamp(x, r - w, w - r), cy = clamp(y, r - h, h - r); // rounded ends: rays fan out there
            const a = Math.hypot(x - cx, y - cy) > 0.01 ? Math.atan2(y - cy, x - cx) : Math.atan2(y, x);
            const beat = 0.5 + 0.5 * Math.sin(turn * TAU * 0.8 + (i % 2) * Math.PI), [ux, uy] = [Math.cos(a), Math.sin(a)];
            const from = gap * (0.8 + 0.5 * beat), to = from + long * (0.45 + 0.55 * beat);
            m.setAttribute('d', 'M' + [px(w + x + ux * from), px(h + y + uy * from)] + 'L' + [px(w + x + ux * to), px(h + y + uy * to)]);
            m.setAttribute('stroke-width', px(Math.min(full, Math.max(3, full * 0.13))));
          });
        },
      };
    },
  });

  // ---- bang
  R.element('bang', {
    size: [360, 260],
    build(node, el) {
      const s = stage(node), n = el.points || 14, seed = el.seed || 0;
      const ink = R.paint(el.outline, 'var(--ink)'), fill = R.paint(el.fill, 'var(--ac)');
      const lines = Array.from({ length: n }, () => { const l = svgEl(s, 'path', { fill: 'none', 'stroke-linecap': 'round' }); l.style.stroke = ink; return l; });
      const back = svgEl(s, 'path', { 'stroke-linejoin': 'round' }), front = svgEl(s, 'path', { 'stroke-linejoin': 'round' });
      back.style.fill = back.style.stroke = front.style.stroke = ink; front.style.fill = fill;
      const word = div(node, 'position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;white-space:nowrap;line-height:1;font-family:var(--font-heading);font-weight:900;font-style:italic');
      const text = div(word, '');
      text.dataset.bangText = '';
      return {
        update(st) {
          const p = st.props, w = node.offsetWidth, h = node.offsetHeight, b = p._burst;
          const wide = Math.max(2, Math.min(w, h) * 0.022);
          text.textContent = p.text;
          text.style.color = R.paint(p.color, 'var(--bg)');
          text.style.fontSize = '100px';
          text.style.fontSize = Math.floor(100 * Math.min((w * 0.6) / (text.offsetWidth || 1), (h * 0.42) / (text.offsetHeight || 1))) + 'px';
          // each spike shoots out in its own time and stops where it belongs
          const out = (i) => { if (b == null) return 1; const q = clamp((b - 0.12 * draw(seed, i, 1, 0)) / 0.3); return 1 - Math.pow(1 - q, 3); };
          const at = (a, r, dx = 0) => [px(w / 2 + dx + (Math.cos(a) * r * w) / 2), px(h / 2 + dx + (Math.sin(a) * r * h) / 2)];
          const star = (dx) => {
            let d = '';
            for (let i = 0; i < n; i++) {
              const a = ((i + (draw(seed, i, 0, 1) - 0.5) * 0.5) / n) * TAU - TAU / 4, a2 = ((i + 0.5) / n) * TAU - TAU / 4, k = out(i);
              d += (i ? 'L' : 'M') + at(a, (0.8 + 0.19 * draw(seed, i, 0, 2)) * k, dx) + 'L' + at(a2, (0.62 + 0.06 * draw(seed, i, 0, 3)) * Math.min(k, out(i + 1)), dx);
            }
            return d + 'Z';
          };
          back.setAttribute('d', star(wide * 2.2)); front.setAttribute('d', star(0));
          back.setAttribute('stroke-width', wide); front.setAttribute('stroke-width', wide);
          const seen = b == null ? 1 : clamp((b - 0.1) / 0.18);
          word.style.opacity = String(seen); word.style.transform = 'rotate(-6deg) scale(' + (0.4 + 0.6 * (1 - Math.pow(1 - seen, 3))) + ')';
          lines.forEach((l, i) => {
            const q = b == null ? 1 : clamp((b - 0.15) / 0.6), a = ((i + 0.5) / n) * TAU - TAU / 4, e = 1 - Math.pow(1 - q, 2);
            l.style.display = q > 0 && q < 1 ? '' : 'none';
            l.setAttribute('d', 'M' + at(a, 0.9 + 0.3 * e) + 'L' + at(a, 1 + 0.33 * e + 0.12 * Math.sin(Math.PI * q)));
            l.setAttribute('stroke-width', px(wide * 1.6 * (1 - 0.6 * q))); l.style.opacity = String(px(1 - q * q));
          });
        },
      };
    },
  });

  // ---- countdown
  const ROLL = 0.28; // s a number takes to give way to the next
  const said = (n, minutes) => (minutes ? Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0') : String(n));
  R.element('countdown', {
    size: [240, 240],
    build(node, el) {
      const kind = el.kind || 'digits', s = kind === 'digits' ? null : stage(node), minutes = el.from >= 60;
      const face = kind === 'clock', color = R.paint(el.color, 'var(--ac)');
      const track = s && svgEl(s, 'circle', { fill: 'none' }), pie = face && svgEl(s, 'path'), arc = s && !face && svgEl(s, 'path', { fill: 'none', 'stroke-linecap': 'round' });
      const ticks = face ? Array.from({ length: 12 }, () => svgEl(s, 'path', { fill: 'none', 'stroke-linecap': 'round' })) : [];
      const hand = face && svgEl(s, 'path', { fill: 'none', 'stroke-linecap': 'round' }), hub = face && svgEl(s, 'circle');
      if (track) { track.style.stroke = face ? 'var(--ink)' : color; if (!face) track.style.opacity = '.22'; }
      if (arc) arc.style.stroke = color;
      if (face) { pie.style.fill = color; pie.style.opacity = '.3'; hand.style.stroke = hub.style.fill = color; for (const k of ticks) k.style.stroke = 'var(--ink)'; }
      const clip = div(node, 'position:absolute;inset:0;overflow:hidden;color:' + (s ? 'var(--ink)' : color) + ';font-family:var(--font-heading);font-weight:800;line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums');
      const [now, gone] = [0, 1].map(() => div(clip, 'position:absolute;inset:0;display:flex;align-items:center;justify-content:center'));
      now.dataset.count = '';
      const widest = div(clip, 'position:absolute;visibility:hidden;font-size:100px');
      return {
        update(st, t) {
          const p = st.props, from = p.from, dur = p.dur || from, w = node.offsetWidth, h = node.offsetHeight, side = Math.min(w, h);
          const part = clamp((t - (p.start || 0)) / dur), eased = p.ease != null ? clamp(R.tween.ease(p.ease)(part)) : part;
          const left = part >= 1 ? 0 : Math.max(1e-6, from * (1 - eased)), n = Math.ceil(left - 1e-9), end = p.end != null ? p.end : said(0, minutes);
          const text = (v) => (v <= 0 ? end : said(v, minutes));
          // the numbers keep one size: that of the widest
          const size = (v) => { widest.textContent = v; const [rw, rh] = s ? [side * 0.62, side * 0.5] : [w * 0.96, h * 0.86]; return Math.min((100 * rw) / (widest.offsetWidth || 1), (100 * rh) / (widest.offsetHeight || 1)); };
          const most = size(said(from, minutes).replace(/\d/g, '0')), fit = (v) => (v <= 0 && p.end != null ? Math.min(most, size(end)) : most);
          const roll = Math.min(ROLL, (0.6 * dur) / from), q = clamp((n > 0 ? ((n - left) * dur) / from : t - (p.start || 0) - dur) / roll);
          const e = n >= from ? 1 : 1 - Math.pow(1 - q, 3);
          now.textContent = face && n > 0 ? '' : text(n); gone.textContent = face || n >= from || e >= 1 ? '' : text(n + 1);
          now.style.fontSize = fit(n) + 'px'; gone.style.fontSize = fit(n + 1) + 'px';
          now.style.transform = 'translateY(' + px((1 - e) * -60) + '%)'; gone.style.transform = 'translateY(' + px(e * 60) + '%)';
          now.style.opacity = String(px(e)); gone.style.opacity = String(px(1 - e));
          if (!s) return;
          const c = [w / 2, h / 2], wide = side * (face ? 0.035 : 0.075), r = side / 2 - wide / 2, share = left / from;
          const at = (a, d) => [px(c[0] + Math.sin(a) * d), px(c[1] - Math.cos(a) * d)];
          for (const [k, v] of [['cx', c[0]], ['cy', c[1]], ['r', r], ['stroke-width', wide]]) track.setAttribute(k, v);
          const a = share * TAU, sweep = (d) => (share >= 1 ? 'M' + at(0, d) + 'A' + [d, d] + ' 0 1 1 ' + at(Math.PI, d) + 'A' + [d, d] + ' 0 1 1 ' + at(0, d) : 'M' + at(0, d) + 'A' + [d, d] + ' 0 ' + up(a > Math.PI) + ' 1 ' + at(a, d));
          if (arc) { arc.setAttribute('d', share > 0 ? sweep(r) : ''); arc.setAttribute('stroke-width', wide); return; }
          const on = n > 0 ? 1 : 1 - e; // at 0 the face gives its room to the end text
          pie.setAttribute('d', share > 0 ? sweep(r * 0.94) + (share >= 1 ? 'Z' : 'L' + c + 'Z') : '');
          ticks.forEach((k, i) => { const q4 = i % 3 === 0; k.setAttribute('d', 'M' + at((i / 12) * TAU, r * 0.9) + 'L' + at((i / 12) * TAU, r * (q4 ? 0.74 : 0.82))); k.setAttribute('stroke-width', px(wide * (q4 ? 0.8 : 0.5))); k.style.opacity = String(px(0.25 + 0.75 * on)); });
          hand.setAttribute('d', 'M' + c + 'L' + at(a, r * 0.68)); hand.setAttribute('stroke-width', wide); hand.style.opacity = hub.style.opacity = String(px(on));
          for (const [k, v] of [['cx', c[0]], ['cy', c[1]], ['r', wide * 1.3]]) hub.setAttribute(k, v);
        },
      };
    },
  });
})();
