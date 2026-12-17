// board { data: {columns, steps, cards: [{id, title, stages, blocked?}]}, title?, every?, caption? }:
// a task board; cards move between columns, one step at a time.
'use strict';
(() => {
  const { pr, esc, node, read, heading, caption } = reelspec.util;
  const T0 = 0.9;
  reelspec.define('board', {
    anim: (s) => T0 + (s.every || 1.2) * (s.data.steps.length - 1) + 1.3,
    build(s, el, ctx) {
      const { W } = ctx, D = s.data, n = D.steps.length, nc = D.columns.length;
      heading(s, el, ctx);
      const cw = Math.floor((W - 112 - (nc - 1) * 22) / nc), ch = 112, gap = 10, bh = 3 * (ch + gap) + 56;
      const bd = el.appendChild(document.createElement('div')); bd.style.cssText = 'position:relative;width:' + (W - 112) + 'px;height:' + bh + 'px';
      D.columns.forEach((c, i) => {
        const k = bd.appendChild(document.createElement('div'));
        k.style.cssText = 'position:absolute;top:0;height:' + bh + 'px;left:' + (i * (cw + 22)) + 'px;width:' + cw + 'px;border-radius:16px;background:rgba(255,255,255,.04);border:1px solid var(--line,rgba(255,255,255,.1))';
        const hd = k.appendChild(read(node('div', '', c, ctx.ptr + '/data/columns/' + i)));
        hd.style.cssText = 'text-align:center;font-size:24px;font-weight:700;padding-top:12px;color:' + (i === nc - 1 ? 'var(--ac2)' : 'var(--dim)');
      });
      const cards = D.cards.map((c, i) => {
        const d = bd.appendChild(document.createElement('div'));
        d.style.cssText = 'position:absolute;width:' + (cw - 28) + 'px;height:' + ch + 'px;border-radius:12px;padding:12px 16px;background:var(--panel);border:2px solid var(--line,rgba(255,255,255,.14));box-shadow:0 8px 24px var(--shadow,rgba(0,0,0,.4))';
        d.appendChild(read(node('div', '', c.title, ctx.ptr + '/data/cards/' + i + '/title'))).style.cssText = 'font-size:24px;font-weight:600;line-height:1.2';
        const sub = d.appendChild(node('div', 'mono')); sub.style.cssText = 'font-size:18px;color:var(--dim);margin-top:8px';
        return { d, sub };
      });
      const lab = el.appendChild(node('div', 'mono'));
      lab.style.cssText = 'margin-top:22px;height:44px;font-size:30px;font-weight:700;color:var(--ac2);text-align:center';
      const cap = caption(s, el, ctx);
      // a revealed caption keeps the steps at their own pace: it shows after them, so steps
      // stretched to dur would move it with the dur its reading time sets
      const per = s.every || (ctx.pace === 'reveal' && s.caption ? 1.2 : Math.max(0.5, (ctx.dur - T0 - 1.3) / Math.max(1, n - 1)));
      const col = (i, k) => D.columns.indexOf(D.cards[i].stages[Math.min(k, D.cards[i].stages.length - 1)]);
      const R = D.steps.map((_, k) => { const cnt = D.columns.map(() => 0), r = {}; D.cards.forEach((c, i) => { r[i] = cnt[Math.max(0, col(i, k))]++; }); return r; });
      const pos = (i, k) => ({ x: Math.max(0, col(i, k)) * (cw + 22) + 14, y: 52 + R[k][i] * (ch + gap) });
      return (t) => {
        const f = (t - T0) / per, k = Math.max(0, Math.min(n - 1, Math.floor(f))), fr = t < T0 || k >= n - 1 ? 0 : pr(f - k, 0, 0.55);
        const k2 = Math.min(n - 1, k + 1), kk = fr > 0.5 ? k2 : k;
        cards.forEach((o, i) => {
          const a = pos(i, k), b = pos(i, k2), x = a.x + (b.x - a.x) * fr, y = a.y + (b.y - a.y) * fr;
          const done = col(i, kk) === nc - 1, bl = (D.cards[i].blocked || [])[kk] || '';
          const lift = a.x !== b.x ? Math.sin(Math.PI * fr) * 10 : 0;
          o.d.style.transform = 'translate(' + x + 'px,' + (y - lift) + 'px)';
          o.d.style.opacity = pr(t, 0.1 + i * 0.15, 0.6 + i * 0.15) * (bl ? 0.6 : 1);
          o.d.style.borderColor = done ? 'var(--ac2)' : (bl ? 'var(--line,rgba(255,255,255,.14))' : 'var(--ac)');
          o.sub.innerHTML = bl ? '<span style="color:var(--n)">blocked by ' + esc(bl) + '</span>' : esc(D.cards[i].id) + (done ? ' <span style="color:var(--ac2)">✓ merged</span>' : '');
        });
        const cur = t < T0 ? -1 : Math.min(n - 1, Math.floor(f + 0.45));
        lab.textContent = cur >= 0 ? D.steps[cur] : ''; lab.style.opacity = t < T0 ? 0 : 1;
        if (cap) cap.style.opacity = pr(t, T0 + per * (n - 1) + 0.6, T0 + per * (n - 1) + 1.2);
      };
    },
  });
})();
