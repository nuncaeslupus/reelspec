// compare { from, to, title?, fromLabel?, toLabel?, caption?, w?, h?, width?, height?, scale?, sweep? }:
// before/after: a divider sweeps across (over `sweep` seconds) and turns "from" into "to" (promo.cjs "morph").
'use strict';
(() => {
  const { svgFit, pr, esc, node, read, heading, caption } = reelspec.util;
  const T0 = 1.4;
  const t1 = (s) => T0 + (s.sweep || 2.0);
  reelspec.define('compare', {
    anim: (s) => t1(s) + (s.caption ? 0.6 : 0),
    build(s, el, ctx) {
      const h = heading(s, el, ctx);
      const { w, h: bh } = reelspec.scale.box(s, ctx, 1000, 550, s.w, s.h);
      const box = el.appendChild(document.createElement('div')); box.className = 'compare';
      box.style.cssText = 'position:relative;width:' + w + 'px;height:' + bh + 'px';
      reelspec.scale.knob(s, box, ctx, w, bh);
      const img = (r) => {
        if (r.src) { const i = new Image(); i.src = r.src; return i; }
        const d = document.createElement('div'); d.style.cssText = 'width:100%;height:100%;overflow:hidden;background:#fff;color:#111';
        if (r.svg) {
          d.innerHTML = r.svg; svgFit(d.querySelector('svg'), 'width:100%;height:100%');
        } else d.innerHTML = r.html || (r.text != null ? '<pre style="color:#111">' + esc(r.text) + '</pre>' : '');
        return d;
      };
      const A = document.createElement('div'); A.appendChild(img(s.from || {}));
      const Bt = document.createElement('div'); Bt.appendChild(img(s.to || {}));
      const dv = node('div', 'div');
      const cl = read(node('div', 'chip l', null, s.fromLabel ? ctx.ptr + '/fromLabel' : null)); cl.textContent = s.fromLabel || '';
      const cr = read(node('div', 'chip r', null, s.toLabel ? ctx.ptr + '/toLabel' : null)); cr.textContent = s.toLabel || '';
      box.append(A, Bt, dv, cl, cr);
      const cap = caption(s, el, ctx), end = t1(s);
      return (t) => {
        if (h) h.style.opacity = pr(t, 0, 0.5);
        box.style.opacity = pr(t, 0, 0.5);
        const x = 1 - pr(t, T0, end); // 1 = all "from", 0 = all "to"; "to" shows right of the divider
        Bt.style.clipPath = 'inset(0 0 0 ' + (x * 100) + '%)'; A.style.clipPath = 'inset(0 ' + ((1 - x) * 100) + '% 0 0)';
        dv.style.left = (x * 100) + '%'; dv.style.opacity = x > 0.003 && x < 0.997 ? 1 : 0;
        cl.style.opacity = x > 0.2 ? 1 : 0; cr.style.opacity = x < 0.8 ? 1 : 0;
        if (cap) cap.style.opacity = pr(t, end, end + 0.6);
      };
    },
  });
})();
