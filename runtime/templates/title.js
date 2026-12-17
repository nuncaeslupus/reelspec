// title { text, sub? }: a big heading with an optional subtitle.
'use strict';
(() => {
  const { pr, node } = reelspec.util;
  reelspec.define('title', {
    anim: (s) => (s.sub ? 1.3 : 0.9),
    build(s, el, ctx) {
      const h = el.appendChild(node('h1', '', s.text, ctx.ptr + '/text'));
      const sb = s.sub ? el.appendChild(node('div', 'sub', s.sub, ctx.ptr + '/sub')) : null;
      return (t) => {
        const a = pr(t, 0.1, 0.9); h.style.transform = 'translateY(' + (30 * (1 - a)) + 'px)'; h.style.opacity = a;
        if (sb) { const b = pr(t, 0.6, 1.3); sb.style.opacity = b; sb.style.transform = 'translateY(' + (20 * (1 - b)) + 'px)'; }
      };
    },
  });
})();
