// `solid` and `room` (elements_space.py). A solid is a convex body of flat faces, turned, tilted and
// seen from a little way off; each face is as light as it looks to the light, up on the left.
'use strict';
(() => {
  const R = window.reelspec, { svgEl } = R.people, RAD = Math.PI / 180, TAU = 2 * Math.PI;
  const f1 = (v) => +v.toFixed(2), poly = (ps) => 'M' + ps.map((p) => `${f1(p[0])} ${f1(p[1])}`).join('L') + 'Z';
  const USUAL = { box: [2, 2, 2], sphere: [2, 2, 2], cylinder: [2, 2.6, 2], cone: [2.2, 2.6, 2.2], prism: [2, 2.6, 2], pyramid: [2.4, 2.2, 2.4] };
  const ROUND = 72, FAR = 4.5; // sides of what is round; the eye's way off, in radii of the body
  const LIGHT = [-0.45, 0.75, 0.55].map((v) => v / Math.hypot(0.45, 0.75, 0.55));

  // The corners [x, y up, z towards us] and the faces of a body of size 1, its edges as pairs of faces.
  function mesh(kind, sides) {
    const round = kind === 'cylinder' || kind === 'cone', tip = kind === 'cone' || kind === 'pyramid';
    const n = kind === 'box' ? 4 : round ? ROUND : sides ?? (tip ? 4 : 3);
    const wide = kind === 'box' || (!round && n === 4) ? Math.SQRT1_2 : 0.5, from = n % 2 ? 90 : 90 + 180 / n; // a flat side towards us
    const ring = (y) => Array.from({ length: n }, (_, i) => { const a = from * RAD - (i / n) * TAU; return [wide * Math.cos(a), y, wide * Math.sin(a)]; });
    const low = ring(-0.5), points = tip ? [...low, [0, 0.5, 0]] : [...low, ...ring(0.5)];
    const faces = Array.from({ length: n }, (_, i) => { const j = (i + 1) % n; return tip ? [i, n, j] : [i, n + i, n + j, j]; });
    faces.push(Array.from({ length: n }, (_, i) => i));
    if (!tip) faces.push(Array.from({ length: n }, (_, i) => 2 * n - 1 - i));
    const edges = [];
    for (let i = 0; i < n; i++) {
      edges.push({ a: i, b: tip ? n : n + i, f: [i, (i + n - 1) % n], round }, { a: i, b: (i + 1) % n, f: [i, n] });
      if (!tip) edges.push({ a: n + i, b: n + ((i + 1) % n), f: [i, n + 1] });
    }
    return { points, faces, edges };
  }

  R.element('solid', {
    size: [400, 400],
    build(node, el) {
      const usual = USUAL[el.kind], all = [el.dims || usual, ...(el._grown || [])], ball = el.kind === 'sphere', radius = Math.max(...all.map((d) => (ball ? Math.max(...d) : Math.hypot(...d)))) / 2; // room for the largest it grows to
      const svg = node.appendChild(svgEl('svg', { preserveAspectRatio: 'xMidYMid meet', viewBox: '-100 -100 200 200' }));
      svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const ground = el.stands ? svg.appendChild(svgEl('path', { fill: '#000', opacity: 0.28 })) : null; // its shadow, where it touches the floor
      if (ground) ground.style.filter = 'blur(4px)';
      const place = (low, d) => { // its lowest point on the lower edge of the box
        svg.style.transform = `translateY(${f1((97 - low) * Math.min(node.offsetWidth, node.offsetHeight) / 200 + Math.max(0, node.offsetHeight - node.offsetWidth) / 2)}px)`;
        ground.setAttribute('d', d);
      };
      const colour = R.paint(el.fill, 'var(--ac)'), shade = (q) => (q < 0 ? `color-mix(in oklab, ${colour} ${f1(100 + q * 100)}%, #000)` : `color-mix(in oklab, ${colour} ${f1(100 - q * 100)}%, #fff)`);
      const show = el.edges ?? 'none', stroke = el.stroke ? R.paint(el.stroke) : shade(-0.6), thick = el['edge-width'] ?? 3, solidity = el.solidity ?? (show === 'all' ? 0.55 : 1);
      const back = svg.appendChild(svgEl('path', { fill: 'none', 'stroke-linecap': 'round', opacity: 0.7 })), sides = svg.insertBefore(svgEl('g', { opacity: solidity }), back);
      const front = svg.appendChild(svgEl('path', { fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
      for (const n of [back, front]) { n.style.stroke = stroke; n.style.display = show === 'none' ? 'none' : ''; }
      const body = ball ? null : mesh(el.kind, el.sides), drawn = body && body.faces.map(() => sides.appendChild(svgEl('path', { 'stroke-width': 0.4, 'stroke-linejoin': 'round' })));
      let disc;
      if (ball) {
        const id = 'rs-ball-' + R.solids++, g = svg.insertBefore(svgEl('radialGradient', { id, cx: 0.34, cy: 0.28, r: 0.78 }), sides);
        for (const [offset, q] of [[0, 0.5], [0.35, 0.1], [0.75, -0.28], [1, -0.5]]) { const s = g.appendChild(svgEl('stop', { offset })); s.style.stopColor = shade(q); }
        disc = sides.appendChild(svgEl('ellipse', { cx: 0, cy: 0, fill: `url(#${id})` }));
      }
      return {
        update(st, t) {
          const turn = ((st.props.turn ?? 30) + (st.props.spin ?? 0) * t) * RAD, tilt = (st.props.tilt ?? 20) * RAD, now = (st.props.dims || usual).map((v) => Math.max(v, radius * 0.002)), over = Math.min(1, (2 * radius) / (ball ? Math.max(...now) : Math.hypot(...now))), dims = now.map((v) => v * over); // a spring past its end stays inside
          const [ct, stn, cl, sl] = [Math.cos(turn), Math.sin(turn), Math.cos(tilt), Math.sin(tilt)], eye = FAR * radius;
          const unit = Math.min(node.offsetWidth, node.offsetHeight) / 200 || 1, px = thick / unit, k = (94 / radius) * Math.sqrt(1 - 1 / (FAR * FAR));
          for (const n of [back, front]) n.setAttribute('stroke-width', f1(px));
          back.setAttribute('stroke-dasharray', `${f1(px * 2)} ${f1(px * 2.6)}`); // round ends fill one width of each gap
          const at = ([x, y, z]) => { // turned about its own axis, then tilted towards us
            const u = x * ct + z * stn, w = -x * stn + z * ct;
            return [u, y * cl - w * sl, y * sl + w * cl];
          };
          const seen = (p) => { const q = (k * eye) / (eye - p[2]); return [p[0] * q, -p[1] * q]; };
          if (ball) {
            const wide = at([1, 0, 0]), deep = at([0, 0, 1]), [w, h, d] = dims.map((v) => v / 2);
            const high = Math.hypot(h * cl, Math.hypot(w * wide[1], d * deep[1])), broad = Math.hypot(w * wide[0], d * deep[0]);
            const near = 1 / Math.sqrt(1 - Math.min(0.9, (Math.max(w, h, d) / eye) ** 2));
            if (ground) place(high * k * near, `M${f1(-broad * k * 0.6)} ${f1(high * k * near * 0.97)}a${f1(broad * k * 0.7)} ${f1(high * k * 0.13)} 0 1 0 ${f1(broad * k * 1.4)} 0a${f1(broad * k * 0.7)} ${f1(high * k * 0.13)} 0 1 0 ${f1(-broad * k * 1.4)} 0`);
            disc.setAttribute('rx', f1(broad * k * near)); disc.setAttribute('ry', f1(high * k * near));
            const lines = [[], []], end = [];
            for (const ring of [(a) => [w * Math.cos(a), 0, d * Math.sin(a)], (a) => [w * Math.cos(a), h * Math.sin(a), 0]]) for (let i = 0; i < 64; i++) {
              const p = at(ring((i / 64) * TAU)), q = at(ring(((i + 1) / 64) * TAU)), a = seen(p), b = seen(q);
              const to = p[2] + q[2] > (2 * Math.max(w, h, d) ** 2) / eye ? 1 : 0;
              lines[to].push(`${i && end[to] === i ? '' : `M${f1(a[0])} ${f1(a[1])}`}L${f1(b[0])} ${f1(b[1])}`);
              end[to] = i + 1;
            }
            front.setAttribute('d', lines[1].join('') + (show === 'none' ? '' : `M${f1(-broad * k * near)} 0a${f1(broad * k * near)} ${f1(high * k * near)} 0 1 0 ${f1(2 * broad * k * near)} 0a${f1(broad * k * near)} ${f1(high * k * near)} 0 1 0 ${f1(-2 * broad * k * near)} 0`));
            back.setAttribute('d', show === 'all' ? lines[0].join('') : '');
            return;
          }
          const space = body.points.map((p) => at(p.map((v, i) => v * dims[i]))), flat = space.map(seen);
          if (ground) { // the foot, a little larger and to the right, away from the light
            const foot = body.points.filter((p) => p[1] < 0).map((p) => seen(at([p[0] * dims[0] * 1.1 + 0.05 * dims[1] * ct, -dims[1] / 2, p[2] * dims[2] * 1.1 + 0.05 * dims[1] * stn])));
            place(Math.max(...flat.map((p) => p[1])), poly(foot));
          }
          const faces = body.faces.map((f, i) => {
            const ps = f.map((j) => flat[j]), [a, b, c] = [space[f[0]], space[f[1]], space[f[2]]];
            const area = ps.reduce((n, p, j) => { const q = ps[(j + 1) % ps.length]; return n + p[0] * q[1] - q[0] * p[1]; }, 0);
            const u = b.map((v, j) => v - a[j]), w = c.map((v, j) => v - a[j]);
            const m = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], long = Math.hypot(...m) || 1;
            const lit = -m.reduce((n, v, j) => n + v * LIGHT[j], 0) / long, there = area > 0.01;
            const n = drawn[i];
            n.style.display = there ? '' : 'none';
            if (!there) n.removeAttribute('d'), n.style.fill = n.style.stroke = '';
            if (there) { const c1 = shade(lit > 0.45 ? (lit - 0.45) * 0.5 : (lit - 0.45) * 0.42); n.setAttribute('d', poly(ps)); n.style.fill = c1; n.style.stroke = c1; }
            return there;
          });
          if (show === 'none') return;
          const lines = [[], []], end = []; // what goes on from the line before is one line, so its dashes run on
          for (const { a, b, f, round } of body.edges) {
            const [p, q] = f.map((i) => faces[i]);
            if (round && p === q) continue; // of what is round, the outline alone
            const to = p || q ? 1 : 0;
            lines[to].push(`${end[to] === a ? '' : `M${f1(flat[a][0])} ${f1(flat[a][1])}`}L${f1(flat[b][0])} ${f1(flat[b][1])}`);
            end[to] = b;
          }
          front.setAttribute('d', lines[1].join(''));
          back.setAttribute('d', show === 'all' ? lines[0].join('') : '');
        },
      };
    },
  });
  R.solids = 0;
  R.solidDims = (kind) => USUAL[kind];

  R.element('room', {
    size: [1920, 1080],
    build(node, el) {
      const svg = node.appendChild(svgEl('svg', { preserveAspectRatio: 'none' }));
      svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
      const wall = R.paint(el.wall ?? '#e9dfd0'), ground = R.paint(el.ground ?? '#b98a5c'), top = R.paint(el.ceiling ?? '#f7f3ec');
      const dim = (c, by) => `color-mix(in srgb, ${c} ${100 - by}%, #000)`, light = (c, by) => `color-mix(in srgb, ${c} ${100 - by}%, #fff)`;
      const put = (d, fill, stroke, width) => { const n = svg.appendChild(svgEl('path', { d })); n.style.fill = fill; if (stroke) { n.style.stroke = stroke; n.setAttribute('stroke-width', width); } return n; };
      return {
        lay() {
          svg.replaceChildren();
          const w = node.offsetWidth || 1920, h = node.offsetHeight || 1080, k = 1 - (el.far ?? 0.4), u = Math.min(w, h) / 1080;
          svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
          const eye = [w / 2, h * 0.44], back = (x, y) => [eye[0] + (x - eye[0]) * k, eye[1] + (y - eye[1]) * k]; // towards the point all lines go to
          const near = [[0, 0], [w, 0], [w, h], [0, h]], far = near.map(([x, y]) => back(x, y)), quad = (...ps) => poly(ps);
          put(quad(near[0], near[1], far[1], far[0]), top);
          put(quad(near[0], far[0], far[3], near[3]), dim(wall, 9));
          put(quad(near[1], far[1], far[2], near[2]), dim(wall, 15));
          put(quad(near[3], far[3], far[2], near[2]), ground);
          // rows of the floor lie as they do in space: each at 1 / its way off
          const row = (q) => { const z = 1 / (1 + q * (1 / k - 1)); return [[eye[0] + (0 - eye[0]) * z, eye[1] + (h - eye[1]) * z], [eye[0] + (w - eye[0]) * z, eye[1] + (h - eye[1]) * z]]; };
          const along = (l, r, x) => [l[0] + (r[0] - l[0]) * x, l[1] + (r[1] - l[1]) * x], across = 10, rows = Math.max(3, Math.round((across * h * (1 / k - 1) * 0.9) / w + 3));
          const tiles = [];
          if (el.floor === 'tiles') for (let i = 0; i < across; i++) for (let j = 0; j < rows; j++) if ((i + j) % 2) {
            const a = row(j / rows), b = row((j + 1) / rows);
            tiles.push(quad(along(...a, i / across), along(...a, (i + 1) / across), along(...b, (i + 1) / across), along(...b, i / across)));
          }
          if (tiles.length) put(tiles.join(''), light(ground, 28));
          if (el.floor === 'boards') for (let i = 0; i < across; i++) {
            const a = row(0), b = row(1);
            put(quad(along(...a, i / across), along(...a, (i + 1) / across), along(...b, (i + 1) / across), along(...b, i / across)), i % 3 ? (i % 2 ? dim(ground, 5) : ground) : light(ground, 7), dim(ground, 24), 1.6 * u);
            for (const q of [(i * 0.37) % 0.5, 0.5 + ((i * 0.37) % 0.5)]) if (q > 0.04) { const c = row(q); put('M' + [along(...c, i / across), along(...c, (i + 1) / across)].map((p) => p.map(f1).join(' ')).join('L'), 'none', dim(ground, 24), 1.6 * u); }
          }
          put(quad(...far), wall);
          const [x0, y0] = far[0], bw = far[1][0] - x0, bh = far[2][1] - y0, rect = ([x, y, a, b], by = 0) => quad([x0 + x * bw - by, y0 + y * bh - by], [x0 + (x + a) * bw + by, y0 + y * bh - by], [x0 + (x + a) * bw + by, y0 + (y + b) * bh + by], [x0 + x * bw - by, y0 + (y + b) * bh + by]);
          const board = 14 * u * k + 4 * u; // along the foot of the walls
          put(quad([x0, far[3][1] - board], [far[1][0], far[2][1] - board], far[2], far[3]), light(wall, 45));
          for (const [n, f] of [[near[3], far[3]], [near[2], far[2]]]) put(quad([n[0], n[1] - board / k], [f[0], f[1] - board], f, n), light(wall, 30));
          if (el.window) {
            put(rect(el.window, 12 * u), light(wall, 70), dim(wall, 22), 2 * u);
            const pane = put(rect(el.window), '#bfe3f5');
            if (el.sky != null) pane.style.fill = R.paint(el.sky);
            const [x, y, a, b] = el.window;
            put(`M${f1(x0 + (x + a / 2) * bw)} ${f1(y0 + y * bh)}V${f1(y0 + (y + b) * bh)}M${f1(x0 + x * bw)} ${f1(y0 + (y + b / 2) * bh)}H${f1(x0 + (x + a) * bw)}`, 'none', light(wall, 70), 9 * u);
          }
          if (el.door) {
            let [x, y, a, b] = el.door; // one that comes near the floor stands on it, and its frame ends there
            if (y + b > 0.93) b = 1 - y;
            const by = 10 * u, foot = y + b === 1 ? 0 : by, [l, m, n, q] = [x0 + x * bw - by, x0 + (x + a) * bw + by, y0 + y * bh - by, y0 + (y + b) * bh + foot];
            put(quad([l, n], [m, n], [m, q], [l, q]), light(wall, 55));
            put(`M${f1(l)} ${f1(q)}V${f1(n)}H${f1(m)}V${f1(q)}${foot ? 'Z' : ''}`, 'none', dim(wall, 22), 2 * u);
            put(rect([x, y, a, b]), dim(ground, 14));
            const r = 9 * u, cx = x0 + (x + a * 0.87) * bw, cy = y0 + (y + b * 0.54) * bh;
            put(`M${f1(cx - r)} ${f1(cy)}a${f1(r)} ${f1(r)} 0 1 0 ${f1(2 * r)} 0a${f1(r)} ${f1(r)} 0 1 0 ${f1(-2 * r)} 0Z`, '#e3b84f');
          }
          for (const [a, b] of [[near[0], far[0]], [near[1], far[1]], [far[0], far[1]], [far[0], far[3]], [far[1], far[2]]]) put(`M${a.map(f1).join(' ')}L${b.map(f1).join(' ')}`, 'none', dim(wall, 24), 1.5 * u);
        },
      };
    },
  });
})();
