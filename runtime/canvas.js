// reelspec canvas engine: a canvas scene is elements laid out in a design space plus a
// timeline of actions, drawn as a pure function of t (no frame-to-frame state).
//
//   reelspec.element(name, {size?: [w, h], build(node, el, ctx, ptr: its pointer) -> {content?, update?(st, t, actx)}?})
//                          (span?(el) -> seconds: an element that times itself counts toward the scene's anim)
//                          (update gets the action ctx below: state(id) reads another element this frame)
//   reelspec.action(name, {dur, enter?, exit?, walks?: what points at its target goes along, comes?(entry, before): it starts from another place, where it waits (before: the entries its target had earlier), targets?: [params], words?: [what those may say instead], apply(st, p, entry, ctx, s)})
//                          (s: seconds since the entry, or its pass of a `repeat`, started;
//                          span?(entry, dur) -> its seconds; repeats: it reads `repeat` itself, s counting every pass; late:
//                          applied after every other element entry, so it reads other
//                          elements' final states; hides: a param naming an element kept
//                          hidden until the entry ends). Every action takes `repeat`, and a
//                          list of targets as one entry per target, `stagger` s apart
//                          ctx: {W, H, box(id), point(entry, param) -> a target param's
//                          centre {x, y, box}, state(ref) -> the state of the element an id or
//                          pointer names, this frame}
//   reelspec.warp(name, draw(node, box, st) -> layer): an element whose state has
//                          warp {name, ...} this frame is drawn as the layer instead; box:
//                          its design-space box this frame (where the layer's origin is 0, 0)
//   reelspec.registry() -> {elements: [names], actions: [names]}
//   reelspec.boxes(t)   -> [{scene, target, box, scale, tip?, content?}] element boxes at t in
//                          page px, camera applied, on canvas and overlay scenes; scale: the
//                          on-screen scale (letterbox x camera zoom); tip: a cursor's
//                          tip point; content: the content box of a frame (what `in` fills)
//   reelspec.motion()   -> [{pointer, action, cursor, dur, px}] each cursor move/swipe and
//                          camera zoom-to/pan/follow with its on-screen travel (page px)
//   reelspec.overlay(tpl, sceneEl, ctx), reelspec.overlayAnim(scene) -> a template scene's
//                          overlay layer around its update, and the overlay timeline's seconds
//
// An element's build may also return fit(anchors, {safe, at, W, H}) -> [x, y, w, h] | null:
// its box from its targets' boxes (def `targets`: field names) or the safe area (`room`: the
// size `at` gives), after(st, t, ctx): drawn once all the others are (ctx.live), and
// home(box) -> [x, y]: its rest point (default the box centre; a cursor's tip). A def with
// holds: <field> (a group) holds the elements that field names: they are built in its
// content like `in` children (laid out in the design space, not its content box), and its
// fit gets anchors[field]: their boxes.
//
// A def with `space: true` (a block) is a design space of its own: its content is `el.size`
// px, scaled to the node's box, and everything inside it (boxes, targets, points, travel) is
// in its px. An item's `sp` is the block it sits in, or null; `conv` maps a box between two.
//
// Each seek resets every element's state ({tx, ty, scale, sx, sy (one-axis scales), rotate, opacity, blur, clip, mask (motion.js),
// glow: null | {px, color}, spot: 0..1 dims the rest of the canvas, warp: null | {name, ...}, scroll: px its content
// box (the elements `in` it) is scrolled, letters: [effects] (actions/letters.js), flip: {axis, deg} and
// pixels: block px (actions/flip.js), boil: {copy, by} (actions/boil.js), home: [x, y] its rest point in design space,
// props}; props is a deep copy of the element, so in-place edits never outlive the seek)
// and the camera's ({x, y, scale, rotate}: the design point at the frame centre), then
// applies every entry that has started, at eased progress p, in start order. An element
// whose first entry (`set`, `animate` and `boil` aside) is an `enter` action gets that entry at p = 0 until it starts; an
// `enter` entry after an `exit` one starts from the state the exit began from.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const elements = {}, actions = {}, warps = {};
  const CAMERA = 'camera';
  const TWEENS = ['set', 'animate', 'boil']; // never an element's first entry for hiding it (below)
  const CURSOR_MOVES = ['move', 'swipe'], CAMERA_MOVES = ['zoom-to', 'pan', 'follow', 'turn']; // checked by motion()
  const DEFAULT_EASE = 'out';
  // Theme colour tokens (as the theme accepts them), drawspec's aliases, and `card` (a
  // canvas background on the panel colour, spec §5).
  const TOKENS = { ...R.util.THEME_VARS, ground: '--bg', rule: '--line', card: '--panel' };

  const actionOf = (name) => {
    if (!actions[name]) throw new Error('unknown action ' + JSON.stringify(name));
    return actions[name];
  };
  // dur, else len(text) / cps for a typing rate, else the action's default; an action's span
  // turns that into the entry's seconds.
  const baseDur = (e) => (e.dur != null ? e.dur : e.cps && typeof e.text === 'string' ? Array.from(e.text).length / e.cps
    : actions[e.action] ? actions[e.action].dur : 0);
  // `repeat` plays an entry n times over, or (`loop`) to the scene's end, one pass counting
  // toward its seconds; each target of a list starts `stagger` s after the one before.
  const listed = (e) => Array.isArray(e.target) && typeof e.target[0] === 'string';
  const passes = (e) => (e.repeat === 'loop' ? Infinity : Number.isInteger(e.repeat) ? e.repeat : 1);
  const entryDur = (e) => ((actions[e.action] || {}).span ? actions[e.action].span(e, baseDur(e)) : baseDur(e)) * (passes(e) < Infinity ? passes(e) : 1) + (listed(e) ? (e.stagger || 0) * (e.target.length - 1) : 0);
  // An entry on a list: one entry per target, each `stagger` s later, spanning its own share.
  const spread = (x) => {
    if (!listed(x.e)) return [x];
    const { stagger: lag = 0, ...e } = x.e, one = x.end - x.start - lag * (e.target.length - 1);
    return e.target.map((id, n) => ({ ...x, e: { ...e, target: id }, start: x.start + n * lag, end: x.start + n * lag + one }));
  };

  // [{e, start, end}] with "+s" resolved after the previous entry's end.
  function times(timeline) {
    let prev = 0;
    return (timeline || []).map((e) => {
      const start = typeof e.at === 'string' ? prev + parseFloat(e.at.slice(1)) : e.at;
      prev = start + entryDur(e);
      return { e, start, end: prev };
    });
  }
  // A part's animation end: its timeline's, or later for an element that times itself (a
  // type registered with span(el) -> seconds, such as run).
  const anim = (s) => Math.max(times(s.timeline).reduce((m, x) => Math.max(m, x.end), 0),
    ...(s.elements || []).map((el) => (elements[el.type] && elements[el.type].span ? elements[el.type].span(el) : 0)));

  // {p, since}: the entry's eased progress at t and its seconds, within the pass it is in. The
  // last pass ends at 1 and stays there; at `rest` a loop stands at the end of a pass.
  const easeOf = (e) => R.tween.ease(e.ease || actionOf(e.action).ease || DEFAULT_EASE);
  // {p: eased progress, n: progress in time, since: s since the pass began}
  function clock(x, t, rest) {
    const n = passes(x.e), { repeats: own, span } = actionOf(x.e.action), pass = span && !own ? span(x.e, baseDur(x.e)) : baseDur(x.e);
    const at = own || n === 1 || t < x.start || pass <= 0 ? 0 : rest && n === Infinity ? Infinity : Math.min(n - 1, Math.floor((t - x.start) / pass + 1e-9));
    const since = at === Infinity ? pass : t - x.start - at * pass, d = n === 1 || own ? x.end - x.start : pass;
    const ended = n === Infinity && !own ? at === Infinity : t >= x.end;
    if (t < x.start) return { p: 0, n: 0, since };
    if (d <= 0 || ended) return { p: 1, n: 1, since };
    const n1 = clamp(since / d);
    return { p: easeOf(x.e)(n1), n: n1, since };
  }

  // A coordinate: px, or "n%" of the parent's content extent.
  const coord = (v, extent) => (typeof v === 'string' && v.endsWith('%') ? (parseFloat(v) / 100) * extent : Number(v));

  // A colour: a theme token, else the CSS colour as given.
  const paint = (v, fallback) => (v == null ? fallback : Object.hasOwn(TOKENS, v) ? 'var(' + TOKENS[v] + ')' : v);

  // Text on a fill: black or white, whichever reads on it (the fill's OKLCH lightness; at
  // L 0.57 the two contrast about equally). Any CSS colour, var() included.
  const onPaint = (fill) => 'oklch(from ' + fill + ' clamp(0, (0.57 - l) * 1000, 1) 0 0)';

  function background(bg) {
    if (!bg) return '';
    if (Object.hasOwn(TOKENS, bg)) return 'var(' + TOKENS[bg] + ')';
    if (bg.startsWith('data:')) return 'center / cover no-repeat url("' + bg + '")';
    if (/^[A-Za-z][A-Za-z0-9-]*$/.test(bg) && !CSS.supports('color', bg)) {
      throw new Error('canvas bg ' + JSON.stringify(bg) + ' is neither a theme token nor a CSS colour; tokens: ' + Object.keys(TOKENS).join(', '));
    }
    return bg;
  }

  // A scene's overlays as {elements, timeline, base} (base: the pointer of their elements).
  function overlaysOf(scene) {
    const o = scene.overlays;
    if (!o) return null;
    return Array.isArray(o) ? { elements: o, timeline: [], base: '/overlays' } : { elements: o.elements, timeline: o.timeline || [], base: '/overlays/elements' };
  }
  const overlayAnim = (scene) => { const o = overlaysOf(scene); return o ? anim(o) : 0; };
  const keyOf = (target) => (typeof target === 'string' ? target : JSON.stringify(target));
  const PLACE = { build() {} }; // an overlay timeline's pointer or region target: an empty box on it

  // A canvas scene (s = scene.canvas), or the overlay layer of a template scene (s has no
  // elements; tpl is the template's update, run first each frame). Overlays are drawn above
  // the canvas in its design space and move with the camera, except fixed elements
  // (footnote), which stay on screen. Targeted elements (def `targets` fields, or an
  // implicit box for an overlay timeline's pointer or region target) are placed by layout
  // on their target's box: an element id, a field pointer, a region or a box (boxes.js).
  function engine(s, sceneEl, ctx, tpl) {
    // design space: the canvas's size, else the preset's (ctx.design: its narrowest output's
    // px); an overlay layer on a template scene shares the template's page px
    const [dw, dh] = s.size || (!tpl && ctx.design) || [ctx.W, ctx.H];
    const k = Math.min(ctx.W / dw, ctx.H / dh), ox = (ctx.W - dw * k) / 2, oy = (ctx.H - dh * k) / 2;
    const kz = tpl && ctx.zoom ? k * ctx.zoom : k; // on-screen: a template scene's own zoom too
    const ov = overlaysOf(ctx.scene) || { elements: [], timeline: [], base: '' };
    const stage = document.createElement('div');
    stage.className = tpl ? 'overlay-stage' : 'canvas-stage';
    stage.style.cssText = 'position:absolute;left:0;top:0;overflow:hidden;transform-origin:0 0;width:' + dw + 'px;height:' + dh + 'px;'
      + 'transform:translate(' + ox + 'px,' + oy + 'px) scale(' + k + ')';
    if (!tpl && typeof s.bg !== 'object') stage.style.background = background(s.bg); // an object: backgrounds.js
    const layer = () => {
      const d = document.createElement('div');
      d.style.cssText = 'position:absolute;left:0;top:0;transform-origin:0 0;width:' + dw + 'px;height:' + dh + 'px';
      d.dataset.layer = ''; // no element of its own (reelspec.js mixes across it)
      return stage.appendChild(d);
    };
    const world = layer(), fixed = layer();
    sceneEl.appendChild(stage);

    // Build parents before children (`in`, or held by a group); a missing parent or type is an error.
    const items = [], byId = {}, holder = {};
    const specs = [
      ...(s.elements || []).map((el, j) => ({ el, ptr: '/canvas/elements/' + j })),
      ...ov.elements.map((el, j) => ({ el, ptr: ov.base + '/' + j })),
    ];
    const add = (spec, def, parent) => {
      const { el } = spec;
      const node = document.createElement('div');
      node.style.position = 'absolute';
      if (el.id) node.dataset.el = el.id;
      parent.appendChild(node);
      if (el.mask != null) node.dataset.masked = ctx.scenePtr + spec.ptr; // for the check of what it hides
      const made = def.build(node, el, ctx, ctx.scenePtr + spec.ptr) || {};
      if (el._style) R.styles.element(node, el._style);
      const item = { ...spec, key: el.id, def, node, content: made.content || node, update: made.update, after: made.after, fit: made.fit, lay: made.lay, homeOf: made.home, parts: made.parts, rig: made.rig, unit: made.unit, steps: made.steps, water: made.water, float: made.float, box: null, j: items.length, up: inOf(el) ? byId[inOf(el)] : null };
      item.sp = item.up ? (item.up.def.space ? item.up : item.up.sp) : null;
      items.push(item);
      if (item.key != null) byId[item.key] = item;
      // the same element again at other depths (a diagram's piece): drawn in the first one's state
      for (const twin of made.twins || []) items.push({ ...item, key: null, node: twin, content: twin, lead: item, j: items.length });
      return item;
    };
    for (const { el } of specs) {
      const holds = (elements[el.type] || {}).holds;
      if (holds) for (const id of el[holds]) holder[id] = el.id;
    }
    const inOf = (el) => el.in || holder[el.id];
    let pending = specs;
    while (pending.length) {
      const next = pending.filter(({ el }) => inOf(el) && !byId[inOf(el)]);
      const ready = pending.filter((x) => !next.includes(x));
      if (!ready.length) throw new Error('canvas element "in" (or group) names no element: ' + JSON.stringify(inOf(next[0].el)));
      for (const spec of ready) {
        const def = elements[spec.el.type];
        if (!def) throw new Error('unknown element type ' + JSON.stringify(spec.el.type));
        add(spec, def, inOf(spec.el) ? byId[inOf(spec.el)].content : def.fixed ? fixed : world);
      }
      pending = next;
    }
    const tl = [...times(s.timeline).map((x, j) => ({ ...x, ptr: '/canvas/timeline/' + j })),
      ...times(ov.timeline).map((x, j) => ({ ...x, over: true, ptr: '/overlays/timeline/' + j }))]
      .flatMap(spread).map((x, i) => ({ ...x, i, key: keyOf(x.e.target) })).sort((a, b) => a.start - b.start || a.i - b.i);
    for (const x of tl) {
      actionOf(x.e.action);
      if (x.over && !byId[x.key] && (Array.isArray(x.e.target) || /^(\/|box:)/.test(x.e.target))) {
        const it = add({ el: { target: x.e.target }, implicit: true }, PLACE, world);
        it.key = x.key; byId[x.key] = it;
      }
      if (x.e.target === CAMERA ? tpl : !byId[x.key]) throw new Error('timeline target names no element: ' + JSON.stringify(x.e.target));
    }
    // for reveal.js: a text whose `words` may change swaps its text nodes, not only its text
    for (const it of items) if (it.el.words || tl.some((x) => (x.e.words || (x.e.props && x.e.props.words)) && byId[x.key] === it)) it.node.dataset.worded = '';
    // a text that is or turns to a gradient: the letters not read yet cannot be hidden one by one (reveal.js), so it is read as one
    for (const it of items) if (it.el.type === 'text' && [it.el, ...tl.filter((x) => byId[x.key] === it).flatMap((x) => [x.e, x.e.to, x.e.props])].some((o) => o && R.gradient.is(o.color))) for (const x of it.node.querySelectorAll('[data-read]')) x.dataset.whole = '';
    // a warped element and its warp layer get compositor layers of their own from the start,
    // so warping never re-rasters (partially, so seek-order dependent) what lies around them
    for (const x of tl) if (actionOf(x.e.action).warp) byId[x.key].node.style.willChange = 'transform, opacity';
    // a scrolled panel (a `scroll` on it, or on a cursor at it) shows what it cuts off by
    // scrolling, so its cut is not E-OVERFLOW (reelspec.js clipped)
    for (const x of tl) {
      if (x.e.action !== 'scroll') continue;
      let it = byId[x.key];
      if (it && it.el.type === 'cursor') {
        const moves = tl.filter((y) => y.key === x.key && y.e.action === 'move' && y.start <= x.start && typeof y.e.to === 'string');
        it = byId[moves.length ? moves[moves.length - 1].e.to : it.el.target];
      }
      for (let n = it && it.content; n; n = n === it.node ? null : n.parentElement) n.dataset.scrolls = ''; // content up to node
    }
    // What the camera's travel and zoom come to for an element, from its `depth` or that of what
    // holds it (depth.py): each element so placed gets a layer of its own, in its place.
    const share = (it) => { for (; it; it = it.up) if (it.el.depth) return 1 / (1 + it.el.depth); return 1; };
    // what an overlay's entry points at by a pointer takes its place's depth
    for (const it of items) {
      const at = it.implicit && typeof it.el.target === 'string' && items.find((x) => x.ptr && (it.el.target === x.ptr || it.el.target.startsWith(x.ptr + '/')));
      if (at && share(at) !== 1) it.el = { ...it.el, depth: 1 / share(at) - 1 };
    }
    const planes = items.filter((it) => it.node.parentNode === world && share(it) !== 1).map((it) => {
      const d = world.insertBefore(layer(), it.node);
      d.style.pointerEvents = 'none';
      it.node.style.pointerEvents ||= 'auto'; // the checks still find what it paints
      d.appendChild(it.node);
      return { layer: d, node: it.node, f: share(it) };
    });
    for (const it of items) if (it.el.blend) (planes.find((x) => x.node === it.node)?.layer || it.node).style.mixBlendMode = it.el.blend;
    // The moving world hides from a blend what lies behind it, so the scene's background is
    // drawn again inside it (backgrounds.js fills `behind`), where it stays still.
    const behind = !tpl && items.some((it) => it.el.blend) && document.createElement('div');
    if (behind) {
      behind.dataset.behind = '';
      behind.style.cssText = 'position:absolute;left:0;top:0;transform-origin:0 0;pointer-events:none;width:' + ctx.W + 'px;height:' + ctx.H + 'px';
      if (stage.style.background) { const d = behind.appendChild(document.createElement('div')); d.style.cssText = 'position:absolute;left:' + ox + 'px;top:' + oy + 'px;width:' + dw * k + 'px;height:' + dh * k + 'px'; d.style.background = stage.style.background; }
      world.prepend(behind);
    }
    const owners = new Set(items.map((it) => it.node));
    const firsts = new Set(), gone = new Set(), before = {};
    for (const x of tl) {
      const c = actionOf(x.e.action).comes; // the first that comes in from somewhere waits there
      if (c && !gone.has(x.key)) { gone.add(x.key); if (c(x.e, before[x.key] || [])) x.first = true; }
      (before[x.key] ||= []).push(x.e);
      if (firsts.has(x.key) || TWEENS.includes(x.e.action)) continue; // tweens keep it hidden
      firsts.add(x.key); if (actionOf(x.e.action).enter) x.first = true;
    }
    // What points at a figure that some entry walks, with the first entry that takes it to a
    // place of its own: from then on it goes there (a formula path starts from where it is).
    const bearer = (id) => (byId[id] && byId[id].el._held ? byId[id].el._held.by : id); // what is held goes with who holds it
    const riders = items.filter((it) => it.fit && !it.lead && it.el.target != null && byId[it.el.target] && tl.some((x) => x.key === bearer(it.el.target) && actionOf(x.e.action).walks))
      .map((it) => [it, tl.find((x) => x.key === it.key && (x.e.action === 'move' || (x.e.action === 'along' ? !(x.e.path || {}).pts : Array.isArray((x.e.to || x.e.props || {}).at))))]);
    // Each element's time on screen [from, to]: from its first entry's start when that is an
    // `enter` (else 0) to the end of its first later `exit` (else the scene's end). Passed to
    // update() as `shown`: a video's clock and kenburns run over it (elements/media.js).
    for (const it of items) it.shown = [0, ctx.dur];
    for (const x of tl) {
      const it = byId[x.key];
      if (!it) continue;
      if (x.first && actionOf(x.e.action).enter) it.shown[0] = x.start;
      else if (!it.left && actionOf(x.e.action).exit && x.start >= it.shown[0]) { it.shown[1] = passes(x.e) === Infinity ? ctx.dur : x.end; it.left = true; }
    }
    // what a block holds is on screen no longer than the block (parents come first)
    for (const it of items) if (it.sp) it.shown = [Math.max(it.shown[0], it.sp.shown[0]), Math.min(it.shown[1], it.sp.shown[1])];

    // The preset's safe area ([top, right, bottom, left] page px) in design space.
    const [sT, sR, sB, sL] = ctx.safe || [0, 0, 0, 0];
    const sx = Math.max(0, (sL - ox) / k), sy = Math.max(0, (sT - oy) / k);
    const safe = { x: sx, y: sy, w: Math.min(dw, (ctx.W - sR - ox) / k) - sx, h: Math.min(dh, (ctx.H - sB - oy) / k) - sy };

    const spaces = items.filter((it) => it.def.space);
    const zoomOf = (sp) => (sp ? sp.zk : 1);
    const sizeIn = (sp) => (sp ? sp.el.size : [dw, dh]);
    const safeIn = (sp) => (sp ? { x: 0, y: 0, w: sp.el.size[0], h: sp.el.size[1] } : safe);
    // a box of space `from` in the px of space `to` (null: the canvas)
    function conv(b, from, to) {
      if (from === to) return b;
      const w = from ? { x: from.ox + b.x * from.zk, y: from.oy + b.y * from.zk, w: b.w * from.zk, h: b.h * from.zk } : b;
      return to ? { x: (w.x - to.ox) / to.zk, y: (w.y - to.oy) / to.zk, w: w.w / to.zk, h: w.h / to.zk } : w;
    }

    const flowState = {}; // layout.js's root and slots, kept between layout passes
    // Geometry once, before any seek: at / in / % against the parent's content box, then
    // containers flowed and frozen (layout.js), then targeted elements on their targets (in
    // dependency order).
    // `<diagram id>#<part>`: the part's rest box (diagram.js), else undefined
    // (at t, when the diagram has turned into another by then)
    const partBox = (ref, t = -1) => {
      const i = ref.indexOf('#'), it = i > 0 && byId[ref.slice(0, i)], id = ref.slice(i + 1);
      if (!it || !it.partBoxes) return undefined;
      const later = it.partBoxes.filter((x) => x.at <= t && x.boxes.has(id)).pop() || it.partBoxes.find((x) => x.boxes.has(id));
      return later && later.boxes.get(id);
    };
    const owner = (ref) => (typeof ref === 'string' && !byId[ref] && partBox(ref) ? ref.slice(0, ref.indexOf('#')) : ref);
    function layout() {
      if (tpl) { tpl.layout?.(); tpl(ctx.settle); } // the template's own layout, then at rest, so its field boxes are final
      const o = world.getBoundingClientRect();
      const boxOf = (r, sp) => {
        const q = sp ? sp.content.getBoundingClientRect() : o, z = kz * zoomOf(sp);
        return { x: (r.left - q.left) / z, y: (r.top - q.top) / z, w: r.width / z, h: r.height / z };
      };
      for (const it of items) {
        const parent = it.el.in ? byId[it.el.in].content : null;
        const pw = parent ? parent.clientWidth : dw, ph = parent ? parent.clientHeight : dh;
        const at = it.el.at || [0, 0], size = (!it.def.container && Array.isArray(it.el.size) && it.el.size) || it.def.size || [];
        it.at = [coord(at[0], pw), coord(at[1], ph)];
        const w = at.length === 4 ? coord(at[2], pw) : size[0], h = at.length === 4 ? coord(at[3], ph) : size[1];
        it.room = at.length === 4 ? [w, h] : null; // the size `at` gives, if any
        const st = it.node.style;
        st.left = it.at[0] + 'px'; st.top = it.at[1] + 'px';
        if (w != null) st.width = w + 'px';
        if (h != null) st.height = h + 'px';
      }
      R.layout.pass({ items: spaces.length ? items.filter((it) => !it.sp) : items, world, s, safe, kz, dw, dh, fontMin: ctx.fontMin, state: flowState, settle: settled }); // containers and `layout:` (layout.js)
      for (const b of spaces) { // each block's content scaled to the box it got, then laid out in its own px
        const [bw, bh] = b.el.size, cs = b.content.style, nw = b.node.offsetWidth, nh = b.node.offsetHeight;
        b.zk = Math.min(nw / bw, nh / bh) || 1;
        b.content.dataset.space = b.zk;
        cs.left = (nw - bw * b.zk) / 2 + 'px'; cs.top = (nh - bh * b.zk) / 2 + 'px';
        cs.transform = 'scale(' + b.zk + ')';
        R.layout.pass({ items: items.filter((it) => it.sp === b), world: b.content, inner: true, s: {}, safe: safeIn(b), kz: kz * b.zk, dw: bw, dh: bh, fontMin: ctx.fontMin, state: {}, settle: settled });
        const at = boxOf(b.content.getBoundingClientRect());
        b.ox = at.x; b.oy = at.y;
      }
      for (const it of items) if (it.lay && !it.lead) it.lay();
      inHand();
      for (const it of items) it.box = boxOf(it.node.getBoundingClientRect(), it.sp);
      // a diagram's parts (`<id>#<part>` targets, diagram.js): their groups' union box, at rest
      for (const it of items.filter((x) => x.parts)) {
        const many = it.parts();
        it.partBoxes = (Array.isArray(many) ? many : [many]).map((parts, k) => ({ at: k ? tl.find((x) => byId[x.key] === it && x.e._k && x.e._k[it.el._key] === k).start : -1, boxes: new Map([...parts].map(([id, gs]) => {
          const rs = gs.map(R.pieces.rect), l = Math.min(...rs.map((r) => r.left)), t = Math.min(...rs.map((r) => r.top));
          return [id, boxOf({ left: l, top: t, width: Math.max(...rs.map((r) => r.right)) - l, height: Math.max(...rs.map((r) => r.bottom)) - t }, it.sp)];
        })), groups: parts }));
      }
      const placing = new Set(), placed = new Set();

      // A field pointer's box: an element's, else the union of the template's text under it
      // (walking up the pointer until some text is tagged there).
      function pointerBox(p, sp) {
        const it = items.find((x) => x.ptr && (p === x.ptr || p.startsWith(x.ptr + '/')));
        if (it) return conv(place(it), it.sp, sp);
        for (let q = ctx.scenePtr + p; tpl && q.length > ctx.scenePtr.length; q = q.slice(0, q.lastIndexOf('/'))) {
          const nodes = [...sceneEl.querySelectorAll('[data-pointer]')].filter((n) => n.dataset.pointer === q || n.dataset.pointer.startsWith(q + '/'));
          if (!nodes.length) continue;
          const rs = nodes.map((n) => { const t = R.util.textRect(n); return t.w > 0 ? t : rectOf(n); });
          const l = Math.min(...rs.map((r) => r.x)), t = Math.min(...rs.map((r) => r.y));
          const r = Math.max(...rs.map((b) => b.x + b.w)), b = Math.max(...rs.map((b) => b.y + b.h));
          return boxOf({ left: l, top: t, width: r - l, height: b - t });
        }
        throw new Error('overlay target names nothing: ' + JSON.stringify(p));
      }
      const rectOf = (n) => { const r = n.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
      function anchor(target, sp = null, t = -1) { // in the px of space `sp`
        if (Array.isArray(target)) return { x: target[0], y: target[1], w: target[2] || 0, h: target[3] || 0 };
        if (target.startsWith('/')) return pointerBox(target, sp);
        if (target.startsWith('box:')) return boxOf(R.boxRect(target, ctx.scene, sceneEl));
        if (partBox(target)) return conv(partBox(target, t), byId[owner(target)].sp, sp);
        if (!byId[target]) throw new Error('overlay target names no element: ' + JSON.stringify(target));
        return conv(place(byId[target]), byId[target].sp, sp);
      }
      function place(it) {
        if (placed.has(it)) return it.box;
        if (placing.has(it)) throw new Error('overlay targets form a cycle at ' + JSON.stringify(it.key));
        placing.add(it);
        const anchors = {};
        for (const f of it.implicit ? ['target'] : it.def.targets || []) if (it.el[f] != null) anchors[f] = anchor(it.el[f], it.sp);
        if (it.def.holds) anchors[it.def.holds] = it.el[it.def.holds].map((id) => place(byId[id]));
        const box = (it.fit && it.fit(anchors, { safe: safeIn(it.sp), at: it.at, room: it.room, W: sizeIn(it.sp)[0], H: sizeIn(it.sp)[1] })) || (anchors.target && [anchors.target.x, anchors.target.y, anchors.target.w, anchors.target.h]);
        if (box) {
          const st = it.node.style;
          // a placed flow's group sits in the flow's container: its box is from there
          const o2 = it.el._on && it.up ? boxOf(it.node.parentElement.getBoundingClientRect(), it.sp) : { x: 0, y: 0 };
          [st.left, st.top, st.width, st.height] = [box[0] - o2.x, box[1] - o2.y, box[2], box[3]].map((v) => v + 'px');
          it.box = boxOf(it.node.getBoundingClientRect(), it.sp);
        }
        placed.add(it);
        return it.box;
      }
      for (const it of items) {
        place(it);
        it.home = it.homeOf ? it.homeOf(it.box) : [it.box.x + it.box.w / 2, it.box.y + it.box.h / 2];
        it.rest = [it.node.offsetWidth, it.node.offsetHeight];
        it.maxScroll = Math.max(0, it.content.scrollHeight - it.content.clientHeight);
      }
      for (const x of tl) {
        const fs = actionOf(x.e.action).targets || [];
        if (fs.length) points.set(x.e, Object.fromEntries(fs.filter((f) => x.e[f] != null && !(actionOf(x.e.action).words || []).includes(x.e[f])).map((f) => [f, centre(anchor(x.e[f], (byId[x.key] || {}).sp, x.start))])));
      }
    }
    // The flowed items' content at the scene's last frame (layout.js measures final content).
    function settled(flowed) {
      const { st } = frame(ctx.settle);
      items.forEach((it, j) => { if (flowed.has(it) && it.update) it.update(st[j], ctx.settle, actxOf(it.sp), it.shown); });
    }
    // What is held rests where the hand has it at the end: what points at it finds it there.
    function inHand() {
      const kept = items.filter((it) => it.el._held);
      if (!kept.length) return;
      const { st } = frame(ctx.settle);
      for (const it of kept) {
        const who = byId[it.el._held.by], { grip } = it.el._held;
        who.update(st[who.j], ctx.settle, actxOf(who.sp), who.shown);
        const at = handOf(it);
        if (at) [it.node.style.left, it.node.style.top] = [at.x - it.node.offsetWidth * grip[0], at.y - it.node.offsetHeight * grip[1]].map((v) => Math.round(v) + 'px');
      }
    }
    const points = new Map(); // timeline entry -> {param: centre of its target}
    const centre = (b) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2, box: b });
    let cur = []; // this frame's states, by item
    const named = (ref) => (it) => (ref.startsWith('/') ? it.ptr && (ref === it.ptr || ref.startsWith(it.ptr + '/')) : it.key === ref);
    // an element's state as another space sees it: its travel in that space's px
    const travel = (s, it, sp) => {
      if (!s || it.sp === sp) return s;
      const r = zoomOf(it.sp) / zoomOf(sp);
      return { ...s, tx: s.tx * r, ty: s.ty * r };
    };
    // Where `ref` (an element, or a diagram's part) is drawn now, whatever carries it there (its
    // own actions, a group, its parent, its diagram): {x, y: its middle, w, h, seen: its opacity} in the px of
    // `node` as it would be with no transform of its own. Null for a box, a pointer or a point.
    // Read off the page, so only from an element's `after`, once all are drawn.
    const live = (ref, node) => {
      if (typeof ref !== 'string' || /^(\/|box:)/.test(ref)) return null;
      const i = ref.indexOf('#'), whole = byId[ref], it = whole || byId[ref.slice(0, i)], st = it && cur[it.j];
      if (!st) return null;
      const box = (els) => {
        const rs = els.map(R.pieces.rect), l = Math.min(...rs.map((r) => r.left)), t = Math.min(...rs.map((r) => r.top));
        const w = Math.max(...rs.map((r) => r.right)) - l, h = Math.max(...rs.map((r) => r.bottom)) - t;
        return { x: l + w / 2, y: t + h / 2, w, h };
      };
      let at;
      if (whole) {
        at = box([it.node]);
        const q = st.rotate * Math.PI / 180, [cos, sin] = [Math.abs(Math.cos(q)), Math.abs(Math.sin(q))], flat = (it.node.offsetHeight * st.sy) / (it.node.offsetWidth * st.sx);
        if (q && flat > 0 && flat < Infinity) { at.w /= cos + sin * flat; at.h = at.w * flat; } // its own box, not the one around it turned
      }
      else {
        // in a diagram that turns into another: on its way from its place there to its place here
        const b = st.become || { to: 0, p: 1 }, of = (k) => { const gs = it.partBoxes[k] && it.partBoxes[k].groups.get(ref.slice(i + 1)); return gs && box(gs); };
        const to = of(b.to) || of(b.to - 1) || it.partBoxes.map((_, k) => of(k)).find(Boolean), from = of(b.to - 1) || to;
        at = Object.fromEntries(Object.keys(to).map((k) => [k, from[k] + (to[k] - from[k]) * b.p]));
      }
      const own = node.style.transform, probe = node.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg'));
      probe.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px';
      node.style.transform = 'none';
      const m = probe.getScreenCTM(), c = new DOMPoint(at.x, at.y).matrixTransform(m.inverse()), k = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c));
      node.style.transform = own;
      probe.remove();
      return { x: c.x, y: c.y, w: at.w / k, h: at.h / k, seen: st.opacity };
    };
    // The camera's way to centre c, a point of `ref`: further for what moves less than it does.
    const aim = (ref, c) => {
      const it = typeof ref !== 'string' ? null : ref.startsWith('/') ? items.find((x) => x.ptr && (ref === x.ptr || ref.startsWith(x.ptr + '/'))) : byId[owner(ref)];
      const f = it ? share(it) : 1;
      return f === 1 ? c : { x: dw / 2 + (c.x - dw / 2) / f, y: dh / 2 + (c.y - dh / 2) / f };
    };
    const makeActx = (sp) => ({
      live, aim,
      W: sizeIn(sp)[0], H: sizeIn(sp)[1],
      // (a diagram's piece: its first place, or with an entry e where it is as e starts)
      box: (id, e) => { const t = e ? (tl.find((y) => y.e === e) || { start: -1 }).start : -1; if (partBox(id)) return conv(partBox(id, t), byId[owner(id)].sp, sp); if (!byId[id]) throw new Error('no element ' + JSON.stringify(id)); return conv(byId[id].box, byId[id].sp, sp); },
      rig: (id) => byId[id].rig && byId[id].rig(), // what a figure's steps depend on (person.js)
      spot: (id) => byId[id].el._spot, // a placed flow's own [w, h] (layout.js onSpot)
      point: (e, f) => points.get(e)[f],
      state: (ref) => (typeof ref === 'string' ? travel(cur[items.findIndex(named(owner(ref)))], items.find(named(owner(ref))), sp) : undefined),
      // where the middle of a diagram's piece is now: on its way as the diagram turns into
      // others, moved by its own entries and with the diagram; null for anything else
      piece: (ref) => {
        const i = typeof ref === 'string' ? ref.indexOf('#') : -1, it = i > 0 && byId[ref.slice(0, i)], own = cur[items.findIndex(named(ref))], st = it && cur[it.j];
        if (!it || !it.partBoxes || !own || !st || own === st) return null;
        const at = (k) => { const q = it.partBoxes[k] && it.partBoxes[k].boxes.get(ref.slice(i + 1)); return q && centre(q); };
        const b = st.become || { to: 0, p: 1 }, to = at(b.to) || at(b.to - 1) || centre(partBox(ref)), from = at(b.to - 1) || to;
        const x = from.x + (to.x - from.x) * b.p + own.tx - st.home[0], y = from.y + (to.y - from.y) * b.p + own.ty - st.home[1];
        const q = st.rotate * Math.PI / 180, [kx, ky] = [st.scale * st.sx, st.scale * st.sy];
        const c = { x: st.home[0] + st.tx + x * kx * Math.cos(q) - y * ky * Math.sin(q), y: st.home[1] + st.ty + x * kx * Math.sin(q) + y * ky * Math.cos(q) };
        return centre(conv({ ...c, w: 0, h: 0 }, it.sp, sp));
      },
      camAt: (e) => { const x = tl.find((y) => y.e === e); return frame(x.start, x).cam; }, // the camera as e starts
    });
    const actxs = new Map([null, ...spaces].map((sp) => [sp, makeActx(sp)])), actxOf = (sp) => actxs.get(sp);

    // A copy of an element's fields that a frame may change; its drawing, which nothing edits, is shared.
    const propsOf = ({ src, ...own }) => ({ ...structuredClone(own), ...(src !== undefined && { src }) });

    // Every state at t: element entries in start order, then camera entries (so a camera
    // entry reads its target's final state this frame).
    // `stop`: a camera entry; the camera stops before it (its state at that entry's start).
    // `lean`: only for where things are: what no entry touches keeps its fields uncopied.
    const touched = new Set([...tl.map((x) => x.key), ...items.filter((it) => it.lead || it.def.goes).map((it) => it.key)]);
    function frame(t, stop, lean) {
      const st = items.map((it) => ({ tx: 0, ty: 0, scale: 1, sx: 1, sy: 1, rotate: 0, opacity: 1, blur: 0, clip: '', mask: null, glow: null, spot: 0, scroll: 0, warp: null, gone: null, home: it.home, props: lean && !touched.has(it.key) ? it.el : propsOf(it.el) }));
      const states = new Map(items.map((it, j) => [it.key, st[j]]));
      const prev = cur;
      cur = st;
      const cam = { x: dw / 2, y: dh / 2, scale: 1, rotate: 0, jolt: [0, 0] };
      for (const pass of ['element', 'late', 'camera']) {
        const onCam = pass === 'camera';
        for (const x of tl) {
          if (onCam && x === stop) break;
          if ((x.e.target === CAMERA) !== onCam || (t < x.start && !x.first)) continue;
          const a = actionOf(x.e.action), s = onCam ? cam : states.get(x.key);
          if (!onCam && !a.late !== (pass === 'element')) continue;
          if ((a.targets || []).length && !points.has(x.e)) continue; // layout's settle runs before targets have points
          // an entry after an exit starts from the state before that exit
          if (a.exit && !s.gone) s.gone = { tx: s.tx, ty: s.ty, scale: s.scale, opacity: s.opacity, blur: s.blur, clip: s.clip, mask: s.mask, sx: s.sx, sy: s.sy };
          else if (a.enter && s.gone) { Object.assign(s, s.gone); s.gone = null; }
          const { p, n, since } = clock(x, t, update.still || t >= ctx.settle);
          if (x.e.unit && !onCam && byId[x.key].el.type === 'text') { R.letters.byUnit(s, a, x.e, n, since, easeOf(x.e)); continue; }
          a.apply(s, p, x.e, actxOf(onCam ? null : byId[x.key].sp), since);
        }
      }
      // an action's `hides` param names an element kept hidden until that entry ends (morph's `to`)
      for (const x of tl) { const h = actionOf(x.e.action).hides; if (h && (t < x.end || passes(x.e) === Infinity) && states.has(x.e[h])) { const s = states.get(x.e[h]); s.shown ??= s.opacity; s.opacity = 0; } }
      items.forEach((it, j) => { if (it.lead) st[j] = st[it.lead.j]; });
      if (stop) cur = prev;
      return { st, cam };
    }

    // The hand that holds it (between the two, for both), in the px of what it is in.
    function handOf(it) {
      const { by, hand } = it.el._held, { node } = byId[by];
      const at = (node._hand && (hand === 'both' ? [0, 1] : [hand === 'left' ? 0 : 1]).map((i) => node._hand(i)).filter(Boolean)) || [];
      if (!at.length) return null;
      return new DOMPoint(...['x', 'y'].map((c) => at.reduce((n, q) => n + q[c], 0) / at.length)).matrixTransform(R.finish.plane(it.node.parentNode).inverse());
    }

    function hold(it, st) {
      const { by, grip } = it.el._held, who = byId[by], s = st[it.j], ns = it.node.style, at = handOf(it);
      if (!at) return;
      const { x, y } = at, w = it.node.offsetWidth, h = it.node.offsetHeight;
      const z = [Math.abs(s.scale * s.sx), Math.abs(s.scale * s.sy)];
      const dx = x - it.node.offsetLeft - w / 2 - (grip[0] - 0.5) * w * z[0], dy = y - it.node.offsetTop - h / 2 - (grip[1] - 0.5) * h * z[1];
      ns.transform = 'translate(' + dx + 'px,' + dy + 'px) ' + ns.transform;
      ns.opacity = s.opacity * st[who.j].opacity;
      s.tx += dx; s.ty += dy;
    }

    // A boat goes with the waves of its sea (layers.py finds it).
    function float(it, st, t) {
      const a = st[it.j], sinks = 0.08 * dh, top = it.node.offsetTop + a.ty, left = it.node.offsetLeft + a.tx;
      const all = items.filter((o) => !o.up && !o.lead && it.el._afloat.includes(o.el._sea)).map((o) => ({ o, x: o.node.offsetLeft + st[o.j].tx, y: o.node.offsetTop + st[o.j].ty, w: o.node.offsetWidth, h: o.node.offsetHeight }));
      // the one it is in by now, the nearest of them; else the one whose edge is nearest
      const foot = top + it.node.offsetHeight, away = (s) => Math.max(s.y + s.h * s.o.el._of.horizon - sinks - foot, foot - s.y - s.h, left - s.x - s.w, s.x - left - it.node.offsetWidth, 0);
      const s = all.reduce((p, q) => (away(q) <= away(p) ? q : p));
      // a sea to the edge of the picture goes on past it
      it.float(s.o, a, t, { dx: left - s.x, dy: top - s.y, home: a.ty - st[s.o.j].ty, shores: [s.x <= 0 ? -Infinity : 0, s.x + s.w >= dw ? Infinity : s.w], sinks });
    }

    // Who is in front of whom (layers.py): the place of each element by now, or null as they are listed.
    const ranks = (s._layers || []).map(([from, order]) => [from, new Map(order.map((n, k) => ['/canvas/elements/' + n, k]))]);
    function rankAt(t) {
      let now = null;
      if (ranks.length) for (const [from, r] of ranks) if (from <= t + 1e-9) now = r;
      return now;
    }

    // What goes by itself (def `goes`: wheels, legs). `st.trod`: how far forwards it has come, in the
    // units of its drawing, summed over a fixed grid of moments, so that it is a function of t alone
    // and that a scale or a size counts for the way made at that size; `st.pace`: units a second now, and
    // `st.sure` 0 to 1: how long ago it started and how soon it stops, as a share of EASE s.
    const goers = items.filter((it) => it.def.goes), TICK = 1 / 30, EASE = 0.25, sums = [goers.map(() => 0)], paces = [];
    let grid = null; // the states at the last moment summed
    // The way forwards from one moment to another.
    function stride(from, to, it, dt) {
      const s = to[it.j], [w, h] = R.tween.size(s.size, it.rest), unit = it.unit(w, h) || 1;
      let turn = 0, k = 1, way = 0;
      for (let q = it; q; q = q.up) {
        const a = from[q.j], b = to[q.j];
        turn += (b.rotate * Math.PI) / 180;
        k *= Math.max(0.02, Math.abs(b.scale * b.sx)) * (q !== it && q.def.space ? q.zk : 1);
        way += ((b.tx - a.tx) * Math.cos(turn) + (b.ty - a.ty) * Math.sin(turn)) / k;
      }
      return ((s.props.flip ? -way : way) + (s.props.speed ?? it.el._of.speed ?? 0) * dt) / unit;
    }
    const steps = (it, way, dt) => (it.steps ? it.steps(way, Math.abs(way) / dt) : way);
    function goes(t) {
      const n = Math.floor(t / TICK + 1e-6), end = Math.max(1, Math.ceil(ctx.dur / TICK - 1e-6)), at = (u) => frame(u, undefined, true).st;
      while (sums.length <= Math.max(n, Math.min(end, n + Math.ceil(EASE / TICK) + 1))) {
        const k = sums.length, last = grid || at((k - 1) * TICK), next = at(k * TICK), ways = goers.map((it) => stride(last, next, it, TICK));
        paces.push(ways.map((way) => Math.abs(way) / TICK));
        sums.push(goers.map((it, i) => sums[k - 1][i] + steps(it, ways[i], TICK)));
        grid = next;
      }
      const rest = t - n * TICK, tick = Math.min(n, paces.length - 1), from = rest > 1e-6 && at(n * TICK), now = from && at(t);
      return goers.map((it, i) => {
        const pace = (k) => paces[Math.max(0, Math.min(paces.length - 1, k))][i], goesIn = (k) => pace(k) > 0.5;
        const way = from ? stride(from, now, it, rest) : 0;
        let a = tick, b = tick; // the ticks it goes in without a stop; the scene's ends are none
        while (a > 0 && tick - a < 9 && goesIn(a - 1)) a -= 1;
        while (b < end - 1 && b - tick < 9 && goesIn(b + 1)) b += 1;
        const since = a > 0 ? t - a * TICK : EASE, until = b < end - 1 ? (b + 1) * TICK - t : EASE;
        const u = rest / TICK - 0.5, near = pace(tick + (u < 0 ? -1 : 1));
        return {
          trod: sums[n][i] + (way ? steps(it, way, Math.abs(way) / Math.max(1e-9, pace(tick))) : 0),
          pace: pace(tick) + (goesIn(tick + (u < 0 ? -1 : 1)) ? (near - pace(tick)) * Math.abs(u) : 0),
          sure: goesIn(tick) ? Math.max(0, Math.min(1, since / EASE, until / EASE)) : 0,
        };
      });
    }
    function update(t) {
      if (tpl) tpl(t);
      const went = goers.length ? goes(t) : [];
      const { st, cam } = frame(t);
      goers.forEach((it, i) => Object.assign(st[it.j], went[i]));
      if (update.still) Object.assign(cam, { x: dw / 2, y: dh / 2, scale: 1, rotate: 0, jolt: [0, 0] });
      // at rest for measure(), an element an exit hid, and nothing showed again, stands where
      // it was last shown, not where the exit carried it (a sheet that slides out past the
      // frame is not E-OVERFLOW)
      const shrunk = (s) => Math.abs(s.scale * s.sx * s.sy) <= 0.001; // to nothing, still solid
      if (update.still) for (const s of st) if (s.gone && (s.opacity <= 0.001 || shrunk(s))) Object.assign(s, { opacity: 0, tx: s.gone.tx, ty: s.gone.ty, scale: s.gone.scale, sx: s.gone.sx, sy: s.gone.sy });
      update.cam = cam;
      for (const it of items) R.tween.unpaint(it.node); // all before any draws: a diagram writes on its pieces' shapes
      // What is on a figure that walks goes where the figure goes: a balloon over a `person` (at
      // rest for measure(), not out of the picture).
      for (const [it, own] of riders) {
        const on = byId[bearer(it.el.target)], s = travel(st[on.j], on, it.sp);
        const left = !own || t < own.start ? 1 : own.e.action === 'along' ? 0 : 1 - clock(own, t, update.still || t >= ctx.settle).p;
        if (update.still && (on.box.x + on.box.w + st[on.j].tx < 1 || on.box.x + st[on.j].tx > dw - 1)) continue;
        st[it.j].tx += s.tx * left; st[it.j].ty += s.ty * left;
      }
      const rank = rankAt(t);
      items.forEach((it, j) => {
        const s1 = st[j], ns = it.node.style;
        // a scrolled parent's content moves up (clamped to its overflow, like scrollTop)
        const lift = it.up ? Math.max(0, Math.min(it.up.maxScroll, st[it.up.j].scroll)) : 0;
        ns.transform = 'translate(' + s1.tx + 'px,' + (s1.ty - lift) + 'px) ' + R.scaled(s1) + ' rotate(' + s1.rotate + 'deg)'
          + (s1.flip && s1.flip.deg ? ' perspective(1400px) rotate' + (s1.flip.axis === 'x' ? 'X' : 'Y') + '(' + s1.flip.deg + 'deg)' : '');
        ns.opacity = s1.opacity;
        ns.filter = ((s1.props.filter ? R.looks.filter(it.node, s1.props.filter) + ' ' : '') + (s1.boil ? R.boil(s1.boil, dw, dh) + ' ' : '') + (s1.blur ? 'blur(' + s1.blur + 'px)' : '') + (s1.glow ? ' drop-shadow(0 0 ' + s1.glow.px + 'px ' + s1.glow.color + ')' : '') + (s1.pixels ? ' ' + R.pixels(s1.pixels) : '')).trim();
        ns.clipPath = s1.clip;
        ns.boxShadow = s1.spot ? '0 0 0 4000px rgba(0,0,0,' + s1.spot + ')' : '';
        ns.zIndex = rank && !it.up ? String(s1.spot ? 2 * specs.length : rank.get(it.ptr) ?? specs.length) : s1.spot ? '1' : '';
        R.letters.clear(it.node);
        if (it.update) it.update(s1, t, actxOf(it.sp), it.shown);
        // a diagram's colours reach the pieces that are elements too, but for the ones they set
        if ('piece' in it.node.dataset) for (const k of ['fill', 'stroke', 'color']) s1[k] ??= st[it.up.j][k];
        R.tween.paint(it.node, s1, owners);
        if (s1.letters) R.letters.draw(it.node, s1);
        R.mask(it.node, s1.mask); // last: its px follow the size drawn now
        R.cutout(it.node, s1);
      });
      world.style.transform = 'translate(' + dw / 2 + 'px,' + dh / 2 + 'px) ' + (cam.rotate ? 'rotate(' + cam.rotate + 'deg) ' : '') + 'scale(' + cam.scale + ') translate(' + -cam.x + 'px,' + -cam.y + 'px)';
      if (behind) behind.style.transform = 'translate(' + cam.x + 'px,' + cam.y + 'px) scale(' + 1 / cam.scale + ') ' + (cam.rotate ? 'rotate(' + -cam.rotate + 'deg) ' : '') + 'translate(' + (-dw / 2 - ox / k) + 'px,' + (-dh / 2 - oy / k) + 'px) scale(' + 1 / k + ')';
      // a plane at another depth: the camera's own transform undone, then its share of it
      for (const { layer: d, node, f } of planes) {
        const [jx, jy] = cam.jolt, x = dw / 2 + (cam.x - jx - dw / 2) * f + jx, y = dh / 2 + (cam.y - jy - dh / 2) * f + jy, z = Math.pow(cam.scale, f - 1);
        d.style.transform = x === cam.x && y === cam.y && z === 1 ? '' : 'translate(' + cam.x + 'px,' + cam.y + 'px) scale(' + z + ') translate(' + -x + 'px,' + -y + 'px)';
        d.style.zIndex = node.style.zIndex;
      }
      // what a person holds goes where the hand is drawn
      for (const it of items) if (it.el._held) hold(it, st);
      for (const it of items) if (it.el._afloat != null) float(it, st, t);
      R.finish.cast(items, update.still ? null : st);
      for (const it of items) if (it.after) it.after(st[it.j], t, actxOf(it.sp)); // what follows others, now that they are drawn
      // A warp (genie) draws its element as copies in a layer on top of its root layer
      // (world or fixed: not clipped by a parent), which it hides; once every element is
      // drawn, so a parent's copies show its children now. Its box: the rest box moved as
      // the node is this frame (its own and its parents' tx/ty, less their scroll).
      for (const it of items) { it.warped?.remove(); it.warped = null; }
      items.forEach((it, j) => {
        if (!st[j].warp) return;
        let x = it.box.x + st[j].tx, y = it.box.y + st[j].ty, root = it;
        for (; root.up && root.up !== it.sp; root = root.up) { // up to the canvas, or the block it is in
          const p = st[root.up.j];
          x += p.tx; y += p.ty - Math.max(0, Math.min(root.up.maxScroll, p.scroll));
        }
        it.warped = warps[st[j].warp.name](it.node, { ...it.box, x, y }, st[j]);
        it.warped.style.zIndex ||= root.node.style.zIndex;
        if (it.el.blend) it.warped.style.mixBlendMode = it.el.blend;
        // over the rest, as without a depth: in a layer of its own that goes with the element's
        const plane = planes.find((x) => x.node === root.node);
        if (plane) {
          const top = world.appendChild(plane.layer.cloneNode());
          top.style.zIndex = it.warped.style.zIndex;
          top.appendChild(it.warped);
          it.warped = top;
        } else root.node.parentNode.appendChild(it.warped);
        it.node.style.opacity = 0;
      });
    }
    // For measure(): tags each element's text nodes with the element's pointer (at the
    // settled frame; text drawn inside an SVG picture, such as a logo's wordmark, is part of
    // the picture and never board text, nor is aria-hidden text) and returns Map(node -> its smallest on-screen scale): the letterbox
    // times the smallest camera scale at 8 points over every entry, so an overshooting ease
    // counts (fixed elements: the letterbox only).
    function textScales() {
      const at = [0, ...tl.flatMap((x) => Array.from({ length: 9 }, (_, i) => x.start + (x.end - x.start) * i / 8))];
      const zooms = at.map((t) => frame(t).cam.scale), zoom = (it) => Math.min(...zooms.map((z) => Math.pow(z, share(it))));
      update(ctx.settle);
      const owners = new Set(items.map((it) => it.node)), out = new Map();
      const ownerOf = (n) => { while (!owners.has(n)) n = n.parentElement; return n; };
      const texty = (n) => [...n.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim());
      for (const it of items) {
        if (it.implicit) continue;
        const z = (it.def.fixed ? k : k * zoom(it)) * zoomOf(it.sp);
        out.set(it.node, z); // the element's own: for text it redraws (a chart's labels)
        const whole = it.node.querySelector(':scope > [data-whole]');
        if (whole) { // many small boxes that read as one text (math), its smallest size counting
          const px = (n) => parseFloat(getComputedStyle(n).fontSize);
          whole.dataset.pointer = ctx.scenePtr + it.ptr + '/text';
          const sizes = [...whole.querySelectorAll('span')].filter(texty).map(px);
          out.set(whole, sizes.length ? z * Math.min(...sizes) / px(whole) : z);
          continue;
        }
        for (const n of [it.node, ...it.node.querySelectorAll('*')]) {
          if (n.dataset.pointer || (!texty(n) && !n.querySelector(':scope > [data-word]')) || ownerOf(n) !== it.node || n.closest('svg, [aria-hidden="true"]')) continue;
          // the element's `text` field when the node shows exactly it, else the element
          n.dataset.pointer = ctx.scenePtr + it.ptr + (n.dataset.word != null ? '/words/' + n.dataset.word.replaceAll('~', '~0').replaceAll('/', '~1') : it.el.text != null && n.textContent === String(it.el.text) ? '/text' : '');
          out.set(n, z);
        }
      }
      return out;
    }
    // For motion checks: each cursor move or swipe and camera move with its start-to-end
    // on-screen travel in page px (design px x letterbox x the larger camera zoom; a zoom
    // adds half the frame width per e-fold of scale). Leaves the frame to the caller's seek.
    function motion() {
      const out = [];
      for (const x of tl) {
        const onCam = x.e.target === CAMERA;
        if (!(onCam ? CAMERA_MOVES : CURSOR_MOVES).includes(x.e.action)) continue;
        // a loop is back at its start by x.end; a repeat travels this far in each of its passes
        const a = frame(x.start), b = frame(passes(x.e) === Infinity ? x.end - 1e-6 : x.end), zoom = Math.max(a.cam.scale, b.cam.scale);
        let px;
        if (onCam) {
          px = Math.hypot(b.cam.x - a.cam.x, b.cam.y - a.cam.y) * k * zoom + Math.abs(Math.log(b.cam.scale / a.cam.scale)) * ctx.W / 2 + Math.abs(b.cam.rotate - a.cam.rotate) * Math.PI / 180 * ctx.W / 2;
        } else {
          const j = items.indexOf(byId[x.key]), at = (f) => [f.st[j].home[0] + f.st[j].tx, f.st[j].home[1] + f.st[j].ty];
          const [p, q] = [at(a), at(b)];
          px = Math.hypot(q[0] - p[0], q[1] - p[1]) * kz * zoomOf(items[j].sp) * (items[j].def.fixed ? 1 : Math.pow(zoom, share(items[j])));
        }
        out.push({ pointer: ctx.scenePtr + x.ptr, action: x.e.action, cursor: !onCam, dur: passes(x.e) === 1 ? x.end - x.start : baseDur(x.e), px });
      }
      return out;
    }
    Object.assign(update, { layout, share, items, onCanvas: (it) => conv(it.box, it.sp, null), textScales, motion, safe, size: [dw, dh], k: kz, still: false, cam: null });
    return update;
  }
  const build = (s, sceneEl, ctx) => engine(s, sceneEl, ctx, null);
  // A template scene's overlays above its update `tpl`.
  const overlay = (tpl, sceneEl, ctx) => engine({ elements: [], timeline: [] }, sceneEl, ctx, tpl);

  // Element boxes at t in page px (letterbox and camera applied), for every canvas scene on
  // screen at t; elements with an id only, since targets name ids. Restores the current frame.
  function boxes(t) {
    const prev = R.now();
    R.seek(t);
    const out = [];
    R.scenes().forEach((sc, i) => {
      if (!sc.upd.items || sc.el.style.visibility !== 'visible') return;
      for (const it of sc.upd.items) {
        if (!it.el.id) continue;
        const r = it.node.getBoundingClientRect(), tip = it.node.querySelector('[data-tip]');
        const scale = sc.upd.k * (it.def.fixed ? 1 : Math.pow(sc.upd.cam.scale, sc.upd.share(it))) * (it.sp ? it.sp.zk : 1);
        const row = { scene: i, target: it.el.id, box: { x: r.left, y: r.top, w: r.width, h: r.height }, scale };
        if (tip) { const q = tip.getBoundingClientRect(); row.tip = { x: q.left, y: q.top }; }
        if (it.content !== it.node) { const c = it.content.getBoundingClientRect(); row.content = { x: c.left, y: c.top, w: c.width, h: c.height }; }
        out.push(row);
      }
    });
    R.seek(prev);
    return out;
  }

  // Every scene's cursor and camera moves (engine motion()), pointers from the board root.
  function motion() {
    const prev = R.now();
    const out = R.scenes().flatMap((sc) => (sc.upd.motion ? sc.upd.motion() : []));
    R.seek(prev);
    return out;
  }

  R.define('canvas', { anim, build });
  Object.assign(R, {
    element: (name, def) => { elements[name] = def; },
    action: (name, def) => { actions[name] = def; },
    warp: (name, draw) => { warps[name] = draw; },
    registry: () => ({ elements: Object.keys(elements), actions: Object.keys(actions) }),
    boxes,
    motion,
    overlay,
    overlayAnim,
    paint,
    onPaint,
  });
})();
