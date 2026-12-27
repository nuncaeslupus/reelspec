// A texture: marks of light and dark that fill a shape of any colour, from a few numbers
// (`grain`, `lines`, `shine`; see textures.py, whose presets are only such numbers). The marks
// that stay are drawn once on a tile that repeats; the glints are drawn on each frame from t.
//
//   R.texture.make(spec, seed) -> { still, paint(g, w, h, t, { x, y, scale, flat }) }
//     paint: over the clip set on the 2D context `g`; `x`, `y` px it has moved, `flat` how
//     lying it is (1 upright, 0.5 a floor or the sea)
//   R.texture.draw(...ints)   -> a number in [0, 1), the same for the same ones
'use strict';
(() => {
  const R = window.reelspec, TAU = 2 * Math.PI, SIDE = 512;

  function draw(...of) {
    let h = 17;
    for (const v of of) {
      h ^= Math.imul(v | 0, 0xcc9e2d51);
      h = (Math.imul(h << 13 | h >>> 19, 5) + 0xe6546b64) | 0;
    }
    h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
    h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }
  const between = ([a, b], q) => a + (b - a) * q;
  const tone = (light, a) => (light ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${a})`);

  // each mark again where it leaves the tile, so that no seam shows
  function around(x, y, reach, put) {
    for (const dx of [-SIDE, 0, SIDE]) {
      for (const dy of [-SIDE, 0, SIDE]) {
        if (x + dx > -reach && x + dx < SIDE + reach && y + dy > -reach && y + dy < SIDE + reach) put(x + dx, y + dy);
      }
    }
  }

  function grains(g, { size = [1, 2], amount = 0.5, stretch = 1 }, seed) {
    const mean = (size[0] + size[1]) / 2, many = Math.min(9000, Math.round(amount * SIDE * SIDE / (mean * mean * Math.max(1, stretch) * 5)));
    for (let i = 0; i < many; i++) {
      const r = (k) => draw(seed, 1, i, k), s = between(size, r(2) ** 2) / 2, long = s * stretch;
      g.fillStyle = tone(r(3) < 0.45, (0.06 + 0.2 * r(4)) * Math.min(1, 0.4 + amount));
      around(r(0) * SIDE, r(1) * SIDE, long + 2, (x, y) => { g.beginPath(); g.ellipse(x, y, long, s, 0, 0, TAU); g.fill(); });
    }
  }

  function lines(g, { gap = 20, width = 1.5, wave = 0.4, amount = 0.3, broken = 0, cross = false }, seed) {
    const rows = Math.max(1, Math.round(SIDE / gap)), step = SIDE / rows;
    for (const turned of cross ? [false, true] : [false]) {
      for (let k = 0; k < rows; k++) {
        const r = (n) => draw(seed, 2 + turned, k, n), sway = 0.9 * Math.sin(TAU * 2 * k / rows) + 0.5 * r(0);
        const at = (x) => (k + 0.5) * step + wave * step * (Math.sin(TAU * (x / SIDE) + sway) + 0.6 * Math.sin(TAU * (3 * x / SIDE) + 2 * sway + r(1)));
        const cuts = broken ? 1 + Math.round(broken * 4) : 1;
        for (let c = 0; c < cuts; c++) {
          const from = broken ? SIDE * (c + r(10 + c)) / cuts : 0, long = broken ? SIDE / cuts * (1 - 0.8 * broken * r(20 + c)) : SIDE;
          g.strokeStyle = tone(r(30 + c) < 0.5, amount * (0.35 + 0.65 * r(40 + c)));
          g.lineWidth = width * (0.6 + 0.8 * r(50 + c)); g.lineCap = broken ? 'round' : 'butt';
          for (const off of broken ? [0, -SIDE] : [0]) {
            g.beginPath();
            for (let x = 0; x <= long; x += 8) { const p = from + x, y = at(p); if (turned) g.lineTo(y, p + off); else g.lineTo(p + off, y); }
            g.stroke();
          }
        }
      }
    }
  }

  // Light that comes and goes on small spots: `size` from and to, `amount`, `twinkle` how much
  // each one goes out, `stretch` how long it lies.
  function glints(g, w, h, t, { size = [1, 3], amount = 0.4, twinkle = 0.8, stretch = 1 }, seed, { x, y, scale, flat, rgb }) {
    const cell = Math.max(12, 46 * scale), low = cell * flat;
    for (let j = Math.floor(-y / low) - 1; j <= (h - y) / low; j++) {
      for (let i = Math.floor(-x / cell) - 1; i <= (w - x) / cell; i++) {
        const r = (k) => draw(seed, 9, i * 7919 + j, k);
        if (r(0) > amount) continue;
        const beat = Math.max(0, Math.sin(TAU * (t * (0.12 + 0.35 * r(1)) + r(2)))) ** 5;
        const a = (1 - twinkle + twinkle * beat) * (0.45 + 0.5 * r(3));
        if (a < 0.03) continue;
        const s = between(size, r(4) ** 2) * scale / 2 * (0.6 + 0.4 * (twinkle ? beat : 1));
        g.fillStyle = `rgba(${rgb},${a})`;
        g.beginPath(); g.ellipse((i + r(5)) * cell + x, (j + r(6)) * low + y, s * stretch, s * (stretch > 1 ? 1 : flat ** 0.5), 0, 0, TAU); g.fill();
      }
    }
  }

  function make(spec, seed = 1, node = null) {
    const { grain, lines: ruled, shine, angle = 0, drift = 0, strength = 1, scale: own = 1 } = spec;
    const rgb = R.bg.rgb((shine && shine.color) || '#fff', node).join(','); // in the look of its scene
    let tile = null;
    if (grain || ruled) {
      tile = Object.assign(document.createElement('canvas'), { width: SIDE, height: SIDE });
      const g = tile.getContext('2d');
      if (ruled) lines(g, ruled, seed);
      if (grain) grains(g, grain, seed);
    }
    const lit = shine && shine.amount !== 0;
    return {
      still: !lit && !drift,
      paint(g, w, h, t, { x = 0, y = 0, scale = 1, flat = 1 } = {}) {
        const s = scale * own, to = { x: x + drift * t * s, y, scale: s, flat, rgb };
        g.save();
        g.globalAlpha *= strength;
        if (tile) {
          const fill = g.createPattern(tile, 'repeat');
          fill.setTransform(new DOMMatrix().translate(to.x, y).scale(s, s * flat).rotate(angle));
          g.fillStyle = fill;
          g.fillRect(0, 0, w, h);
        }
        if (lit) glints(g, w, h, t, shine, seed, to);
        g.restore();
      },
    };
  }

  // A canvas over `node` with the texture, inside the `path` of a shape `w` by `h` px.
  function over(node, spec, seed) {
    const made = make(spec, seed, node), canvas = node.appendChild(document.createElement('canvas')), g = canvas.getContext('2d');
    canvas.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none';
    let last = null;
    return (t, w, h, path, own, shown, edge = 0) => { // `own`: where a path of its own units is, and its scale; `edge`: how wide its border is
      canvas.style.opacity = shown == null ? '' : String(shown); // as the fill of a shape that is being drawn
      const at = [made.still || t, w, h, path, edge].join(' ');
      if (at === last || !(w > 0 && h > 0)) return;
      last = at;
      const k = devicePixelRatio, size = [Math.round(w * k), Math.round(h * k)];
      if (canvas.width !== size[0] || canvas.height !== size[1]) {
        [canvas.width, canvas.height] = size;
        canvas.style.width = w + 'px'; canvas.style.height = h + 'px';
      }
      g.setTransform(k, 0, 0, k, 0, 0);
      g.clearRect(0, 0, w, h);
      g.save();
      const line = new Path2D();
      line.addPath(new Path2D(path), new DOMMatrix(own ? [own.k, 0, 0, own.k, own.x, own.y] : [1, 0, 0, 1, 0, 0]));
      g.clip(line);
      made.paint(g, w, h, t);
      if (edge) { g.globalCompositeOperation = 'destination-out'; g.lineWidth = edge * (own ? own.k : 1); g.stroke(line); } // the border stays clean
      g.restore();
    };
  }

  R.texture = { make, draw, over };
})();
