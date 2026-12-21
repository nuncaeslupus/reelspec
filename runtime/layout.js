// Layout without coordinates (v0.7, R47; see layout.py): the container elements and the
// flow pass the canvas engine runs once per scene, before any seek.
//
//   reelspec.layout.pass({items, world, s, safe, kz, dw, dh, state, settle}) -> Set of flowed items
//     items: the engine's items; s: the canvas (its `layout`, `_gap`); safe: the safe area
//     in design px; kz: design px -> page px; state: an object kept between passes (a
//     second pass, after fit: shrink, flows again from scratch); settle(flowed): draws
//     the flowed items at the scene's last frame, so the flow measures final content.
//
// An item flows when it has no `at`, is not fixed (footnote), holds nothing (group), is not
// placed on targets (def `targets`, or a `fit` from its build: cursors, callouts,
// connectors), and its parent is a container, or it is top-level on a canvas with
// `layout:`. Flowed nodes are laid out by CSS flex and grid, their boxes read back, then
// frozen as absolute boxes, so actions (transforms and opacity only) never move a box and
// frame = f(t) holds. An item with `at` stays absolute in its parent: `at` wins.
// Every knob reaches CSS only through the maps below or as a finite number (layout.py's
// schema refuses anything else; this is the second lock).
'use strict';
(() => {
  const R = window.reelspec;
  const STEPS = { tight: 0.5, normal: 1, loose: 2 };
  const BASE = 24; // px of the `normal` step when resolve gave no number (layout.py BASE_PX)
  const FLEX = { start: 'flex-start', center: 'center', end: 'flex-end', stretch: 'stretch' };
  const ITEMS = { start: 'start', center: 'center', end: 'end', stretch: 'stretch' };
  const JUSTIFY = { start: 'flex-start', center: 'center', end: 'flex-end', between: 'space-between', around: 'space-around', evenly: 'space-evenly' };
  const SLOTS = ['top', 'main', 'aside', 'bottom'];
  const SLOT_JUSTIFY = { top: 'flex-start', main: 'center', aside: 'center', bottom: 'flex-end' };
  const CONTAINERS = ['stack', 'row', 'grid', 'split', 'overlay', 'center'];
  const DEFAULT_ALIGN = { stack: 'stretch', row: 'start', grid: 'stretch', split: 'stretch', overlay: 'stretch', center: 'center' };

  const num = (v, lo, hi) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
  const px = (v, base, dflt) => (num(v, 0, 4000) ? v : Object.hasOwn(STEPS, v) ? STEPS[v] * base : dflt);
  const pick = (map, v, dflt) => (Object.hasOwn(map, v) ? map[v] : map[dflt]);
  const count = (v) => (Number.isInteger(v) && v >= 1 && v <= 24 ? v : null);
  const fr = (n) => 'repeat(' + n + ', minmax(0, 1fr))';

  // A container's own box: flex or grid with its knobs (type: a container or root name).
  function style(node, type, el, gapBase) {
    const st = node.style, gap = px(el.gap, gapBase, gapBase), align = el.align || DEFAULT_ALIGN[type] || 'stretch';
    st.boxSizing = 'border-box';
    st.gap = gap + 'px';
    st.padding = px(el.pad, BASE, 0) + 'px';
    if (type === 'stack' || type === 'row' || type === 'center') {
      st.display = 'flex';
      st.flexDirection = type === 'row' ? 'row' : 'column';
      st.flexWrap = el.wrap === true ? 'wrap' : 'nowrap';
      st.alignItems = pick(FLEX, align, 'stretch');
      st.justifyContent = pick(JUSTIFY, type === 'center' ? el.justify || 'center' : el.justify, 'start');
      return;
    }
    st.display = 'grid';
    st.alignItems = pick(ITEMS, align, 'stretch');
    if (Object.hasOwn(ITEMS, el.justify)) st.justifyItems = ITEMS[el.justify];
    else if (Object.hasOwn(JUSTIFY, el.justify)) st.justifyContent = JUSTIFY[el.justify];
    if (type === 'split') {
      const r = num(el.ratio, 0.01, 0.99) ? el.ratio : 0.5;
      st.gridTemplateColumns = 'minmax(0, ' + r + 'fr) minmax(0, ' + (1 - r) + 'fr)';
    } else if (type === 'grid') {
      const cols = count(el.cols), rows = count(el.rows);
      if (cols) st.gridTemplateColumns = fr(cols);
      else if (rows) { st.gridAutoFlow = 'column'; st.gridTemplateRows = fr(rows); }
      else st.gridTemplateColumns = 'repeat(auto-fill, minmax(' + (num(el.min, 1, 4000) ? el.min : 240) + 'px, 1fr))';
      if (cols && rows) st.gridTemplateRows = fr(rows);
    }
  }

  for (const name of CONTAINERS) {
    R.element(name, { container: true, build(node, el) { style(node, name, el, BASE); return { content: node }; } });
  }

  const box = (v) => Array.isArray(v) && v.length === 2 && v.every((n) => num(n, 0, 4000));
  const sizeOf = (it) => {
    if (!it.def.container) return it.def.size || null;
    const v = it.el.size;
    return box(v) || v === 'fill' || v === 'fit' ? v : it.el.type === 'center' ? 'fill' : 'fit';
  };
  const flows = (it, up, root) => !it.implicit && !it.el.at && !it.def.fixed && !it.def.holds && !(it.def.targets || []).length && !it.fit
    && (up ? !!up.def.container : !!root);

  // A flowed node's style before the read: in flow, with its own size.
  function inFlow(it, parentType) {
    const st = it.node.style, size = sizeOf(it);
    Object.assign(st, { position: 'relative', left: '', top: '', width: '', height: '', margin: '0', flex: '0 0 auto', minWidth: '', minHeight: '', alignSelf: '', justifySelf: '', gridArea: '' });
    if (Array.isArray(size)) { st.width = size[0] + 'px'; st.height = size[1] + 'px'; }
    else if (size === 'fill') Object.assign(st, { flex: '1 1 0', minWidth: '0', minHeight: '0', alignSelf: 'stretch', justifySelf: 'stretch' });
    if (parentType === 'overlay') st.gridArea = '1 / 1';
  }

  // An unflowed container's size: [w, h], or fill (what is left of its parent from `at`).
  function sized(it, dw, dh) {
    const size = sizeOf(it), st = it.node.style, at = it.el.at || [];
    if (!it.def.container || at.length === 4) return;
    if (Array.isArray(size)) { st.width = size[0] + 'px'; st.height = size[1] + 'px'; }
    else if (size === 'fit') { st.width = ''; st.height = ''; } // its content's (again on a second pass)
    else if (size === 'fill') {
      const p = it.node.parentElement, pw = it.up ? p.clientWidth : dw, ph = it.up ? p.clientHeight : dh;
      st.width = Math.max(0, pw - (it.at ? it.at[0] : 0)) + 'px'; st.height = Math.max(0, ph - (it.at ? it.at[1] : 0)) + 'px';
    }
  }

  // The root container (a canvas `layout:`) on the safe area; for `page`, its used slots.
  function rootOf(env, used) {
    const { s, safe, world, state } = env;
    if (!state.root) { state.root = document.createElement('div'); state.root.dataset.layout = 'root'; world.prepend(state.root); }
    const root = state.root, st = root.style, gap = px(s._gap, 1, BASE);
    st.cssText = 'position:absolute;box-sizing:border-box;left:' + safe.x + 'px;top:' + safe.y + 'px;width:' + safe.w + 'px;height:' + safe.h + 'px';
    if (s.layout !== 'page') { style(root, s.layout, { gap }, gap); return { root, slot: () => root, slots: [] }; }
    style(root, 'grid', { gap }, gap);
    const has = (n) => used.has(n);
    st.gridTemplateRows = [has('top') && 'auto', 'minmax(0, 1fr)', has('bottom') && 'auto'].filter(Boolean).join(' ');
    st.gridTemplateColumns = has('aside') ? 'minmax(0, 2fr) minmax(0, 1fr)' : 'minmax(0, 1fr)';
    state.slots = state.slots || {};
    const mid = has('top') ? 2 : 1, area = { top: '1 / 1 / 2 / -1', main: mid + ' / 1', aside: mid + ' / 2', bottom: (mid + 1) + ' / 1 / ' + (mid + 2) + ' / -1' };
    const slots = [];
    for (const n of SLOTS) {
      if (!has(n)) continue;
      const d = state.slots[n] || (state.slots[n] = root.appendChild(document.createElement('div')));
      d.dataset.slot = n;
      d.style.cssText = 'position:relative;box-sizing:border-box;min-width:0;min-height:0;display:flex;flex-direction:column;align-items:stretch;gap:' + gap
        + 'px;justify-content:' + SLOT_JUSTIFY[n] + ';grid-area:' + area[n];
      slots.push(d);
    }
    return { root, slot: (el) => state.slots[Object.hasOwn(SLOT_JUSTIFY, el.slot) ? el.slot : 'main'], slots };
  }

  function pass(env) {
    const { items, s, kz, dw, dh, state } = env;
    const flowed = new Set(items.filter((it) => flows(it, it.up, s.layout)));
    for (const it of items) if (!flowed.has(it)) sized(it, dw, dh);
    if (!flowed.size) return flowed;
    env.settle(flowed); // final content (full text, every inserted item), so boxes never grow with t
    for (const it of items) it.node.style.transform = ''; // boxes are read at rest
    env.world.style.transform = '';
    const tops = [...flowed].filter((it) => !it.up);
    const root = tops.length ? rootOf(env, new Set(tops.map((it) => (Object.hasOwn(SLOT_JUSTIFY, it.el.slot) ? it.el.slot : 'main')))) : null;
    const marks = new Map(); // a top-level node's place among the world's children (its z-order)
    for (const it of items) {
      if (!flowed.has(it)) continue;
      if (!it.up) {
        marks.set(it.node, it.node.parentElement.insertBefore(document.createComment('flow'), it.node));
        root.slot(it.el).appendChild(it.node);
      }
      inFlow(it, it.up ? it.up.el.type : s.layout);
    }
    // read every box, then freeze them all: absolute in the same positioned parent
    // (a container sized by its content that does not flow itself is frozen too)
    const holders = [...flowed].filter((it) => it.up && !flowed.has(it.up)).map((it) => it.up.node);
    const boxes = [...new Set([...(root ? root.slots : []), ...holders, ...[...flowed].map((it) => it.node)])];
    const rects = new Map([env.world, ...boxes, ...boxes.map((n) => n.parentElement)].map((n) => [n, n.getBoundingClientRect()]));
    // top-level nodes go back to their place in the world (so warps and z-order are as
    // without layout); the root and its slots stay empty
    for (const [n, mark] of marks) mark.replaceWith(n);
    for (const n of boxes) {
      const r = rects.get(n), p = n.parentElement, q = rects.get(p);
      n.dataset.frozen = '';
      Object.assign(n.style, {
        position: 'absolute', boxSizing: 'border-box', margin: '0', flex: 'none', gridArea: '',
        left: (r.left - q.left) / kz - p.clientLeft + 'px', top: (r.top - q.top) / kz - p.clientTop + 'px',
        width: r.width / kz + 'px', height: r.height / kz + 'px',
      });
    }
    for (const it of flowed) it.at = [parseFloat(it.node.style.left), parseFloat(it.node.style.top)];
    return flowed;
  }

  R.layout = { pass, CONTAINERS };
})();
