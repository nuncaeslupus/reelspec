// split { code, result, title?, file?, lang?, cmd?, resultW?, resultH?, codeW?, fontSize?, typeDur?, wrap?, caption?, width?, height?, scale? }:
// source typed on the left, an optional command run under it, the result slides in on the right
// (from the left in `layout: right`, where the code panel is on the right). On a vertical page
// the result sits under the code. width/height size the row of both.
'use strict';
(() => {
  const { clamp, pr, esc, res, codePanel, heading, caption } = reelspec.util;
  const times = (s) => {
    const t0 = 0.3, t1 = t0 + (s.typeDur || 1.6), tc = t1 + 0.2, tcEnd = tc + (s.cmd ? s.cmd.length / 40 : 0);
    return { t0, tl: s.typeDur || 1.6, tc, tcEnd, tr: tcEnd + 0.3 };
  };
  reelspec.define('split', {
    anim: (s) => times(s).tr + (s.caption ? 1.0 : 0.6),
    build(s, el, ctx) {
      el.style.justifyContent = 'flex-start';
      const h = heading(s, el, ctx);
      const row = el.appendChild(document.createElement('div'));
      row.style.cssText = 'display:flex;gap:36px;align-items:center;flex:1;width:100%;justify-content:center';
      const tall = ctx.H > ctx.W, sized = s.width != null || s.height != null;
      const room = sized || tall ? reelspec.scale.box(s, ctx, ctx.W - 112, ctx.H - (s.title ? 190 : 110) - (s.caption ? 60 : 0)) : null;
      if (sized) { row.style.flex = 'none'; row.style.width = room.w + 'px'; row.style.height = room.h + 'px'; }
      reelspec.scale.knob(s, row, ctx, room ? room.w : ctx.W - 112, room ? room.h : null);
      if (tall) row.style.flexDirection = 'column';
      const avail = room ? (tall ? (room.h - 36) / 2 : room.h) : ctx.H - (s.title ? 190 : 110) - (s.caption ? 60 : 0);
      const cw = s.codeW || (tall ? room.w : room ? Math.min(540, (room.w - 36) / 2) : 540);
      const cp = codePanel(s.code, s.lang, s.file, cw, avail); row.appendChild(cp);
      if (s.fontSize) cp._pre.style.fontSize = s.fontSize + 'px';
      if (s.wrap) cp._pre.style.cssText += ';white-space:pre-wrap;overflow-wrap:anywhere';
      let cmd = null;
      if (s.cmd) {
        cmd = document.createElement('pre'); cmd.className = 'mono';
        cmd.style.cssText = 'position:absolute;bottom:0;left:0;right:0;background:rgba(0,0,0,.35);font-size:18px;padding:10px 20px';
        cp.style.position = 'relative'; cp.appendChild(cmd); cp._pre.style.paddingBottom = '50px';
      }
      const rw = room ? (tall ? room.w : room.w - cw - 36) : ctx.W - 112 - cw - 36;
      const rr = res(s.result, s.resultW || rw, s.resultH || avail); row.appendChild(rr);
      const cap = caption(s, el, ctx);
      const L = cp._lines, { t0, tl, tc, tcEnd, tr } = times(s), from = s.layout === 'right' ? -40 : 40;
      return (t) => {
        if (h) h.style.opacity = pr(t, 0, 0.5);
        cp._pre.innerHTML = L.slice(0, Math.ceil(clamp((t - t0) / tl) * L.length)).join('\n');
        if (cmd) {
          const m = Math.floor(clamp((t - tc) / (tcEnd - tc || 1)) * s.cmd.length);
          cmd.innerHTML = t >= tc ? '<span class="p">$</span> ' + esc(s.cmd.slice(0, m)) + (t < tcEnd + 0.3 ? '▍' : '') : '';
        }
        const b = pr(t, tr, tr + 0.6); rr.style.opacity = b; rr.style.transform = 'translateX(' + (from * (1 - b)) + 'px) scale(' + (0.94 + 0.06 * b) + ')';
        if (cap) cap.style.opacity = pr(t, tr + 0.5, tr + 1.0);
      };
    },
  });
})();
