// stack { items: [{code, lang?, file?} | {result}], title?, every?, cardW?, cardH? }: cards piling up, tilted.
'use strict';
(() => {
  const { pr, rnd, res, codePanel, node } = reelspec.util;
  reelspec.define('stack', {
    anim: (s) => 0.3 + (s.items.length - 1) * (s.every || 0.55) + 0.4,
    build(s, el, ctx) {
      if (s.title) {
        const h = el.appendChild(node('h2', '', s.title, ctx.ptr + '/title'));
        h.style.cssText = 'position:absolute;top:40px;left:0;right:0;z-index:999';
      }
      const per = s.every || 0.55, cw = s.cardW || 580, ch = s.cardH || 380;
      const cards = s.items.map((it, i) => {
        let c;
        if (it.code !== undefined) {
          c = codePanel(it.code, it.lang, it.file || '', cw, ch);
          c._pre.innerHTML = c._lines.slice(0, Math.floor((ch - 60) / 26)).join('\n'); c._pre.style.fontSize = '18px';
        } else c = res(it.result, cw, ch);
        c.classList.add('card'); c.style.zIndex = i + 1; el.appendChild(c);
        const side = i % 2 ? 1 : -1;
        c._rot = rnd(i) * 14 - 7; c._x = side * (170 + rnd(i + 7) * 70); c._y = rnd(i + 3) * 60 - 30;
        return c;
      });
      return (t) => cards.forEach((c, i) => {
        const st = 0.3 + i * per, a = pr(t, st, st + 0.4); c.style.opacity = t < st ? 0 : 1;
        c.style.transform = 'translate(calc(-50% + ' + c._x + 'px), calc(-50% + ' + (c._y + 260 * (1 - a)) + 'px)) rotate(' + (c._rot * a + (1 - a) * c._rot * 3) + 'deg) scale(' + (1.5 - 0.5 * a) + ')';
      });
    },
  });
})();
