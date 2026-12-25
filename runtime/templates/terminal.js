// terminal { lines: [{cmd, pause?} | {out}] | text, title?, file?, w?, h?, width?, height?, scale?, fontSize?, cps? }:
// a short shell session in large type (`fontSize: fill`: as large as its window allows); text lines starting "$ " are commands, the rest output.
'use strict';
(() => {
  const { clamp, esc, codePanel, heading } = reelspec.util;
  const seq = (s) => {
    const lines = typeof s.lines === 'string'
      ? s.lines.split('\n').filter(Boolean).map((l) => (l.startsWith('$ ') ? { cmd: l.slice(2) } : { out: l, pause: 0.2 }))
      : s.lines;
    let t = 0.3;
    return lines.map((l, i) => {
      const st = t, ptr = typeof s.lines === 'string' ? '/lines' : '/lines/' + i + (l.cmd !== undefined ? '/cmd' : '/out');
      t += l.cmd !== undefined ? l.cmd.length / (s.cps || 30) + (l.pause != null ? l.pause : 0.35) : (l.pause != null ? l.pause : 0.45);
      return { ...l, st, en: t, ptr };
    });
  };
  reelspec.define('terminal', {
    anim: (s) => { const q = seq(s); return q.length ? q[q.length - 1].en : 0.3; },
    build(s, el, ctx) {
      heading(s, el, ctx);
      const { w, h } = reelspec.scale.box(s, ctx, 1000, 470, s.w, s.h);
      const p = reelspec.scale.knob(s, codePanel('', 'sh', s.file || 'terminal', w, h), ctx, w, h); el.appendChild(p);
      const big = s.fontSize === 'fill', zoom = parseFloat(p.style.zoom) || 1;
      p._pre.style.fontSize = (big ? 24 : s.fontSize || 24) + 'px';
      const q = seq(s);
      const upd = (tt) => {
        p._pre.innerHTML = q.filter((l) => tt >= l.st).map((l) => {
          const mark = '<span data-pointer="' + esc(ctx.ptr + l.ptr) + '">';
          if (l.cmd === undefined) return mark + '<span class="c">' + esc(l.out) + '</span></span>';
          const m = Math.floor(clamp((tt - l.st) / Math.max(0.01, l.en - l.st - 0.3)) * l.cmd.length);
          return mark + '<span class="p">$</span> ' + esc(l.cmd.slice(0, m)) + '</span>';
        }).join('\n');
      };
      // `fill`: every line written, the text takes the window's width, or its height (a set one,
      // else the room under the heading) if that is reached first; at most three times the size.
      if (big) {
        upd(Infinity);
        const pre = p._pre, r = document.createRange(); r.selectNodeContents(pre);
        const cs = getComputedStyle(pre), k = pre.getBoundingClientRect().width / pre.clientWidth, t = r.getBoundingClientRect();
        const wide = pre.clientWidth - 2 * parseFloat(cs.paddingLeft), hd = el.querySelector('h2');
        const set = s.h != null || s.height != null;
        const chrome = (pre.getBoundingClientRect().top - p.getBoundingClientRect().top) / k + parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
        // the room is in the page's px, the window in its own: `zoom` times smaller under `scale`
        const high = (set ? p.offsetHeight : (reelspec.scale.room(ctx).h - (hd ? 1.5 * hd.offsetHeight : 0)) / zoom) - chrome;
        pre.style.fontSize = 24 * Math.min(3, (wide * k) / t.width, (high * k) / t.height) + 'px';
      }
      // Without a set height, the window grows to its lines, at most to the safe area less
      // the heading. On a tall room (a vertical preset) it also shrinks to them, and without
      // a set fontSize the longest line fills the window's width (at most twice the size).
      if (s.h == null && s.height == null) {
        upd(Infinity);
        const room = reelspec.scale.room(ctx), tall = room.h > room.w, pre = p._pre;
        if (tall && s.fontSize == null) {
          const r = document.createRange(); r.selectNodeContents(pre);
          const pad = parseFloat(getComputedStyle(pre).paddingLeft) * 2;
          const fill = (pre.getBoundingClientRect().width * (1 - pad / pre.clientWidth)) / r.getBoundingClientRect().width;
          pre.style.fontSize = 24 * Math.min(2, Math.max(1, fill)) + 'px';
        }
        p.style.height = 'auto';
        const need = p.offsetHeight;
        const hd = el.querySelector('h2'), cs = hd && getComputedStyle(hd);
        const head = hd ? hd.offsetHeight + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom) : 0;
        const most = Math.min(need, (room.h - head) / (big ? zoom : 1));
        p.style.height = (tall ? most : Math.max(h, most)) + 'px';
      }
      return upd;
    },
  });
})();
