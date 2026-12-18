// In-place actions: set, insert, remove, tick, show-tooltip (R19 r4). Rows of a list,
// checklist, stepper or table become objects here; a row's _k (0..1) is its open height and
// opacity while it slides in or out, its _t (0..1) the drawn check; a connector row's
// switch is props._t.
'use strict';
(() => {
  const R = window.reelspec;
  const row = (x) => (typeof x === 'string' ? { text: x } : Array.isArray(x) ? { cells: x } : { ...x });
  // a table's rows are `rows` (arrays of cells, as {cells}), every other element's `items`
  const rows = (st) => { const k = st.props.type === 'table' ? 'rows' : 'items'; return (st.props[k] = (st.props[k] || []).map(row)); };

  // set: the target's fields beside `action`, then `props` over them (actions_inplace.set_props)
  const ENTRY = ['at', 'target', 'action', 'dur', 'ease', 'props'];
  const setProps = (e) => ({ ...Object.fromEntries(Object.entries(e).filter(([k]) => !ENTRY.includes(k))), ...e.props });
  // its animate keys also apply as animate at p = 1 (R25); `none` and `shimmer` fills, a
  // number `size` (a text's font size) and an `at` with non-numbers stay element fields only
  const MOTION = ['at', 'size', 'fill', 'stroke', 'color', 'opacity', 'rotate', 'scale'];
  const tweens = (k, v) => MOTION.includes(k) && v !== 'none' && v !== 'shimmer'
    && (!['at', 'size'].includes(k) || (Array.isArray(v) && v.every((n) => typeof n === 'number')));
  R.action('set', {
    dur: 0, ease: 'linear',
    apply(st, p, e, ctx) {
      const props = setProps(e), to = Object.fromEntries(Object.entries(props).filter(([k, v]) => tweens(k, v)));
      Object.assign(st.props, structuredClone(props));
      for (const k of ['fill', 'stroke']) if (props[k] === 'none' || props[k] === 'shimmer') st[k] = undefined; // drop earlier tweens
      if (Object.keys(to).length) R.animate(st, 1, { ...e, to }, ctx);
    },
  });
  R.action('insert', {
    dur: 0.35,
    apply(st, p, e) { const r = rows(st); r.splice(Math.min(e.index != null ? e.index : r.length, r.length), 0, { ...row(e.item), _k: p }); },
  });
  R.action('remove', {
    dur: 0.35,
    apply(st, p, e) {
      const r = rows(st);
      if (!r.length) return;
      const i = Math.min(e.index != null ? e.index : r.length - 1, r.length - 1);
      if (p >= 1) r.splice(i, 1); else r[i]._k = (r[i]._k != null ? r[i]._k : 1) * (1 - p);
    },
  });
  R.action('tick', {
    dur: 0.25,
    apply(st, p, e) {
      const done = e.done != null ? e.done : true, t = done ? p : 1 - p;
      if (!Array.isArray(st.props.items)) { st.props.on = done; st.props._t = t; return; }
      const r = rows(st), i = e.index != null ? e.index : r.findIndex((x) => !x.done);
      if (i < 0 || i >= r.length) return;
      r[i].done = done; r[i]._t = t;
    },
  });
  R.action('show-tooltip', {
    dur: 0.2, enter: true,
    apply(st, p, e) { if (e.text != null) st.props.text = e.text; st.opacity *= p; st.ty += 6 * (1 - p); },
  });
})();
