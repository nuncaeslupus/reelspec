// gallery { items: [result | {result, label?, caption?}], title?, cols?, ratio?, zoomIn?, every?, caption?, bigW?, bigH? }:
// a grid of results popping in; with zoomIn each opens large with its name, then flies to its cell.
'use strict';
(() => {
  const { pr, res, node, read, heading, caption } = reelspec.util;
  const per = (s) => s.every || (s.zoomIn ? 0.85 : 0.12);
  reelspec.define('gallery', {
    anim: (s) => 1 + s.items.length * per(s),
    build(s, el, ctx) {
      const { W, H } = ctx;
      heading(s, el, ctx);
      const cols = s.cols || 4, cw = (W - 112 - (cols - 1) * 18) / cols, rows = Math.ceil(s.items.length / cols);
      const lab = s.items.some((i) => i.label) ? 30 : 0;
      const ch = Math.min(cw * (s.ratio || 0.66), (H - (s.title ? 190 : 110) - (s.caption ? 50 : 0) - (rows - 1) * 18) / rows - lab);
      const g = el.appendChild(document.createElement('div'));
      g.style.cssText = 'display:grid;gap:18px;grid-template-columns:repeat(' + cols + ',' + cw + 'px)';
      const cells = s.items.map((it, i) => {
        const w = g.appendChild(document.createElement('div'));
        w.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:8px;position:relative';
        w.appendChild(res(it.result, cw, ch));
        if (it.label) { const l = w.appendChild(read(node('div', 'mono', null, ctx.ptr + '/items/' + i + '/label'))); l.style.cssText = 'font-size:18px;color:var(--dim)'; l.textContent = it.label; }
        return w;
      });
      const cap = caption(s, el, ctx), p = per(s);
      if (!s.zoomIn) {
        return (t) => {
          cells.forEach((c, i) => { const a = pr(t, 0.3 + i * p, 0.7 + i * p); c.style.opacity = a; c.style.transform = 'scale(' + (0.8 + 0.2 * a) + ')'; });
          if (cap) cap.style.opacity = pr(t, 0.5 + cells.length * p, 1 + cells.length * p);
        };
      }
      const big = el.appendChild(node('div', 'mono'));
      big.style.cssText = 'position:absolute;left:0;right:0;text-align:center;font-size:34px;font-weight:700;color:var(--ac2);z-index:99';
      let geo = [];
      const upd = (t) => {
        let cur = -1;
        cells.forEach((c, i) => {
          const gi = geo[i], st = 0.3 + i * p, a = pr(t, st, st + 0.25), f = pr(t, st + 0.6, st + 0.95);
          const l = c.children[1];
          if (t < st) { c.style.opacity = 0; if (l) l.style.opacity = 0; return; }
          const sc = gi.S * (0.85 + 0.15 * a) * (1 - f) + f;
          c.style.opacity = a; c.style.zIndex = f < 1 ? 10 : 1;
          c.style.transform = 'translate(' + gi.dx * (1 - f) + 'px,' + gi.dy * (1 - f) + 'px) scale(' + sc + ')';
          if (l) l.style.opacity = f;
          if (t < st + 0.95) cur = i;
        });
        if (cur >= 0) {
          const gi = geo[cur], st = 0.3 + cur * p;
          big.textContent = s.items[cur].label || ''; big.style.top = (H / 2 + 15 + gi.h * gi.S / 2 + 14) + 'px';
          big.style.opacity = Math.min(pr(t, st + 0.05, st + 0.3), 1 - pr(t, st + 0.5, st + 0.7));
        } else big.style.opacity = 0;
        if (cap) cap.style.opacity = pr(t, 0.5 + cells.length * p, 1 + cells.length * p);
      };
      // Read each cell's resting geometry once, at load, so a frame never depends on the previous one.
      upd.layout = () => {
        const sr = el.getBoundingClientRect(), z = ctx.zoom || 1; // rects: page px; W, H: the scene's
        geo = cells.map((c) => {
          c.style.transform = 'none';
          const q = c.firstChild.getBoundingClientRect();
          const r = { left: q.left / z, top: q.top / z, width: q.width / z, height: q.height / z };
          const S = Math.min((s.bigW || 720) / r.width, (s.bigH || 380) / r.height);
          return { dx: W / 2 - (r.left - sr.left / z + r.width / 2), dy: H / 2 + 15 - (r.top - sr.top / z + r.height / 2), S, h: r.height };
        });
      };
      return upd;
    },
  });
})();
