// Animated backgrounds: bg {type, colors, speed, seed, motion, src} drawn on a <canvas>
// as a pure function of (t, seed). Board-level (defaults.bg) draws one layer under every
// scene; a scene's or canvas's bg draws inside that scene, below its content. Every motion
// is periodic (integer cycles of one period), so a looping board's background loops too.
//
//   reelspec.bg.types                      -> the type names (same as reelspec.backgrounds)
//   reelspec.bg.mount(board, scenes, total) -> Promise, called by load()
//   reelspec.bg.seek(t)                    -> draws every visible layer at t, called by seek()
'use strict';
(() => {
  const R = window.reelspec;
  const SPEEDS = { slow: 0.5, medium: 1, fast: 2 };
  const CYCLE = 16; // seconds of one motion period at speed 1 (slow: 32 s)
  const TOKENS = { ...R.util.THEME_VARS, ground: '--bg', rule: '--line', card: '--panel' };
  const DEFAULT_COLORS = ['bg', 'accent', 'accent2', 'panel'];
  const TAU = Math.PI * 2;

  // A colour (theme token or CSS colour) as [r, g, b].
  let probe = null;
  function rgb(c) {
    if (Object.hasOwn(TOKENS, c)) c = getComputedStyle(document.documentElement).getPropertyValue(TOKENS[c]).trim() || '#000';
    probe = probe || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    probe.clearRect(0, 0, 1, 1);
    probe.fillStyle = '#000'; probe.fillStyle = c;
    probe.fillRect(0, 0, 1, 1);
    const d = probe.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2]];
  }
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const css = (c, a = 1) => 'rgba(' + c.map(Math.round).join(',') + ',' + a + ')';
  const wrap = (x) => x - Math.floor(x);
  function rng(seed) { // mulberry32
    let a = (seed * 2654435761 + 0x6d2b79f5) >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function glow(g, x, y, r, c, a) {
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, css(c, a)); gr.addColorStop(1, css(c, 0));
    g.fillStyle = gr; g.fillRect(0, 0, g.canvas.width, g.canvas.height);
  }
  function vignette(g, W, H, c, a) {
    const gr = g.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.hypot(W, H) * 0.6);
    gr.addColorStop(0, css(c, 0)); gr.addColorStop(1, css(c, a));
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
  }
  const fill = (g, W, H, c) => { g.fillStyle = css(c); g.fillRect(0, 0, W, H); };

  // Each type: init(r, ctx) -> per-layer constants from the seeded r(); draw(g, W, H, ph, C, k)
  // with ph the phase in periods (ph = 1 is one period), C the colours [base, a1, a2, a3]
  // and k the constants. Only integer multiples of TAU * ph appear, so ph and ph + 1 match.
  const TYPES = {
    solid: { draw(g, W, H, ph, C) { fill(g, W, H, C[0]); } },
    gradient: {
      init: (r) => ({ a: r() * TAU, o: r() }),
      draw(g, W, H, ph, C, k) {
        const a = k.a + 0.6 * Math.sin(TAU * (ph + k.o)), d = Math.hypot(W, H) / 2;
        const dx = Math.cos(a) * d, dy = Math.sin(a) * d;
        const gr = g.createLinearGradient(W / 2 - dx, H / 2 - dy, W / 2 + dx, H / 2 + dy);
        gr.addColorStop(0, css(mix(C[0], C[1], 0.38)));
        gr.addColorStop(0.55, css(C[0]));
        gr.addColorStop(1, css(mix(C[0], C[2], 0.3)));
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      },
    },
    mesh: {
      init: (r) => [1, 2, 3, 1].map((c) => ({ c, x: 0.2 + 0.6 * r(), y: 0.2 + 0.6 * r(), o: r(), p: r(), kx: 1 + Math.floor(r() * 2) })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        const R0 = Math.max(W, H) * 0.62;
        for (const p of k) {
          const x = (p.x + 0.22 * Math.sin(TAU * (p.kx * ph + p.o))) * W, y = (p.y + 0.22 * Math.cos(TAU * (ph + p.p))) * H;
          glow(g, x, y, R0, C[p.c], 0.3);
        }
      },
    },
    aurora: {
      init: (r) => [1, 2, 1].map((c, i) => ({ c, f: 1 + Math.floor(r() * 2), o: r(), y: 0.12 + 0.1 * i + 0.06 * r(), k: i % 2 ? -1 : 1 })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, mix(C[0], [0, 0, 0], 0.15));
        g.globalCompositeOperation = 'screen';
        g.filter = 'blur(' + Math.round(H * 0.025) + 'px)'; // soft curtain edges
        for (const b of k) {
          for (let s = 0; s < 3; s++) { // three passes, each lower and thinner
            const top = (x) => H * (b.y + 0.02 * s) + H * 0.08 * Math.sin(TAU * (b.f * x / W + b.k * ph + b.o)) + H * 0.03 * Math.sin(TAU * (3 * x / W - b.k * ph));
            const thick = H * (0.28 - 0.06 * s);
            const gr = g.createLinearGradient(0, H * (b.y - 0.1), 0, H * (b.y + 0.1) + thick);
            gr.addColorStop(0, css(C[b.c], 0)); gr.addColorStop(0.35, css(C[b.c], 0.16)); gr.addColorStop(1, css(C[b.c], 0));
            g.fillStyle = gr; g.beginPath();
            for (let x = 0; x <= W; x += W / 48) g.lineTo(x, top(x));
            for (let x = W; x >= 0; x -= W / 48) g.lineTo(x, top(x) + thick);
            g.closePath(); g.fill();
          }
        }
        g.globalCompositeOperation = 'source-over'; g.filter = 'none';
        vignette(g, W, H, C[0], 0.5);
      },
    },
    grid: {
      init: (r) => ({ dx: r() < 0.5 ? 1 : -1, dy: r() < 0.5 ? 1 : -1, x: 0.3 + 0.4 * r(), y: 0.3 + 0.4 * r() }),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        glow(g, k.x * W, k.y * H, Math.max(W, H) * 0.6, C[1], 0.22);
        const cell = Math.min(W, H) / 9, ox = wrap(ph * 2 * k.dx) * cell, oy = wrap(ph * 2 * k.dy) * cell;
        g.strokeStyle = css(mix(C[0], C[1], 0.5), 0.22); g.lineWidth = Math.max(1, Math.min(W, H) / 720);
        g.beginPath();
        for (let x = ox - cell; x <= W + cell; x += cell) { g.moveTo(x, 0); g.lineTo(x, H); }
        for (let y = oy - cell; y <= H + cell; y += cell) { g.moveTo(0, y); g.lineTo(W, y); }
        g.stroke();
        vignette(g, W, H, C[0], 0.85);
      },
    },
    dots: {
      init: (r) => ({ x: r(), y: r(), l: 6 + Math.floor(r() * 4) }),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        const cell = Math.min(W, H) / 20, cx = k.x * W, cy = k.y * H;
        for (let y = cell / 2; y < H; y += cell) {
          for (let x = cell / 2; x < W; x += cell) {
            const w = 0.5 + 0.5 * Math.sin(TAU * (Math.hypot(x - cx, y - cy) / cell / k.l - ph * 2));
            g.fillStyle = css(mix(C[1], C[2], x / W), 0.14 + 0.3 * w);
            g.beginPath(); g.arc(x, y, cell * (0.07 + 0.07 * w), 0, TAU); g.fill();
          }
        }
        vignette(g, W, H, C[0], 0.6);
      },
    },
    noise: {
      init: (r) => [0, 1, 2, 3].map(() => ({ fx: (r() - 0.5) * 9, fy: (r() - 0.5) * 9, k: r() < 0.5 ? 1 : -1, o: r() })),
      draw(g, W, H, ph, C, k) {
        const w = 64, h = Math.max(1, Math.round(w * H / W));
        const lo = this.lo || (this.lo = document.createElement('canvas'));
        lo.width = w; lo.height = h;
        const lg = lo.getContext('2d'), img = lg.createImageData(w, h);
        for (let y = 0; y < h; y++) {
          for (let x = 0; x < w; x++) {
            let a = 0, b = 0;
            k.forEach((q, i) => {
              const v = Math.sin(q.fx * x / w * 3 + q.fy * y / h * 3 + TAU * (q.k * ph + q.o));
              if (i % 2) b += v; else a += v;
            });
            const c = mix(mix(C[0], C[1], 0.3 * (0.5 + a / 4)), C[2], 0.25 * (0.5 + b / 4));
            const j = (y * w + x) * 4;
            img.data[j] = c[0]; img.data[j + 1] = c[1]; img.data[j + 2] = c[2]; img.data[j + 3] = 255;
          }
        }
        lg.putImageData(img, 0, 0);
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        g.drawImage(lo, 0, 0, W, H);
        vignette(g, W, H, C[0], 0.45);
      },
    },
    blobs: {
      init: (r) => [1, 2, 1, 3, 2].map((c) => ({ c, x: 0.15 + 0.7 * r(), y: 0.15 + 0.7 * r(), s: 0.16 + 0.12 * r(), o: r(), k: r() < 0.5 ? 1 : -1 })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        const m = Math.min(W, H);
        for (const b of k) {
          const a = TAU * (b.k * ph + b.o);
          const x = (b.x + 0.12 * Math.cos(a)) * W, y = (b.y + 0.14 * Math.sin(a)) * H, r = b.s * m * (1 + 0.12 * Math.sin(2 * a));
          const gr = g.createRadialGradient(x, y, 0, x, y, r * 1.6);
          gr.addColorStop(0, css(C[b.c], 0.4)); gr.addColorStop(0.5, css(C[b.c], 0.3)); gr.addColorStop(1, css(C[b.c], 0));
          g.fillStyle = gr; g.beginPath(); g.arc(x, y, r * 1.6, 0, TAU); g.fill();
        }
      },
    },
    waves: {
      init: (r) => [0, 1, 2, 3].map((i) => ({ f: 1 + Math.floor(r() * 2), k: i % 2 ? -1 : 1, o: r(), y: 0.58 + 0.1 * i })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        glow(g, W * 0.5, 0, Math.max(W, H) * 0.7, C[1], 0.12);
        k.forEach((w, i) => {
          g.fillStyle = css(mix(C[0], C[1 + (i % 2)], 0.1 + 0.06 * i));
          g.beginPath(); g.moveTo(0, H);
          for (let x = 0; x <= W; x += W / 64) {
            g.lineTo(x, H * w.y + H * 0.045 * Math.sin(TAU * (w.f * x / W + w.k * ph + w.o)) + H * 0.015 * Math.sin(TAU * (3 * x / W - w.k * ph)));
          }
          g.lineTo(W, H); g.closePath(); g.fill();
        });
      },
    },
    stripes: {
      init: (r) => ({ a: (r() < 0.5 ? -1 : 1) * (0.45 + 0.35 * r()), k: r() < 0.5 ? 1 : -1, x: r() }),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        const w = Math.min(W, H) / 14, d = Math.hypot(W, H);
        g.save(); g.translate(W / 2, H / 2); g.rotate(k.a);
        g.fillStyle = css(mix(C[0], C[1], 0.08));
        for (let x = -d + wrap(ph * 2 * k.k) * 2 * w; x < d; x += 2 * w) g.fillRect(x, -d, w, 2 * d);
        g.restore();
        glow(g, k.x * W, H * 0.3, Math.max(W, H) * 0.6, C[2], 0.14);
        vignette(g, W, H, C[0], 0.75);
      },
    },
    particles: {
      init: (r) => Array.from({ length: 56 }, () => ({ x: r(), y: r(), s: 0.6 + r() * 1.6, a: 0.25 + 0.5 * r(), k: 1 + Math.floor(r() * 2), o: r(), c: 1 + Math.floor(r() * 2) })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        glow(g, W * 0.5, H * 1.1, Math.max(W, H) * 0.7, C[1], 0.16);
        const m = Math.min(W, H) / 360, near = Math.min(W, H) * 0.2;
        const pts = k.map((p) => ({ ...p, px: (p.x + 0.02 * Math.sin(TAU * (ph + p.o))) * W, py: (wrap(p.y - p.k * ph) * 1.1 - 0.05) * H }));
        g.lineWidth = Math.max(1, m * 0.6);
        for (let i = 0; i < pts.length; i++) {
          for (let j = i + 1; j < pts.length; j++) {
            const d = Math.hypot(pts[i].px - pts[j].px, pts[i].py - pts[j].py);
            if (d < near) {
              g.strokeStyle = css(C[1], 0.14 * (1 - d / near));
              g.beginPath(); g.moveTo(pts[i].px, pts[i].py); g.lineTo(pts[j].px, pts[j].py); g.stroke();
            }
          }
        }
        for (const p of pts) { g.fillStyle = css(C[p.c], p.a); g.beginPath(); g.arc(p.px, p.py, p.s * m * 1.6, 0, TAU); g.fill(); }
      },
    },
    bokeh: {
      init: (r) => Array.from({ length: 16 }, () => ({ x: r(), y: r(), s: 0.04 + 0.11 * r(), a: 0.07 + 0.14 * r(), k: r() < 0.5 ? 1 : -1, o: r(), c: 1 + Math.floor(r() * 3) })),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, C[0]);
        g.globalCompositeOperation = 'screen';
        const m = Math.min(W, H);
        for (const b of k) {
          const r = b.s * m, x = (wrap(b.x + b.k * ph) * 1.3 - 0.15) * W, y = (b.y + 0.04 * Math.sin(TAU * (ph + b.o))) * H;
          const gr = g.createRadialGradient(x, y, 0, x, y, r);
          gr.addColorStop(0, css(C[b.c], b.a)); gr.addColorStop(0.75, css(C[b.c], b.a * 0.9)); gr.addColorStop(1, css(C[b.c], 0));
          g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
        }
        g.globalCompositeOperation = 'source-over';
        vignette(g, W, H, C[0], 0.5);
      },
    },
    spotlight: {
      init: (r) => ({ o: r(), p: r(), k: r() < 0.5 ? 1 : -1 }),
      draw(g, W, H, ph, C, k) {
        fill(g, W, H, mix(C[0], [0, 0, 0], 0.35));
        const a = TAU * (k.k * ph + k.o), m = Math.max(W, H);
        glow(g, (0.5 + 0.3 * Math.sin(a)) * W, (0.4 + 0.18 * Math.cos(a)) * H, m * 0.55, mix(C[0], C[1], 0.5), 0.55);
        glow(g, (0.5 - 0.28 * Math.sin(a + TAU * k.p)) * W, (0.6 - 0.15 * Math.cos(2 * a)) * H, m * 0.35, C[2], 0.16);
        vignette(g, W, H, [0, 0, 0], 0.55);
      },
    },
    image: {
      init: (r) => ({ o: r(), p: r() }),
      draw(g, W, H, ph, C, k, img) {
        fill(g, W, H, C[0]);
        if (img && img.naturalWidth) {
          const a = TAU * (ph + k.o), z = 1.1 + 0.05 * Math.sin(a);
          const s = Math.max(W / img.naturalWidth, H / img.naturalHeight) * z;
          const w = img.naturalWidth * s, h = img.naturalHeight * s;
          g.drawImage(img, (W - w) / 2 + 0.03 * W * Math.sin(a + TAU * k.p), (H - h) / 2 + 0.03 * H * Math.cos(a), w, h);
        }
        g.fillStyle = css(C[0], 0.45); g.fillRect(0, 0, W, H); // tint: text keeps its contrast
      },
    },
  };

  let layers = [];

  // One layer: a full-page canvas inside `host` (before `before`), drawn from spec at t.
  async function layer(spec, host, before, period) {
    if (spec === 'plain') spec = { type: 'solid', colors: ['bg'] }; // the theme's flat bg, no glow
    if (typeof spec === 'string') spec = spec.startsWith('data:') ? { type: 'image', src: spec } : { type: 'solid', colors: [spec] };
    const type = TYPES[spec.type];
    if (!type) throw new Error('bg type ' + JSON.stringify(spec.type) + ' is unknown; types: ' + Object.keys(TYPES).join(', '));
    const given = spec.colors || [];
    const C = DEFAULT_COLORS.map((d, i) => rgb(given[i] || d));
    const speed = typeof spec.speed === 'number' ? spec.speed : SPEEDS[spec.speed || 'slow'];
    let P = CYCLE / speed;
    if (period) P = period / Math.max(1, Math.round(period / P)); // whole cycles over a loop
    const cv = document.createElement('canvas');
    const dpr = window.devicePixelRatio || 1;
    cv.width = Math.round(window.innerWidth * dpr); cv.height = Math.round(window.innerHeight * dpr);
    cv.className = 'bg-layer';
    cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;z-index:-1;pointer-events:none';
    host.insertBefore(cv, before);
    let img = null;
    if (spec.type === 'image' && spec.src) { img = new Image(); img.src = spec.src; await img.decode().catch(() => {}); }
    const k = type.init ? type.init(rng(spec.seed || 0)) : null;
    const still = spec.motion === 'none' || spec.type === 'solid';
    return {
      cv, base: C[0],
      draw(t) {
        const g = cv.getContext('2d');
        g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.filter = 'none';
        type.draw.call(type, g, cv.width, cv.height, still ? 0 : t / P, C, k, img);
      },
    };
  }

  async function mount(board, scenes, total) {
    document.querySelectorAll('.bg-layer').forEach((e) => e.remove());
    const glowEl = document.querySelector('.bgglow');
    if (glowEl) glowEl.style.display = '';
    document.body.style.backgroundColor = '';
    layers = [];
    const defaults = board.defaults || {};
    const period = defaults.loop ? total : 0;
    if (defaults.bg) {
      const l = await layer(defaults.bg, document.body, document.getElementById('root'), period);
      l.cv.style.zIndex = '';
      if (glowEl) glowEl.style.display = 'none';
      document.body.style.backgroundColor = 'rgb(' + l.base.map(Math.round).join(',') + ')'; // contrast checks read it
      layers.push(l);
    }
    for (const sc of scenes) {
      const own = sc.name === 'canvas' && sc.s.bg && typeof sc.s.bg === 'object' ? sc.s.bg : sc.scene.bg;
      if (!own) continue;
      const l = await layer(own, sc.el, sc.el.firstChild, period);
      l.el = sc.el;
      sc.el.style.backgroundColor = 'rgb(' + l.base.map(Math.round).join(',') + ')';
      layers.push(l);
    }
  }

  function seek(t) {
    for (const l of layers) if (!l.el || l.el.style.visibility !== 'hidden') l.draw(t);
  }

  R.bg = { types: Object.keys(TYPES), mount, seek };
})();
