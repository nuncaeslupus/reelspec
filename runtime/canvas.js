// reelspec canvas engine: a canvas scene is elements laid out in a design space plus a
// timeline of actions, drawn as a pure function of t (no frame-to-frame state).
//
//   reelspec.element(name, {size?: [w, h], build(node, el, ctx) -> {content?, update?(st)}?})
//   reelspec.action(name, {dur, enter?, apply(st, p, entry, ctx)})
//   reelspec.registry() -> {elements: [names], actions: [names]}
//   reelspec.boxes(t)   -> [{scene, target, box}] element boxes at t in page px, camera applied
//
// Each seek resets every element's state ({tx, ty, scale, rotate, opacity, blur, clip,
// glow: null | {px, color}, spot: 0..1 dims the rest of the canvas, props}; props is a deep copy of the element, so in-place edits never outlive the seek)
// and the camera's ({x, y, scale}: the design point at the frame centre), then
// applies every entry that has started, at eased progress p, in start order. An element
// whose first entry is an `enter` action gets that entry at p = 0 until it starts.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const elements = {}, actions = {};
  const CAMERA = 'camera';
  const DEFAULT_EASE = 'out';
  // Theme colour tokens (as the theme accepts them), drawspec's aliases, and `card` (a
  // canvas background on the panel colour, spec §5).
  const TOKENS = { ...R.util.THEME_VARS, ground: '--bg', rule: '--line', card: '--panel' };

  // cubic-bezier(x1, y1, x2, y2) as a function of x, solved by bisection (deterministic).
  function bezier(x1, y1, x2, y2) {
    const at = (a, b, s) => 3 * a * s * (1 - s) * (1 - s) + 3 * b * s * s * (1 - s) + s * s * s;
    return (x) => {
      let lo = 0, hi = 1;
      for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (at(x1, x2, m) < x) lo = m; else hi = m; }
      return at(y1, y2, (lo + hi) / 2);
    };
  }
  const EASES = {
    linear: (x) => x,
    in: (x) => x * x * x,
    out: (x) => 1 - Math.pow(1 - x, 3),
    'in-out': (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    soft: bezier(0.4, 0, 0.2, 1),
    spring: (x) => 1 - Math.exp(-6 * x) * Math.cos(2.5 * Math.PI * x), // closed form, 1 at x = 1
  };

  const actionOf = (name) => {
    if (!actions[name]) throw new Error('unknown action ' + JSON.stringify(name));
    return actions[name];
  };
  const entryDur = (e) => (e.dur != null ? e.dur : actions[e.action] ? actions[e.action].dur : 0);

  // [{e, start, end}] with "+s" resolved after the previous entry's end.
  function times(timeline) {
    let prev = 0;
    return (timeline || []).map((e) => {
      const start = typeof e.at === 'string' ? prev + parseFloat(e.at.slice(1)) : e.at;
      prev = start + entryDur(e);
      return { e, start, end: prev };
    });
  }
  const anim = (s) => times(s.timeline).reduce((m, x) => Math.max(m, x.end), 0);

  function progress(x, t) {
    if (t < x.start) return 0;
    const d = x.end - x.start;
    if (d <= 0 || t >= x.end) return 1;
    const ease = EASES[x.e.ease || actionOf(x.e.action).ease || DEFAULT_EASE];
    return ease(clamp((t - x.start) / d));
  }

  // A coordinate: px, or "n%" of the parent's content extent.
  const coord = (v, extent) => (typeof v === 'string' && v.endsWith('%') ? (parseFloat(v) / 100) * extent : Number(v));

  // A colour: a theme token, else the CSS colour as given.
  const paint = (v, fallback) => (v == null ? fallback : Object.hasOwn(TOKENS, v) ? 'var(' + TOKENS[v] + ')' : v);

  function background(bg) {
    if (!bg) return '';
    if (Object.hasOwn(TOKENS, bg)) return 'var(' + TOKENS[bg] + ')';
    if (bg.startsWith('data:')) return 'center / cover no-repeat url("' + bg + '")';
    if (/^[A-Za-z][A-Za-z0-9-]*$/.test(bg) && !CSS.supports('color', bg)) {
      throw new Error('canvas bg ' + JSON.stringify(bg) + ' is neither a theme token nor a CSS colour; tokens: ' + Object.keys(TOKENS).join(', '));
    }
    return bg;
  }

  function build(s, sceneEl, ctx) {
    const [dw, dh] = s.size || [ctx.W, ctx.H];
    const k = Math.min(ctx.W / dw, ctx.H / dh);
    const stage = document.createElement('div');
    stage.className = 'canvas-stage';
    stage.style.cssText = 'position:absolute;left:0;top:0;overflow:hidden;transform-origin:0 0;width:' + dw + 'px;height:' + dh + 'px;'
      + 'transform:translate(' + (ctx.W - dw * k) / 2 + 'px,' + (ctx.H - dh * k) / 2 + 'px) scale(' + k + ')';
    stage.style.background = background(s.bg);
    const world = document.createElement('div');
    world.style.cssText = 'position:absolute;left:0;top:0;transform-origin:0 0;width:' + dw + 'px;height:' + dh + 'px';
    stage.appendChild(world); sceneEl.appendChild(stage);

    // Build parents before children (`in`); a missing parent or type is an error.
    const items = [], byId = {};
    let pending = (s.elements || []).slice();
    while (pending.length) {
      const next = pending.filter((el) => el.in && !byId[el.in]);
      const ready = pending.filter((el) => !next.includes(el));
      if (!ready.length) throw new Error('canvas element "in" names no element: ' + JSON.stringify(next[0].in));
      for (const el of ready) {
        const def = elements[el.type];
        if (!def) throw new Error('unknown element type ' + JSON.stringify(el.type));
        const node = document.createElement('div');
        node.style.position = 'absolute';
        if (el.id) node.dataset.el = el.id;
        (el.in ? byId[el.in].content : world).appendChild(node);
        const made = def.build(node, el, ctx) || {};
        const item = { el, def, node, content: made.content || node, update: made.update, box: null };
        items.push(item);
        if (el.id) byId[el.id] = item;
      }
      pending = next;
    }
    const tl = times(s.timeline).map((x, i) => ({ ...x, i })).sort((a, b) => a.start - b.start || a.i - b.i);
    for (const x of tl) {
      actionOf(x.e.action);
      if (x.e.target !== CAMERA && !byId[x.e.target]) throw new Error('timeline target names no element: ' + JSON.stringify(x.e.target));
    }
    const firsts = new Set();
    for (const x of tl) if (!firsts.has(x.e.target)) { firsts.add(x.e.target); if (actionOf(x.e.action).enter) x.first = true; }

    // Geometry once, before any seek: at / in / % against the parent's content box.
    function layout() {
      for (const it of items) {
        const parent = it.el.in ? byId[it.el.in].content : null;
        const pw = parent ? parent.clientWidth : dw, ph = parent ? parent.clientHeight : dh;
        const at = it.el.at || [0, 0], size = it.def.size || [];
        const w = at.length === 4 ? coord(at[2], pw) : size[0], h = at.length === 4 ? coord(at[3], ph) : size[1];
        const st = it.node.style;
        st.left = coord(at[0], pw) + 'px'; st.top = coord(at[1], ph) + 'px';
        if (w != null) st.width = w + 'px';
        if (h != null) st.height = h + 'px';
      }
      const o = world.getBoundingClientRect();
      for (const it of items) {
        const r = it.node.getBoundingClientRect();
        it.box = { x: (r.left - o.left) / k, y: (r.top - o.top) / k, w: r.width / k, h: r.height / k };
      }
    }
    const actx = { W: dw, H: dh, box: (id) => { if (!byId[id]) throw new Error('no element ' + JSON.stringify(id)); return byId[id].box; } };

    function update(t) {
      const st = items.map((it) => ({ tx: 0, ty: 0, scale: 1, rotate: 0, opacity: 1, blur: 0, clip: '', glow: null, spot: 0, props: structuredClone(it.el) }));
      const states = new Map(items.map((it, j) => [it.el.id, st[j]]));
      const cam = { x: dw / 2, y: dh / 2, scale: 1 };
      for (const x of tl) {
        if (t < x.start && !x.first) continue;
        const target = x.e.target === CAMERA ? cam : states.get(x.e.target);
        actionOf(x.e.action).apply(target, progress(x, t), x.e, actx);
      }
      items.forEach((it, j) => {
        const s1 = st[j], ns = it.node.style;
        ns.transform = 'translate(' + s1.tx + 'px,' + s1.ty + 'px) scale(' + s1.scale + ') rotate(' + s1.rotate + 'deg)';
        ns.opacity = s1.opacity;
        ns.filter = (s1.blur ? 'blur(' + s1.blur + 'px)' : '') + (s1.glow ? ' drop-shadow(0 0 ' + s1.glow.px + 'px ' + s1.glow.color + ')' : '');
        ns.clipPath = s1.clip;
        ns.boxShadow = s1.spot ? '0 0 0 4000px rgba(0,0,0,' + s1.spot + ')' : '';
        ns.zIndex = s1.spot ? '1' : '';
        if (it.update) it.update(s1);
      });
      world.style.transform = 'translate(' + dw / 2 + 'px,' + dh / 2 + 'px) scale(' + cam.scale + ') translate(' + -cam.x + 'px,' + -cam.y + 'px)';
    }
    update.layout = layout;
    update.items = items;
    return update;
  }

  // Element boxes at t in page px (letterbox and camera applied), for every canvas scene on
  // screen at t; elements with an id only, since targets name ids. Restores the current frame.
  function boxes(t) {
    const prev = R.now();
    R.seek(t);
    const out = [];
    R.scenes().forEach((sc, i) => {
      if (sc.name !== 'canvas' || sc.el.style.visibility !== 'visible') return;
      for (const it of sc.upd.items) {
        if (!it.el.id) continue;
        const r = it.node.getBoundingClientRect();
        out.push({ scene: i, target: it.el.id, box: { x: r.left, y: r.top, w: r.width, h: r.height } });
      }
    });
    R.seek(prev);
    return out;
  }

  R.define('canvas', { anim, build });
  Object.assign(R, {
    element: (name, def) => { elements[name] = def; },
    action: (name, def) => { actions[name] = def; },
    registry: () => ({ elements: Object.keys(elements), actions: Object.keys(actions) }),
    boxes,
    eases: EASES,
    paint,
  });
})();
