// outro { text, sub?, cmd?, url? }: the closing card.
'use strict';
(() => {
  const { pr, node, read } = reelspec.util;
  const parts = (s) => 1 + ['sub', 'cmd', 'url'].filter((k) => s[k]).length;
  reelspec.define('outro', {
    anim: (s) => 0.8 + (parts(s) - 1) * 0.35,
    build(s, el, ctx) {
      el.appendChild(node('h1', '', s.text, ctx.ptr + '/text'));
      if (s.sub) el.appendChild(node('div', 'sub', s.sub, ctx.ptr + '/sub'));
      if (s.cmd) el.appendChild(node('div', 'pill mono', s.cmd, ctx.ptr + '/cmd'));
      if (s.url) el.appendChild(node('div', 'url', s.url, ctx.ptr + '/url'));
      const kids = [...el.children];
      kids.forEach(read);
      return (t) => kids.forEach((k, i) => {
        const a = pr(t, 0.1 + i * 0.35, 0.8 + i * 0.35);
        k.style.opacity = a; k.style.transform = 'translateY(' + (24 * (1 - a)) + 'px) scale(' + (0.96 + 0.04 * a) + ')';
      });
    },
  });
})();
