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
// Relations (`_rel` from layout.py: below, above, beside, near, align) come after the
// freeze, in dependency order (a target, and every container above either end, first): a
// related item leaves the flow and is moved, by whole px deltas in its parent, to sit
// from its target's box; `align` alone moves a flowed or absolute item on one axis.
// Every knob reaches CSS only through the maps below or as a finite number (layout.py's
// schema refuses anything else; this is the second lock).
'use strict';
(() => {
  const R = window.reelspec;
  const STEPS = { tight: 0.5, normal: 1, loose: 2 };
  const BASE = 24; // px of the `normal` step when resolve gave no number (layout.py BASE_PX)
  const NODE_TEXT = 20; // px of a flow node's label (uikit.js card)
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
    const v = it.el.size;
    if (!it.def.container) return (box(v) && v) || (v === 'fill' && it.el.type === 'chart' && v) || it.def.size || null; // a frame's or chart's own [w, h]
    return box(v) || v === 'fill' || v === 'fit' ? v : it.el.type === 'center' ? 'fill' : 'fit';
  };
  const KINDS = ['below', 'above', 'beside', 'near'];
  const relOf = (it) => (it.el._rel && typeof it.el._rel === 'object' ? it.el._rel : null);
  const leaves = (it) => KINDS.includes((relOf(it) || {}).kind);
  const flows = (it, up, root) => !leaves(it) && !it.implicit && !it.el.at && !it.def.fixed && !it.def.holds && !(it.def.targets || []).length && !it.fit
    && (up ? !!up.def.container : !!root);

  // A placed flow's size: its own, scaled down to what the safe area leaves inside the pads
  // (and past the `at`) of the containers around it; a parent sized by its content has no
  // room of its own to give. A narrower parent shrinks it further (inFlow, onSpot).
  function fitted(it, safe) {
    let [w, h] = [safe.w, safe.h];
    for (let u = it.up; u && u.def.container; u = u.up) {
      const p = 2 * px(u.el.pad, BASE, 0), at = u.el.at || [];
      w -= p + (num(at[0], 0, 4000) ? at[0] : 0); h -= p + (num(at[1], 0, 4000) ? at[1] : 0);
    }
    const [ow, oh] = it.el._spot, k = Math.min(1, Math.max(1, w) / ow, Math.max(1, h) / oh);
    return [ow * k, oh * k];
  }

  // A flowed node's style before the read: in flow, with its own size.
  function inFlow(it, parentType, room) {
    const st = it.node.style, size = it.el._spot || sizeOf(it);
    Object.assign(st, { position: 'relative', left: '', top: '', width: '', height: '', margin: '0', flex: '0 0 auto', minWidth: '', minHeight: '', maxWidth: '', maxHeight: '', aspectRatio: '', alignSelf: '', justifySelf: '', gridArea: '' });
    if (it.el._spot) { // a flow's place: its own size, less where its room is less, in its shape
      const mid = it.up && it.up.el.align ? '' : 'center';
      const own = fitted(it, room);
      Object.assign(st, { width: own[0] + 'px', maxWidth: '100%', maxHeight: '100%', aspectRatio: size[0] + ' / ' + size[1], flex: '0 1 auto', minWidth: '0', minHeight: '0', alignSelf: mid, justifySelf: mid });
    } else if (it.def.space) { // a block keeps its shape and shrinks to its container
      Object.assign(st, { width: size[0] + 'px', maxWidth: '100%', maxHeight: '100%', aspectRatio: size[0] + ' / ' + size[1], flex: '0 1 auto', minWidth: '0', minHeight: '0', alignSelf: it.up && it.up.el.align ? '' : 'center' });
    } else if (Array.isArray(size)) { st.width = size[0] + 'px'; st.height = size[1] + 'px'; }
    else if (size === 'fill') Object.assign(st, { flex: '1 1 0', minWidth: '0', minHeight: '0', alignSelf: 'stretch', justifySelf: 'stretch' });
    if (size === 'fill' && !it.def.container) Object.assign(st, { minWidth: '240px', minHeight: '200px' }); // a chart: the least it reads at
    if (parentType === 'overlay') st.gridArea = '1 / 1';
  }

  // An unflowed container's size: [w, h], or fill (what is left of its parent from `at`).
  function sized(it, dw, dh, safe) {
    const size = it.el._spot ? fitted(it, safe) : sizeOf(it), st = it.node.style, at = it.el.at || [];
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

  // A placed flow (elements_flow.py): maps a point of its layout, `size` = [w, h] from (0, 0),
  // to the box its container gave it: scaled to fit, centred.
  function onSpot(b, size) {
    const k = Math.min(1, b.w / size[0], b.h / size[1]), x = b.x + (b.w - size[0] * k) / 2, y = b.y + (b.h - size[1] * k) / 2;
    return (p) => ({ x: x + p.x * k, y: y + p.y * k, k });
  }

  // The labels of a flow's scaled-down cards: the largest size at which each fits its card, one
  // for the flow, never below `least` px, the smallest legible one (a label too long even then
  // is an E-OVERFLOW).
  function fitLabels(nodes, least) {
    const parts = nodes.flatMap((n) => [...n.querySelectorAll('[data-box], [data-box] > :first-child')]);
    const over = () => parts.some((e) => e.scrollWidth > e.clientWidth || e.scrollHeight > e.clientHeight);
    for (let size = NODE_TEXT; size >= Math.min(least, NODE_TEXT); size--) {
      for (const n of nodes) n.style.setProperty('--node-text', size + 'px');
      if (!over()) return;
    }
  }

  // Each related item moved from its target's box (design px in the world), targets first.
  function relate(env, related) {
    const { items, world, kz, safe } = env, o = world.getBoundingClientRect();
    const boxOf = (it) => { const r = it.node.getBoundingClientRect(); return { x: (r.left - o.left) / kz, y: (r.top - o.top) / kz, w: r.width / kz, h: r.height / kz }; };
    const byId = new Map(items.filter((it) => it.key != null).map((it) => [it.key, it]));
    const done = new Set(), busy = new Set(), small = new Map(); // small: a scaled-down flow's place -> its cards
    const target = (id) => { const t = byId.get(id); if (!t) throw new Error('layout relation names no element: ' + JSON.stringify(id)); return t; };
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
    function place(it) {
      if (!it || done.has(it) || !items.includes(it)) return; // not the block around it
      if (busy.has(it)) throw new Error('layout relations form a cycle at ' + JSON.stringify(it.key));
      busy.add(it);
      place(it.up); // its parent sits where it ends up first
      if (it.el._on) {
        const spot = byId.get(it.el._on);
        place(spot);
        if (it.def.holds) { // the group is in the flow's container: its content starts at the design space's origin
          const c = it.content.style, b = boxOf({ node: it.content });
          c.left = (parseFloat(c.left) || 0) - b.x + 'px'; c.top = (parseFloat(c.top) || 0) - b.y + 'px';
        } else if (it.el.at) {
          const [x, y, w, h] = it.el.at, p = onSpot(boxOf(spot), spot.el._spot)({ x, y });
          it.at = [p.x, p.y];
          Object.assign(it.node.style, { left: p.x + 'px', top: p.y + 'px', width: w * p.k + 'px', height: h * p.k + 'px' });
          if (p.k < 1) small.set(spot, [...(small.get(spot) || []), it.node]);
        }
      }
      const r = relOf(it);
      if (r) {
        const t = KINDS.includes(r.kind) ? target(r.to) : null, a = r.align ? target(r.align.to) : null;
        for (const x of [t, a]) for (let u = x; u; u = u.up) place(u);
        const me = boxOf(it), g = num(r.gap, 0, 4000) ? r.gap : BASE;
        let { x, y } = me;
        if (t) {
          const b = boxOf(t);
          let sides = ['right', 'below', 'left', 'above']; // the order `near` tries them in
          if (it.el._spot) { // a flow shrinks to what the safe area leaves on that side
            const room = (side) => {
              const across = { left: b.x - g - safe.x, right: safe.x + safe.w - b.x - b.w - g }[side] ?? safe.w;
              const down = { above: b.y - g - safe.y, below: safe.y + safe.h - b.y - b.h - g }[side] ?? safe.h;
              return Math.min(1, across / me.w, down / me.h);
            };
            let side = r.kind === 'beside' ? (r.side === 'left' ? 'left' : 'right') : r.kind;
            if (side === 'near') { // the first side it fits at its own size, else the one that shrinks it least
              side = sides.reduce((m, k) => (room(k) > room(m) ? k : m));
              if (room(side) > 0) sides = [side];
            }
            const f = room(side);
            if (f > 0) { me.w *= f; me.h *= f; it.node.style.width = me.w + 'px'; it.node.style.height = me.h + 'px'; } // else no room: E-OVERFLOW
          }
          const cx = b.x + (b.w - me.w) / 2, cy = b.y + (b.h - me.h) / 2;
          const at = {
            below: [cx, b.y + b.h + g], above: [cx, b.y - g - me.h],
            right: [b.x + b.w + g, cy], left: [b.x - g - me.w, cy],
          };
          if (r.kind === 'near') {
            // the first side that fits the safe area (cross axis kept inside it), else the least spill
            const inX = (v) => clamp(v, safe.x, safe.x + safe.w - me.w), inY = (v) => clamp(v, safe.y, safe.y + safe.h - me.h);
            const spill = ([px, py]) => Math.max(0, safe.x - px, px + me.w - safe.x - safe.w) + Math.max(0, safe.y - py, py + me.h - safe.y - safe.h);
            const tries = sides.map((k) => (k === 'right' || k === 'left' ? [at[k][0], inY(at[k][1])] : [inX(at[k][0]), at[k][1]]));
            const best = tries.find((p) => spill(p) === 0) || tries.reduce((m, p) => (spill(p) < spill(m) ? p : m));
            [x, y] = [inX(best[0]), inY(best[1])];
          } else [x, y] = at[r.kind === 'beside' ? (r.side === 'left' ? 'left' : 'right') : r.kind];
          if (it.el._spot) { // kept in the safe area across the relation: a wide flow under an off-centre heading
            if (r.kind === 'beside') y = clamp(y, safe.y, safe.y + safe.h - me.h); else x = clamp(x, safe.x, safe.x + safe.w - me.w);
          }
        }
        if (a) {
          const b = boxOf(a), e = r.align.edge;
          if (e === 'left') x = b.x; else if (e === 'center') x = b.x + (b.w - me.w) / 2; else if (e === 'right') x = b.x + b.w - me.w;
          else if (e === 'top') y = b.y; else if (e === 'middle') y = b.y + (b.h - me.h) / 2; else if (e === 'bottom') y = b.y + b.h - me.h;
          if (it.el._spot) { // a flow too wide (or tall) for that edge stays in the safe area
            if (['left', 'center', 'right'].includes(e)) x = clamp(x, safe.x, safe.x + safe.w - me.w); else y = clamp(y, safe.y, safe.y + safe.h - me.h);
          }
        }
        const st = it.node.style, left = (parseFloat(st.left) || 0) + x - me.x, top = (parseFloat(st.top) || 0) + y - me.y;
        Object.assign(st, { position: 'absolute', margin: '0', left: left + 'px', top: top + 'px' });
        it.at = [left, top];
      }
      busy.delete(it); done.add(it);
    }
    for (const it of items) if (it.el._on) place(it);
    for (const it of related) place(it);
    for (const nodes of small.values()) fitLabels(nodes, Math.ceil(env.fontMin / kz));
  }

  function pass(env) {
    const { items, s, kz, dw, dh, state } = env;
    const flowed = new Set(items.filter((it) => flows(it, it.up, s.layout)));
    const related = items.filter((it) => relOf(it) && !it.implicit);
    for (const it of items) if (!flowed.has(it)) sized(it, dw, dh, env.safe);
    for (const it of items) it.laid = related.includes(it) ? 'rel' : flowed.has(it) ? 'flow' : false; // measure() reports it
    if (!flowed.size && !related.length) return flowed;
    env.settle(new Set([...flowed, ...related])); // final content (full text, every inserted item), so boxes never grow with t
    for (const it of items) it.node.style.transform = ''; // boxes are read at rest
    if (!env.inner) env.world.style.transform = ''; // a block keeps its scale
    if (flowed.size) flow(env, flowed);
    relate(env, related);
    return flowed;
  }

  // Flowed items laid out by CSS, read back and frozen as absolute boxes.
  function flow(env, flowed) {
    const { items, s, kz } = env;
    const tops = [...flowed].filter((it) => !it.up);
    const root = tops.length ? rootOf(env, new Set(tops.map((it) => (Object.hasOwn(SLOT_JUSTIFY, it.el.slot) ? it.el.slot : 'main')))) : null;
    const marks = new Map(); // a top-level node's place among the world's children (its z-order)
    for (const it of items) {
      if (!flowed.has(it)) continue;
      if (!it.up) {
        marks.set(it.node, it.node.parentElement.insertBefore(document.createComment('flow'), it.node));
        root.slot(it.el).appendChild(it.node);
      }
      inFlow(it, it.up ? it.up.el.type : s.layout, env.safe);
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
      const r = rects.get(n), p = n.parentElement;
      const q = rects.get(p) || p.getBoundingClientRect(); // (the layer of an element with a `depth`)
      n.dataset.frozen = '';
      Object.assign(n.style, {
        position: 'absolute', boxSizing: 'border-box', margin: '0', flex: 'none', gridArea: '',
        left: (r.left - q.left) / kz - p.clientLeft + 'px', top: (r.top - q.top) / kz - p.clientTop + 'px',
        width: r.width / kz + 'px', height: r.height / kz + 'px',
      });
    }
    for (const it of flowed) it.at = [parseFloat(it.node.style.left), parseFloat(it.node.style.top)];
  }

  R.layout = { pass, onSpot, CONTAINERS };
})();
