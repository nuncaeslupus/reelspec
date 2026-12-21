// Fixture plugin page code: a ticket element, a stamp action and a curtain transition.
'use strict';
(() => {
  const R = window.reelspec;
  R.register.element('ticket', {
    size: [320, 120],
    build(node, el) {
      const d = node.appendChild(document.createElement('div'));
      d.className = 'ticket';
      d.textContent = el.text;
      d.style.cssText = 'position:absolute;inset:0;display:flex;align-items:center;justify-content:center;'
        + 'font:700 32px sans-serif;color:#fff;border-radius:12px';
      d.style.background = R.paint(el.fill, 'var(--ac)');
    },
  });
  R.register.action('stamp', { dur: 0.5, apply(st, p) { st.scale *= 1 + 0.2 * Math.sin(Math.PI * p); } });
  R.register.transition('curtain', (e, incoming) => ({
    opacity: 1, transform: '', clip: incoming ? '' : 'inset(0 0 ' + e * 100 + '% 0)',
  }));
})();
