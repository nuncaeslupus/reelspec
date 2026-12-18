// AI and data actions: stream, send, count, grow (R19; grow's box form R25). stream shows
// floor(cps × elapsed) characters (all of them once it ends) and a caret while it runs; send
// moves the composer's text into props._sent (drawn as rising bubbles by elements/uikit.js).
'use strict';
(() => {
  const R = window.reelspec;
  const CPS = 30;
  const toward = (key) => (st, p, e) => {
    const from = e.from != null ? e.from : st.props[key] || 0;
    st.props[key] = p >= 1 ? e.to : from + (e.to - from) * p;
  };

  R.action('stream', {
    dur: 1, enter: true, ease: 'linear',
    apply(st, p, e) {
      const c = Array.from(String(e.text != null ? e.text : st.props.text || '')), cps = e.cps || CPS;
      const d = e.dur != null ? e.dur : c.length / cps;
      const n = p >= 1 ? c.length : Math.min(c.length, Math.floor(cps * d * p + 1e-9));
      st.props.text = c.slice(0, n).join('');
      st.props._caret = p < 1;
    },
  });
  R.action('send', {
    dur: 0.45,
    apply(st, p) {
      if (!st.props.text || p <= 0) return;
      st.props._sent = [...(st.props._sent || []), { text: st.props.text, k: p }];
      st.props.text = '';
    },
  });
  R.action('count', { dur: 1.2, apply: toward('value') });
  // grow: a bar's value, else (axis, origin, a [w, h] to, or another element) its box, from
  // its size at the start to `to`, holding the origin side still (R25)
  const SHIFT = { left: [0, 0.5], right: [1, 0.5], top: [0.5, 0], bottom: [0.5, 1], center: [0.5, 0.5] };
  const fillBar = toward('value');
  R.action('grow', {
    dur: 0.8,
    apply(st, p, e, ctx) {
      if (st.props.type === 'bar' && !e.axis && !e.origin && !Array.isArray(e.to)) return fillBar(st, p, e);
      const box = ctx.box(e.target), [w0, h0] = R.tween.size(st.size, [box.w, box.h]);
      const axis = e.axis || 'both', [tw, th] = Array.isArray(e.to) ? e.to : [e.to, e.to];
      const w = axis === 'y' ? w0 : w0 + (tw - w0) * p, h = axis === 'x' ? h0 : h0 + (th - h0) * p;
      const [fx, fy] = SHIFT[e.origin || 'center'];
      st.tx -= (w - w0) * fx;
      st.ty -= (h - h0) * fy;
      st.size = [w, h];
    },
  });
})();
