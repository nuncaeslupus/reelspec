// light (elements_light.py): one source, whose settings (el._of) make it a sun, a lamp, a beam or
// a window: one sheet with the light and, past its reach, the dark. What has no face is blended
// as light on what is under it (`hard-light` darkens below the middle grey and brightens above
// it), so the two never share a place: a mix of both would be a grey that does neither, and cut
// the light short. A sun or a moon is painted, as its face has a colour of its own.
'use strict';
(() => {
  const R = window.reelspec, { clamp } = R.util, TAU = 2 * Math.PI, RAD = Math.PI / 180;

  // Smooth from 0 to 1 at random, as a flame does.
  function waver(t, seed) {
    const at = (rate, k) => { const u = t * rate, i = Math.floor(u), f = u - i, s = f * f * (3 - 2 * f); return R.texture.draw(seed, i, k) * (1 - s) + R.texture.draw(seed, i + 1, k) * s; };
    return 0.6 * at(5, 1) + 0.4 * at(11, 2);
  }

  const ease = (u) => { const v = clamp(u); return v * v * (3 - 2 * v); };

  R.element('light', {
    span: (el) => (el._of.to ? el._of.start + el._of.dur : 0),
    build(node, el) {
      const o = el._of, seed = el.seed ?? 1, dpr = devicePixelRatio / 2, rgb = R.bg.rgb(o.color, node).join(',');
      const lights = o.blended, sheet = node.appendChild(document.createElement('canvas'));
      sheet.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%';
      const as = (c, to) => R.bg.rgb(c, node).map((v) => Math.round(lights ? to(v) : v)).join(',');
      const shine = as(o.color, (v) => Math.max(127.5, 51 + 0.8 * v)), night = as(o.night, (v) => v / 2); // what the colour lacks stays as it is
      const disc = node.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg'));
      disc.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible';
      const face = o.disc ? disc.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'path')) : null;
      if (face) face.style.fill = `rgb(${rgb})`;
      // a round, or a moon with that share of it lit
      const round = (x, y, r) => `M${x} ${y - r}A${r} ${r} 0 0 1 ${x} ${y + r}` + (o.phase == null ? `A${r} ${r} 0 0 1 ${x} ${y - r}` : `A${Math.abs(1 - 2 * o.phase) * r} ${r} 0 0 ${o.phase > 0.5 ? 1 : 0} ${x} ${y - r}`) + 'Z';

      // Where the light falls, full where it is bright. With `hole`, almost all it reaches and a soft edge
      // outside of that: what the dark leaves free.
      const mask = document.createElement('canvas');
      function lit(x, y, w, h, t, hole) {
        mask.width = sheet.width; mask.height = sheet.height;
        const g = mask.getContext('2d');
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        if (o.panes) {
          const [cols, rows] = o.panes, [pw, ph] = o.size, bar = Math.min(pw / cols, ph / rows) * 0.12;
          g.filter = `blur(${o.soft * 40 * dpr}px)`;
          g.transform(1, 0, Math.tan(o.angle * RAD), 1, x, y);
          g.fillStyle = `rgb(${shine})`;
          for (let n = hole ? 6 : 1; n--;) for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++) g.fillRect(-pw / 2 + (c * pw) / cols + bar / 2, -ph / 2 + (r * ph) / rows + bar / 2, pw / cols - bar, ph / rows - bar);
          return mask;
        }
        const far = hole ? o.reach * 1.35 : o.reach, fall = g.createRadialGradient(x, y, 0, x, y, far);
        for (let k = 0; k <= 12; k++) fall.addColorStop(k / 12, `rgba(${shine},${hole ? 1 - ease((k / 12 - 2 / 3) * 3) : (1 - k / 12) ** (1 + 2 * o.soft)})`);
        g.fillStyle = fall; g.fillRect(0, 0, w, h);
        if (o.spread >= 360) return mask;
        // Only the cone stays, from full inside its edge to nothing outside: one pass, so no steps show.
        const way = (o.angle + o.turn * t) * RAD, half = o.spread / 720, edge = half * o.soft * 0.6;
        const full = Math.min(0.498, hole ? half + edge : half - edge), wide = Math.min(0.5, hole ? full + half * 0.2 + edge : half + edge + 1e-3);
        const cone = g.createConicGradient(way - Math.PI, x, y);
        for (const [at, a] of [[0.5 - wide, 0], [0.5 - full, 1], [0.5 + full, 1], [0.5 + wide, 0]]) cone.addColorStop(clamp(at), `rgba(0,0,0,${a})`);
        g.globalCompositeOperation = 'destination-in'; g.fillStyle = cone; g.fillRect(0, 0, w, h);
        return mask;
      }
      let last = null;
      const still = !o.flicker && !o.turn && !o.rays && !o.shafts && !o.to;
      return {
        update(st, t) {
          const [w, h] = st.size ? R.tween.size(st.size, [node.offsetWidth, node.offsetHeight]) : [node.offsetWidth, node.offsetHeight];
          const key = [w, h, still ? 0 : t].join(' ');
          if (key === last || !(w > 0 && h > 0)) return;
          last = key;
          const q = o.to ? R.tween.ease(o.ease)(clamp((t - o.start) / Math.max(o.dur, 1e-6))) : 0;
          const [x, y] = o.place.map((v, k) => (v + (o.to ? o.to[k] - v : 0) * q) * [w, h][k]);
          node._lit = { x, y }; // where shadows look for it (finish.js)
          const power = o.amount * (1 - o.flicker * waver(t, seed));
          [sheet.width, sheet.height] = [w, h].map((v) => Math.max(1, Math.round(v * dpr))); // half as fine: it is soft
          const g = sheet.getContext('2d');
          g.setTransform(dpr, 0, 0, dpr, 0, 0);
          if (o.dark) {
            g.fillStyle = `rgba(${night},${o.dark})`; g.fillRect(0, 0, w, h);
            g.save();
            g.globalCompositeOperation = 'destination-out';
            g.drawImage(lit(x, y, w, h, t, true), 0, 0, w, h);
            g.restore();
          }
          g.globalAlpha = power;
          if (o.rays) {
            const beam = g.createRadialGradient(x, y, o.disc, x, y, o.reach);
            beam.addColorStop(0, `rgba(${shine},0.4)`); beam.addColorStop(1, `rgba(${shine},0)`);
            g.fillStyle = beam;
            for (let k = 0; k < o.rays; k++) {
              const a = (TAU * k) / o.rays + t * 0.06, half = (Math.PI / o.rays) * (0.35 + 0.35 * R.texture.draw(seed, k));
              g.beginPath(); g.moveTo(x, y); g.arc(x, y, o.reach, a - half, a + half); g.closePath(); g.fill();
            }
          }
          if (o.shafts) { // from the surface down, each swaying and fading at its own pace
            g.save();
            g.filter = `blur(${10 * o.soft * dpr * 2}px)`;
            for (let k = 0; k < o.shafts; k++) {
              const r = (i) => R.texture.draw(seed, k, i), wide = (w / o.shafts) * (0.2 + 0.45 * r(1)), x0 = w * (-0.05 + (1.1 * (k + 0.2 + 0.6 * r(2))) / o.shafts);
              const a = (Math.max(30, Math.min(150, o.angle)) + 9 * (r(3) - 0.5) + 2.5 * Math.sin(t * (0.35 + 0.3 * r(4)) + TAU * r(5))) * RAD, far = o.reach * (0.65 + 0.35 * r(6)), dx = far * Math.cos(a) / Math.sin(a);
              const down = g.createLinearGradient(0, y, 0, y + far), on = 0.3 + 0.7 * (0.5 + 0.5 * Math.sin(t * (0.5 + 0.6 * r(7)) + TAU * r(8)));
              for (const [at, v] of [[0, 0.75], [0.4, 0.36], [1, 0]]) down.addColorStop(at, `rgba(${shine},${v * on})`);
              g.fillStyle = down;
              g.beginPath(); g.moveTo(x0, y - 30); g.lineTo(x0 + wide, y - 30); g.lineTo(x0 + wide * 1.9 + dx, y + far); g.lineTo(x0 - wide * 0.6 + dx, y + far); g.closePath(); g.fill();
            }
            g.restore();
          } else g.drawImage(lit(x, y, w, h, t), 0, 0, w, h);
          if (face) face.setAttribute('d', round(x, y, o.disc));
        },
      };
    },
  });
})();
