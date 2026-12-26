// light (elements_light.py): one source, whose settings (el._of) make it a sun, a lamp, a beam or
// a window. Two sheets: the dark it leaves round it, and over that what it adds, blended as light.
'use strict';
(() => {
  const R = window.reelspec, { clamp } = R.util, TAU = 2 * Math.PI, RAD = Math.PI / 180;

  // Smooth from 0 to 1 at random, as a flame does.
  function waver(t, seed) {
    const at = (rate, k) => { const u = t * rate, i = Math.floor(u), f = u - i, s = f * f * (3 - 2 * f); return R.texture.draw(seed, i, k) * (1 - s) + R.texture.draw(seed, i + 1, k) * s; };
    return 0.6 * at(5, 1) + 0.4 * at(11, 2);
  }

  R.element('light', {
    span: (el) => (el._of.to ? el._of.start + el._of.dur : 0),
    build(node, el) {
      const o = el._of, seed = el.seed ?? 1, dpr = devicePixelRatio / 2, rgb = R.bg.rgb(o.color).join(','), night = R.bg.rgb(o.night).join(',');
      const sheets = ['normal', 'screen'].map((blend) => {
        const c = node.appendChild(document.createElement('canvas'));
        c.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;mix-blend-mode:' + blend;
        return c;
      });
      const disc = node.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg'));
      disc.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible';
      const face = o.disc ? disc.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'path')) : null;
      if (face) face.style.fill = `rgb(${rgb})`;
      // a round, or a moon with that share of it lit
      const round = (x, y, r) => `M${x} ${y - r}A${r} ${r} 0 0 1 ${x} ${y + r}` + (o.phase == null ? `A${r} ${r} 0 0 1 ${x} ${y - r}` : `A${Math.abs(1 - 2 * o.phase) * r} ${r} 0 0 ${o.phase > 0.5 ? 1 : 0} ${x} ${y - r}`) + 'Z';

      // What is lit, full where it is bright: the same for the light and for the hole in the dark.
      function lit(g, x, y, w, h, t, paint) {
        if (o.panes) {
          const [cols, rows] = o.panes, [pw, ph] = o.size, bar = Math.min(pw / cols, ph / rows) * 0.12;
          g.filter = `blur(${o.soft * 40 * dpr}px)`;
          g.transform(1, 0, Math.tan(o.angle * RAD), 1, x, y);
          g.fillStyle = paint(1);
          for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++) g.fillRect(-pw / 2 + (c * pw) / cols + bar / 2, -ph / 2 + (r * ph) / rows + bar / 2, pw / cols - bar, ph / rows - bar);
          return;
        }
        const fall = g.createRadialGradient(x, y, 0, x, y, o.reach);
        for (let k = 0; k <= 8; k++) fall.addColorStop(k / 8, paint((1 - k / 8) ** (1 + 2 * o.soft)));
        g.fillStyle = fall;
        if (o.spread >= 360) { g.fillRect(0, 0, w, h); return; }
        const way = (o.angle + o.turn * t) * RAD, layers = 8; // each wider and fainter: a soft edge
        g.globalAlpha /= layers;
        for (let k = 0; k < layers; k++) {
          const half = (o.spread / 2) * RAD * (1 - o.soft * 0.6 + (o.soft * 1.2 * k) / (layers - 1));
          g.beginPath(); g.moveTo(x, y); g.arc(x, y, o.reach, way - half, way + half); g.closePath(); g.fill();
        }
      }
      let last = null;
      const still = !o.flicker && !o.turn && !o.rays && !o.to;
      return {
        update(st, t) {
          const [w, h] = st.size ? R.tween.size(st.size, [node.offsetWidth, node.offsetHeight]) : [node.offsetWidth, node.offsetHeight];
          const key = [w, h, still ? 0 : t].join(' ');
          if (key === last || !(w > 0 && h > 0)) return;
          last = key;
          const q = o.to ? R.tween.ease(o.ease)(clamp((t - o.start) / Math.max(o.dur, 1e-6))) : 0;
          const [x, y] = o.place.map((v, k) => (v + (o.to ? o.to[k] - v : 0) * q) * [w, h][k]);
          const power = o.amount * (1 - o.flicker * waver(t, seed));
          const pens = sheets.map((c) => {
            c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); // half as fine: it is soft
            const g = c.getContext('2d');
            g.setTransform(dpr, 0, 0, dpr, 0, 0);
            return g;
          });
          if (o.dark) {
            const g = pens[0];
            g.fillStyle = `rgba(${night},${o.dark})`; g.fillRect(0, 0, w, h);
            g.globalCompositeOperation = 'destination-out'; g.globalAlpha = 1 - o.flicker * waver(t, seed);
            lit(g, x, y, w, h, t, (a) => `rgba(0,0,0,${a})`);
          }
          const g = pens[1];
          g.globalAlpha = power;
          if (o.rays) {
            const beam = g.createRadialGradient(x, y, o.disc, x, y, o.reach);
            beam.addColorStop(0, `rgba(${rgb},0.4)`); beam.addColorStop(1, `rgba(${rgb},0)`);
            g.fillStyle = beam;
            for (let k = 0; k < o.rays; k++) {
              const a = (TAU * k) / o.rays + t * 0.06, half = (Math.PI / o.rays) * (0.35 + 0.35 * R.texture.draw(seed, k));
              g.beginPath(); g.moveTo(x, y); g.arc(x, y, o.reach, a - half, a + half); g.closePath(); g.fill();
            }
          }
          lit(g, x, y, w, h, t, (a) => `rgba(${rgb},${a})`);
          if (face) face.setAttribute('d', round(x, y, o.disc));
        },
      };
    },
  });
})();
