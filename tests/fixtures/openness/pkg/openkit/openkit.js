// Fixture pip package page code: the seal element, the sway action and the starfield
// background (drawn as a pure function of the phase, like the built-in types).
'use strict';
(() => {
  const R = window.reelspec;
  R.register.element('seal', {
    size: [160, 160],
    build(node, el) {
      const d = node.appendChild(document.createElement('div'));
      d.className = 'seal';
      d.textContent = el.text;
      d.style.cssText = 'position:absolute;inset:0;display:flex;align-items:center;justify-content:center;'
        + 'border-radius:50%;font:700 36px sans-serif;color:#fff;background:var(--ac)';
    },
  });
  R.register.action('sway', { dur: 0.6, apply(st, p) { st.rotate += 8 * Math.sin(2 * Math.PI * p); } });
  R.register.background('starfield', {
    draw(g, W, H, ph, C) {
      g.fillStyle = 'rgb(' + C[0].map(Math.round).join(',') + ')';
      g.fillRect(0, 0, W, H);
      g.fillStyle = 'rgb(' + C[1].map(Math.round).join(',') + ')';
      for (let i = 0; i < 24; i++) {
        const x = ((i * 0.618) % 1) * W, y = ((i * 0.377) % 1) * H;
        const r = 3 + 3 * (0.5 + 0.5 * Math.sin(2 * Math.PI * (ph + i / 24)));
        g.fillRect(x - r, y - r, 2 * r, 2 * r);
      }
    },
  });
})();
