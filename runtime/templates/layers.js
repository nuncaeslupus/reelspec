// layers { items: [{label, result, note?, h?}], title?, cardW?, step?, every?, caption? }: sheets stacking, each with a tab label.
'use strict';
(() => {
  const { pr, res, node, read, heading, caption } = reelspec.util;
  const st = (s, i) => 0.4 + i * (s.every || 1.6);
  reelspec.define('layers', {
    anim: (s) => st(s, s.items.length - 1) + (s.caption ? 1.8 : 0.8),
    build(s, el, ctx) {
      el.style.justifyContent = 'flex-start';
      heading(s, el, ctx);
      const n = s.items.length, cw = s.cardW || 860, step = s.step || 40, hmax = Math.max(...s.items.map((i) => i.h || 300));
      const stage = el.appendChild(document.createElement('div'));
      stage.style.cssText = 'position:relative;width:' + cw + 'px;height:' + (hmax + n * step + 16) + 'px;margin-top:44px';
      const note = el.appendChild(document.createElement('div'));
      note.style.cssText = 'position:relative;height:40px;width:100%;margin-top:14px';
      const cards = s.items.map((it, i) => {
        const c = stage.appendChild(document.createElement('div'));
        c.style.cssText = 'position:absolute;left:0;top:' + ((n - 1) * step) + 'px;width:' + cw + 'px;background:#fff;border-radius:14px;padding-top:' + step + 'px;box-shadow:0 18px 50px var(--shadow,rgba(0,0,0,.45))';
        const tab = c.appendChild(read(node('div', 'mono', null, ctx.ptr + '/items/' + i + '/label'))); tab.textContent = it.label || '';
        tab.style.cssText = 'position:absolute;top:-38px;left:' + (18 + i * 130) + 'px;height:38px;padding:0 18px;line-height:38px;font-size:24px;font-weight:700;border-radius:12px 12px 0 0;background:var(--ac);color:var(--bg)';
        const rb = c.appendChild(res(it.result, cw, it.h || 300)); rb.style.boxShadow = 'none'; rb.style.borderRadius = '0 0 14px 14px';
        const nt = note.appendChild(read(node('div', '', it.note || '', it.note ? ctx.ptr + '/items/' + i + '/note' : null)));
        nt.style.cssText = 'position:absolute;left:0;right:0;text-align:center;font-size:25px;color:var(--ink)';
        return { c, nt };
      });
      const cap = caption(s, el, ctx);
      return (t) => {
        cards.forEach((k, i) => {
          const a = pr(t, st(s, i), st(s, i) + 0.6);
          let up = 0; for (let j = i + 1; j < n; j++) up += pr(t, st(s, j), st(s, j) + 0.6);
          k.c.style.opacity = t < st(s, i) ? 0 : Math.min(1, a * 1.6);
          k.c.style.transform = 'translate(' + (70 * (1 - a)) + 'px,' + (50 * (1 - a) - up * step) + 'px)';
          k.nt.style.opacity = pr(t, st(s, i) + 0.3, st(s, i) + 0.8) * (i < n - 1 ? 1 - pr(t, st(s, i + 1), st(s, i + 1) + 0.4) : 1);
        });
        if (cap) cap.style.opacity = pr(t, st(s, n - 1) + 1.2, st(s, n - 1) + 1.8);
      };
    },
  });
})();
