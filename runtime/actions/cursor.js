// Cursor actions: move, hover, click, tap, swipe, type, scroll. The cursor is at its own
// `target`, then at each move's `to` (props._at); a click or tap records what it is at as
// the clicked field (props._clicked) that a `type` on the cursor fills. Each folds into the
// states at eased progress p, so a path depends on t alone.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const isCursor = (st) => st.props.type === 'cursor';
  const at = (st) => (st.props._at !== undefined ? st.props._at : st.props.target);
  const PRESS = 0.15; // the cursor shrinks this much (about its tip) at the deepest press
  const DIP = 0.04; // what it presses dips this much
  // what a cursor's `type` fills (canvas.py TYPED)
  const TYPED = new Set(['composer', 'prompt-box', 'search']);

  R.action('move', {
    dur: 0.8, ease: 'in-out', targets: ['to'],
    apply(st, p, e, ctx) {
      const to = ctx.point(e, 'to'), dx = to.x - st.home[0] - st.tx, dy = to.y - st.home[1] - st.ty;
      const bend = 0.12 * Math.sin(Math.PI * p); // a slight arc, left of the travel direction
      st.tx += dx * p + dy * bend; st.ty += dy * p - dx * bend;
      st.props._at = e.to;
    },
  });
  R.action('hover', {
    dur: 0.6, ease: 'linear',
    apply(st, p, e, ctx) { const u = ctx.state(at(st)); if (u) u.scale *= 1 + DIP * clamp(Math.min(p, 1 - p) / 0.25); },
  });
  function press(st, p, ctx, ring) {
    const k = Math.sin(Math.PI * p), u = ctx.state(at(st));
    st.scale *= 1 - PRESS * k;
    if (u) u.scale *= 1 - DIP * k;
    st.props._ripple = p; // 0..1 over the press, hidden once it ends
    st.props._ring = ring; // the ring's size: a click's is smaller than a tap's
    st.props._clicked = at(st);
  }
  R.action('click', { dur: 0.12, ease: 'linear', apply: (st, p, e, ctx) => press(st, p, ctx, 0.6) });
  R.action('tap', { dur: 0.3, ease: 'linear', apply: (st, p, e, ctx) => press(st, p, ctx, 1) });
  R.action('swipe', {
    dur: 0.5, ease: 'in-out',
    apply(st, p, e) {
      st.tx += e.by[0] * p; st.ty += e.by[1] * p;
      st.scale *= 1 - PRESS * clamp(Math.min(p, 1 - p) / 0.15);
      st.props._at = null;
    },
  });
  R.action('type', {
    dur: 1, ease: 'linear',
    apply(st, p, e, ctx) {
      const field = isCursor(st) ? ctx.state(st.props._clicked) : st;
      if (!field || (isCursor(st) && !TYPED.has(field.props.type))) return; // check flags E-ACTION
      const c = Array.from(e.text);
      field.props.text = (field.props.text || '') + c.slice(0, Math.floor(c.length * p + 1e-9)).join('');
    },
  });
  R.action('scroll', {
    dur: 0.6, ease: 'in-out',
    apply(st, p, e, ctx) { const panel = isCursor(st) ? ctx.state(at(st)) : st; if (panel) panel.scroll += e.by * p; },
  });
})();
