// `animal` (elements_animals.py): four legs, a bird, a fish or something with wings, drawn from the
// numbers of its kind (el._of). Its feet stay where they stand while it goes on: a step is as long
// as the way it has gone, so a frame depends on t alone.
'use strict';
(() => {
  const R = window.reelspec, { svgEl } = R.people, { clamp } = R.util, TAU = 2 * Math.PI, RAD = Math.PI / 180;
  const n1 = (v) => +v.toFixed(2), smooth = (u) => u * u * (3 - 2 * u), wrap = (u) => ((u % 1) + 1) % 1;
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

      // A leg of two bones from [x, y] to a foot at [fx, fy]; `way` 1: its knee goes forward.
      function limb(x, y, fx, fy, up, down, way) {
        const dx = fx - x, dy = fy - y, far = Math.min(Math.hypot(dx, dy), (up + down) * 0.999) || 1e-3, base = Math.atan2(dy, dx);
        const bend = Math.acos(clamp((up * up + far * far - down * down) / (2 * up * far), -1, 1));
        const a = base - way * bend;
        return `M${n1(x)} ${n1(y)}L${n1(x + up * Math.cos(a))} ${n1(y + up * Math.sin(a))}L${n1(fx)} ${n1(fy)}`;
      }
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
        const L = o.long, G = o.legs, rb = (o.deep / 2) + (o.rump || 0), rs = o.deep / 2, yc = -G - o.deep * 0.36, h = o.head;
        const legW = o.leg, bone = (G + o.deep * 0.135 - legW * 0.4) * 0.52;
        const back = group(all), trunk = group(all);
        const legs = [[0, 1, 0], [L, 1, 0.5], [0, 0, 0.5], [L, 0, 0]].map(([x, far, at]) => { // the two far ones first
          const g = far ? back : trunk;
          return { x: x + (x ? -legW * 0.2 : legW * 0.1) + (far ? legW * 0.55 : 0), far, hind: !x, at: at + (o.gait === 'walk' ? (x ? 0.25 : 0) : 0),
            bone: line(g, '', (far ? '~' : '') + (C.legs ? 'legs' : 'body'), legW), end: o.hoof ? line(g, '', 'dark', legW * 0.95) : dot(g, 0, 0, legW * 0.8, (far ? '~' : '') + (C.legs ? 'legs' : 'body'), legW * 0.5) };
        });
        // the tail, behind the body
        const tail = back.insertBefore(svgEl('g', {}), back.firstChild), T = o.tail;
        const hair = o.coat === 'wool' ? 'body' : 'mark';
        if (T === 'stub') dot(tail, -3, 2, 7, 'body', 5);
        if (T === 'ball') dot(tail, -3, 2, 9, 'light');
        if (T === 'thin') line(tail, `M4 0C-14 4-22 ${G * 0.5 + 8}-46 ${G * 0.5 + 6}`, o.shell ? 'body' : 'light', o.shell ? 5 : 3);
        if (T === 'tuft') { const d = o.deep * 0.85; line(tail, `M3 0C-9 6-9 ${d * 0.6}-7 ${d}`, 'body', 4.5); dot(tail, -7, d + 4, 5, hair, 9); }
        if (T === 'long') line(tail, 'M4 2C-26 6-22-34-40-40', 'body', 8);
        if (T === 'up') line(tail, 'M4 3C-12 0-18-12-19-26', 'body', 8);
        if (T === 'bushy') { path(tail, 'M6-3C-14-12-40-2-58 16C-40 30-12 24 6 9Z', 'body'); path(tail, 'M-58 16C-51 10-45 6-38 3-34 11-34 18-36 23-44 23-51 20-58 16Z', 'light'); }
        if (T === 'hair') path(tail, `M6-3C-20-2-24 ${G * 0.5}-20 ${G * 0.85}C-10 ${G * 0.7}-4 ${G * 0.4} 6 10Z`, 'mark');
        if (T === 'curl') line(tail, 'M4 0C-8-2-14-10-8-14S2-6-7-3-20-6-20-12', 'body', 4);
        // the trunk: two rounds and what is between them
        const belly = yc + rs + (o.belly || 0) * 1.6;
        const hull = `M0 ${n1(yc + rs - 2 * rb)}C${n1(L * 0.33)} ${n1(o.rump > 0 ? yc + rs - 2 * rb : yc - rs * 0.92)} ${n1(L * 0.66)} ${n1(yc - rs * 0.92)} ${L} ${n1(yc - rs)}A${rs} ${rs} 0 0 1 ${L} ${n1(yc + rs)}C${n1(L * 0.66)} ${n1(belly)} ${n1(L * 0.33)} ${n1(belly)} 0 ${n1(yc + rs)}A${n1(rb)} ${n1(rb)} 0 0 1 0 ${n1(yc + rs - 2 * rb)}Z`;
        const neckG = trunk.insertBefore(svgEl('g', {}), trunk.firstChild), body = trunk.insertBefore(svgEl('g', {}), trunk.children[1]);
        for (let i = 0; i < (o.hump || 0); i++) dot(body, L * (o.hump > 1 ? 0.28 + 0.42 * i : 0.5), yc - rs * 0.95, L * 0.17, 'body', rs * 0.85);
        if (o.coat === 'wool') {
          const r = rs * 0.42;
          for (let i = 0; i < 16; i++) { const a = (i / 16) * TAU; dot(body, L / 2 + (L / 2 + rs * 0.72) * Math.cos(a), yc + rs * 0.72 * Math.sin(a), r, 'body'); }
        }
        path(body, hull, 'body');
        const rnd = wave(L), marks = inside(body, hull);
        const patch = (g, x, y, r, k) => path(g, 'M' + Array.from({ length: 7 }, (_, i) => { const a = (i / 7) * TAU, q = r * (0.75 + 0.5 * rnd(k * 7 + i)); return `${n1(x + q * Math.cos(a))} ${n1(y + q * 0.85 * Math.sin(a))}`; }).join('L') + 'Z', 'mark', { 'stroke-linejoin': 'round', stroke: 'mark', 'stroke-width': r * 0.3 });
        const small = o.neck > 90; // a giraffe's patches are many
        if (o.coat === 'patches') for (let i = 0, m = small ? 12 : 4; i < m; i++) patch(marks, -rb + (L + 2 * rb) * ((i + 0.5) / m), yc + rs * (rnd(i) * 1.5 - 0.8), small ? rs * 0.26 : rs * 0.55, i);
        if (o.coat === 'spots') for (let i = 0; i < 14; i++) dot(marks, -rb * 0.6 + (L + rb) * rnd(i), yc - rs * (0.85 - 0.9 * rnd(i + 40)), 2.6, 'mark');
        if (o.coat === 'stripes') for (let i = 0, m = Math.round((L + 2 * rb) / 13); i < m; i++) { const x = -rb + 6 + i * 13; path(marks, `M${x - 3} ${n1(yc - rb - 3)}h7c-3 ${n1(rs * 0.5)} 2 ${n1(rs)} -2 ${n1(rs * (1.1 + 0.7 * rnd(i)))}c-5 ${n1(-rs * 0.5)} -2 ${n1(-rs)} -5 ${n1(-rs * 1.5)}z`, 'mark'); }
        if (/pointed|round|floppy/.test(o.ears) && o.coat !== 'wool') dot(marks, L * 0.5, yc + rs * 1.05, L * 0.55, 'light', rs * 0.3);
        if (o.shell) {
          const y = yc + rs * 0.7, d = `M${-rb - 8} ${n1(y)}C${-rb} ${n1(y - 62)} ${L + rs} ${n1(y - 62)} ${L + rs + 6} ${n1(y)}Z`;
          path(body, d, 'light');
          const s = inside(body, d);
          for (const k of [0.1, 0.36, 0.64, 0.9]) line(s, `M${n1(-rb + (L + 2 * rb) * k)} ${n1(y)}L${n1(L / 2 + (k - 0.5) * L * 0.5)} ${n1(y - 60)}`, '~light', 3);
          line(s, `M${-rb - 10} ${n1(y - 22)}H${L + rs + 10}`, '~light', 3);
          line(body, `M${-rb - 8} ${n1(y)}H${L + rs + 6}`, '~light', 6);
        }
        // the neck and the head turn about the shoulder and about the nape
        const a0 = o.up, sx = L + rs * 0.35, sy = yc - rs * 0.25, w0 = Math.min(rs * 0.85, o.neck * 0.6 + h * 0.4), w1 = h * 0.72, neck = group(neckG), headG = group(all);
        const hx = o.neck + h * 0.2, front = C.head ? 'head' : 'body';
        const throat = `M0 ${n1(-w0)}L${n1(hx)} ${n1(-w1)}A${n1(w1)} ${n1(w1)} 0 0 1 ${n1(hx)} ${n1(w1)}L0 ${n1(w0)}A${n1(w0)} ${n1(w0)} 0 0 1 0 ${n1(-w0)}Z`;
        if (o.mane === 'neck') path(neck, `M${n1(-w0 * 0.6)} ${n1(-w0 * 0.8)}L${n1(hx + h * 0.4)} ${n1(-w1 - h * 0.1)}L${n1(hx)} ${n1(-w1 - h * 0.5)}L0 ${n1(-w0 - h * 0.45)}Z`, 'mark', { stroke: 'mark', 'stroke-width': 4, 'stroke-linejoin': 'round' });
        path(neck, throat, o.coat === 'wool' ? front : 'body');
        const nm = inside(neck, throat);
        if (o.coat === 'patches' && small) for (let i = 0; i < 9; i++) patch(nm, hx * ((i + 0.4) / 9), (i % 2 ? 0.45 : -0.45) * w1, w1 * 0.42, i + 30);
        if (o.coat === 'stripes') for (let x = 4; x < hx; x += 12) path(nm, `M${n1(x)} ${n1(-w0)}h6l-3 ${n1(w0 * 1.5)}z`, 'mark');
        const face = group(headG), S = o.snout, m = (o.muzzle || 0.5) * h;
        if (o.mane === 'round') { for (let i = 0; i < 14; i++) { const a = (i / 14) * TAU; dot(face, -h * 0.25 + h * 1.15 * Math.cos(a), h * 0.1 + h * 1.15 * Math.sin(a), h * 0.5, 'mark'); } dot(face, -h * 0.25, h * 0.1, h * 1.3, 'mark'); }
        const ear = (g, far) => {
          const f = far ? '~' + front : front, x = far ? h * 0.12 : -h * 0.3, y = -h * 0.72;
          if (o.ears === 'small') path(g, `M${x - 4} ${y + 3}L${x - 2} ${y - h * 0.65}L${x + 6} ${y + 1}Z`, f, { stroke: f, 'stroke-width': 2, 'stroke-linejoin': 'round' });
          if (o.ears === 'pointed') { path(g, `M${x - h * 0.34} ${y + 5}L${x - h * 0.12} ${y - h * 0.62}L${x + h * 0.42} ${y}Z`, f, { stroke: f, 'stroke-width': 3, 'stroke-linejoin': 'round' }); if (!far) path(g, `M${x - h * 0.12} ${y + 2}L${x - h * 0.06} ${y - h * 0.36}L${x + h * 0.24} ${y}Z`, 'light'); }
          if (o.ears === 'round') { dot(g, x, y, h * 0.34, f); if (!far) dot(g, x, y, h * 0.18, 'light'); }
          if (o.ears === 'big') { dot(g, x - 1, y, h * 0.62, f); if (!far) dot(g, x - 1, y, h * 0.42, 'light'); }
          if (o.ears === 'floppy') path(g, `M${x - 4} ${y + 2}C${x - h * 0.9} ${y + 2} ${x - h * 0.8} ${y + h * 1.4} ${x - h * 0.3} ${y + h * 1.5}C${x + 2} ${y + h * 1.2} ${x + 6} ${y + h * 0.4} ${x - 4} ${y + 2}Z`, '~' + front);
          if (o.ears === 'side') path(g, `M${x + 3} ${y + 3}C${x - h * 0.4} ${y - h * 0.5} ${x - h * 1.1} ${y - h * 0.3} ${x - h * 1.2} ${y}C${x - h * 0.9} ${y + h * 0.4} ${x - h * 0.3} ${y + h * 0.4} ${x + 3} ${y + 3}Z`, f);
          if (/tall|long/.test(o.ears)) { const l = h * (o.ears === 'long' ? 2.1 : 1.5); put(g, 'ellipse', { cx: x - 2, cy: y - l * 0.42, rx: h * 0.24, ry: l / 2, fill: f, transform: `rotate(${far ? 8 : -14} ${n1(x)} ${n1(y)})` }); if (!far) put(g, 'ellipse', { cx: x - 2, cy: y - l * 0.42, rx: h * 0.11, ry: l * 0.36, fill: 'light', transform: `rotate(-14 ${n1(x)} ${n1(y)})` }); }
        };
        ear(face, true);
        if (o.horns === 'antlers') for (const d of ['M0 0C-4-16-14-20-14-36M-8-19L4-32M-12-26L-26-32', 'M8 0C10-16 20-18 22-34M12-15L26-20']) line(face, d, 'horn', 4, { transform: `translate(${-h * 0.2} ${-h * 0.8})` });
        if (o.trunk) line(face, `M${h * 0.7} ${h * 0.2}C${h * 1.5} ${h * 0.5} ${h * 1.2} ${h * 1.6} ${h * 1.35} ${h * 2.1}S${h * 1.9} ${h * 2.5} ${h * 2} ${h * 2.1}`, 'body', h * 0.42);
        if (S) path(face, `M${h * 0.1} ${-h * 0.62}L${h * 0.6 + S * 0.8} ${-m * 0.35}A${m * 0.7} ${m * 0.7} 0 0 1 ${h * 0.6 + S * 0.8} ${m * 1.05}L0 ${h * 0.8}Z`, front, { stroke: front, 'stroke-width': 3, 'stroke-linejoin': 'round' });
        dot(face, 0, 0, h, front, h * 0.88);
        const nx = h * 0.6 + S * 0.8 + m * 0.62, ny = m * 0.2;
        if (S && o.coat !== 'wool') dot(face, h * 0.62 + S * 0.7, m * 0.5, S * 0.42 + m * 0.4, 'light', m * 0.62);
        if (o.trunk) path(face, `M${h * 0.62} ${h * 0.62}C${h} ${h * 1.1} ${h * 1.35} ${h * 1.1} ${h * 1.6} ${h * 0.85}C${h * 1.3} ${h * 0.9} ${h * 1.05} ${h * 0.8} ${h * 0.85} ${h * 0.4}Z`, 'horn');
        else { dot(face, nx, ny, o.hoof ? 1.8 : Math.max(2.6, h * 0.15), 'nose'); line(face, `M${n1(nx - 2)} ${n1(m * 0.85)}C${n1(nx - S * 0.4)} ${n1(m * 1.05)} ${n1(nx - S * 0.7)} ${n1(m)} ${n1(nx - S * 0.9)} ${n1(m * 0.75)}`, 'nose', 1.5, { 'stroke-opacity': 0.6 }); }
        eye(face, h * 0.34, -h * 0.2, Math.max(2.3, h * 0.13));
        if (o.whiskers) for (const k of [-1, 0, 1]) line(face, `M${n1(nx - 5)} ${n1(m * 0.55)}l${-h * 0.75} ${k * 4 + 2}`, 'dark', 0.9, { 'stroke-opacity': 0.55 });
        if (o.beard) path(face, `M${h * 0.5 + S * 0.3} ${m * 1.1}l${-h * 0.1} ${h * 0.75}l${-h * 0.4} ${-h * 0.7}z`, 'light');
        if (o.horns === 'short') line(face, `M${-h * 0.1} ${-h * 0.75}C${-h * 0.3} ${-h * 1.2} ${h * 0.1} ${-h * 1.5} ${h * 0.3} ${-h * 1.45}`, 'horn', 5);
        if (o.horns === 'back') line(face, `M0 ${-h * 0.75}C${-h * 0.1} ${-h * 1.6} ${-h * 0.9} ${-h * 1.8} ${-h * 1.5} ${-h * 1.3}`, 'horn', 5.5);
        if (o.horns === 'knobs') for (const x of [-0.25, 0.15]) { line(face, `M${h * x} ${-h * 0.7}V${-h * 1.35}`, 'body', 4); dot(face, h * x, -h * 1.4, 3.6, 'dark'); }
        if (o.ears === 'fan') { dot(face, -h * 0.55, h * 0.1, h * 0.78, '~body', h * 1.05); dot(face, -h * 0.5, h * 0.1, h * 0.6, 'light', h * 0.85); } else ear(face, false);
        const lift = Math.sin(a0 * RAD), tall = -sy + (o.neck + h) * lift + h * ({ long: 2.6, tall: 2, big: 1.6 }[o.ears] || 1.5) + (o.horns === 'antlers' ? 34 : 0);
        const tailW = { bushy: 62, long: 44, thin: 48, up: 24, hair: 26, tuft: 14, curl: 20 }[T] || 10;
        const x0 = -rb - tailW - legW * 0.2, x1 = Math.max(L + rs + 6, sx + o.neck * Math.cos(a0 * RAD) + h * 1.3 + S + (o.trunk ? h * 1.2 : 0));
        const height = Math.max(tall, -yc + rb + (o.hump ? rs : 0) + 6, T === 'long' || T === 'up' ? -yc + rb + 26 : 0);
        view = [x0, -height, x1 - x0, height];
        return (st, t, gone, amp) => {
          const c = gone, hop = o.gait === 'hop', run = o.gait === 'run';
          const jump = hop ? -amp * G * 0.9 * Math.max(0, Math.sin(Math.PI * clamp((wrap(c) - DUTY) / (1 - DUTY)))) : -amp * G * (run ? 0.1 : 0.03) * (0.5 - 0.5 * Math.cos(2 * TAU * c));
          const tilt = run || hop ? -amp * 4 * Math.sin(TAU * c) : 0;
          for (const q of legs) {
            const at = hop ? (q.hind ? 0 : 0.12) : run ? (q.hind ? 0 : 0.5) + (q.far ? 0.12 : 0) : q.at, [fx, fy] = foot(wrap(c + at), amp);
            const hipY = yc + rs * 0.45, y = Math.min(0, fy + (hop ? jump : 0));
            q.bone.setAttribute('d', limb(q.x, hipY, q.x + fx, y - legW * 0.4, bone, bone, q.hind ? 1 : -1));
            if (o.hoof) q.end.setAttribute('d', `M${n1(q.x + fx)} ${n1(y - legW * 0.5)}l0.1 0`);
            else { q.end.setAttribute('cx', n1(q.x + fx + legW * 0.22)); q.end.setAttribute('cy', n1(y - legW * 0.42)); }
          }
          const breath = Math.sin((t * TAU) / 3.4) * 0.6;
          for (const g of [body, neckG]) g.setAttribute('transform', `translate(0 ${n1(jump)}) rotate(${n1(tilt)} ${L / 2} ${n1(yc)})`);
          move(tail, -rb * 0.86, yc - rs * 0.5 + jump, (T === 'up' ? 14 * Math.sin(t * TAU * 1.6) : 6 * Math.sin((t * TAU) / 2.2)) + (T === 'tuft' || T === 'hair' ? amp * 14 : 0));
          const down = (st.props.head ?? el.head ?? 0) * (o.trunk ? 0.4 : 1), // a trunk reaches down by itself
             nod = amp * 3 * Math.sin(2 * TAU * c) + breath, a = -a0 + down * (o.neck > 30 ? 1 : 0.6) + nod;
          move(neck, sx, sy, a);
          const [px, py] = [sx + o.neck * Math.cos(a * RAD), sy + o.neck * Math.sin(a * RAD)];
          headG.setAttribute('transform', `translate(0 ${n1(jump)}) rotate(${n1(tilt)} ${L / 2} ${n1(yc)}) translate(${n1(px)} ${n1(py)}) rotate(${n1((o.hoof && o.neck > 25 ? 24 : 4) + down * 0.55 - nod * 0.6)})`);
        };
      }

      function bird() {
        const L = o.long, D = o.deep, G = o.legs, h = o.head, a = -o.up, yc = -G - Math.max(D / 2, (L / 2) * Math.sin(o.up * RAD)) + 2, W = o.wing;
        const farWing = group(all), legs = [0, 1].map((i) => ({ i, bone: line(all, '', 'nose', 3.2), toes: line(all, '', 'nose', 3.2) }));
        const rump = group(all), body = group(all), tip = -L / 2;
        const feather = (g, c) => path(g, `M0 0C${W * 0.1} ${-W * 0.35} ${-W * 0.5} ${-W * 0.42} ${-W} ${-W * 0.06}C${-W * 0.7} ${W * 0.12} ${-W * 0.25} ${W * 0.22} 0 0Z`, c);
        if (o.tail === 'fan') path(rump, `M${tip + 10} -4L${tip - 24} -8L${tip - 22} 8L${tip + 10} 6Z`, 'mark', { stroke: 'mark', 'stroke-width': 3, 'stroke-linejoin': 'round' });
        if (o.tail === 'up') path(rump, `M${tip + 14} -6C${tip} -10 ${tip - 14} -26 ${tip - 16} -34C${tip - 2} -30 ${tip + 14} -24 ${tip + 26} -12Z`, 'mark');
        if (o.tail === 'stub') path(rump, `M${tip + 8} -8L${tip - 8} 4L${tip + 8} 10Z`, 'mark');
        const hull = `M${tip} 0C${tip} ${-D * 0.62} ${L * 0.2} ${-D * 0.68} ${L / 2} ${-D * 0.22}C${L * 0.62} ${D * 0.2} ${L * 0.2} ${D * 0.62} ${-L * 0.1} ${D * 0.5}C${-L * 0.36} ${D * 0.42} ${tip} ${D * 0.2} ${tip} 0Z`;
        path(body, hull, 'body');
        dot(inside(body, hull), L * 0.2, D * 0.42, L * 0.5, 'light', D * (o.up > 60 ? 0.5 : 0.36));
        const nk = [L * 0.36, -D * 0.2], turn = (x, y, q) => [x * Math.cos(q) - y * Math.sin(q), x * Math.sin(q) + y * Math.cos(q)];
        const neck = o.neck > 12 ? line(all, '', C.head ? 'head' : 'body', h * 1.15) : null, head = group(all);
        if (o.comb) { for (const [x, y] of [[-5, -h], [2, -h - 3], [8, -h + 1]]) dot(head, x, y, 5, '#d9342b'); dot(head, h * 0.75, h * 0.8, 3.6, '#d9342b', 6); }
        path(head, o.bill ? `M${h * 0.5} -4C${h} -5 ${h + o.beak * 0.8} -1 ${h + o.beak} 3C${h + o.beak * 0.6} 8 ${h} 8 ${h * 0.5} 7Z` : `M${h * 0.6} ${-h * 0.42}L${h * 0.85 + o.beak} ${o.hook ? 3 : 1}${o.hook ? `l-1 7l-7 -5` : ''}L${h * 0.6} ${h * 0.45}Z`, 'nose', { stroke: 'nose', 'stroke-width': 1.5, 'stroke-linejoin': 'round' });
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
          if (neck) neck.setAttribute('d', `M${n1(nx - 4)} ${n1(ny + 6)}L${n1(hx)} ${n1(hy)}`);
          move(head, hx, hy, dip / RAD * 0.6);
          for (const l of legs) {
            const x = (l.i ? 3 : -5) + (o.up > 60 ? 0 : -2), [fx, fy] = foot(wrap(c + l.i * 0.5), amp), top = yc + D * 0.35 + bob;
            const [ex, ey] = fly ? [x - 14, top + 8] : [x + fx, Math.min(fy, 0) - 1.5];
            l.bone.setAttribute('d', `M${x} ${n1(top)}L${n1(ex)} ${n1(ey)}`);
            l.toes.setAttribute('d', fly ? '' : `M${n1(ex - 3)} ${n1(ey)}H${n1(ex + 8)}`);
          }
        };
      }

      function fish() {
        const L = o.long, D = o.deep / 2, F = o.fin, T = o.tail, tail = group(all), body = group(all);
        path(tail, o.flat ? `M6 0C${-T * 0.3} -6 ${-T * 0.6} ${-T * 0.5} ${-T} ${-T * 0.6}C${-T * 0.75} ${-T * 0.2} ${-T * 0.75} ${T * 0.1} ${-T * 0.9} ${T * 0.4}C${-T * 0.5} ${T * 0.35} ${-T * 0.2} 8 6 6Z` : `M8 0L${-T} ${-T * 0.85}C${-T * 0.7} ${-T * 0.3} ${-T * 0.7} ${T * 0.3} ${-T * (o.sharp ? 0.7 : 1)} ${T * (o.sharp ? 0.55 : 0.85)}Z`, 'mark', { stroke: 'mark', 'stroke-width': 3, 'stroke-linejoin': 'round' });
        const thin = o.flat && !o.beak ? D * 0.16 : D * 0.14;
        path(body, `M${L * 0.4} ${-D * 0.8}C${L * 0.44} ${-D * 0.9 - F} ${L * (o.sharp || o.beak ? 0.36 : 0.3)} ${-D * 0.9 - F} ${L * 0.3} ${-D * 0.8 - F}C${L * 0.33} ${-D * 0.9} ${L * 0.3} ${-D * 0.8} ${L * 0.24} ${-D * 0.6}Z`, 'mark', { stroke: 'mark', 'stroke-width': 3, 'stroke-linejoin': 'round' });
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
          path(g, `M0 0C${W * 0.1} ${W * 0.05} ${W * 0.35} ${W * 0.1} ${W * 0.1} ${W * 0.55}C${-W * 0.25} ${W * 0.8} ${-W * 0.45} ${W * 0.3} 0 0Z`, c, { stroke: 'mark', 'stroke-width': 3 });
          if (k) { dot(g, W * 0.5, -W * 0.6, W * 0.13, 'light'); dot(g, W * 0.28, -W * 0.3, W * 0.08, 'light'); dot(g, -W * 0.04, W * 0.4, W * 0.09, 'light'); }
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
            near.setAttribute('transform', `rotate(-14) scale(${n1(0.55 + 0.45 * b)} 1)`); far.setAttribute('transform', `translate(3 -2) rotate(-4) scale(${n1(-0.3 + 0.35 * b)} 1)`);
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
