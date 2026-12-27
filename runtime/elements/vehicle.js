// `vehicle` (elements_vehicles.py): one drawing (el._of) whose wheels turn as far as it has gone,
// whose propellers and flames move by themselves, and which rocks as a boat or a plane does.
'use strict';
(() => {
  const R = window.reelspec, { svgEl } = R.people, TAU = 2 * Math.PI;
  const lerp = (a, b, q) => a + (b - a) * q;
  const set = (n, attrs) => { for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v)); return n; };

  R.element('vehicle', {
    size: [400, 200],
    goes: true, // canvas.js tells it how far it has gone
    build(node, el) {
      const o = el._of, [w, h] = o.view, head = o.rider ? o.seat.head + (o.rider.grip ? 36 : 0) : 0, colour = (c) => (c === 'none' ? c : R.paint(o.colors[c] ?? c));
      const g = node.appendChild(svgEl('svg', { viewBox: `0 ${-head} ${w} ${h + head}`, preserveAspectRatio: 'xMidYMax meet' }));
      g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const all = g.appendChild(svgEl('g', {})), body = svgEl('g', {});
      const put = (to, [tag, attrs]) => {
        const n = to.appendChild(svgEl(tag, {}));
        for (const [k, v] of Object.entries(attrs)) if (k === 'fill' || k === 'stroke') n.style[k] = colour(v); else n.setAttribute(k, v);
        return n;
      };
      const flames = [], blades = [];
      for (const s of o.spin) if (s.flame) {
        const [x, y, a, b] = s.flame, d = s.down ? 1 : -1, y0 = s.down ? y : y + b;
        const f = body.appendChild(svgEl('g', {}));
        for (const [k, c] of [[1, '#f08a24'], [0.55, '#ffd34d']]) put(f, ['path', { fill: c, d: `M${x - (a * k) / 2} ${y0}Q${x - (a * k) / 2} ${y0 + d * b * k * 0.5} ${x} ${y0 + d * b * k}Q${x + (a * k) / 2} ${y0 + d * b * k * 0.5} ${x + (a * k) / 2} ${y0}Z` }]);
        flames.push({ f, y: y0, rate: s.rate });
      }
      for (const p of o.under) put(body, p);
      all.append(body);
      for (const p of o.parts) put(body, p);
      let lights = null;
      if (o.siren) {
        const [x, y] = o.siren;
        lights = ['#3b82f6', '#ef4444'].map((c, i) => put(body, ['rect', { fill: c, x: x + i * 14, y: y - 8, width: 14, height: 9, rx: 3 }]));
      }
      const wheels = o.wheels.map(([x, y, r]) => {
        if (!o.spokes) put(all, ['circle', { fill: 'dark', cx: x, cy: y, r: r + 2.5 }]);
        const m = all.appendChild(svgEl('g', {}));
        if (o.spokes) {
          put(m, ['circle', { fill: 'none', stroke: 'tyre', 'stroke-width': 4, cx: 0, cy: 0, r: r - 2 }]);
          put(m, ['path', { fill: 'none', stroke: 'hub', 'stroke-width': 1.4, d: Array.from({ length: o.spokes }, (_, i) => `M0 0L${(Math.cos((i * TAU) / o.spokes) * (r - 4)).toFixed(2)} ${(Math.sin((i * TAU) / o.spokes) * (r - 4)).toFixed(2)}`).join('') }]);
        } else {
          put(m, ['circle', { fill: 'tyre', cx: 0, cy: 0, r }]);
          put(m, ['circle', { fill: 'hub', cx: 0, cy: 0, r: r * 0.58 }]);
          put(m, ['path', { fill: 'none', stroke: 'dark', 'stroke-width': r * 0.13, d: Array.from({ length: 5 }, (_, i) => `M0 0L${(Math.cos((i * TAU) / 5) * r * 0.5).toFixed(2)} ${(Math.sin((i * TAU) / 5) * r * 0.5).toFixed(2)}`).join('') }]);
        }
        return { m, x, y, r };
      });
      for (const s of o.spin) if (s.blade) {
        const [x, y, a, b] = s.blade, n = put(body, ['ellipse', { fill: 'dark', cx: x, cy: y, rx: a / 2, ry: s.round ? 2.5 : b / 2 }]);
        blades.push({ n, a, b, x, y, rate: s.rate, round: s.round });
      }
      let ride = null, crank = null;
      if (o.rider) {
        if (o.seat.pedal) crank = put(all, ['path', { fill: 'none', stroke: 'dark', 'stroke-width': 4, 'stroke-linecap': 'round' }]);
        ride = R.people.rider(all, o.rider, o.seat);
      }
      const foam = o.float && g.appendChild(svgEl('path', { fill: 'none', 'stroke-linecap': 'round' }));
      return {
        // On the water of a `relief` (relief.js `water`), whose box is at `dx`, `dy` from this one: it goes
        // up, down and leans with the wave it is on, and what is under the water is not seen. `home`: how
        // far it has gone down since it began; `shores`: where the water ends at the left and the right, px
        // of that box; `sinks`: from how high it is let down on the water. Out of it, it is as any vehicle.
        float(sea, st, t, { dx, dy, home, shores, sinks }) {
          const wide = node.offsetWidth, high = node.offsetHeight, u = Math.min(wide / w, high / h), left = (wide - w * u) / 2, foot = high - o.float[2] * u;
          const [a, b] = st.props.flip ? [w - o.float[1], w - o.float[0]] : o.float, Q = 8, x = (k) => left + (a + (b - a) * k / Q) * u;
          const rest = foot + dy - home, { far } = sea.water(rest), down = far > rest && far - rest - o.float[2] * u <= sinks ? far - rest : 0, on = sea.water(foot + dy + down);
          const wet = (px) => px >= shores[0] && px <= shores[1];
          let sum = 0, turn = 0, size = 0, some = 0; // the straight line that fits the water under the middle of it best
          for (let k = 2; k <= Q - 2; k++) { const y = on.at(x(k) + dx, t) - on.y; sum += y; turn += (k - Q / 2) * y; size += (k - Q / 2) ** 2; }
          for (let k = 0; k <= Q; k++) some += wet(x(k) + dx) / (Q + 1);
          const q = some * Math.max(0, 1 - on.off / (o.float[2] * u)); // how much of it the water carries
          const lift = (down + q * sum / (Q - 3)) / u, slope = turn / size / ((b - a) * u / Q), sway = st.props.sway ?? o.sway, more = lerp(sway, o.rocks || st.props.sway != null ? sway : 0, q);
          const tilt = Math.atan(slope) * 180 / Math.PI * 0.8 * q + lerp(4, 3, q) * more * Math.sin((t * TAU) / 3.1);
          all.setAttribute('transform', `translate(0 ${lift}) rotate(${tilt} ${w / 2} ${h - o.float[2]})` + (st.props.flip ? ` translate(${w} 0) scale(-1 1)` : ''));
          const line = [], from = -0.15 * wide, to = 1.15 * wide, step = Math.max(3, (to - from) / 160), low = 3 * high;
          for (let px = from; px <= to; px += step) line.push([px, wet(px + dx) && on.wet ? Math.min(on.at(px + dx, t), on.near(px + dx, t)) - dy - on.wide / 2 : low]);
          g.style.clipPath = `path('M${from} ${-low}` + line.map(([px, y]) => `L${px.toFixed(1)} ${y.toFixed(1)}`).join('') + `L${to} ${-low}Z')`;
          const seen = line.filter(([px, y]) => px >= x(0) && px <= x(Q) && y < low), thick = Math.max(3, on.wide * 1.6);
          set(foam, { d: seen.map(([px, y], k) => `${k ? 'L' : 'M'}${((px - left) / u).toFixed(1)} ${((y - thick / 2 - high) / u + h).toFixed(1)}`).join(''), stroke: on.crest || 'rgba(255,255,255,0.5)', 'stroke-width': thick / u, opacity: q });
        },
        unit: (a, b) => Math.min(a / w, b / (h + head)),
        update(st, t) {
          const way = st.props.flip ? -1 : 1;
          for (const q of wheels) q.m.setAttribute('transform', `translate(${q.x} ${q.y}) rotate(${(((st.trod || 0) / q.r) * 180) / Math.PI})`);
          if (ride) {
            const turn = o.seat.pedal ? 0.5 + (st.trod || 0) / (o.wheels[0][2] * 2.2) : 0, [x, y] = o.seat.foot; // one turn of the pedals, two and a bit of the wheels
            if (crank) { const [a, b] = [o.seat.pedal * Math.cos(turn), o.seat.pedal * Math.sin(turn)]; crank.setAttribute('d', `M${x - a - 5} ${y - b}h10M${x - a} ${y - b}L${x + a} ${y + b}m-5 0h10`); }
            ride(turn, t);
          }
          for (const q of blades) {
            const u = t * q.rate * TAU;
            if (q.round) q.n.setAttribute('transform', `rotate(${(u * 180) / Math.PI} ${q.x} ${q.y})`);
            else q.n.setAttribute(q.a > q.b ? 'rx' : 'ry', (Math.max(q.a, q.b) / 2) * (0.25 + 0.75 * Math.abs(Math.cos(u / 2))));
          }
          for (const q of flames) set(q.f, { transform: `translate(0 ${q.y}) scale(1 ${0.85 + 0.15 * Math.sin(t * q.rate * TAU) + 0.08 * Math.sin(t * q.rate * 2.7 * TAU)}) translate(0 ${-q.y})` });
          if (lights) lights.forEach((n, i) => { n.style.opacity = Math.floor(t * 4) % 2 === i ? 1 : 0.35; });
          const sway = st.props.sway ?? o.sway, tilt = 4 * sway * Math.sin((t * TAU) / 3.1), up = h * 0.03 * sway * Math.sin((t * TAU) / 2.3);
          all.setAttribute('transform', (way < 0 ? `translate(${w} 0) scale(-1 1) ` : '') + `translate(0 ${up}) rotate(${tilt} ${w / 2} ${h})`);
        },
      };
    },
  });
})();
