// title { text, sub? }: a big heading with an optional subtitle.
'use strict';
(() => {
  const { pr, node, read } = reelspec.util;
  // The default layout is larger for a short title on a landscape or square page; a long title
  // or a vertical page keeps base.css's sizes, so what fitted there still fits.
  const WIDE = 1000, SHORT = 90; // layout px; columns, about three lines (a CJK character takes two)
  const columns = (text) => [...String(text)].reduce((n, c) => n + (c >= '\u1100' ? 2 : 1), 0);
  reelspec.define('title', {
    anim: (s) => (s.sub ? 1.3 : 0.9),
    build(s, el, ctx) {
      const h = el.appendChild(read(node('h1', '', s.text, ctx.ptr + '/text')));
      const sb = s.sub ? el.appendChild(read(node('div', 'sub', s.sub, ctx.ptr + '/sub'))) : null;
      if ((!s.layout || s.layout === 'center') && ctx.W >= WIDE && columns(s.text) <= SHORT) {
        h.style.fontSize = 'calc(72px * var(--type-scale, 1))';
        if (sb) sb.style.fontSize = '34px';
      }
      return (t) => {
        const a = pr(t, 0.1, 0.9); h.style.transform = 'translateY(' + (30 * (1 - a)) + 'px)'; h.style.opacity = a;
        if (sb) { const b = pr(t, 0.6, 1.3); sb.style.opacity = b; sb.style.transform = 'translateY(' + (20 * (1 - b)) + 'px)'; }
      };
    },
  });
})();
