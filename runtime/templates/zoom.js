// zoom { a, b, title?, labelA?, labelB?, aspect?, focus?: [x, y], max?, caption? }:
// two renderings of one picture side by side, zooming into the same point.
'use strict';
(() => {
  const { svgFit, clamp, pr, esc, node, heading, caption } = reelspec.util;
  reelspec.define('zoom', {
    anim: () => 6.0,
    build(s, el, ctx) {
      heading(s, el, ctx);
      const row = el.appendChild(document.createElement('div')); row.style.cssText = 'display:flex;gap:36px;justify-content:center';
      const asp = s.aspect || 1, avail = ctx.H - (s.title ? 190 : 110) - (s.caption ? 50 : 0);
      const pw = Math.min((ctx.W - 112 - 36) / 2, avail * asp), ph = pw / asp;
      const [fx, fy] = s.focus || [0.5, 0.5], zmax = s.max || 12;
      const mk = (r, label, key) => {
        const col = row.appendChild(document.createElement('div')); col.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:10px';
        const f = col.appendChild(document.createElement('div')); f.className = 'result'; f.style.cssText = 'width:' + pw + 'px;height:' + ph + 'px';
        const inner = f.appendChild(document.createElement('div'));
        inner.style.cssText = 'width:100%;height:100%;transform-origin:' + (fx * 100) + '% ' + (fy * 100) + '%;background:#fff';
        if (r.svg) {
          inner.innerHTML = r.svg; svgFit(inner.querySelector('svg'), 'display:block;width:100%;height:100%');
        } else if (r.src) {
          const i = new Image(); i.src = r.src; i.style.cssText = 'display:block;width:100%;height:100%;object-fit:fill'; inner.appendChild(i);
        } else if (r.html != null) inner.innerHTML = r.html;
        const l = col.appendChild(node('div', 'mono', null, label ? ctx.ptr + '/' + key : null)); l.style.cssText = 'font-size:22px;color:var(--dim)';
        return { inner, l };
      };
      const A = mk(s.a || {}, s.labelA, 'labelA'), Bp = mk(s.b || {}, s.labelB, 'labelB');
      const cap = caption(s, el, ctx);
      // the zoom ends TAIL s before the scene does (a shorter tail when paced: reveal holds less)
      const t0 = 0.8, t1 = Math.max(t0 + 1, ctx.dur - (ctx.pace === 'reveal' ? 1.2 : 2.2));
      return (t) => {
        const p = clamp((t - t0) / (t1 - t0)), e = p * p * (3 - 2 * p), z = Math.exp(Math.log(zmax) * e);
        A.inner.style.transform = Bp.inner.style.transform = 'scale(' + z + ')';
        A.l.style.opacity = Bp.l.style.opacity = pr(t, t0, t0 + 0.4);
        const zl = p > 0 ? ' <b style="color:var(--ac)">' + (z < 10 ? z.toFixed(1) : Math.round(z)) + 'x</b>' : '';
        A.l.innerHTML = esc(s.labelA || '') + zl;
        Bp.l.innerHTML = esc(s.labelB || '') + zl.replace('--ac)', '--ac2)');
        if (cap) cap.style.opacity = pr(t, t1 + 0.2, t1 + 0.8);
      };
    },
  });
})();
