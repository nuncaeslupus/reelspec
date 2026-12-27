// `animal` (elements_animals.py): four legs, a bird, a fish or something with wings, drawn from the
// numbers of its kind (el._of). Its feet stay where they stand while it goes on: a step is as long
// as the way it has gone, so a frame depends on t alone.
'use strict';
(() => {
  const R = window.reelspec, { svgEl } = R.people, { clamp } = R.util, TAU = 2 * Math.PI, RAD = Math.PI / 180;
  const n1 = (v) => +v.toFixed(2), lerp = (a, b, k) => a + (b - a) * k, within = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = (u) => u * u * (3 - 2 * u), wrap = (u) => ((u % 1) + 1) % 1;
  let count = 0;

  R.element('animal', {
    size: [400, 300],
    goes: true, // canvas.js tells it how far it has gone, and how fast it goes
    build(node, el) {
      const o = el._of, C = o.colors;
      const shade = (c, by) => `color-mix(in srgb, ${R.paint(c)} ${100 - by}%, #000)`;
      const colour = (c) => (c === 'none' ? c : c[0] === '~' ? shade(C[c.slice(1)] ?? c.slice(1), 18) : R.paint(C[c] ?? c));
      const put = (to, tag, attrs) => {
        const n = to.appendChild(svgEl(tag, {}));
        for (const [k, v] of Object.entries(attrs)) if (k === 'fill' || k === 'stroke') n.style[k] = colour(v); else n.setAttribute(k, typeof v === 'number' ? n1(v) : v);
        return n;
      };
      const path = (to, d, fill, more = {}) => put(to, 'path', { d, fill, ...more });
      const line = (to, d, stroke, width, more = {}) => put(to, 'path', { d, fill: 'none', stroke, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...more });
      const dot = (to, x, y, r, fill, ry = r, more = {}) => put(to, 'ellipse', { cx: x, cy: y, rx: r, ry, fill, ...more });
      const group = (to) => to.appendChild(svgEl('g', {}));
      const move = (g, x, y, a = 0, sx = 1, sy = 1) => g.setAttribute('transform', `translate(${n1(x)} ${n1(y)}) rotate(${n1(a)}) scale(${n1(sx)} ${n1(sy)})`);
      const svg = node.appendChild(svgEl('svg', { preserveAspectRatio: 'xMidYMax meet' })), all = group(svg);
      svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      // a place for marks, inside the outline `d` alone
      const inside = (to, d) => {
        const id = 'rs-animal-' + ++count, clip = to.appendChild(svgEl('clipPath', { id }));
        clip.appendChild(svgEl('path', { d }));
        const g = group(to);
        g.setAttribute('clip-path', `url(#${id})`);
        return g;
      };
      const eye = (to, x, y, r) => { dot(to, x, y, r, 'eye'); dot(to, x + r * 0.3, y - r * 0.35, r * 0.32, '#ffffff'); };
      const wave = (seed) => (k) => { const v = Math.sin((k + 1) * 127.1 + seed * 311.7) * 43758.5453; return v - Math.floor(v); };

      // Where a foot is about its hip, in a cycle `u`: on the ground it goes back as the body goes on.
      const DUTY = { walk: 0.62, run: 0.4, hop: 0.45 }[o.gait], reach = (o.legs || 0) * { walk: 0.42, run: 0.62, hop: 0.9 }[o.gait], stride = (2 * reach) / DUTY;
      const foot = (u, amp) => {
        if (u < DUTY) return [amp * reach * (1 - (2 * u) / DUTY), 0];
        const s = (u - DUTY) / (1 - DUTY);
        return [amp * reach * (2 * smooth(s) - 1), -amp * (o.legs || 0) * 0.3 * Math.sin(Math.PI * s)];
      };
      // Steps are shorter as it goes slower, and as many as the way takes; all but still, it stands.
      const full = stride || o.long, long = (pace) => 0.4 + 0.6 * smooth(clamp(pace / full / 0.5));
      const pace = (st) => long(st.pace || 0) * smooth(st.sure || 0) * smooth(clamp((st.pace || 0) / full / 0.03));
      let view = [0, 0, 100, 100], draw;

      if (o.shape === 'four') draw = four(); else if (o.shape === 'bird') draw = bird(); else if (o.shape === 'fish') draw = fish(); else draw = wings();

      function four() {
        const L = o.long, D = o.deep, G = o.legs, rb = (D / 2) + (o.rump || 0), rs = D / 2, yc = -G - D * 0.36, h = o.head, legW = o.leg;
        const back = yc - rs, chest = yc + rs, rear = chest - 2 * rb, tuck = rs * (o.tuck ?? 0.25), low = (o.belly || 0) * 1.3, sag = rs * 0.1;
        const front = C.head ? 'head' : 'body', shin = C.legs ? 'legs' : 'body', wool = o.coat === 'wool', wide = clamp((legW / G) * 1.6);
        // everything in the order it is seen: what is far, the neck, the body, the near legs, its marks, the head
        const far = group(all), neckG = group(all), body = group(all), near = group(all), coat = group(all), headG = group(all);
        const tail = group(far), T = o.tail;
        const hipY = yc + rs * 0.12, high = -hipY - legW * 0.45, thigh = Math.min(rb * 1.25, legW * 3.4), arm = Math.min(rs * 1.05, legW * 2.5);
        const legs = [[0, 1, 0], [L, 1, 0.5], [0, 0, 0.5], [L, 0, 0]].map(([x, away, at]) => { // the two far ones first
          const g = group(away ? far : near), f = away ? '~' : '';
          const q = { x: x + (x ? 0 : -rb * 0.12) + (away ? legW * 0.7 : 0), hind: !x, far: away, at: at + (o.gait === 'walk' ? (x ? 0.25 : 0) : 0) };
          q.low = path(g, '', f + shin); q.top = path(g, '', f + 'body');
          if (o.coat === 'stripes') q.bars = line(g, '', 'mark', Math.max(2, legW * 0.24), { 'stroke-linecap': 'butt', 'stroke-opacity': away ? 0.6 : 1 });
          q.end = path(g, '', o.hoof ? 'dark' : f + shin, { class: 'foot' });
          return q;
        });
        // the tail, behind the body
        const hair = wool ? 'body' : 'mark';
        if (T === 'stub') path(tail, 'M8-5C-2-12-13-9-14-3-9 5 0 7 8 7Z', 'body');
        if (T === 'ball') dot(tail, -4, 6, 9, 'light');
        if (T === 'thin') { if (o.shell) path(tail, 'M8-5L-14 8 8 7Z', 'body'); else line(tail, `M4 0C-14 4-22 ${G * 0.5 + 8}-46 ${G * 0.5 + 6}`, 'light', 3); }
        if (T === 'tuft') { const d = D * 0.85; line(tail, `M5-2C-11 2-10 ${d * 0.6}-8 ${d}`, 'body', 4.5); path(tail, `M-8 ${d - 5}C-14 ${d + 4}-13 ${d + 11}-7 ${d + 17}C-2 ${d + 10}-3 ${d + 2}-8 ${d - 5}Z`, hair); }
        if (T === 'long') { path(tail, 'M8-7C-14-6-24-14-25-30-26-42-34-47-41-42-45-38-41-33-37-35-33-36-34-30-33-26-31-6-12 6 8 7Z', 'body'); if (o.coat === 'stripes') line(tail, 'M-18-11l-6 6M-25-24l-8 2M-28-37l-6 4', 'mark', 3.4, { 'stroke-linecap': 'butt' }); }
        if (T === 'up') path(tail, 'M10-4C-6-6-12-16-13-30-14-38-23-37-22-28-21-10-12 7 8 10Z', 'body');
        if (T === 'bushy') { const id = 'M8-6C-8-13-24-9-36-1-48 6-57 13-66 14-56 27-34 29-16 20-6 15 2 11 8 8Z'; path(tail, id, 'body'); path(inside(tail, id), 'M-70 0H-46C-49 6-42 10-46 15-42 20-44 26-46 32H-70Z', 'light'); }
        if (T === 'hair') path(tail, `M8-5C-10-10-19 2-20 ${n1(G * 0.35)}C-21 ${n1(G * 0.55)}-27 ${n1(G * 0.7)}-25 ${n1(G * 0.86)}C-13 ${n1(G * 0.8)}-7 ${n1(G * 0.62)}-7 ${n1(G * 0.42)}C-7 ${n1(G * 0.25)}-2 12 8 9Z`, 'mark');
        if (T === 'curl') line(tail, 'M4 0C-8-2-14-10-8-14S2-6-7-3-20-6-20-12', 'body', 4);
        // the body: rump, back, withers, chest and a belly that goes up to the flank
        const belly = `C${n1(L * 0.62)} ${n1(chest + low)} ${n1(L * 0.4)} ${n1(chest - tuck * 0.6 + low)} ${n1(L * 0.14)} ${n1(chest - tuck + low * 0.5)}`;
        const hull = `M${n1(-rb)} ${n1(yc - rb * 0.05)}C${n1(-rb)} ${n1(rear + rb * 0.38)} ${n1(-rb * 0.6)} ${n1(rear)} 0 ${n1(rear)}C${n1(L * 0.3)} ${n1(rear)} ${n1(L * 0.42)} ${n1(back + sag * 1.6)} ${n1(L * 0.72)} ${n1(back + sag * 0.6)}`
          + `C${n1(L * 0.9)} ${n1(back - sag)} ${n1(L + rs * 0.6)} ${n1(back + rs * 0.05)} ${n1(L + rs * 0.84)} ${n1(yc - rs * 0.3)}C${n1(L + rs * 1.08)} ${n1(yc + rs * 0.25)} ${n1(L + rs * 0.7)} ${n1(chest)} ${n1(L * 0.88)} ${n1(chest)}`
          + `${belly}C${n1(-rb * 0.45)} ${n1(chest - tuck * 0.7)} ${n1(-rb)} ${n1(yc + rb * 0.7)} ${n1(-rb)} ${n1(yc - rb * 0.05)}Z`;
        for (let i = 0; i < (o.hump || 0); i++) { const x = L * (o.hump > 1 ? 0.16 + 0.46 * i : 0.45), w = L * 0.27; path(body, `M${n1(x - w)} ${n1(back + rs * 0.3)}C${n1(x - w * 0.5)} ${n1(back)} ${n1(x - w * 0.55)} ${n1(back - rs * 0.85)} ${n1(x)} ${n1(back - rs * 0.85)}S${n1(x + w * 0.5)} ${n1(back)} ${n1(x + w)} ${n1(back + rs * 0.3)}Z`, 'body'); }
        const curl = (g, x, y, rx, ry, m, r) => { for (let i = 0; i < m; i++) { const a = (i / m) * TAU; dot(g, x + rx * Math.cos(a), y + ry * Math.sin(a), r, 'body'); } };
        if (wool) curl(body, L * 0.5, yc, L / 2 + rs * 0.72, rs * 0.8, 15, rs * 0.4);
        path(body, hull, 'body');
        const rnd = wave(L), marks = inside(coat, hull);
        // a round patch with an uneven edge
        const patch = (g, x, y, r, k) => {
          const p = Array.from({ length: 7 }, (_, i) => { const a = (i / 7) * TAU, q = r * (0.8 + 0.5 * rnd(k * 7 + i)); return [x + q * Math.cos(a), y + q * 0.85 * Math.sin(a)]; });
          const mid = (i) => [0, 1].map((j) => n1((p[i % 7][j] + p[(i + 1) % 7][j]) / 2)).join(' ');
          return path(g, `M${mid(6)}` + p.map((v, i) => `Q${n1(v[0])} ${n1(v[1])} ${mid(i)}`).join('') + 'Z', 'mark');
        };
        const small = o.neck > 90; // a giraffe's patches are many
        const stripe = (g, x, y, w, l, lean) => path(g, `M${n1(x - w / 2)} ${n1(y)}h${n1(w)}q${n1(lean - w * 0.2)} ${n1(l * 0.5)} ${n1(lean * 0.6 - w / 2)} ${n1(l)}q${n1(-lean * 0.2 - w * 0.6)} ${n1(-l * 0.4)} ${n1(-lean * 0.6 - w / 2)} ${n1(-l)}z`, 'mark');
        if (o.coat === 'patches' && small) for (let i = 0; i < 21; i++) patch(marks, -rb + (L + 2 * rb) * ((i % 7) + 0.5 + 0.5 * (Math.floor(i / 7) % 2)) / 7, back + D * (0.14 + 0.3 * Math.floor(i / 7)), D * 0.115, i);
        else if (o.coat === 'patches') [[-0.02, -0.35, 0.72], [0.38, -0.75, 0.62], [0.62, 0.45, 0.42], [0.92, -0.4, 0.62]].forEach(([x, y, r], i) => patch(marks, L * x, yc + rs * y, rs * r, i));
        if (o.coat === 'spots') for (let i = 0; i < 15; i++) dot(marks, -rb * 0.6 + (L + rb * 0.9) * (Math.floor(i / 3) + 0.2 + 0.33 * ((i * 2) % 3)) / 5, back + D * (0.13 + 0.15 * (i % 3) + 0.04 * rnd(i)), 2.5, 'mark');
        if (o.coat === 'stripes') for (let i = 0, m = Math.round((L + 2 * rb) / 12); i < m; i++) { const x = -rb + 7 + i * 12; stripe(marks, x, Math.min(rear, back) - 2, 6.5, D * (0.55 + 0.3 * rnd(i)), (x / L - 0.45) * -12); }
        if (!o.hoof && !wool && !o.trunk && !o.shell && !o.hump) line(inside(body, hull), `M${n1(L + rs * 0.9)} ${n1(yc + rs * 0.35)}C${n1(L + rs * 0.7)} ${n1(chest)} ${n1(L)} ${n1(chest)} ${n1(L * 0.88)} ${n1(chest)}${belly}`, 'light', rs * 0.5);
        if (o.shell) {
          const y = yc + rs * 0.7, x0 = -rb - 6, x1 = L + rs + 2, w = x1 - x0, d = `M${x0} ${n1(y)}C${n1(x0 + w * 0.06)} ${n1(y - 58)} ${n1(x1 - w * 0.12)} ${n1(y - 62)} ${x1} ${n1(y)}Z`;
          path(coat, d, 'light');
          const s = inside(coat, d), X = (k) => n1(x0 + w * k), hi = n1(y - 27);
          line(s, `M${X(0)} ${hi}L${X(0.2)} ${hi}L${X(0.3)} ${n1(y - 41)}H${X(0.42)}L${X(0.5)} ${hi}L${X(0.58)} ${n1(y - 41)}H${X(0.7)}L${X(0.8)} ${hi}H${X(1)}M${X(0.3)} ${n1(y - 41)}L${X(0.25)} ${n1(y - 60)}M${X(0.7)} ${n1(y - 41)}L${X(0.75)} ${n1(y - 60)}M${X(0.2)} ${hi}L${X(0.28)} ${n1(y - 12)}H${X(0.42)}L${X(0.5)} ${hi}L${X(0.58)} ${n1(y - 12)}H${X(0.72)}L${X(0.8)} ${hi}M${X(0.28)} ${n1(y - 12)}V${n1(y)}M${X(0.72)} ${n1(y - 12)}V${n1(y)}`, '~light', 2.6);
          line(coat, `M${x0} ${n1(y)}H${x1}`, '~light', 6);
        }
        // the neck: one outline from the withers and the chest to the head, wherever that is
        const a0 = o.up, sx = L + rs * 0.35, sy = yc - rs * 0.25, w1 = h * 0.72, W0 = [L * 0.74, back + sag * 0.6], C0 = [L + rs * 0.9, yc + rs * 0.12];
        const mane = o.mane === 'neck' ? line(neckG, '', 'mark', h * 0.75) : null, throat = path(neckG, '', 'body');
        const nm = inside(neckG, ''), edge = nm.previousSibling.firstChild, skin = group(nm), hx = o.neck + h * 0.2;
        if (o.bib) dot(skin, hx * 0.62, w1 * 1.35, hx * 0.8 + 6, 'light', w1 * 0.85);
        if (o.coat === 'patches' && small) for (let i = 0; i < 16; i++) patch(skin, hx * ((i + 0.3) / 16), (i % 2 ? 0.42 : -0.42) * (w1 + (1 - i / 16) * 9), w1 * 0.44, i + 30);
        if (o.coat === 'stripes') for (let x = -4; x < hx; x += 11) stripe(skin, x, -rs, 6, rs * (o.mane ? 2 : 1.25), 4);
        // the head, about its nape: forehead, muzzle and jaw in one outline; `stop` is the step between the eyes and the muzzle
        const face = group(headG), S = o.snout, m = (o.muzzle || 0.5) * h, stop = o.stop ?? (o.hoof ? 0.2 : 0.8), x1 = h * 0.62 + S * 0.8 + m * 0.6;
        const between = (a, b) => n1(a + (b - a) * stop), topX = x1 - m * 0.45, topY = -m * 0.42;
        const skull = `M${n1(-h * 0.96)} ${n1(h * 0.02)}C${n1(-h * 0.96)} ${n1(-h * 0.62)} ${n1(-h * 0.55)} ${n1(-h * 0.92)} 0 ${n1(-h * 0.92)}C${between(h * 0.45, h * 0.85)} ${between(-h * 0.92, -h * 0.94)} ${between(topX * 0.72, h * 0.72)} ${between(topY - h * 0.16, topY)} ${n1(topX)} ${n1(topY)}`
          + `C${n1(x1 + m * 0.12)} ${n1(topY * 0.9)} ${n1(x1 + m * 0.1)} ${n1(m * 0.92)} ${n1(x1 - m * 0.4)} ${n1(m * 0.98)}C${n1(x1 - m * 0.8 - S * 0.3)} ${n1(m * 1.08)} ${n1(h * 0.55)} ${n1(h * 0.86)} ${n1(h * 0.02)} ${n1(h * 0.88)}C${n1(-h * 0.6)} ${n1(h * 0.88)} ${n1(-h * 0.96)} ${n1(h * 0.6)} ${n1(-h * 0.96)} ${n1(h * 0.02)}Z`;
        if (o.mane === 'round') {
          const ring = (r, c, q) => { for (let i = 0; i < 13; i++) { const a = (i / 13) * TAU; dot(face, -h * 0.3 + h * r * Math.cos(a), h * 0.14 + h * r * 1.06 * Math.sin(a), h * q, c); } dot(face, -h * 0.3, h * 0.14, h * r, c, h * r * 1.06); };
          ring(1.24, 'mark', 0.42); ring(0.92, '~mark', 0.34);
        }
        const ear = (g, away) => {
          const f = away ? '~' + front : front, x = away ? h * 0.16 : -h * 0.32, y = -h * 0.72, u = (a, b) => `${n1(x + a * h)} ${n1(y + b * h)}`;
          if (o.ears === 'small') { path(g, `M${u(-0.24, 0.24)}C${u(-0.34, -0.2)} ${u(-0.16, -0.62)} ${u(0.02, -0.74)}C${u(0.24, -0.5)} ${u(0.32, -0.1)} ${u(0.26, 0.16)}Z`, f); if (!away) path(g, `M${u(-0.1, 0.05)}C${u(-0.14, -0.2)} ${u(-0.06, -0.42)} ${u(0.02, -0.52)}C${u(0.12, -0.36)} ${u(0.14, -0.1)} ${u(0.1, 0.05)}Z`, '~' + front); }
          if (o.ears === 'pointed') { path(g, `M${u(-0.42, 0.3)}C${u(-0.42, -0.2)} ${u(-0.3, -0.62)} ${u(-0.16, -0.8)}C${u(0.12, -0.6)} ${u(0.42, -0.24)} ${u(0.52, 0.06)}Z`, f); if (!away) path(g, `M${u(-0.24, 0.1)}C${u(-0.24, -0.16)} ${u(-0.18, -0.4)} ${u(-0.12, -0.54)}C${u(0.06, -0.38)} ${u(0.22, -0.16)} ${u(0.28, 0.02)}Z`, 'light'); }
          if (o.ears === 'round') { dot(g, x, y, h * 0.36, f); if (!away) dot(g, x + h * 0.03, y + h * 0.04, h * 0.2, 'light'); }
          if (o.ears === 'big') { dot(g, x - 1, y - h * 0.1, h * 0.64, f); if (!away) dot(g, x, y - h * 0.06, h * 0.44, 'light'); }
          if (o.ears === 'floppy') path(g, away ? `M${u(-0.2, 0.2)}C${u(-0.1, -0.24)} ${u(0.3, -0.2)} ${u(0.3, 0.1)}Z` : `M${u(0.3, -0.06)}C${u(-0.1, -0.34)} ${u(-0.62, -0.1)} ${u(-0.72, 0.5)}C${u(-0.8, 1.05)} ${u(-0.62, 1.5)} ${u(-0.3, 1.46)}C${u(0.06, 1.38)} ${u(0.02, 0.7)} ${u(0.3, -0.06)}Z`, '~' + front);
          if (o.ears === 'side') { path(g, `M${u(0.16, 0.12)}C${u(-0.2, -0.42)} ${u(-0.9, -0.5)} ${u(-1.2, -0.16)}C${u(-1, 0.3)} ${u(-0.3, 0.5)} ${u(0.16, 0.12)}Z`, f); if (!away) path(g, `M${u(-0.1, 0.05)}C${u(-0.3, -0.2)} ${u(-0.75, -0.28)} ${u(-0.98, -0.12)}C${u(-0.8, 0.16)} ${u(-0.36, 0.22)} ${u(-0.1, 0.05)}Z`, '~' + front); }
          if (/tall|long/.test(o.ears)) { const l = o.ears === 'long' ? 2.1 : 1.5, at = `rotate(${away ? 10 : -16} ${n1(x)} ${n1(y)})`; for (const [k, c] of away ? [[1, f]] : [[1, f], [0.62, 'light']]) path(g, `M${u(-0.2 * k, 0.16)}C${u(-0.42 * k, -l * 0.4)} ${u(-0.2 * k, -l * (0.55 + 0.42 * k))} ${u(0.02, -l * (0.62 + 0.38 * k))}C${u(0.26 * k, -l * (0.5 + 0.4 * k))} ${u(0.4 * k, -l * 0.4)} ${u(0.24 * k, 0.16)}Z`, c, { transform: at }); }
        };
        ear(face, true);
        if (o.horns === 'antlers') for (const [d, c] of [['M8 0C10-16 22-18 24-36M13-15L30-22M20-22L33-34', '~horn'], ['M0 0C-4-16-15-20-15-40M-7-16L6-30M-14-26L-28-34M-15-33L-7-43', 'horn']]) line(face, d, c, 3.6, { transform: `translate(${n1(-h * 0.2)} ${n1(-h * 0.75)})` });
        if (o.trunk) line(face, `M${n1(h * 0.62)} ${n1(h * 0.12)}C${n1(h * 1.35)} ${n1(h * 0.4)} ${n1(h * 1.12)} ${n1(h * 1.4)} ${n1(h * 1.2)} ${n1(h * 2)}S${n1(h * 1.7)} ${n1(h * 2.55)} ${n1(h * 1.85)} ${n1(h * 2.1)}`, 'body', h * 0.38);
        path(face, skull, front);
        const on = inside(face, skull), nx = x1 - m * 0.2, ny = m * 0.02;
        if (S && !wool && !o.shell && !o.disk) {
          if (o.hoof || o.hump) dot(on, x1 + m * 0.1, m * 0.45, m * 0.6 + S * 0.36, 'light', m * 1.25);
          else { dot(on, h * 0.72 + S * 0.6, m * 1.02, S * 0.55 + h * 0.52, 'light', m * 0.92); if (o.bib) dot(on, h * 0.1, h * 0.95, h * 0.75, 'light', h * 0.5); }
        }
        if (o.coat === 'stripes') for (const [x, y, r] of [[-0.42, -1, 14], [-0.08, -1.02, 4], [0.24, -0.98, -8]]) path(on, 'M-2.4 0h4.8l-2.4 11z', 'mark', { transform: `translate(${n1(h * x)} ${n1(h * y)}) rotate(${r}) scale(${n1(h / 18)})` });
        if (o.coat === 'patches' && !small) dot(on, -h * 0.5, -h * 0.4, h * 0.55, 'mark', h * 0.75);
        if (o.trunk) path(face, `M${n1(h * 0.6)} ${n1(h * 0.55)}C${n1(h * 0.95)} ${n1(h * 1.05)} ${n1(h * 1.4)} ${n1(h * 1.12)} ${n1(h * 1.66)} ${n1(h * 0.8)}C${n1(h * 1.3)} ${n1(h * 0.86)} ${n1(h * 1.05)} ${n1(h * 0.7)} ${n1(h * 0.88)} ${n1(h * 0.34)}Z`, 'horn');
        else if (o.disk) { dot(face, x1 - m * 0.12, m * 0.28, m * 0.42, 'light', m * 0.8); for (const k of [-0.2, 0.12]) dot(face, x1 - m * 0.1 + m * k, m * 0.2, m * 0.08, 'mark', m * 0.2); }
        else if (o.hoof || o.hump) { put(face, 'ellipse', { cx: nx, cy: m * 0.16, rx: 1.6, ry: 2.4, fill: 'nose', transform: `rotate(24 ${n1(nx)} ${n1(m * 0.16)})` }); }
        else if (!o.shell) path(face, `M${n1(nx - h * 0.17)} ${n1(ny - h * 0.16)}C${n1(nx)} ${n1(ny - h * 0.24)} ${n1(nx + h * 0.22)} ${n1(ny - h * 0.18)} ${n1(nx + h * 0.22)} ${n1(ny)}C${n1(nx + h * 0.2)} ${n1(ny + h * 0.16)} ${n1(nx - h * 0.06)} ${n1(ny + h * 0.16)} ${n1(nx - h * 0.17)} ${n1(ny - h * 0.16)}Z`, 'nose');
        if (!o.trunk) line(face, `M${n1(x1 - m * 0.22)} ${n1(m * 0.62)}C${n1(x1 - m * 0.6)} ${n1(m * 0.86)} ${n1(x1 - m * 0.9 - S * 0.15)} ${n1(m * 0.8)} ${n1(x1 - m * 1.1 - S * 0.25)} ${n1(m * 0.56)}`, 'nose', 1.5, { 'stroke-opacity': 0.6 });
        eye(face, h * 0.32, -h * 0.2, Math.max(2.4, h * (o.hoof ? 0.14 : 0.16)));
        if (o.whiskers) for (const k of [-1, 0, 1]) line(face, `M${n1(x1 - m * 0.7)} ${n1(m * 0.5)}l${n1(-h * 0.7)} ${k * 4 + 2}`, 'dark', 0.9, { 'stroke-opacity': 0.5 });
        if (o.beard) path(face, `M${n1(x1 - m * 0.5)} ${n1(m * 0.9)}C${n1(x1 - m * 0.6)} ${n1(m + h * 0.4)} ${n1(x1 - m - 2)} ${n1(m + h * 0.7)} ${n1(x1 - m - 5)} ${n1(m + h * 0.8)}C${n1(x1 - m * 1.5 - 5)} ${n1(m + h * 0.4)} ${n1(x1 - m * 1.8)} ${n1(m * 1.1)} ${n1(x1 - m * 1.7)} ${n1(m * 0.9)}Z`, 'light');
        if (o.horns === 'short') path(face, `M${n1(-h * 0.22)} ${n1(-h * 0.8)}C${n1(-h * 0.3)} ${n1(-h * 1.3)} ${n1(h * 0.05)} ${n1(-h * 1.5)} ${n1(h * 0.42)} ${n1(-h * 1.52)}C${n1(h * 0.16)} ${n1(-h * 1.3)} ${n1(h * 0.08)} ${n1(-h * 1.1)} ${n1(h * 0.1)} ${n1(-h * 0.8)}Z`, 'horn');
        if (o.horns === 'back') path(face, `M${n1(h * 0.18)} ${n1(-h * 0.8)}C${n1(h * 0.1)} ${n1(-h * 1.7)} ${n1(-h * 0.8)} ${n1(-h * 2)} ${n1(-h * 1.6)} ${n1(-h * 1.35)}C${n1(-h * 0.9)} ${n1(-h * 1.62)} ${n1(-h * 0.3)} ${n1(-h * 1.4)} ${n1(-h * 0.2)} ${n1(-h * 0.8)}Z`, 'horn');
        if (o.horns === 'knobs') for (const x of [0.2, -0.2]) { line(face, `M${n1(h * x)} ${n1(-h * 0.7)}V${n1(-h * 1.35)}`, x > 0 ? '~body' : 'body', 4); dot(face, h * x, -h * 1.4, 3.6, 'dark'); }
        if (o.mane === 'neck') path(face, `M${n1(-h * 0.5)} ${n1(-h * 0.86)}C${n1(-h * 0.1)} ${n1(-h * 1.2)} ${n1(h * 0.45)} ${n1(-h * 0.95)} ${n1(h * 0.5)} ${n1(-h * 0.5)}C${n1(h * 0.2)} ${n1(-h * 0.7)} ${n1(-h * 0.1)} ${n1(-h * 0.7)} ${n1(-h * 0.5)} ${n1(-h * 0.86)}Z`, 'mark');
        if (wool) curl(face, -h * 0.25, -h * 0.78, h * 0.5, h * 0.2, 7, h * 0.32);
        if (o.ears === 'fan') { path(face, `M${n1(-h * 0.05)} ${n1(-h * 0.72)}C${n1(-h * 0.7)} ${n1(-h * 1.3)} ${n1(-h * 1.65)} ${n1(-h * 0.95)} ${n1(-h * 1.55)} ${n1(h * 0.1)}C${n1(-h * 1.5)} ${n1(h * 0.95)} ${n1(-h * 0.85)} ${n1(h * 1.5)} ${n1(-h * 0.5)} ${n1(h * 1.12)}C${n1(-h * 0.1)} ${n1(h * 0.8)} ${n1(h * 0.05)} ${n1(h * 0.2)} ${n1(-h * 0.05)} ${n1(-h * 0.72)}Z`, '~body'); path(face, `M${n1(-h * 0.2)} ${n1(-h * 0.55)}C${n1(-h * 0.75)} ${n1(-h * 1)} ${n1(-h * 1.42)} ${n1(-h * 0.7)} ${n1(-h * 1.35)} ${n1(h * 0.1)}C${n1(-h * 1.28)} ${n1(h * 0.75)} ${n1(-h * 0.82)} ${n1(h * 1.2)} ${n1(-h * 0.58)} ${n1(h * 0.95)}C${n1(-h * 0.25)} ${n1(h * 0.65)} ${n1(-h * 0.12)} ${n1(h * 0.15)} ${n1(-h * 0.2)} ${n1(-h * 0.55)}Z`, 'light'); } else ear(face, false);
        const lift = Math.sin(a0 * RAD), tall = -sy + (o.neck + h) * lift + h * ({ long: 2.6, tall: 2, big: 1.6 }[o.ears] || 1.5) + (o.horns === 'antlers' ? 34 : 0);
        const tailW = { bushy: 62, long: 44, thin: o.shell ? 14 : 48, up: 24, hair: 26, tuft: 14, curl: 20 }[T] || 10;
        const x0 = -rb - tailW - legW * 0.2, xr = Math.max(L + rs + 6, sx + o.neck * Math.cos(a0 * RAD) + h * 1.3 + S + (o.trunk ? h * 1.2 : 0) + (o.horns === 'antlers' ? 14 : 0));
        const height = Math.max(tall, -yc + rb + (o.hump ? rs : 0) + 6, T === 'long' || T === 'up' ? -yc + rb + 26 : 0, o.shell ? 50 - yc - rs * 0.7 : 0) + (o.gait === 'hop' ? G * 0.9 : 0); // and room to hop
        view = [x0, -height, xr - x0, height];
        // a limb as one outline: through points, each with how thick it is there
        const limb = (p) => p.map(([x, y, w], i) => {
          const r = n1(w / 2), ball = `M${n1(x - w / 2)} ${n1(y)}a${r} ${r} 0 1 1 ${n1(w)} 0a${r} ${r} 0 1 1 ${n1(-w)} 0z`;
          if (!i) return ball;
          const [u, v, z] = p[i - 1], l = Math.hypot(x - u, y - v) || 1, ax = (y - v) / l / 2, ay = -(x - u) / l / 2;
          return `M${n1(u + ax * z)} ${n1(v + ay * z)}L${n1(x + ax * w)} ${n1(y + ay * w)}L${n1(x - ax * w)} ${n1(y - ay * w)}L${n1(u - ax * z)} ${n1(v - ay * z)}Z` + ball;
        }).join('');
        // where two bones from [x, y] to [u, v] meet, to the front
        const knee = (x, y, u, v, up, down) => {
          const dx = u - x, dy = v - y, d = within(Math.hypot(dx, dy), Math.abs(up - down) + 0.01, (up + down) * 0.999), a = Math.atan2(dy, dx) - Math.acos(within((up * up + d * d - down * down) / (2 * up * d), -1, 1));
          return [x + up * Math.cos(a), y + up * Math.sin(a)];
        };
        return (st, t, gone, amp) => {
          const c = gone, hop = o.gait === 'hop', run = o.gait === 'run';
          const jump = hop ? -amp * G * 0.9 * Math.max(0, Math.sin(Math.PI * clamp((wrap(c) - DUTY) / (1 - DUTY)))) : -amp * G * (run ? 0.1 : 0.03) * (0.5 - 0.5 * Math.cos(2 * TAU * c));
          const tilt = run || hop ? -amp * 4 * Math.sin(TAU * c) : 0;
          for (const q of legs) {
            const at = hop ? (q.hind ? 0 : 0.12) : run ? (q.hind ? 0 : 0.5) + (q.far ? 0.12 : 0) : q.at, [fx, fy] = foot(wrap(c + at), amp);
            const turnY = -tilt * RAD * (L / 2 - q.x), hy = hipY + jump + turnY, y = Math.min(0, fy + (hop ? jump : 0)), up = -fy / G; // its foot, and how high it is
            const X = q.x + fx, Y = y - legW * 0.45, wAnkle = legW * (o.hoof ? 0.78 : 0.92);
            let joint, mid;
            if (q.hind) { // the hock is behind the foot: the lower bone leans back as it stands, and forward as the foot leaves
              const s = (Math.atan2(-fx, high) * 0.8 - (0.34 - 0.24 * wide) + up * 1.5), b = high * 0.36;
              mid = [X + b * Math.sin(s), Y - b * Math.cos(s), legW * (o.hoof ? 0.95 : 1)];
              joint = [...knee(q.x, hy, mid[0], mid[1], high * 0.36, high * 0.35), Math.max(legW * 1.35, thigh * 0.62)];
            } else { joint = [...knee(q.x, hy, X, Y, high * 0.52, high * 0.485), legW * 1.12]; mid = null; }
            const w0 = q.hind ? thigh : arm;
            q.top.setAttribute('d', limb([[q.x, hy, w0], joint, ...(shin === 'body' && mid ? [mid] : [])])
              + (mid ? limb([[q.x - rb * 0.32, hy, rb * 1.1], [lerp(q.x, mid[0], 0.62), lerp(hy, mid[1], 0.62), legW * 1.7], [mid[0], mid[1], legW]]) : '')); // the back of the thigh, down to the hock
            q.low.setAttribute('d', limb([mid || joint, [X, Y, wAnkle]]) + (mid && shin !== 'body' ? limb([[joint[0], joint[1], legW * 1.2], mid]) : ''));
            if (o.hoof) { const w = wAnkle / 2; q.end.setAttribute('d', `M${n1(X - w)} ${n1(y - legW * 0.6)}h${n1(2 * w)}L${n1(X + w + legW * 0.2)} ${n1(y)}H${n1(X - w - 0.5)}Z`); }
            else { const f = legW * (o.gait === 'hop' && q.hind ? 1.9 : 1.02), r = legW * 0.5; q.end.setAttribute('d', `M${n1(X - r)} ${n1(y - r * 0.5)}C${n1(X - r)} ${n1(y - legW)} ${n1(X + f)} ${n1(y - legW * 1.05)} ${n1(X + f)} ${n1(y - r * 0.6)}Q${n1(X + f)} ${n1(y)} ${n1(X + f - r * 0.7)} ${n1(y)}H${n1(X - r * 0.6)}Q${n1(X - r)} ${n1(y)} ${n1(X - r)} ${n1(y - r * 0.5)}Z`); }
            if (q.bars) {
              const [a, b] = [mid || joint, [X, Y]], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, ux = (b[1] - a[1]) / l, uy = -(b[0] - a[0]) / l, k = legW * 0.42;
              q.bars.setAttribute('d', [0.1, 0.42, 0.74].map((s) => { const x = a[0] + (b[0] - a[0]) * s, z = a[1] + (b[1] - a[1]) * s; return `M${n1(x - ux * k)} ${n1(z - uy * k)}L${n1(x + ux * k * 0.5)} ${n1(z + uy * k * 0.5)}`; }).join(''));
            }
          }
          const breath = Math.sin((t * TAU) / 3.4) * 0.6, sway = `translate(0 ${n1(jump)}) rotate(${n1(tilt)} ${n1(L / 2)} ${n1(yc)})`;
          for (const g of [body, coat, neckG, headG]) g.setAttribute('transform', sway);
          move(tail, -rb * 0.86, yc - rs * 0.5 + jump + tilt * RAD * -L / 2, (T === 'up' ? 14 * Math.sin(t * TAU * 1.6) : 6 * Math.sin((t * TAU) / 2.2)) + (T === 'tuft' || T === 'hair' ? amp * 14 : 0));
          const down = (st.props.head ?? el.head ?? 0) * (o.trunk ? 0.4 : 1), // a trunk reaches down by itself
             nod = amp * 3 * Math.sin(2 * TAU * c) + breath, a = -a0 + down * (o.neck > 30 ? 1 : 0.6) + nod;
          const u = [Math.cos(a * RAD), Math.sin(a * RAD)], p = [sx + o.neck * u[0], sy + o.neck * u[1]], N = o.neck * 0.45;
          const side = (k, b) => `${n1(p[0] + k * w1 * u[1] - b * u[0])} ${n1(p[1] - k * w1 * u[0] - b * u[1])}`;
          const nape = `M${n1(W0[0])} ${n1(W0[1])}C${n1(W0[0] + Math.min(o.neck * 0.5, L * 0.24))} ${n1(W0[1])} ${side(1, N)} ${side(1, 0)}`;
          const d = `${nape}L${side(-1, 0)}C${side(-1, N)} ${n1(C0[0] + rs * 0.05)} ${n1(C0[1] - rs * 0.5)} ${n1(C0[0])} ${n1(C0[1])}L${n1(L * 0.8)} ${n1(yc + rs * 0.3)}Z`;
          throat.setAttribute('d', d); edge.setAttribute('d', d); if (mane) mane.setAttribute('d', nape);
          move(skin, sx, sy, a);
          move(face, p[0], p[1], (o.hoof && o.neck > 25 ? 26 : 4) + down * 0.55 - nod * 0.6);
        };
      }

      function bird() {
        const L = o.long, D = o.deep, G = o.legs, h = o.head, a = -o.up, yc = -G - Math.max(D / 2, (L / 2) * Math.sin(o.up * RAD)) + 2, W = o.wing;
        const farWing = group(all), wide = o.up > 60, legs = [0, 1].map((i) => ({ i, bone: line(all, '', 'nose', 3.2), toes: line(all, '', 'nose', wide || o.bill ? 5 : 3.2) }));
        const rump = group(all), body = group(all), tip = -L / 2;
        const at1 = (x, y) => `${n1(-W * x)} ${n1(W * y)}`;
        const feather = (g, c) => { // the front edge, then one long feather after another, and the short ones over them
          path(g, `M${at1(-0.06, 0.04)}C${at1(0, -0.3)} ${at1(0.5, -0.36)} ${at1(1.02, -0.12)}C${at1(0.96, 0)} ${at1(0.88, 0.05)} ${at1(0.8, 0.05)}C${at1(0.76, 0.13)} ${at1(0.67, 0.16)} ${at1(0.59, 0.14)}C${at1(0.54, 0.22)} ${at1(0.45, 0.24)} ${at1(0.37, 0.2)}C${at1(0.3, 0.27)} ${at1(-0.02, 0.28)} ${at1(-0.06, 0.04)}Z`, c);
          path(g, `M${at1(-0.02, 0.03)}C${at1(0.04, -0.22)} ${at1(0.4, -0.27)} ${at1(0.7, -0.15)}C${at1(0.6, -0.04)} ${at1(0.5, -0.03)} ${at1(0.44, -0.04)}C${at1(0.38, 0.05)} ${at1(0.28, 0.06)} ${at1(0.22, 0.04)}C${at1(0.16, 0.12)} ${at1(0, 0.12)} ${at1(-0.02, 0.03)}Z`, c[0] === '~' ? c : 'body');
        };
        const T = (x, y) => `${n1(tip + x)} ${n1(y)}`;
        if (o.tail === 'fan') { path(rump, `M${T(16, -7)}C${T(0, -8)} ${T(-16, -9)} ${T(-28, -8)}L${T(-24, -3)}L${T(-31, 1)}L${T(-25, 4)}L${T(-28, 9)}C${T(-14, 11)} ${T(4, 9)} ${T(16, 6)}Z`, 'mark'); line(rump, `M${T(4, 0)}L${T(-20, -3)}M${T(4, 2)}L${T(-19, 4)}`, '~mark', 1.6); }
        if (o.tail === 'up' && o.comb) for (const [a1, l, c] of [[16, 30, '~mark'], [38, 36, 'mark'], [62, 34, '~mark']]) path(rump, `M0 6C${-l * 0.5} 8 ${-l} 0 ${-l * 1.05} -9C${-l * 0.75} -13 ${-l * 0.3} -10 0 -6Z`, c, { transform: `translate(${T(11, -4)}) rotate(${a1})` });
        else if (o.tail === 'up') path(rump, `M${T(22, -12)}C${T(8, -12)} ${T(-6, -14)} ${T(-14, -22)}C${T(-17, -10)} ${T(-8, 4)} ${T(12, 8)}Z`, 'body');
        if (o.tail === 'stub') path(rump, `M${tip + 12} -14L${tip - 5} -10L${tip + 10} 2Z`, 'mark');
        const hull = `M${tip} 0C${tip} ${-D * 0.62} ${L * 0.2} ${-D * 0.68} ${L / 2} ${-D * 0.22}C${L * 0.62} ${D * 0.2} ${L * 0.2} ${D * 0.62} ${-L * 0.1} ${D * 0.5}C${-L * 0.36} ${D * 0.42} ${tip} ${D * 0.2} ${tip} 0Z`;
        path(body, hull, 'body');
        dot(inside(body, hull), L * 0.2, D * 0.42, L * 0.5, 'light', D * (o.up > 60 ? 0.5 : 0.36));
        const nk = [L * 0.36, -D * 0.2], turn = (x, y, q) => [x * Math.cos(q) - y * Math.sin(q), x * Math.sin(q) + y * Math.cos(q)];
        const neck = path(all, '', C.head && o.neck > 12 ? 'head' : 'body', wide ? { display: 'none' } : {}), head = group(all);
        if (o.comb) { for (const [x, y] of [[-5, -h], [2, -h - 3], [8, -h + 1]]) dot(head, x, y, 5, '#d9342b'); dot(head, h * 0.75, h * 0.8, 3.6, '#d9342b', 6); }
        path(head, o.bill ? `M${h * 0.5} -4C${h} -5 ${h + o.beak * 0.8} -1 ${h + o.beak} 3C${h + o.beak * 0.6} 8 ${h} 8 ${h * 0.5} 7Z` : o.hook ? `M${h * 0.6} ${-h * 0.42}C${h + o.beak * 0.5} ${-h * 0.5} ${h + o.beak * 0.95} ${-h * 0.1} ${h + o.beak * 0.8} ${h * 0.62}C${h + o.beak * 0.6} ${h * 0.3} ${h + o.beak * 0.2} ${h * 0.34} ${h * 0.6} ${h * 0.45}Z` : `M${h * 0.6} ${-h * 0.42}L${h * 0.85 + o.beak} 1L${h * 0.6} ${h * 0.45}Z`, 'nose', { stroke: 'nose', 'stroke-width': 1.5, 'stroke-linejoin': 'round' });
        dot(head, 0, 0, h, C.head ? 'head' : 'body');
        if (o.up > 60) dot(head, h * 0.35, h * 0.25, h * 0.55, 'light');
        eye(head, h * 0.35, -h * 0.15, Math.max(2, h * 0.16));
        const wing = group(all);
        feather(farWing, '~mark'); feather(wing, 'mark');
        const room = o.fly ? W * 0.95 : 0, high = -yc + D / 2 + o.neck + h * 2 + room;
        view = [-L / 2 - 28, -high, L + 28 + h * 2 + o.beak + 6, high + (o.fly ? Math.max(0, W * 0.62 - G) : 1)];
        return (st, t, gone, amp) => {
          const fly = st.props.fly ?? o.fly;
          const c = gone, beat = Math.sin(t * TAU * (W > 50 ? 1.6 : 3)), bob = fly ? -4 * beat : -amp * 2 * (0.5 - 0.5 * Math.cos(2 * TAU * c)), q = (fly ? a * 0.3 : a) * RAD;
          const waddle = o.up > 60 ? amp * 6 * Math.sin(TAU * c) : 0, at = (x, y) => { const [u, v] = turn(x, y, q + waddle * RAD); return [u, v + yc + bob]; };
          for (const g of [rump, body]) move(g, 0, yc + bob, q / RAD + waddle);
          const [wx, wy] = at(L * 0.12, -D * 0.12);
          if (fly) { const k = 62 * beat; move(wing, wx, wy, 20 + k); move(farWing, wx + 5, wy - 2, 20 + k * 0.9); farWing.style.display = ''; } else { farWing.style.display = 'none'; move(wing, wx, wy, q / RAD - (o.up > 60 ? 8 : 4) + waddle + 4 * Math.sin((t * TAU) / 3)); }
          const [nx, ny] = at(...nk), lean = (fly ? 20 : 62) * RAD, dip = (st.props.head ?? el.head ?? 0) * RAD, poke = amp * 4 * Math.sin(2 * TAU * c);
          const hx = nx + Math.cos(lean - dip) * (o.neck + h * 0.5) + poke, hy = ny - Math.sin(lean - dip) * (o.neck + h * 0.5);
          // the neck is wide at the body and as wide as the head at its end
          const far1 = Math.hypot(hx - nx, hy - ny) || 1, vx = (hy - ny) / far1, vy = -(hx - nx) / far1, w0 = D * 0.34, w1 = h * 0.72, [bx, by] = at(L * 0.14, -D * 0.04);
          const mx = nx + (hx - nx) * 0.45, my = ny + (hy - ny) * 0.45, side = (x, y, w) => `${n1(x + vx * w)} ${n1(y + vy * w)}`;
          neck.setAttribute('d', `M${side(bx, by, w0)}Q${side(mx, my, w1 * 0.95)} ${side(hx, hy, w1)}L${side(hx, hy, -w1)}Q${side(mx, my, -w1 * 0.95)} ${side(bx, by, -w0)}Z`);
          move(head, hx, hy, dip / RAD * 0.6);
          for (const l of legs) {
            const x = (l.i ? 3 : -5) + (o.up > 60 ? 0 : -2), [fx, fy] = foot(wrap(c + l.i * 0.5), amp), top = yc + D * 0.35 + bob;
            const [ex, ey] = fly ? [x - 14, top + 8] : [x + fx, Math.min(fy, 0) - 1.5];
            l.bone.setAttribute('d', `M${x} ${n1(top)}L${n1(ex)} ${n1(ey)}`);
            l.toes.setAttribute('d', fly ? '' : `M${n1(ex - (wide ? 6 : 3))} ${n1(ey - (wide ? 1 : 0))}H${n1(ex + (wide ? 9 : 8))}`);
          }
        };
      }

      function fish() {
        const L = o.long, D = o.deep / 2, F = o.fin, T = o.tail, tail = group(all), body = group(all);
        path(tail, o.flat ? `M6 0C${-T * 0.3} -6 ${-T * 0.6} ${-T * 0.5} ${-T} ${-T * 0.6}C${-T * 0.75} ${-T * 0.2} ${-T * 0.75} ${T * 0.1} ${-T * 0.9} ${T * 0.4}C${-T * 0.5} ${T * 0.35} ${-T * 0.2} 8 6 6Z` : `M8 0L${-T} ${-T * 0.85}C${-T * 0.7} ${-T * 0.3} ${-T * 0.7} ${T * 0.3} ${-T * (o.sharp ? 0.7 : 1)} ${T * (o.sharp ? 0.55 : 0.85)}Z`, 'mark', { stroke: 'mark', 'stroke-width': 3, 'stroke-linejoin': 'round' });
        const thin = o.flat && !o.beak ? D * 0.16 : D * 0.14;
        const top = -D * 0.86, X = (k, y) => `${n1(L * k)} ${n1(y)}`;
        path(body, o.sharp || o.flat ? `M${X(0.6, top + 4)}C${X(0.53, top - F * 0.35)} ${X(0.45, top - F * 0.9)} ${X(0.37, top - F)}C${X(0.41, top - F * 0.6)} ${X(0.4, top - F * 0.25)} ${X(0.39, top + 8)}Z`
          : `M${X(0.74, top + 4)}C${X(0.68, top - F * 0.75)} ${X(0.52, top - F * 1.05)} ${X(0.38, top - F * 0.85)}C${X(0.3, top - F * 0.75)} ${X(0.24, top - F * 0.4)} ${X(0.2, top + D * 0.1)}C${X(0.24, top + D * 0.3)} ${X(0.28, top + D * 0.4)} ${X(0.3, top + D * 0.5)}Z`, 'mark', { stroke: 'mark', 'stroke-width': 3, 'stroke-linejoin': 'round' });
        if (o.beak) path(body, `M${L * 0.9} ${-D * 0.25}L${L + o.beak} ${D * 0.12}C${L + o.beak} ${D * 0.4} ${L} ${D * 0.5} ${L * 0.88} ${D * 0.5}Z`, 'body', { stroke: 'body', 'stroke-width': 3, 'stroke-linejoin': 'round' });
        const hull = `M0 ${-thin}C${L * 0.2} ${-D * 0.9} ${L * 0.45} ${-D * 1.1} ${L * 0.7} ${-D * 0.92}C${L * 0.92} ${-D * 0.75} ${L} ${-D * 0.3} ${L} ${o.sharp ? -D * 0.1 : 0}C${L * 0.98} ${D * 0.6} ${L * 0.75} ${D} ${L * 0.5} ${D * 0.95}C${L * 0.25} ${D * 0.8} ${L * 0.1} ${D * 0.3} 0 ${thin}Z`;
        path(body, hull, 'body');
        const g = inside(body, hull);
        if (o.coat === 'bands') for (const x of [0.2, 0.48, 0.74]) path(g, `M${L * x} ${-D * 1.2}h${L * 0.09}c${L * 0.04} ${D * 0.8} ${L * 0.04} ${D * 1.6} 0 ${D * 2.4}h${-L * 0.09}c${L * 0.04} ${-D * 0.8} ${L * 0.04} ${-D * 1.6} 0 ${-D * 2.4}z`, 'mark'); else dot(g, L * 0.6, D * 0.95, L * 0.55, 'light', D * 0.62);
        if (o.sharp) for (const x of [0, 5, 10]) line(body, `M${L * 0.7 - x} ${-D * 0.2}v${D * 0.5}`, 'mark', 2);
        const fin = group(body);
        path(fin, `M0 0C${-F * 0.2} ${F * 0.5} ${-F * 0.7} ${F * 0.8} ${-F} ${F * 0.8}C${-F * 0.9} ${F * 0.3} ${-F * 0.7} 0 ${-F * 0.5} -3Z`, o.coat === 'bands' ? 'light' : 'mark');
        eye(body, L * (o.sharp || o.flat ? 0.86 : 0.83), -D * (o.flat ? 0.05 : 0.2), Math.max(2.6, D * (o.flat ? 0.07 : 0.13)));
        line(body, `M${L * 0.985} ${D * 0.22}C${L * 0.94} ${D * 0.42} ${L * 0.88} ${D * 0.42} ${L * 0.83} ${D * 0.3}`, 'nose', 1.8, { 'stroke-opacity': 0.6 });
        const spout = o.spout ? group(body) : null;
        if (spout) for (const k of [-1, 1]) line(spout, `M0 0C0 -20 ${k * 6} -30 ${k * 18} -26`, '#a9d8ef', 5);
        const up = D + F * (o.sharp ? 1.1 : 1) + (o.spout ? 24 : 4);
        view = [-T - 4, -up, L + T + 8 + (o.beak || 0), up + D + F * 0.4 + 4];
        return (st, t, _gone, amp) => {
          const s = Math.sin(t * TAU * 1.1 * Math.sqrt(90 / L)), k = 0.45 + 0.55 * amp;
          if (o.flat) move(tail, 2, 0, 16 * k * s); else move(tail, 2, 0, 0, 1 - 0.45 * k * (0.5 + 0.5 * s), 1);
          body.setAttribute('transform', o.flat ? `rotate(${n1(-2.5 * k * s)} ${L * 0.6} 0)` : `translate(${n1(-1.5 * k * s)} 0)`);
          move(fin, L * 0.62, D * 0.35, 12 * Math.sin((t * TAU) / 1.7));
          if (spout) { const p = wrap(t / 2.6); move(spout, L * 0.72, -D * 0.92, 0, 1, clamp(Math.sin(Math.PI * p) * 1.4)); spout.style.opacity = String(clamp(Math.sin(Math.PI * p) * 1.6)); }
          all.setAttribute('transform', `translate(0 ${n1(2.5 * Math.sin((t * TAU) / 2.7))})`);
        };
      }

      function wings() {
        const L = o.long, W = o.wing, far = group(all), body = group(all), near = group(all), bee = !!o.stripes;
        const sheet = (g, c, k) => {
          if (bee) { put(g, 'ellipse', { cx: -W * 0.3, cy: -W * 0.45, rx: W * 0.3, ry: W * 0.52, fill: 'light', 'fill-opacity': 0.85, transform: 'rotate(-28)' }); return; }
          path(g, `M0 0C${-W * 0.1} ${-W * 0.9} ${W * 0.85} ${-W * 1.15} ${W * 0.8} ${-W * 0.5}C${W * 0.75} ${-W * 0.1} ${W * 0.2} 0 0 0Z`, c, { stroke: 'mark', 'stroke-width': 3 });
          path(g, `M0 0C${W * 0.45} ${-W * 0.02} ${W * 0.78} ${W * 0.3} ${W * 0.52} ${W * 0.58}C${W * 0.3} ${W * 0.84} ${W * 0.04} ${W * 0.5} 0 0Z`, c, { stroke: 'mark', 'stroke-width': 3 });
          if (k) { dot(g, W * 0.5, -W * 0.6, W * 0.13, 'light'); dot(g, W * 0.28, -W * 0.3, W * 0.08, 'light'); dot(g, W * 0.4, W * 0.4, W * 0.09, 'light'); }
        };
        sheet(far, '~body', false); sheet(near, 'body', true);
        const hull = bee ? `M${-L / 2} 2C${-L / 2} -16 ${L * 0.3} -20 ${L * 0.36} 0C${L * 0.3} 18 ${-L / 2} 18 ${-L / 2} 2Z` : '';
        if (bee) {
          path(body, `M${-L / 2 + 3} -3l-9 5l9 3z`, 'mark'); path(body, hull, 'body');
          const g = inside(body, hull);
          for (const x of [-0.3, -0.08, 0.14]) put(g, 'rect', { x: L * x, y: -20, width: L * 0.1, height: 40, fill: 'mark' });
          dot(body, L * 0.42, 0, 9, 'mark'); eye(body, L * 0.48, -2, 3); dot(body, L * 0.48, -2, 1.6, '#ffffff');
          line(body, `M${L * 0.46} -8q4 -10 10 -9M${L * 0.4} -8q0 -10 6 -13`, 'mark', 2);
        } else {
          put(body, 'ellipse', { cx: 0, cy: 0, rx: 4.5, ry: L / 2, fill: 'mark', transform: 'rotate(24)' });
          dot(body, L * 0.2, -L * 0.48, 6, 'mark'); line(body, `M${L * 0.2} ${-L * 0.5}q2 -14 14 -18M${L * 0.2} ${-L * 0.5}q8 -8 20 -8`, 'mark', 1.8);
        }
        view = bee ? [-L / 2 - 14, -W * 1.35 - 8, L + 34, W * 1.35 + 30] : [-W * 0.75, -W * 1.15, W * 1.75, W * 1.95];
        return (st, t) => {
          const b = Math.sin(t * TAU * (bee ? 9 : 2.2)), drift = `translate(${n1(3 * Math.sin((t * TAU) / 1.9))} ${n1(4 * Math.sin((t * TAU) / 1.3))})`;
          if (bee) { near.setAttribute('transform', `translate(2 -10) rotate(${n1(22 * b)})`); far.setAttribute('transform', `translate(8 -10) rotate(${n1(22 - 22 * b)})`); } else {
            near.setAttribute('transform', `rotate(-14) scale(${n1(0.74 + 0.26 * b)} 1)`); far.setAttribute('transform', `translate(3 -2) rotate(-4) scale(${n1(-0.58 - 0.22 * b)} 1)`);
          }
          all.setAttribute('transform', drift);
        };
      }

      svg.setAttribute('viewBox', view.map(n1).join(' '));
      const flipped = svgEl('g', {});
      svg.append(flipped); flipped.append(all);
      return {
        unit: (a, b) => Math.min(a / view[2], b / view[3]),
        steps: (way, pace) => way / full / long(pace), // from units to steps
        update(st, t) {
          const way = st.props.flip ? -1 : 1;
          flipped.setAttribute('transform', way < 0 ? `translate(${n1(2 * view[0] + view[2])} 0) scale(-1 1)` : '');
          draw(st, t, st.trod || 0, pace(st));
        },
      };
    },
  });
})();
