// terminal { lines: [{cmd, pause?} | {out}] | text, title?, file?, w?, h?, width?, height?, scale?, fontSize?, cps? }:
// a short shell session in large type; text lines starting "$ " are commands, the rest output.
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
      p._pre.style.fontSize = (s.fontSize || 24) + 'px';
      const q = seq(s);
      const upd = (tt) => {
        p._pre.innerHTML = q.filter((l) => tt >= l.st).map((l) => {
          const mark = '<span data-pointer="' + esc(ctx.ptr + l.ptr) + '">';
          if (l.cmd === undefined) return mark + '<span class="c">' + esc(l.out) + '</span></span>';
          const m = Math.floor(clamp((tt - l.st) / Math.max(0.01, l.en - l.st - 0.3)) * l.cmd.length);
          return mark + '<span class="p">$</span> ' + esc(l.cmd.slice(0, m)) + '</span>';
        }).join('\n');
      };
      // Without a set height, the window grows to its lines, at most to the safe area less
      // the heading.
      if (s.h == null && s.height == null) {
        upd(Infinity);
        const need = p.offsetHeight + p.scrollHeight - p.clientHeight;
        const hd = el.querySelector('h2'), cs = hd && getComputedStyle(hd);
        const head = hd ? hd.offsetHeight + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom) : 0;
        const room = reelspec.scale.room(ctx).h - head;
        if (need > h) p.style.height = Math.max(h, Math.min(need, room)) + 'px';
      }
      return upd;
    },
  });
})();
