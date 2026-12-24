// Enter/exit and emphasis actions. apply(st, p, entry) folds the action at eased progress
// p (0..1) into the element's state; exits run the enter curve backwards (k = 1 - p).
'use strict';
(() => {
  const R = window.reelspec;
  const SIDES = { left: [-1, 0], right: [1, 0], top: [0, -1], bottom: [0, 1] };
  // 0 at both ends, 1 between 20% and 80%: emphasis that rises, holds and returns to rest.
  const bell = (p) => R.util.clamp(Math.min(p, 1 - p) / 0.2);

  // `<name>-in` and `<name>-out` from one look(st, k, entry) where k = 1 is at rest.
  function pair(name, dur, look) {
    R.action(name + '-in', { dur, enter: true, apply: (st, p, e, ctx) => look(st, p, e, ctx) });
    R.action(name + '-out', { dur, exit: true, apply: (st, p, e, ctx) => look(st, 1 - p, e, ctx) });
  }

  pair('fade', 0.4, (st, k) => { st.opacity *= k; });
  pair('slide', 0.5, (st, k, e) => {
    const [dx, dy] = SIDES[e.from || 'bottom'], by = e.by != null ? e.by : 60;
    st.tx += dx * by * (1 - k); st.ty += dy * by * (1 - k); st.opacity *= k;
  });
  const ORIGINS = { center: [0.5, 0.5], left: [0, 0.5], right: [1, 0.5], top: [0.5, 0], bottom: [0.5, 1] };
  // Scales by q along `axis` (both by default) with the `origin` side or corner held still.
  function sizeBy(st, q, e, ctx) {
    const x = e.axis !== 'y', y = e.axis !== 'x', box = e.origin && ctx.box(e.target);
    if (box) { // null while layout settles
      const o = e.origin, [w, h] = R.tween.size(st.size, [box.w, box.h]);
      const side = (low, high) => (o.includes(low) ? 0 : o.includes(high) ? 1 : 0.5);
      // the point it scales about, as a share of its box: its centre, or a cursor's tip
      const [px, py] = st.origin ? ORIGINS[st.origin] : [(st.home[0] - box.x) / box.w, (st.home[1] - box.y) / box.h];
      if (x) st.tx += (1 - q) * st.scale * st.sx * w * (side('left', 'right') - px);
      if (y) st.ty += (1 - q) * st.scale * st.sy * h * (side('top', 'bottom') - py);
    }
    if (x && y) st.scale *= q; else if (x) st.sx *= q; else st.sy *= q;
  }
  pair('pop', 0.35, (st, k, e, ctx) => { sizeBy(st, k * (1 + 0.3 * Math.sin(Math.PI * k)), e, ctx); st.opacity *= Math.min(1, 4 * k); });
  pair('scale', 0.4, (st, k, e, ctx) => {
    const from = e.from != null ? e.from : 0.9;
    sizeBy(st, from + (1 - from) * k, e, ctx);
    if (e.fade !== false) st.opacity *= k;
  });
  pair('blur', 0.5, (st, k, e) => { st.blur += (e.by != null ? e.by : 12) * (1 - k); st.opacity *= k; });

  R.action('typewriter', {
    dur: 1, enter: true, ease: 'linear',
    apply(st, p) { const c = Array.from(String(st.props.text)); st.props.text = c.slice(0, Math.floor(c.length * p + 1e-9)).join(''); },
  });
  R.action('draw', { dur: 1, enter: true, ease: 'in-out', apply(st, p, e) { st.props.draw = p; if (e.reverse) st.props.drawFrom = 'end'; } });

  R.action('pulse', { dur: 0.6, ease: 'linear', apply(st, p, e) { st.scale *= 1 + ((e.scale != null ? e.scale : 1.08) - 1) * Math.sin(Math.PI * p); } });
  R.action('wiggle', { dur: 0.6, ease: 'linear', apply(st, p, e) { st.rotate += (e.deg != null ? e.deg : 6) * Math.sin(4 * Math.PI * p) * (1 - p); } });
  R.action('glow', {
    dur: 1.2, ease: 'linear',
    apply(st, p, e) { const b = bell(p); st.glow = b > 0 ? { px: 18 * b, color: R.paint(e.color, 'var(--ac)') } : st.glow; },
  });
  R.action('spotlight', { dur: 1.5, ease: 'linear', apply(st, p, e) { st.spot = (e.dim != null ? e.dim : 0.6) * bell(p); } });
})();
