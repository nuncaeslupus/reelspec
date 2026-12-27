// relief (elements_relief.py): layers of one wavy line, the far ones first. Its settings (el._of)
// make a sea, dunes, mountains or clouds of it. A layer is a row of crests; each has its own
// height and width from the `seed`, and all of it moves with t: the same t, the same frame.
'use strict';
(() => {
  const R = window.reelspec, TAU = 2 * Math.PI;
  const mix = (a, b, q) => a.map((v, k) => v + (b[k] - v) * q);
  const css = (c, a = 1) => `rgba(${c.map(Math.round).join(',')},${a})`;
  const ramp = (all, q) => { const x = q * (all.length - 1), i = Math.min(all.length - 2, Math.floor(x)); return all.length < 2 ? all[0] : mix(all[i], all[i + 1], x - i); };

  // How high a crest is at `p`, 0 to 1 along it, its top at `m`: `sharp` -1 a bulge, 0 a wave, 1 a peak
  function profile(p, m, sharp) {
    const q = p < m ? p / m / 2 : 0.5 + (p - m) / (1 - m) / 2, wave = 0.5 - 0.5 * Math.cos(TAU * q);
    const other = sharp < 0 ? Math.sqrt(Math.max(0, 1 - (2 * q - 1) ** 2)) : (1 - Math.abs(2 * q - 1)) ** 1.15;
    return wave + (other - wave) * Math.abs(sharp);
  }

  R.element('relief', {
    build(node, el) {
      const o = el._of, draw = R.texture.draw, seed = el.seed ?? 1;
      const box = node.appendChild(document.createElement('div')), canvas = box.appendChild(document.createElement('canvas'));
      box.style.cssText = 'position:absolute;inset:0;overflow:hidden';
      const dpr = devicePixelRatio;
      const rgb = (c) => R.bg.rgb(c, node), of = (x) => x && rgb(x.color); // in the look of its scene
      const g = canvas.getContext('2d'), colors = o.colors.map(rgb), cap = of(o.cap), crest = of(o.crest), haze = of(o.haze);
      const texture = o.texture && R.texture.make(o.texture, seed, node), n = o.layers, side = o.light.from === 'right' ? 1 : -1;
      const glow = o.light.color ? rgb(o.light.color) : [255, 255, 255];

      let W = 0, H = 0, layers = [];
      const lay = () => Array.from({ length: n }, (_, i) => {
        const near = n > 1 ? i / (n - 1) : 1, size = Math.max(0.08, 1 - o.recede * (1 - near));
        const len = o.length * size, high = o.height * size, move = o.drift * size * (1 + 0.15 * (i % 2));
        const lie = H * (o.horizon + (1 - o.horizon) * (n > 1 ? (i / n) ** 1.25 : 0)) + high;
        const r = (k, m) => draw(seed, i + 1, k, m), edge = (k) => (k + 0.7 * o.vary * (r(k, 0) - 0.5)) * len + r(0, 9) * len;
        // the jagged line, half as deep and twice as fine each time
        const jag = (x) => { let sum = 0; for (let d = 0; d < 4; d++) { const u = x / len * 5 * 2 ** d, k = Math.floor(u), f = u - k; sum += ((r(k, 20 + d) * (1 - f) + r(k + 1, 20 + d) * f) - 0.5) / 2 ** d; } return sum; };
        const lap = (o.sharp > 0 ? 0.3 : 0.14) * Math.abs(o.sharp) * len; // the peaks and bulges stand partly behind each other
        const crest = (k) => { const a = edge(k) - lap, b = edge(k + 1) + lap; return { a, b, m: Math.min(0.92, Math.max(0.08, 0.5 + 0.42 * o.lean * -side + 0.16 * o.vary * (r(k, 2) - 0.5))), h: high * (1 - 0.75 * o.vary * r(k, 1)) }; };
        const y = (x, c) => {
          const p = Math.min(1, Math.max(0, (x - c.a) / (c.b - c.a)));
          let v = profile(p, c.m, o.sharp);
          v += o.rough * 0.5 * jag(x) * (0.25 + v);
          if (o.steps) v = Math.round(v * o.steps) / o.steps;
          return lie - c.h * v;
        };
        return { near, len, high, move, lie, crest, y, r };
      });

      const paint = (t) => {
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        g.clearRect(0, 0, W, H);
        layers.forEach((l, i) => {
          const off = l.move * t, bob = o.swell * l.high * 0.35 * Math.sin(TAU * (t / 5 + 0.23 * i)); // px it has gone by
          const first = Math.floor(-off / l.len) - 2, last = Math.ceil((W - off) / l.len) + 1;
          const crests = [], line = [], step = o.rough || o.steps ? 3 : 5;
          for (let k = first - 1; k <= last + 1; k++) crests.push({ c: l.crest(k), part: [] });
          for (let x = Math.ceil(crests[1].c.a / step) * step, k = 1; x < crests[crests.length - 2].c.b; x += step) {
            while (k < crests.length - 2 && x > crests[k].c.b) k++;
            let best = null, y = Infinity; // the highest of those that are here
            for (const n of [crests[k - 1], crests[k], crests[k + 1]]) {
              if (x < n.c.a || x > n.c.b) continue;
              const at = l.y(x, n.c);
              if (at < y) [best, y] = [n, at];
            }
            if (!best) continue;
            best.part.push([x + off, y + bob]);
            line.push(best.part[best.part.length - 1]);
          }
          const own = ramp(colors, l.near), top = l.lie - l.high, deep = Math.max(l.high * 1.6, (H - top) * 0.6);
          const body = new Path2D();
          line.forEach((p) => body.lineTo(p[0], p[1]));
          body.lineTo(line[line.length - 1][0], H + 2); body.lineTo(line[0][0], H + 2); body.closePath();
          g.save();
          g.clip(body);
          const fill = g.createLinearGradient(0, top + bob, 0, top + bob + deep);
          fill.addColorStop(0, css(mix(own, glow, 0.3 * o.light.amount)));
          fill.addColorStop(1, css(mix(own, [0, 0, 0], 0.16 * o.light.amount)));
          g.fillStyle = fill;
          g.fillRect(0, 0, W, H);
          if (o.shade) {
            for (const { c, part } of crests) {
              if (part.length < 3) continue;
              const peak = part.reduce((a, p, k) => (p[1] < part[a][1] ? k : a), 0), [px, py] = part[peak];
              const dark = side < 0 ? part.slice(peak) : part.slice(0, peak + 1).reverse(), foot = l.lie + bob + c.h * 0.7, wide = c.b - c.a;
              if (dark.length < 2 || c.h < 3) continue;
              g.beginPath();
              dark.forEach((p) => g.lineTo(p[0], p[1] - 1));
              const [ex, ey] = dark[dark.length - 1]; // from where it ends, a hollow to the ridge's foot
              g.quadraticCurveTo(ex + (px - ex) * 0.35, ey + (foot - ey) * 0.95, px - side * wide * 0.06, foot);
              // the ridge, from the foot back up to the top: it winds, and is jagged where the rest is
              const way = side * -1, q = 14;
              for (let k = 0; k <= q; k++) {
                const f = 1 - k / q, x = px + way * wide * (0.16 * Math.sin(f * 2.6) - 0.2 * f * f) + o.rough * wide * 0.1 * (l.r(k + 40, 3) - 0.5) * Math.min(1, 3 * f);
                g.lineTo(x, py + (foot - py) * f);
              }
              g.closePath();
              const down = g.createLinearGradient(0, py, 0, foot);
              down.addColorStop(0, `rgba(0,0,0,${0.42 * o.shade})`); down.addColorStop(1, 'rgba(0,0,0,0)');
              g.fillStyle = down;
              g.fill();
            }
          }
          if (texture) texture.paint(g, W, H, t, { x: off, y: l.lie + bob, scale: 0.45 + 0.55 * l.near, flat: 0.55 });
          if (o.cap) {
            for (const { c, part } of crests) {
              const limit = l.lie + bob - l.high * (1 - o.cap.amount), over = part.filter((p) => p[1] < limit);
              if (over.length < 2) continue;
              g.beginPath();
              over.forEach((p) => g.lineTo(p[0], p[1] - 1));
              for (let k = over.length - 1; k >= 0; k -= 4) g.lineTo(over[k][0], limit + (l.r(k, 7) - 0.4) * c.h * 0.3 * Math.min(1, k / 6, (over.length - k) / 6));
              g.closePath();
              g.fillStyle = css(cap, 0.92);
              g.fill();
            }
          }
          g.restore();
          if (o.crest) {
            g.beginPath();
            line.forEach((p) => g.lineTo(p[0], p[1]));
            g.strokeStyle = css(crest, o.crest.amount); g.lineWidth = o.crest.width * (0.4 + 0.6 * l.near);
            g.stroke();
          }
          if (o.haze && l.near < 1) { g.fillStyle = css(haze, o.haze.amount * (1 - l.near) * 0.5); g.fill(body); }
        });
      };
      // the line of layer `i` at `x`, as `paint` draws it
      const level = (l, i, x, t) => {
        const u = x - l.move * t, k0 = Math.floor(u / l.len);
        let y = Infinity;
        for (let k = k0 - 3; k <= k0 + 2; k++) { const c = l.crest(k); if (u >= c.a && u <= c.b) y = Math.min(y, l.y(u, c)); }
        return y + o.swell * l.high * 0.35 * Math.sin(TAU * (t / 5 + 0.23 * i));
      };
      // The water where something floats with its waterline at `y`: `y` or the far edge of the water, how
      // far over that it hangs or below the near edge it lies (`off`), `at` its surface there, between the lines of the layers behind and in front of it, and `near`
      // the highest of the waves nearer than it. All px of this box.
      const water = (y) => {
        const mean = layers.map((l) => l.lie - l.high * 0.45), deep = Math.max(y, mean[0]);
        let j = 0;
        while (j < n - 1 && mean[j + 1] <= deep) j++;
        const next = Math.min(j + 1, n - 1), q = next > j ? (deep - mean[j]) / (mean[next] - mean[j]) : 0, now = still ? () => 0 : (t) => t;
        const part = (i, x, t) => level(layers[i], i, x, now(t)) - mean[i];
        return {
          y: deep, far: mean[0], wet: y <= H, off: Math.max(mean[0] - y, y - H, 0), crest: crest && css(crest, o.crest.amount), wide: o.crest ? o.crest.width : 0,
          at: (x, t) => deep + part(j, x, t) * (1 - q) + part(next, x, t) * q,
          near: (x, t) => { let y = Infinity; for (let i = j + 1; i < n; i++) y = Math.min(y, level(layers[i], i, x, now(t))); return y; },
        };
      };
      let last = null;
      const still = !o.drift && !o.swell && (!texture || texture.still);
      return {
        water,
        update(st, t) {
          const [w, h] = st.size ? R.tween.size(st.size, [node.offsetWidth, node.offsetHeight]) : [node.offsetWidth, node.offsetHeight];
          const at = still ? 0 : t;
          if (!(w > 0 && h > 0) || (at === last && w === W && h === H)) return;
          if (w !== W || h !== H) {
            [W, H] = [w, h];
            Object.assign(canvas, { width: Math.round(W * dpr), height: Math.round(H * dpr) });
            canvas.style.cssText = `display:block;width:${W}px;height:${H}px`;
            layers = lay();
          }
          paint(at);
          last = at;
        },
      };
    },
  });
})();
