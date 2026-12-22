// title { text, sub? }: a big heading with an optional subtitle.
'use strict';
(() => {
  const { pr, node, read } = reelspec.util;
  const WIDE = 1000; // layout px: landscape and square pages; a vertical one keeps base.css's sizes
  reelspec.define('title', {
    anim: (s) => (s.sub ? 1.3 : 0.9),
    build(s, el, ctx) {
      const h = el.appendChild(read(node('h1', '', s.text, ctx.ptr + '/text')));
      const sb = s.sub ? el.appendChild(read(node('div', 'sub', s.sub, ctx.ptr + '/sub'))) : null;
      if ((!s.layout || s.layout === 'center') && ctx.W >= WIDE) { // the default layout alone on a wide page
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
