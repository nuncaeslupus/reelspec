// animate (R24): tweens the keys of `to` from their value at the entry's start (the state
// the earlier entries left this frame) at eased progress p. Numbers tween here; fill,
// stroke, color and size become R.tween.mix values that tween.js draws after the element's
// update (colours in OKLab, from the element's own value when nothing tweened it before).
// along (R22): the element's centre at the share of its path's length that the pass's eased
// progress gives, the path taken as it is at t (a connector's targets' final states this
// frame: along is `late`); trail and rotate: auto are functions of the same t.
// wipe-in / wipe-out (R29): st.clip at share k shown, from a side or radial; with `soft` or
// `angle`, st.mask = {k, angle (null: radial), soft}, drawn by R.mask. marquee (R30):
// a group's content offset (props._shift) = (speed x seconds since) mod |by|, signed as by.
// morph (R33): while 0 < p < 1 the element is drawn as a 'morph' warp: a box tweened from
// its own box to `to`'s, radius and fill mixed from their painted values, holding copies of
// both elements that crossfade; `to` stays hidden until the end (canvas.js `hides`), and
// the element is hidden from then on. animate's `level` tweens props.level (a waveform's).
'use strict';
(() => {
  const R = window.reelspec;
  const { mix } = R.tween;
  const lerp = (a, b, p) => a + (b - a) * p;

  // R.animate(st, p, entry, ctx): an animate entry's apply (set's animate keys use it at p = 1)
  R.action('animate', {
    dur: 0.4,
    apply: (R.animate = (st, p, e, ctx) => {
      const to = e.to;
      for (const k of ['opacity', 'rotate', 'scale']) if (to[k] != null) st[k] = lerp(st[k], to[k], p);
      if (to.data != null) { // a chart's values (elements/chart.js)
        st.props._turn = p < 1 ? { from: st.props.data, to: to.data, k: p } : null; // for a pie's names (pie.js)
        st.props.data = R.mixData(st.props.data, to.data, p);
      }
      for (const [k, usual] of [['turn', 30], ['tilt', 20]]) if (to[k] != null) st.props[k] = lerp(st.props[k] ?? usual, to[k], p); // a solid's (elements/space.js)
      if (to.dims) st.props.dims = to.dims.map((v, i) => lerp((st.props.dims || R.solidDims(st.props.kind))[i], v, p));
      if (to.head != null) st.props.head = lerp(st.props.head ?? 0, to.head, p); // an animal's (elements/animal.js)
      if (to.y != null) st.props.y = lerp(st.props.y, to.y, p); // a chart-ref's value (elements/chart.js)
      for (const k of ['fill', 'stroke', 'color']) {
        if (to[k] == null) continue;
        if (k === 'stroke' || (!R.gradient.is(to[k]) && !R.gradient.is(st.props[k]))) { st[k] = mix(st[k], R.paint(to[k]), p); continue; }
        // to or from a gradient: the field itself turns (paints.js)
        st.props[k] = R.gradient.between(st[k] !== undefined ? st[k] : st.props[k], to[k], k === 'color' ? 'var(--ink)' : st.props.hand || ['line', 'arc'].includes(st.props.kind) ? 'none' : 'var(--ac)', p);
        st[k] = undefined;
      }
      if (to.filter != null) st.props.filter = R.looks.tween(st.props.filter, to.filter, p);
      const box = to.at && ctx.box(e.target, e); // design space, at rest; null while layout settles (no move then)
      if (box) {
        st.tx = lerp(st.tx, to.at[0] - box.x, p);
        st.ty = lerp(st.ty, to.at[1] - box.y, p);
      }
      const size = to.size || (to.at && to.at.length === 4 ? to.at.slice(2) : null);
      if (size) st.size = mix(st.size, size, p);
      if (to.width != null) st.width = mix(st.width, to.width, p); // the line's (elements draw it)
      if (to.mask != null && st.props.mask != null) st.props.mask = R.cutout.tween(st.props.mask, to.mask, p);
      if (to.level != null) st.props.level = lerp(st.props.level != null ? st.props.level : 0.6, to.level, p);
      if (e.origin) st.origin = e.origin;
    }),
  });

  const SVGNS = 'http://www.w3.org/2000/svg';
  let probe = null; // a hidden path that measures connector paths
  function measure(d) {
    if (!probe) {
      const g = document.createElementNS(SVGNS, 'svg');
      g.style.cssText = 'position:absolute;width:0;height:0;visibility:hidden';
      probe = g.appendChild(document.createElementNS(SVGNS, 'path'));
      document.body.appendChild(g);
    }
    probe.setAttribute('d', d);
    const L = probe.getTotalLength();
    return (s) => { const q = probe.getPointAtLength(L * s); return { x: q.x, y: q.y }; };
  }
  // A polyline's point at share s of its length.
  function polyline(pts) {
    const legs = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
    const L = legs.reduce((a, b) => a + b, 0);
    return (s) => {
      let rest = L * s, i = 0;
      while (i < legs.length - 1 && rest > legs[i]) rest -= legs[i++];
      const k = legs[i] ? rest / legs[i] : 0, [a, b] = [pts[i], pts[i + 1]];
      return { x: a[0] + (b[0] - a[0]) * k, y: a[1] + (b[1] - a[1]) * k };
    };
  }
  const HEAD = 20; // the longest outline of an arrow's head, in the drawing's units
  // The parts of an arrow's line, in order: it is in parts where a label or a box cuts it. A part
  // goes on from the end of the one before and away from it. The others in the group come back to
  // the line: a head's outline, the bars at an end, a pen's second stroke.
  function lineParts(node, id) {
    const all = [...node.querySelectorAll('[data-id="' + CSS.escape(id) + '"]')].map((g) => [...g.querySelectorAll('path[data-line]')]).find((l) => l.length) || [];
    const parts = all.slice(0, 1);
    for (const n of all.slice(1)) {
      if ('on' in n.dataset) { parts.push(n); continue; } // it says so itself: a map's route over the date line
      const last = parts[parts.length - 1], L = last.getTotalLength(), N = n.getTotalLength(), steps = Math.max(2, Math.ceil(L));
      const line = Array.from({ length: steps + 1 }, (_, i) => last.getPointAtLength((L * i) / steps));
      // how far a point is from the line, and whether the line's end is what it is nearest to
      const near = (q) => {
        const far = line.map((p) => Math.hypot(p.x - q.x, p.y - q.y)), d = Math.min(...far);
        return { d, end: far[steps] <= d + 0.5 };
      };
      const from = near(n.getPointAtLength(0)), to = near(n.getPointAtLength(N));
      if (from.end && to.d > from.d + 0.8 && (to.end || N > HEAD)) parts.push(n);
    }
    return parts;
  }
  // A path inside an svg element, in design px: its user space mapped through the svg's
  // viewBox (xMidYMid meet) onto the element's box moved by its state this frame. In a
  // diagram, the line of its arrow `from->to`, where the diagram draws it.
  function svgPath(ref, ctx) {
    const i = ref.indexOf('#'), [id, pid] = [ref.slice(0, i), ref.slice(i + 1)], node = document.querySelector('[data-el="' + CSS.escape(id) + '"]');
    const first = node && node.querySelector('svg'), paths = !first ? [] : first.diagram ? lineParts(node, pid) : [node.querySelector('#' + CSS.escape(pid)) || node.querySelector('[data-named="' + CSS.escape(pid) + '"]')];
    if (!paths.length || !paths.every((n) => n && n.getTotalLength)) throw new Error('along: no path ' + JSON.stringify(ref));
    const path = paths[0], root = first.diagram ? path.ownerSVGElement : first; // a piece of a diagram has its own layer
    const vb = root.viewBox.baseVal, box = ctx.box(id), st = ctx.state(id);
    const m = root.getScreenCTM().inverse().multiply(path.getScreenCTM()); // path -> viewBox units
    const k = vb && vb.width ? Math.min(box.w / vb.width, box.h / vb.height) : 1;
    const ox = box.x + st.tx + (vb && vb.width ? (box.w - vb.width * k) / 2 - vb.x * k : 0);
    const oy = box.y + st.ty + (vb && vb.width ? (box.h - vb.height * k) / 2 - vb.y * k : 0);
    const L = paths.map((n) => n.getTotalLength()), all = L.reduce((a, b) => a + b);
    return (s) => {
      let d = all * s, leg = 0;
      while (leg < L.length - 1 && d > L[leg]) d -= L[leg++];
      const q = paths[leg].getPointAtLength(d);
      return { x: ox + k * (m.a * q.x + m.c * q.y + m.e), y: oy + k * (m.b * q.x + m.d * q.y + m.f) };
    };
  }
  // Offsets from `from` at even steps of t (formulas, worked out at resolve: formula.py).
  function offsets(pts, from) {
    return (s) => {
      const u = Math.min(1, Math.max(0, s)) * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(u));
      return { x: from[0] + lerp(pts[i][0], pts[i + 1][0], u - i), y: from[1] + lerp(pts[i][1], pts[i + 1][1], u - i) };
    };
  }
  function pathOf(path, ctx, st) {
    if (path.pts) return offsets(path.pts, [st.home[0] + st.tx, st.home[1] + st.ty]);
    if (Array.isArray(path)) return polyline(path);
    if (path.circle) {
      const [cx, cy, r] = path.circle, a0 = path.from || 0, a1 = path.to != null ? path.to : 360;
      return (s) => { const a = (a0 + (a1 - a0) * s) * Math.PI / 180; return { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) }; };
    }
    if (path.includes('#')) return svgPath(path, ctx);
    return measure(R.connectorPath(ctx.state(path).props, ctx).d);
  }

  const TRAIL = 8; // ghosts in a trail
  // Actions that leave an element in its place; `set` and `animate` do too, unless they name another `at`.
  const STAYS = ['fade-in', 'pop-in', 'scale-in', 'blur-in', 'wipe-in', 'flip-in', 'pixelate-in', 'scatter-in', 'explode-in', 'scramble-in', 'drop-in', 'dust-in', 'draw', 'typewriter', 'type', 'count', 'grow',
    'pulse', 'wiggle', 'wave', 'glow', 'spotlight', 'burst', 'boil', 'flip', 'glitch', 'become', 'pose', 'look', 'talk', 'gesture'];
  const stays = (e) => STAYS.includes(e.action) || (e.action === 'set' && !(e.props || {}).at) || (e.action === 'animate' && !e.to.at);
  R.action('along', {
    // what nothing moved before waits where the path starts: in its own place it would show, then jump
    comes: (e, before) => (Array.isArray(e.path) || !!e.path.pts) && before.every(stays),
    dur: 1, ease: 'linear', late: true, repeats: true, warp: true, // its trail runs back over its passes
    apply(st, p, e, ctx, since) {
      const dur = e.dur != null ? e.dur : 1, passes = e.repeat === 'loop' ? Infinity : e.repeat || 1;
      const ease = R.tween.ease(e.ease || 'linear'), at = pathOf(e.path, ctx, st);
      // the share of the path at s seconds into the entry
      const share = (s) => { const u = dur > 0 ? Math.max(0, s) / dur : passes; return ease(u >= passes ? 1 : u - Math.floor(u)); };
      const q = share(since), pt = at(q);
      st.tx = pt.x - st.home[0];
      st.ty = pt.y - st.home[1];
      if (e.rotate === 'auto') {
        const [u, v] = q < 1 ? [q, Math.min(1, q + 1e-3)] : [q - 1e-3, q], a = at(u), b = at(v);
        st.rotate = Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI;
      }
      if (e.trail > 0) {
        const ghosts = [];
        for (let i = 1; i <= TRAIL && since - e.trail * i / TRAIL >= 0; i++) {
          const g = at(share(since - e.trail * i / TRAIL));
          ghosts.push({ dx: g.x - pt.x, dy: g.y - pt.y, o: 0.6 * (1 - i / (TRAIL + 1)) });
        }
        st.warp = { name: 'trail', ghosts };
      }
    },
  });
  // A trail: fading, shrinking copies of the element at its earlier points, under a copy of it.
  R.warp('trail', (node, S, st) => {
    const layer = document.createElement('div');
    layer.dataset.warp = 'trail';
    layer.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none';
    const op = Number(node.style.opacity || 1);
    for (const g of [...st.warp.ghosts.reverse(), { dx: 0, dy: 0, o: 1 }]) {
      const copy = R.util.twin(node);
      const f = g.o < 1 ? 0.5 + 0.5 * g.o : 1;
      Object.assign(copy.style, { left: S.x + g.dx + 'px', top: S.y + g.dy + 'px', transform: R.scaled(st, f) + ' rotate(' + st.rotate + 'deg)', opacity: String(op * g.o), clipPath: R.cutout.clip(node), mask: R.cutout.of(node) });
      layer.appendChild(copy);
    }
    return layer;
  });

  // The clip showing share k of the box, its visible part anchored at side `from`.
  const WIPES = {
    left: (k) => 'inset(0 ' + (1 - k) * 100 + '% 0 0)',
    right: (k) => 'inset(0 0 0 ' + (1 - k) * 100 + '%)',
    top: (k) => 'inset(0 0 ' + (1 - k) * 100 + '% 0)',
    bottom: (k) => 'inset(' + (1 - k) * 100 + '% 0 0 0)',
    radial: (k) => 'circle(' + k * 70.72 + '% at 50% 50%)', // 70.72% of the box's diagonal/sqrt2 reaches the corners
  };
  const OPPOSITE = { left: 'right', right: 'left', top: 'bottom', bottom: 'top', radial: 'radial' };
  const ANGLES = { left: 0, top: 90, right: 180, bottom: 270, radial: null }; // the way the edge travels from there
  const wipe = (st, k, e, out) => {
    if (k >= 1) return;
    const side = e.from || 'left';
    if (e.angle == null && !e.soft) { st.clip = WIPES[out ? OPPOSITE[side] : side](k); return; }
    const angle = e.angle != null ? e.angle : ANGLES[side];
    st.mask = { k, angle: out && angle !== null ? angle + 180 : angle, soft: e.soft || 0 };
  };
  R.action('wipe-in', { dur: 0.6, enter: true, apply: (st, p, e) => wipe(st, p, e) });
  // out: the hidden part grows from side `from`, so what shows is anchored at the other side
  R.action('wipe-out', { dur: 0.6, exit: true, apply: (st, p, e) => wipe(st, 1 - p, e, true) });
  // Draws a state's mask (none: clears it): a gradient, solid behind an edge that travels
  // along `angle` (0: to the right, 90: down) and clear before it. `soft` is the share of the
  // way the edge is spread over. BLEED: px around the box that the mask covers too (a shadow,
  // a thick line, a callout's far end).
  const BLEED = 4000;
  function gradient(node, { k, angle, soft }) {
    const w = node.offsetWidth, h = node.offsetHeight, a = (angle || 0) * Math.PI / 180;
    const c = Math.abs(Math.cos(a)), s = Math.abs(Math.sin(a)), radial = angle === null;
    const way = radial ? Math.hypot(w, h) / 2 : w * c + h * s, spread = Math.max(1, soft * way);
    const lead = (radial ? 0 : BLEED * (c + s)) + k * (way + spread), ink = k > 0 ? '#000' : 'transparent';
    return (radial ? 'radial-gradient(circle at center,' : 'linear-gradient(' + (angle + 90) + 'deg,')
      + ink + ' ' + (lead - spread) + 'px,transparent ' + lead + 'px) '
      + -BLEED + 'px ' + -BLEED + 'px / ' + (w + 2 * BLEED) + 'px ' + (h + 2 * BLEED) + 'px no-repeat no-clip';
  }
  // What dims the canvas around a panel ([data-veil], its box-shadow, or a [data-scrim] beside
  // it) has no direction: it fades in as a whole while the mask shows the panel.
  R.mask = (node, m) => {
    const panel = node.querySelector(':scope > [data-veil]'), scrim = node.querySelector(':scope > [data-scrim]');
    if (!panel) { if (m || node.style.maskImage) node.style.mask = m ? gradient(node, m) : ''; return; }
    if (scrim) scrim.style.opacity = m ? m.k : '';
    node.querySelector(':scope > [data-dims]')?.remove();
    if (panel._shadow == null) panel._shadow = panel.style.boxShadow;
    panel.style.mask = m ? gradient(panel, m) : '';
    panel.style.boxShadow = panel._shadow;
    if (!m || !panel.dataset.veil || !panel._shadow.includes('4000px')) return; // a style may have set another shadow
    const dims = panel.cloneNode(false), under = panel.childElementCount ? panel.dataset.veil.split('px ')[1] : 'none'; // a spotlight's hole stays clear
    delete dims.dataset.veil;
    dims.dataset.dims = '';
    const [l, t, w, h] = [panel.offsetLeft, panel.offsetTop, panel.offsetWidth, panel.offsetHeight].map((v) => v + 'px');
    Object.assign(dims.style, { position: 'absolute', inset: '', left: l, top: t, width: w, height: h, boxSizing: 'border-box', mask: '', background: under, borderColor: 'transparent', boxShadow: panel.dataset.veil, opacity: m.k * (panel.style.opacity || 1) });
    panel.style.boxShadow = panel._shadow.split(/,(?![^(]*\))/).filter((s) => !s.includes('4000px')).join(',');
    node.insertBefore(dims, panel);
  };

  R.action('morph', {
    dur: 0.5, ease: 'in-out', targets: ['to'], hides: 'to', warp: true, late: true,
    apply(st, p, e, ctx) {
      const to = ctx.state(e.to);
      st.opacity = p >= 1 ? 0 : st.opacity;
      st.warp = p > 0 && p < 1 ? { name: e.outline ? 'outline' : 'morph', p, to: e.to, box: ctx.point(e, 'to').box, tx: to.tx, ty: to.ty, at: to } : null;
    },
  });
  // The painted surface of an element: the first node (itself first) with a fill or a
  // background, as {fill, radius} in px.
  function surfaceOf(node) {
    for (const n of [node, ...node.querySelectorAll('*')]) {
      const cs = getComputedStyle(n);
      if (n instanceof SVGGeometryElement && cs.fill !== 'none') return { fill: n._gradient ? R.gradient.css(n._gradient.stops[n._gradient.stops.length >> 1]) : cs.fill, radius: Number(n.getAttribute('rx')) || 0 };
      if (!(n instanceof SVGElement) && cs.backgroundColor !== 'rgba(0, 0, 0, 0)') return { fill: cs.backgroundColor, radius: parseFloat(cs.borderTopLeftRadius) || 0, stroke: cs.borderTopColor, width: parseFloat(cs.borderTopWidth) || 0 };
    }
    return { fill: 'transparent', radius: 0 };
  }
  R.surfaceOf = (node, size) => {
    const s = surfaceOf(node), r = getComputedStyle(node.querySelector(':scope > *') || node).borderTopLeftRadius;
    return r.endsWith('%') ? { ...s, radius: size * Math.min(50, parseFloat(r)) / 100 } : s;
  };
  const copy = (node, o) => {
    const c = R.util.twin(node);
    Object.assign(c.style, { left: '0px', top: '0px', transform: '', clipPath: R.cutout.clip(node), mask: R.cutout.of(node), opacity: String(o) });
    return c;
  };
  // S: the element's box this frame; the target box: its rest box moved by its state.
  R.warp('morph', (node, S, st) => {
    const { p, box: B } = st.warp, other = document.querySelector('[data-el="' + CSS.escape(st.warp.to) + '"]');
    const T = { x: B.x + st.warp.tx, y: B.y + st.warp.ty, w: B.w, h: B.h };
    const a = surfaceOf(node), b = surfaceOf(other);
    const layer = document.createElement('div');
    layer.dataset.warp = 'morph';
    layer.style.cssText = 'position:absolute;overflow:hidden;pointer-events:none;left:' + lerp(S.x, T.x, p) + 'px;top:' + lerp(S.y, T.y, p) + 'px;width:'
      + lerp(S.w, T.w, p) + 'px;height:' + lerp(S.h, T.h, p) + 'px;border-radius:' + lerp(a.radius, b.radius, p) + 'px;'
      + 'background:color-mix(in oklab, ' + a.fill + ' ' + (1 - p) * 100 + '%, ' + b.fill + ')';
    layer.append(copy(node, (1 - p) * Number(node.style.opacity || 1)), copy(other, p));
    return layer;
  });

  // As `morph`, along the outline: every point of one goes to its place on the other. What a
  // plain element holds fades in or out inside it; a shape is all outline.
  R.warp('outline', (node, S, st) => {
    const { p, box: B, at } = st.warp, other = document.querySelector('[data-el="' + CSS.escape(st.warp.to) + '"]');
    const sized = (box, s) => { const [w, h] = s.size ? R.tween.size(s.size, [box.w, box.h]) : [box.w, box.h]; return { ...box, w, h }; };
    S = sized(S, st);
    const T = sized({ x: B.x + st.warp.tx, y: B.y + st.warp.ty, w: B.w, h: B.h }, at);
    const [a, b] = [R.outlines.of(node, S.w, S.h), R.outlines.of(other, T.w, T.h)];
    // where a point of an element's box is on the canvas, turned and scaled about its origin
    const placed = (o, n, box, s) => {
      const q = s.rotate * Math.PI / 180, [ox, oy] = getComputedStyle(n).transformOrigin.split(' ').map(parseFloat);
      return o.loops.map((l) => ({ ...l, pts: l.pts.map(([x, y]) => {
        const [dx, dy] = [x - ox, y - oy];
        return [box.x + ox + s.scale * s.sx * (dx * Math.cos(q) - dy * Math.sin(q)), box.y + oy + s.scale * s.sy * (dx * Math.sin(q) + dy * Math.cos(q))];
      }) }));
    };
    const from = placed(a, node, S, st), to = placed(b, other, T, at), key = JSON.stringify([from, to]);
    if (!node._way || node._way.key !== key) node._way = { key, go: R.outlines.between(from, to) };
    const { d, lines } = node._way.go(p), mix = (x, y) => 'color-mix(in oklab, ' + x + ' ' + (1 - p) * 100 + '%, ' + y + ')';
    const layer = document.createElement('div');
    layer.dataset.warp = 'outline';
    layer.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;opacity:' + lerp(st.opacity, at.shown ?? at.opacity, p);
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), s = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    svg.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px;overflow:visible';
    s.setAttribute('d', d);
    const [i, j] = [a.paint, b.paint], pen = i.width ? i : j, turning = [i, j].some((o) => o.turning), special = !turning && [i.fill, j.fill].some((f) => f.startsWith('url'));
    if (special) { // a gradient mixes with nothing: the new fill comes in over the old one
      for (const [fill, o] of [[i.fill, j.fill === 'transparent' ? 1 - p : 1], [j.fill, p]]) {
        const under = svg.appendChild(s.cloneNode());
        Object.assign(under.style, { fill, fillOpacity: String(o) });
      }
    }
    const [m, n] = [i, j].map((o) => o.dash || []), solid = ([on, off]) => [on + off, 0];
    const dash = m.length || n.length ? [0, 1].map((x) => lerp((m.length ? m : solid(n))[x], (n.length ? n : solid(m))[x], p)) : [];
    Object.assign(s.style, { fill: special || turning ? 'none' : mix(i.fill, j.fill),  stroke: 'none' });
    svg.appendChild(s);
    if (i.width || j.width) {
      for (const l of lines.every((x) => x.o === 1) ? [{ d: lines.map((x) => x.d).join(''), o: 1 }] : lines) {
        const line = svg.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'path'));
        line.setAttribute('d', l.d);
        Object.assign(line.style, { fill: 'none', stroke: mix(i.width ? i.stroke : j.stroke, j.width ? j.stroke : i.stroke), strokeWidth: String(lerp(i.width, j.width, p)), strokeDasharray: dash.join(' '), strokeOpacity: String(l.o), strokeLinejoin: pen.join, strokeLinecap: pen.cap });
      }
    }
    layer.appendChild(svg);
    if (turning) { // a gradient (paints.js), across the form as it is now
      const [x, y] = [i, j].map((o) => o.turning || (o.fill.startsWith('url') ? 'transparent' : o.fill)), pts = [...d.matchAll(/-?[\d.]+(?:e-?\d+)?/g)].map(Number);
      const xs = pts.filter((_, q) => q % 2 === 0), ys = pts.filter((_, q) => q % 2), [l, t] = [Math.min(...xs), Math.min(...ys)];
      node.parentNode.appendChild(layer); // its colours may be tokens of a theme
      s.style.fill = R.gradient.svg(s, R.gradient.between(x, y, 'transparent', Math.min(p, 1 - 1e-9)), [l, t, Math.max(...xs) - l, Math.max(...ys) - t]);
      layer.remove();
    }
    if (a.shape && b.shape) return layer;
    const held = document.createElement('div');
    held.style.cssText = 'position:absolute;left:0;top:0;clip-path:path("' + d + '")';
    for (const [o, n, box, k, s] of [[a, node, S, 1 - p, st], [b, other, T, p, at]]) {
      if (o.shape) continue;
      const c = held.appendChild(copy(n, k)), all = [n, ...n.querySelectorAll('*')], face = all.findIndex((x) => !(x instanceof SVGElement) && getComputedStyle(x).backgroundColor !== 'rgba(0, 0, 0, 0)');
      // the outline is its surface now
      if (face >= 0) Object.assign([c, ...c.querySelectorAll('*')][face].style, { background: 'none', borderColor: 'transparent', boxShadow: 'none' });
      Object.assign(c.style, { left: lerp(S.x, T.x, p) + (lerp(S.w, T.w, p) - box.w) / 2 + 'px', top: lerp(S.y, T.y, p) + (lerp(S.h, T.h, p) - box.h) / 2 + 'px', transform: R.scaled(s) + ' rotate(' + s.rotate + 'deg)' });
    }
    layer.appendChild(held);
    return layer;
  });

  R.action('marquee', {
    dur: 0, ease: 'linear',
    apply(st, p, e, ctx, since) {
      const span = Math.abs(e.by), run = (e.speed != null ? e.speed : 40) * Math.max(0, since);
      st.props._shift = span > 0 ? Math.sign(e.by) * (run % span) : 0;
    },
  });
})();
