// AI and data actions: stream, send, count, grow (R19). stream shows floor(cps × elapsed)
// characters (all of them once it ends) and a caret while it runs; send moves the
// composer's text into props._sent (drawn as rising bubbles by elements/uikit.js).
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
  R.action('grow', { dur: 0.8, apply: toward('value') });
})();
