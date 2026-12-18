// People and voice elements (elements_people.py), drawn from st.props and t alone.
'use strict';
(() => {
  const R = window.reelspec;
  const { rnd } = R.util;

  // --- voice (v0.5 T14): waveform, ripple ---
  // waveform: bar i's height share = FLOOR + level x (1 - FLOOR) x envelope(i) x a(i, t),
  // a(i, t) two sines with seeded rates and phases, so level 0 draws flat bars at FLOOR.
  // ripple: ring i's phase = (t / period + i / rings) mod 1; radius grows and opacity fades with it.
  const SVGNS = 'http://www.w3.org/2000/svg';
  const FLOOR = 0.1;
  const wave = (i, n, t) => {
    const env = 0.55 + 0.45 * Math.sin(Math.PI * (i + 0.5) / n);
    const a = 0.5 + 0.25 * Math.sin(2 * Math.PI * ((1.2 + 1.6 * rnd(i + 1)) * t + rnd(i + 101)))
      + 0.25 * Math.sin(2 * Math.PI * ((2.7 + 2.1 * rnd(i + 201)) * t + rnd(i + 301)));
    return env * a;
  };
  R.element('waveform', {
    size: [240, 64],
    build(node, el) {
      const n = el.bars || 24;
      node.style.cssText += ';display:flex;align-items:center;justify-content:space-between;gap:' + (n > 48 ? 1 : 3) + 'px';
      const bars = Array.from({ length: n }, () => {
        const b = node.appendChild(document.createElement('div'));
        b.dataset.bar = '';
        b.style.cssText = 'flex:1 1 0;border-radius:999px;min-width:1px';
        return b;
      });
      return {
        update(st, t) {
          const level = st.props.level != null ? st.props.level : 0.6, color = R.paint(st.props.color, 'var(--ac)');
          bars.forEach((b, i) => {
            b.style.height = (FLOOR + level * (1 - FLOOR) * wave(i, n, t)) * 100 + '%';
            b.style.background = color;
          });
        },
      };
    },
  });

  R.element('ripple', {
    size: [160, 160],
    build(node, el) {
      const n = el.rings || 3, period = el.period || 1.5;
      const g = node.appendChild(document.createElementNS(SVGNS, 'svg'));
      g.setAttribute('viewBox', '0 0 100 100');
      g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const rings = Array.from({ length: n }, () => {
        const c = g.appendChild(document.createElementNS(SVGNS, 'circle'));
        c.setAttribute('cx', '50'); c.setAttribute('cy', '50'); c.setAttribute('fill', 'none'); c.setAttribute('stroke-width', '2');
        return c;
      });
      return {
        update(st, t) {
          const color = R.paint(st.props.color, 'var(--ac)');
          rings.forEach((c, i) => {
            const k = ((t / period + i / n) % 1 + 1) % 1;
            c.setAttribute('r', String(4 + 46 * k));
            c.style.stroke = color;
            c.style.opacity = String(1 - k);
          });
        },
      };
    },
  });
})();
