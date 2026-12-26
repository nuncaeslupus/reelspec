// Animated backgrounds: bg {type, colors, speed, seed, motion, src, ...knobs} drawn on a
// <canvas> as a pure function of (t, seed). Knobs (v0.6): every type takes `cycle`,
// `intensity`, `grain`, `vignette` and `scale` (applied around its draw); `stops`, `angle`,
// `center`, `radius` and `drift` reach the types that place things; a type may have its own.
// A colour is a theme role, a ramp step (`primary.300`, `secondary.N`, `neutral.N`) or CSS. Board-level (defaults.bg) draws one layer under every
// scene; a scene's or canvas's bg draws inside that scene, below its content. Every motion
// is periodic (integer cycles of one period), so a looping board's background loops too.
// `image` and `video` (v0.7) take `fit`, `focal`, `kenburns` and `tint`, placed as the media
// elements do (elements/media.js); a video draws its frame at t since its scene's start
// (the board's: since 0), and kenburns runs over that scene (the board's: the whole board).
//
//   reelspec.bg.types                      -> the type names (same as reelspec.backgrounds)
//   reelspec.bg.mount(board, scenes, total) -> Promise, called by load()
//   reelspec.bg.seek(t)                    -> draws every visible layer at t, called by seek()
//   reelspec.bg.rgb(colour, node)          -> [r, g, b] of a role, ramp step or CSS colour, in the look at node
//   reelspec.register.background(name, {init?, draw, dc?, base?}) -> a plugin's type, drawn
//                                            like the built-ins (see TYPES below)
'use strict';
(() => {
  const R = window.reelspec;
  const SPEEDS = { slow: 0.5, medium: 1, fast: 2 };
  const CYCLE = 16; // seconds of one motion period at speed 1 (slow: 32 s)
  const TOKENS = { ...R.util.THEME_VARS, ground: '--bg', rule: '--line', card: '--panel' };
  const DEFAULT_COLORS = ['bg', 'accent', 'accent2', 'panel'];
  const TAU = Math.PI * 2;

  // OKLCH -> sRGB [r, g, b] 0-255, out-of-gamut chroma bisected away (as palettes.py).
  const STEP_L = { 50: 0.97, 100: 0.93, 200: 0.87, 300: 0.79, 400: 0.71, 500: 0.62, 600: 0.53, 700: 0.45, 800: 0.37, 900: 0.29 };
  const RAMP_OF = { primary: 'accent', secondary: 'accent2', neutral: 'dim' };
  const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const gam = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
  function toLch(c) {
    const [r, g, b] = c.map((v) => lin(v / 255));
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    const A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s;
    const B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s;
    return [Math.hypot(A, B), Math.atan2(B, A)];
  }
  function srgb(L, C, h) {
    const a = C * Math.cos(h), b = C * Math.sin(h);
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3;
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s];
  }
  function fromLch(L, C, h) {
    const ok = (v) => v.every((c) => c >= -1e-4 && c <= 1 + 1e-4);
    let v = srgb(L, C, h);
    if (!ok(v)) {
      let lo = 0, hi = C;
      for (let i = 0; i < 24; i++) { const mid = (lo + hi) / 2; if (ok(srgb(L, mid, h))) lo = mid; else hi = mid; }
      v = srgb(L, lo, h);
    }
    return v.map((c) => Math.round(Math.min(Math.max(gam(Math.max(c, 0)), 0), 1) * 255));
  }
  // `primary.300`: the step's lightness at the hue and chroma of the role behind the source.
  function ramp(name, step) {
    const [C, h] = toLch(rgb(RAMP_OF[name])), L = STEP_L[step];
    return fromLch(L, C * (1 - Math.abs(L - 0.6) * 0.8), h);
  }

  // A colour (theme token, ramp step or CSS colour) as [r, g, b].
  // Roles read from `scope`: the page's theme, or the scene's own while its layer is made or drawn.
  let probe = null, scope = document.documentElement;
  function within(host, fn) { scope = host; try { return fn(); } finally { scope = document.documentElement; } }
  function rgb(c) {
    const step = /^(primary|secondary|neutral)\.(\d+)$/.exec(c);
    if (step && STEP_L[step[2]]) return ramp(step[1], step[2]);
    if (Object.hasOwn(TOKENS, c)) c = getComputedStyle(scope).getPropertyValue(TOKENS[c]).trim() || '#000';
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
  // `angle` in degrees, else the seeded default (radians).
  const angle = (o, dflt) => (typeof o.angle === 'number' ? o.angle * Math.PI / 180 : dflt);
  // `center` (or the type's default), moved along a closed path of size `drift`.
  function centre(o, ph, k, dflt) {
    const [x, y] = o.center || dflt, d = (o.drift || 0) * 0.25, p = TAU * (ph + (k.p || 0));
    return [x + d * Math.sin(p), y + d * Math.sin(2 * p) / 2];
  }
  // A picture placed by fit and focal, zoomed by kenburns at o.prog, then tint [rgb, alpha].
  function picture(g, W, H, im, o, tint) {
    if (im && im.naturalWidth) {
      const z = R.media.zoom(o.kenburns, o.focal, o.prog), [x, y, w, h] = R.media.place(W, H, im.naturalWidth, im.naturalHeight, o.fit, o.focal);
      g.save();
      g.translate((z.o[0] + z.d[0]) * W, (z.o[1] + z.d[1]) * H); g.scale(z.s, z.s); g.translate(-z.o[0] * W, -z.o[1] * H);
      g.drawImage(im, x, y, w, h);
      g.restore();
    }
    if (tint) { g.fillStyle = css(tint[0], tint[1]); g.fillRect(0, 0, W, H); }
  }
  const tintOf = (o) => o.tint && [rgb(RAMP_OF[o.tint.color] || o.tint.color), o.tint.alpha ?? 0.3];

  // Colour stops: `stops` positions, else evenly spaced.
  function ramped(gr, list, stops) {
    list.forEach((c, i) => gr.addColorStop(Math.min(1, Math.max(0, stops?.[i] ?? i / (list.length - 1))), css(c)));
  }

  // Each type: init(r, ctx) -> per-layer constants from the seeded r(); draw(g, W, H, ph, C, k)
  // with ph the phase in periods (ph = 1 is one period), C the colours [base, a1, a2, a3]
  // and k the constants. Only integer multiples of TAU * ph appear, so ph and ph + 1 match.
  const TYPES = {
    solid: { draw(g, W, H, ph, C) { fill(g, W, H, C[0]); } },
    gradient: {
      init: (r) => ({ a: r() * TAU, o: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        const a = angle(o, k.a) + 0.6 * Math.sin(TAU * (ph + k.o)), d = Math.hypot(W, H) / 2, st = o.stops || [0, 0.55, 1];
        const dx = Math.cos(a) * d, dy = Math.sin(a) * d;
        const gr = g.createLinearGradient(W / 2 - dx, H / 2 - dy, W / 2 + dx, H / 2 + dy);
        gr.addColorStop(st[0] ?? 0, css(mix(C[0], C[1], 0.38)));
        gr.addColorStop(st[1] ?? 0.55, css(C[0]));
        gr.addColorStop(st[2] ?? 1, css(mix(C[0], C[2], 0.3)));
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
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const [gx, gy] = o.center || [k.x, k.y];
        glow(g, gx * W, gy * H, Math.max(W, H) * 0.6, C[1], 0.22);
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
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const [px, py] = o.center || [k.x, k.y], cell = Math.min(W, H) / 20, cx = px * W, cy = py * H;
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
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        glow(g, W * 0.5, 0, Math.max(W, H) * 0.7, C[1], 0.12);
        const s = o.strength || 0, top = (i) => (o.level == null ? k[i].y : 1 - o.level * (1 - 0.24 * i));
        k.forEach((w, i) => {
          const c = s ? C[1] : C[1 + (i % 2)], soft = 0.1 + 0.06 * i;
          g.fillStyle = css(mix(C[0], c, soft + s * (0.4 + 0.2 * i - soft)));
          g.beginPath(); g.moveTo(0, H);
          for (let x = 0; x <= W; x += W / 64) {
            g.lineTo(x, H * top(i) + H * 0.045 * Math.sin(TAU * (w.f * x / W + w.k * ph + w.o)) + H * 0.015 * Math.sin(TAU * (3 * x / W - w.k * ph)));
          }
          g.lineTo(W, H); g.closePath(); g.fill();
        });
      },
    },
    stripes: {
      init: (r) => ({ a: (r() < 0.5 ? -1 : 1) * (0.45 + 0.35 * r()), k: r() < 0.5 ? 1 : -1, x: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const w = Math.min(W, H) / 14, d = Math.hypot(W, H);
        g.save(); g.translate(W / 2, H / 2); g.rotate(angle(o, k.a));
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
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, mix(C[0], [0, 0, 0], 0.35));
        const a = TAU * (k.k * ph + k.o), m = Math.max(W, H), [sx, sy] = o.center || [0.5, 0.4];
        glow(g, (sx + 0.3 * Math.sin(a)) * W, (sy + 0.18 * Math.cos(a)) * H, m * (o.radius ?? 0.55), mix(C[0], C[1], 0.5), 0.55);
        glow(g, (0.5 - 0.28 * Math.sin(a + TAU * k.p)) * W, (0.6 - 0.15 * Math.cos(2 * a)) * H, m * 0.35, C[2], 0.16);
        vignette(g, W, H, [0, 0, 0], 0.55);
      },
    },
    image: {
      init: (r) => ({ o: r(), p: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        if (o.fit || o.focal || o.kenburns || o.tint) return picture(g, W, H, img, o, tintOf(o) || [C[0], 0.45]);
        if (img && img.naturalWidth) {
          const a = TAU * (ph + k.o), z = 1.1 + 0.05 * Math.sin(a);
          const s = Math.max(W / img.naturalWidth, H / img.naturalHeight) * z;
          const w = img.naturalWidth * s, h = img.naturalHeight * s;
          g.drawImage(img, (W - w) / 2 + 0.03 * W * Math.sin(a + TAU * k.p), (H - h) / 2 + 0.03 * H * Math.cos(a), w, h);
        }
        g.fillStyle = css(C[0], 0.45); g.fillRect(0, 0, W, H); // tint: text keeps its contrast
      },
    },
    radial: {
      dc: (C) => [mix(C[0], C[1], 0.45), C[0]],
      base: (L) => L[L.length - 1],
      init: (r) => ({ o: r(), p: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        const [x, y] = centre(o, ph, k, [0.5, 0.5]);
        const R0 = (o.radius ?? 0.9) * (Math.hypot(W, H) / 2) * (1 + 0.06 * Math.sin(TAU * (ph + k.o)));
        const gr = g.createRadialGradient(x * W, y * H, 0, x * W, y * H, R0);
        ramped(gr, o.list, o.stops);
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      },
    },
    conic: {
      dc: (C) => [C[0], mix(C[0], C[1], 0.35), mix(C[0], C[2], 0.35)],
      init: (r) => ({ a: r() * TAU, o: r(), p: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        const [x, y] = centre(o, ph, k, [0.5, 0.5]), n = Math.max(1, Math.round(o.repeat || 1));
        const gr = g.createConicGradient(angle(o, k.a) + TAU * ph, x * W, y * H);
        const L = [];
        for (let i = 0; i < n; i++) L.push(...o.list);
        ramped(gr, [...L, o.list[0]], null);
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      },
    },
    duotone: {
      dc: (C) => [mix(C[0], C[1], 0.3), mix(C[0], C[2], 0.3)],
      init: (r) => ({ a: r() * TAU, o: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        const a = angle(o, k.a), d = Math.hypot(W, H) / 2, dx = Math.cos(a) * d, dy = Math.sin(a) * d;
        const b = 0.5 + 0.15 * Math.sin(TAU * (ph + k.o)), w = (o.softness ?? 0.35) / 2;
        const gr = g.createLinearGradient(W / 2 - dx, H / 2 - dy, W / 2 + dx, H / 2 + dy);
        gr.addColorStop(0, css(o.list[0])); gr.addColorStop(Math.max(0, b - w), css(o.list[0]));
        gr.addColorStop(Math.min(1, b + w), css(o.list[1])); gr.addColorStop(1, css(o.list[1]));
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      },
    },
    halftone: {
      init: (r) => ({ a: (r() - 0.5) * 0.8 + Math.PI / 4, o: r(), l: 5 + Math.floor(r() * 4) }),
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const cell = Math.min(W, H) / 22, d = Math.hypot(W, H) / 2, dot = o.dot || 'circle';
        const [cx, cy] = centre(o, ph, k, [0.5, 0.5]);
        g.save(); g.translate(cx * W, cy * H); g.rotate(angle(o, k.a));
        g.fillStyle = css(mix(C[0], C[1], 0.4)); g.strokeStyle = g.fillStyle;
        g.lineWidth = cell * 0.25;
        for (let y = -d - cell; y < d + cell; y += cell) {
          for (let x = -d - cell; x < d + cell; x += cell) {
            const w = 0.5 + 0.5 * Math.sin(TAU * (Math.hypot(x, y) / cell / k.l - ph * 2 + k.o));
            const s = cell * (0.08 + 0.36 * w * (0.4 + 0.6 * (x + d) / (2 * d)));
            g.beginPath();
            if (dot === 'square') g.rect(x - s, y - s, 2 * s, 2 * s);
            else if (dot === 'line') { g.moveTo(x - cell / 2, y); g.lineTo(x + cell / 2, y); g.lineWidth = s * 0.7; g.stroke(); continue; }
            else g.arc(x, y, s, 0, TAU);
            g.fill();
          }
        }
        g.restore();
      },
    },
    contours: {
      init: (r) => [0, 1, 2].map(() => ({ fx: 1 + r() * 3, fy: 1 + r() * 3, k: r() < 0.5 ? 1 : -1, o: r() })),
      draw(g, W, H, ph, C, k, img, o) {
        const w = Math.max(16, Math.round(W / 3)), h = Math.max(1, Math.round(w * H / W));
        const lo = this.lo || (this.lo = document.createElement('canvas'));
        lo.width = w; lo.height = h;
        const lg = lo.getContext('2d'), im = lg.createImageData(w, h);
        const n = o.lines || 12, lw = 0.06 * (o.width || 1), ink = [mix(C[0], C[1], 0.45), mix(C[0], C[2], 0.45)];
        for (let y = 0; y < h; y++) {
          for (let x = 0; x < w; x++) {
            let v = 0;
            for (const q of k) v += Math.sin(TAU * (q.fx * x / w + q.o) + Math.cos(TAU * (q.fy * y / h + q.k * ph)));
            const f = (v / 6 + 0.5) * n, band = Math.floor(f), e = Math.abs(f - band - 0.5);
            const c = mix(C[0], ink[band & 1], Math.max(0, Math.min(1, (e - (0.5 - lw)) / lw * 2)));
            const j = (y * w + x) * 4;
            im.data[j] = c[0]; im.data[j + 1] = c[1]; im.data[j + 2] = c[2]; im.data[j + 3] = 255;
          }
        }
        lg.putImageData(im, 0, 0);
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        g.drawImage(lo, 0, 0, W, H);
      },
    },
    rays: {
      init: (r) => ({ a: r() * TAU, o: r(), p: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const n = 2 * Math.max(2, Math.round((o.count || 16) / 2)), [x, y] = centre(o, ph, k, [0.5, 0.6]);
        const cx = x * W, cy = y * H, R0 = Math.hypot(W, H), a0 = angle(o, k.a) + TAU * ph * 2 / n;
        g.fillStyle = css(mix(C[0], C[1], 0.12));
        for (let i = 0; i < n; i += 2) {
          const a = a0 + TAU * i / n;
          g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, R0, a, a + TAU / n); g.closePath(); g.fill();
        }
        glow(g, cx, cy, Math.min(W, H) * 0.6, C[2], 0.25);
      },
    },
    shapes: {
      init: (r) => Array.from({ length: 64 }, () => ({ x: r(), y: r(), s: 0.03 + 0.06 * r(), k: 1 + Math.floor(r() * 2), r: r() < 0.5 ? 1 : -1, o: r(), c: 1 + Math.floor(r() * 3), q: r() })),
      draw(g, W, H, ph, C, k, img, o) {
        fill(g, W, H, C[0]);
        const kinds = o.kinds && o.kinds.length ? o.kinds : ['circle', 'square', 'triangle', 'ring'];
        const m = Math.min(W, H);
        g.lineWidth = Math.max(1, m / 180);
        for (const p of k.slice(0, o.count || 14)) {
          const kind = kinds[Math.floor(p.q * kinds.length)], s = p.s * m;
          const x = (p.x + 0.03 * Math.sin(TAU * (ph + p.o))) * W, y = (wrap(p.y - p.k * ph) * 1.2 - 0.1) * H;
          g.save(); g.translate(x, y); g.rotate(TAU * (p.r * ph + p.o));
          g.fillStyle = css(C[p.c], 0.2); g.strokeStyle = css(C[p.c], 0.35);
          g.beginPath();
          if (kind === 'square') g.rect(-s / 2, -s / 2, s, s);
          else if (kind === 'triangle') { g.moveTo(0, -s / 1.6); g.lineTo(s / 1.8, s / 3); g.lineTo(-s / 1.8, s / 3); g.closePath(); }
          else if (kind === 'cross') { g.rect(-s / 2, -s / 8, s, s / 4); g.rect(-s / 8, -s / 2, s / 4, s); }
          else g.arc(0, 0, s / 2, 0, TAU);
          if (kind === 'ring') g.stroke(); else g.fill();
          g.restore();
        }
      },
    },
    split: {
      dc: (C) => [C[0], mix(C[0], C[1], 0.25)],
      init: (r) => ({ a: (r() - 0.5) * 0.5, o: r() }),
      draw(g, W, H, ph, C, k, img, o) {
        const a = angle(o, k.a), d = Math.hypot(W, H) / 2, dx = Math.cos(a) * d, dy = Math.sin(a) * d;
        const b = (o.at ?? 0.5) + 0.05 * Math.sin(TAU * (ph + k.o)), w = (o.softness ?? 0.01) / 2;
        const gr = g.createLinearGradient(W / 2 - dx, H / 2 - dy, W / 2 + dx, H / 2 + dy);
        gr.addColorStop(0, css(o.list[0])); gr.addColorStop(Math.min(1, Math.max(0, b - w)), css(o.list[0]));
        gr.addColorStop(Math.min(1, Math.max(0, b + w)), css(o.list[1])); gr.addColorStop(1, css(o.list[1]));
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      },
    },
    video: {
      draw(g, W, H, ph, C, k, frames, o) {
        fill(g, W, H, C[0]);
        picture(g, W, H, frames[R.media.frame(o.src.video, o.local, o.loop)], o, tintOf(o));
      },
    },
  };

  let layers = [];
  let copies = []; // of them, for the canvases with a `blend`

  // One layer: a full-page canvas inside `host` (before `before`), drawn from spec at t;
  // on screen from `start` for `span` seconds (a video's clock and kenburns' progress).
  async function layer(spec, host, before, period, start, span) {
    if (spec === 'plain') spec = { type: 'solid', colors: ['bg'] }; // the theme's flat bg, no glow
    if (typeof spec === 'string') spec = spec.startsWith('data:') ? { type: 'image', src: spec } : { type: 'solid', colors: [spec] };
    const type = TYPES[spec.type];
    if (!type) throw new Error('bg type ' + JSON.stringify(spec.type) + ' is unknown; types: ' + Object.keys(TYPES).join(', '));
    const given = spec.colors || [];
    const C = within(host, () => DEFAULT_COLORS.map((d, i) => rgb(given[i] || d)));
    const list = given.length >= 2 ? within(host, () => given.map((c) => rgb(c))) : type.dc ? type.dc(C) : C.slice(0, 2);
    const speed = typeof spec.speed === 'number' ? spec.speed : SPEEDS[spec.speed || 'slow'];
    let P = CYCLE / speed;
    if (period) P = period / Math.max(1, Math.round(period / P)); // whole cycles over a loop
    const cv = document.createElement('canvas'); cv.dataset.bg = ''; // reelspec.picture() knows when it moves
    const dpr = window.devicePixelRatio || 1;
    cv.width = Math.round(window.innerWidth * dpr); cv.height = Math.round(window.innerHeight * dpr);
    cv.className = 'bg-layer';
    cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;z-index:-1;pointer-events:none';
    host.insertBefore(cv, before);
    let img = null;
    if (spec.type === 'image' && spec.src) { img = new Image(); img.src = spec.src; await img.decode().catch(() => {}); }
    const video = spec.type === 'video' ? spec.src && spec.src.video : null;
    if (spec.type === 'video' && !video) throw new Error('video bg src is not resolved to frames');
    if (video) {
      img = R.clips[video.key].map((f) => { const i = new Image(); i.src = f; return i; });
      await Promise.all(img.map((i) => i.decode().catch(() => {})));
    }
    const k = type.init ? type.init(rng(spec.seed || 0)) : null;
    const still = spec.motion === 'none' || spec.type === 'solid';
    const base = type.base ? type.base(list) : C[0];
    const grain = spec.grain ? noiseTile(spec.seed || 0) : null;
    return {
      cv, base,
      draw(t) {
        const g = cv.getContext('2d'), W = cv.width, H = cv.height, ph = still ? 0 : t / P;
        g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.filter = 'none';
        const cyc = spec.cycle ? (0.5 - 0.5 * Math.cos(TAU * ph)) * spec.cycle : 0;
        const shift = (L, from) => (cyc ? L.map((c, i) => (i < from ? c : mix(c, L[from + ((i - from + 1) % (L.length - from))], cyc))) : L);
        const local = still ? 0 : t - start;
        const o = { ...spec, list: shift(list, 0), local, prog: span > 0 ? local / span : 0 };
        if (video) cv.dataset.frame = R.media.frame(video, local, spec.loop);
        const s = spec.scale || 1, draw = (gg, w, h) => within(host, () => type.draw.call(type, gg, w, h, ph, shift(C, 1), k, img, o));
        if (s > 1) { g.translate(W / 2, H / 2); g.scale(s, s); g.translate(-W / 2, -H / 2); draw(g, W, H); g.setTransform(1, 0, 0, 1, 0, 0); }
        else if (s < 1) tiled(g, W, H, s, draw);
        else draw(g, W, H);
        g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.filter = 'none';
        if (spec.intensity !== undefined && spec.intensity < 1) { g.fillStyle = css(base, 1 - spec.intensity); g.fillRect(0, 0, W, H); }
        if (spec.vignette) vignette(g, W, H, [0, 0, 0], Math.min(1, spec.vignette) * 0.8);
        if (grain) {
          g.globalCompositeOperation = 'overlay'; g.globalAlpha = Math.min(1, spec.grain) * 0.6;
          g.fillStyle = g.createPattern(grain, 'repeat'); g.fillRect(0, 0, W, H);
          g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
        }
      },
    };
  }

  // scale < 1: the pattern drawn small and repeated, mirrored so the tiles meet without seams.
  let tile = null;
  function tiled(g, W, H, s, draw) {
    const w = Math.max(1, Math.round(W * s)), h = Math.max(1, Math.round(H * s));
    tile = tile || document.createElement('canvas');
    tile.width = w; tile.height = h;
    draw(tile.getContext('2d'), w, h);
    for (let j = 0; j * h < H; j++) {
      for (let i = 0; i * w < W; i++) {
        g.setTransform(i % 2 ? -1 : 1, 0, 0, j % 2 ? -1 : 1, (i + (i % 2)) * w, (j + (j % 2)) * h);
        g.drawImage(tile, 0, 0);
      }
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
  }

  // Film grain: a seeded grey noise tile, the same on every frame.
  function noiseTile(seed) {
    const n = 128, cv = document.createElement('canvas');
    cv.width = n; cv.height = n;
    const x = cv.getContext('2d'), im = x.createImageData(n, n), r = rng(seed + 7919);
    for (let i = 0; i < n * n * 4; i += 4) {
      const v = 128 + (r() - 0.5) * 160;
      im.data[i] = v; im.data[i + 1] = v; im.data[i + 2] = v; im.data[i + 3] = 255;
    }
    x.putImageData(im, 0, 0);
    return cv;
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
      const l = await layer(defaults.bg, document.body, document.getElementById('root'), period, 0, total);
      l.cv.style.zIndex = '';
      if (glowEl) glowEl.style.display = 'none';
      document.body.style.backgroundColor = 'rgb(' + l.base.map(Math.round).join(',') + ')'; // contrast checks read it
      layers.push(l);
    }
    for (const sc of scenes) {
      const own = sc.name === 'canvas' && sc.s.bg && typeof sc.s.bg === 'object' ? sc.s.bg : sc.scene.bg;
      if (!own) continue;
      const l = await layer(own, sc.el, sc.el.firstChild, period, sc.start, sc.dur);
      l.el = sc.el;
      sc.el.style.backgroundColor = 'rgb(' + l.base.map(Math.round).join(',') + ')';
      layers.push(l);
    }
    copies = [];
    for (const sc of scenes) {
      const to = sc.el.querySelector('[data-behind]');
      if (to) copies.push(copy(sc, to, glowEl));
    }
  }

  // The background behind a scene, drawn again inside its canvas for the elements that `blend`
  // (canvas.js): what is on the page there, or a picture of the background's own layer.
  function copy(sc, to, glowEl) {
    const from = layers.find((l) => l.el === sc.el) || layers.find((l) => !l.el), base = document.createElement('div');
    base.style.cssText = 'position:absolute;inset:0;overflow:hidden;background:' + (from ? '' : 'var(--bg)');
    to.prepend(base);
    if (!from) { if (glowEl) { const g = base.appendChild(glowEl.cloneNode()); g.style.display = ''; } return () => {}; }
    const cv = base.appendChild(document.createElement('canvas')); cv.dataset.bg = '';
    [cv.width, cv.height] = [from.cv.width, from.cv.height];
    cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%';
    return () => {
      if (sc.el.style.visibility === 'hidden') return;
      const g = cv.getContext('2d');
      g.clearRect(0, 0, cv.width, cv.height);
      g.drawImage(from.cv, 0, 0);
    };
  }

  function seek(t) {
    for (const l of layers) if (!l.el || l.el.style.visibility !== 'hidden') l.draw(t);
    for (const draw of copies) draw();
  }

  R.bg = { get types() { return Object.keys(TYPES); }, mount, seek, rgb: (c, node) => within(node || document.documentElement, () => rgb(c)) };
  R.register.background = (name, def) => { TYPES[name] = def; };
})();
