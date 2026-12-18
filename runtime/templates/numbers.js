// numbers { items: [{label, value, note?, ref?}], title?, unit?, min?, max?, decimals?, comma?, every?, caption?,
//           axisNote?, barH?, gap?, big?: {label, to, from?, unit?} }:
// horizontal bars growing in turn, with an optional counter on the right (promo.cjs "bars").
'use strict';
(() => {
  const { pr, node, read, heading, caption } = reelspec.util;
  const VALUE_ROOM = 128, BIG_ROOM = 408; // at 1280x720: 1040 and 760 px of bars, as in v0.1
  const tEnd = (s) => 0.4 + s.items.length * (s.every || 0.45) + 0.5;
  reelspec.define('numbers', {
    anim: (s) => tEnd(s) + (s.caption ? 2.0 : s.big ? 1.6 : 0.2),
    build(s, el, ctx) {
      el.style.justifyContent = 'flex-start';
      heading(s, el, ctx);
      const dec = s.decimals == null ? 2 : s.decimals, unit = s.unit || '';
      const num = (v) => v.toFixed(dec).replace('.', s.comma ? ',' : '.');
      const vals = s.items.map((i) => i.value), mn = s.min == null ? 0 : s.min;
      const mx = s.max != null ? s.max : Math.max(...vals) * 1.02;
      // the bars keep VALUE_ROOM (BIG_ROOM with the big panel) of the scene's room free
      const width = Math.min(s.big ? 760 : 1040, reelspec.scale.room(ctx).w - (s.big ? BIG_ROOM : VALUE_ROOM));
      const span = mx - mn || 1, bw = width - 300, per = s.every || 0.45;
      const row = el.appendChild(document.createElement('div'));
      row.style.cssText = 'display:flex;gap:40px;align-items:center;width:100%;justify-content:center;flex:1';
      const list = row.appendChild(document.createElement('div'));
      list.style.cssText = 'display:flex;flex-direction:column;gap:' + (s.gap != null ? s.gap : 13) + 'px;width:' + width + 'px';
      const rows = s.items.map((it, i) => {
        const r = list.appendChild(document.createElement('div'));
        r.style.cssText = 'display:flex;align-items:center;gap:16px;height:' + (s.barH || 46) + 'px';
        const lab = r.appendChild(read(node('div', '', null, ctx.ptr + '/items/' + i + '/label')));
        lab.style.cssText = 'width:230px;max-height:100%;font-size:21px;line-height:1.1;text-align:right;color:' + (it.ref ? 'var(--dim)' : 'var(--ink)');
        lab.textContent = it.label;
        if (it.note) lab.appendChild(node('div', '', it.note)).style.cssText = 'font-size:15px;color:var(--dim);margin-top:2px';
        const track = r.appendChild(document.createElement('div')); track.style.cssText = 'flex:1;position:relative;height:100%';
        const col = it.ref ? 'repeating-linear-gradient(135deg,#59606f 0 8px,#454b59 8px 16px)'
          : i === 0 ? 'linear-gradient(90deg,var(--ac),var(--ac2))'
            : 'linear-gradient(90deg,color-mix(in srgb,var(--ac) 55%,var(--bg)),color-mix(in srgb,var(--ac2) 55%,var(--bg)))';
        const bar = track.appendChild(document.createElement('div'));
        bar.style.cssText = 'position:absolute;left:0;top:0;bottom:0;border-radius:8px;background:' + col + (i === 0 ? ';box-shadow:0 0 22px color-mix(in srgb,var(--ac) 60%,transparent)' : '');
        const v = track.appendChild(node('div', 'mono', null, ctx.ptr + '/items/' + i + '/value'));
        v.style.cssText = 'position:absolute;top:0;bottom:0;display:flex;align-items:center;font-size:22px;font-weight:700;white-space:nowrap;color:' + (it.ref ? 'var(--dim)' : i === 0 ? 'var(--ac)' : 'var(--ink)');
        return { r, bar, v, track, w: (it.value - mn) / span * bw, it };
      });
      if (s.min != null || s.axisNote) {
        const n = list.appendChild(node('div', '', null, s.axisNote ? ctx.ptr + '/axisNote' : null));
        n.style.cssText = 'font-size:15px;color:var(--dim);text-align:right;margin-top:-4px';
        n.textContent = s.axisNote || 'axis from ' + s.min + (unit ? ' ' + unit : '');
      }
      let big = null, bn = null;
      if (s.big) {
        big = row.appendChild(node('div', 'panel'));
        big.style.cssText = 'width:360px;padding:34px 24px;text-align:center';
        big.appendChild(read(node('div', '', s.big.label, ctx.ptr + '/big/label'))).style.cssText = 'font-size:23px;color:var(--dim);margin-bottom:10px';
        bn = big.appendChild(node('div', 'mono'));
        bn.style.cssText = 'font-size:64px;font-weight:800;line-height:1;white-space:nowrap;color:var(--ac)';
      }
      const cap = caption(s, el, ctx), te = tEnd(s);
      // A value label's room runs from its bar's end to the big panel, else to the row's
      // edge; it is the label's max width, so a longer one overflows its box (E-OVERFLOW).
      let room = Infinity;
      const upd = (t) => {
        rows.forEach((k, i) => {
          const st = 0.4 + i * per, a = pr(t, st, st + 0.7);
          k.r.style.opacity = t < st ? 0 : Math.min(1, a * 2);
          k.bar.style.width = (k.w * a) + 'px';
          k.v.textContent = num(mn + (k.it.value - mn) * a) + (unit ? ' ' + unit : '');
          k.v.style.left = (k.w * a + 12) + 'px';
          k.v.style.maxWidth = (room - k.w * a - 12) + 'px';
        });
        if (big) {
          const b = s.big, from = b.from || 0, c = pr(t, te - 0.2, te + 1.6), a = pr(t, te - 0.4, te + 0.2);
          big.style.opacity = a; big.style.transform = 'translateY(' + (20 * (1 - a)) + 'px)';
          const u = b.unit != null ? b.unit : unit;
          bn.textContent = num(from + (b.to - from) * c) + (u ? ' ' + u : '');
        }
        if (cap) cap.style.opacity = pr(t, te + 1.4, te + 2.0);
      };
      upd.layout = () => {
        if (!rows.length) return;
        const tr = rows[0].track.getBoundingClientRect(), z = tr.width / rows[0].track.offsetWidth || 1;
        const end = big ? big.getBoundingClientRect().left : row.getBoundingClientRect().right;
        room = (end - tr.left) / z;
      };
      return upd;
    },
  });
})();
