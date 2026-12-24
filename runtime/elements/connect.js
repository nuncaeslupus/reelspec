// connector (R23): a line from one element to another, its ends recomputed every frame from
// both targets' boxes at t (their rest box moved, resized and scaled by this frame's state),
// so it follows elements that move, grow or animate; nothing depends on an earlier frame.
// Its node covers the design space; the path is drawn in design px. st.props.draw (0..1)
// and st.props.drawFrom ('end' for `reverse`) come from actions/basic.js.
// group (R30): its items are drawn in its content (canvas.js `holds`), which is offset by
// minus the group's box, so they keep their design-space places; the group's state moves,
// fades and clips them as one, and marquee's props._shift slides the content inside it.
// `via` bend points (design px) replace the route between the ends. flow (R27) is expanded
// into a group, connectors and cards at resolve (elements_flow.py), so the page never builds one.
'use strict';
(() => {
  const R = window.reelspec;
  const { paint } = R;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };
  const PORTS = { top: [0.5, 0], right: [1, 0.5], bottom: [0.5, 1], left: [0, 0.5], center: [0.5, 0.5] };
  const NORMALS = { top: [0, -1], right: [1, 0], bottom: [0, 1], left: [-1, 0] };
  const ORIGINS = { center: [0.5, 0.5], left: [0, 0.5], right: [1, 0.5], top: [0.5, 0], bottom: [0.5, 1] };
  const HEAD = 10; // arrow head length per stroke px of 2

  // 'inbox.right' -> {id, port}; a bare id (or one with dots that is itself an id) has no port.
  function parse(ref, known) {
    const i = ref.lastIndexOf('.');
    if (known(ref) || i < 0) return { id: ref, port: null };
    const port = ref.slice(i + 1);
    if (!PORTS[port]) throw new Error('connector: unknown port ' + JSON.stringify(port) + ' in ' + JSON.stringify(ref));
    return { id: ref.slice(0, i), port };
  }

  // An element's box at this frame in design px: its rest box moved by tx/ty, sized by a
  // tweened size, scaled about its transform origin (rotation is not followed).
  function boxAt(ctx, id) {
    const b = ctx.box(id), s = ctx.state(id);
    const [w, h] = R.tween.size(s.size, [b.w, b.h]);
    const x = b.x + s.tx, y = b.y + s.ty, [fx, fy] = ORIGINS[s.origin || 'center'];
    const ox = x + w * fx, oy = y + h * fy;
    const kx = s.scale * s.sx, ky = s.scale * s.sy;
    return { x: ox + (x - ox) * kx, y: oy + (y - oy) * ky, w: w * kx, h: h * ky };
  }
  const at = (b, port) => ({ x: b.x + b.w * PORTS[port][0], y: b.y + b.h * PORTS[port][1] });
  // the side of b whose midpoint is nearest p
  const nearest = (b, p) => ['top', 'right', 'bottom', 'left']
    .map((s) => [Math.hypot(at(b, s).x - p.x, at(b, s).y - p.y), s]).sort((u, v) => u[0] - v[0])[0][1];
  // a port's outward direction; center points along the main axis towards q
  const normal = (port, p, q) => NORMALS[port]
    || (Math.abs(q.x - p.x) >= Math.abs(q.y - p.y) ? [Math.sign(q.x - p.x) || 1, 0] : [0, Math.sign(q.y - p.y) || 1]);

  // Elbow route points: leave and enter along the ports' normals, one or two bends. Ports
  // facing the same way meet STUB px beyond the further one; facing ones meet halfway.
  const STUB = 32;
  function elbow(a, na, b, nb) {
    const ha = na[0] !== 0, hb = nb[0] !== 0;
    if (ha !== hb) return [a, ha ? { x: b.x, y: a.y } : { x: a.x, y: b.y }, b];
    const [k, n] = ha ? ['x', na[0]] : ['y', na[1]];
    const m = n === (ha ? nb[0] : nb[1]) ? (n > 0 ? Math.max : Math.min)(a[k], b[k]) + n * STUB : (a[k] + b[k]) / 2;
    return ha ? [a, { x: m, y: a.y }, { x: m, y: b.y }, b] : [a, { x: a.x, y: m }, { x: b.x, y: m }, b];
  }

  // A polyline as a path, each bend rounded by r px (clamped to half its shorter leg).
  function rounded(pts, r) {
    let d = 'M' + pts[0].x + ' ' + pts[0].y;
    for (let i = 1; i < pts.length - 1; i++) {
      const [p, q, n] = [pts[i - 1], pts[i], pts[i + 1]];
      const l1 = Math.hypot(q.x - p.x, q.y - p.y), l2 = Math.hypot(n.x - q.x, n.y - q.y);
      const k = Math.min(r, l1 / 2, l2 / 2);
      if (!k) { d += 'L' + q.x + ' ' + q.y; continue; }
      const u = { x: q.x - (q.x - p.x) / l1 * k, y: q.y - (q.y - p.y) / l1 * k };
      const v = { x: q.x + (n.x - q.x) / l2 * k, y: q.y + (n.y - q.y) / l2 * k };
      d += 'L' + u.x + ' ' + u.y + 'Q' + q.x + ' ' + q.y + ' ' + v.x + ' ' + v.y;
    }
    const z = pts[pts.length - 1];
    return d + 'L' + z.x + ' ' + z.y;
  }

  // The dash array that shows the first `len` px of a path of length L in pattern `dash`.
  function partial(len, L, dash) {
    const pat = dash || [L + 1, 0], out = [];
    for (let pos = 0, i = 0; pos < len; i++) {
      const seg = Math.min(pat[i % 2], len - pos);
      out.push(seg); pos += seg;
    }
    if (out.length % 2) out.push(L + 1); else out[out.length - 1] += L + 1;
    return out.join(' ');
  }

  // A connector's path this frame from its props (from, to, route, corner) and the states its
  // targets hold now: {d (design px), a, b (its ends), ta, tb (the directions it leaves a
  // and enters b)}. along (actions/motion.js) moves elements on it.
  R.connectorPath = (p, ctx) => {
    const known = (id) => { try { ctx.box(id); return true; } catch { return false; } };
    const from = parse(p.from, known), to = parse(p.to, known);
    const fb = boxAt(ctx, from.id), tb = boxAt(ctx, to.id);
    const fc = at(fb, 'center'), tc = at(tb, 'center');
    const fp = from.port || nearest(fb, to.port ? at(tb, to.port) : tc);
    const tp = to.port || nearest(tb, from.port ? at(fb, from.port) : fc);
    const a = at(fb, fp), b = at(tb, tp);
    const na = normal(fp, a, b), nb = normal(tp, b, a);
    if (p.route === 'curve') {
      const k = Math.max(40, Math.hypot(b.x - a.x, b.y - a.y) / 2);
      const c1 = { x: a.x + na[0] * k, y: a.y + na[1] * k }, c2 = { x: b.x + nb[0] * k, y: b.y + nb[1] * k };
      const d = 'M' + a.x + ' ' + a.y + 'C' + [c1, c2, b].map((v) => v.x + ' ' + v.y).join(' ');
      return { d, a, b, ta: [a.x - c1.x, a.y - c1.y], tb: [b.x - c2.x, b.y - c2.y] };
    }
    const on = p._on ? R.layout.onSpot(ctx.box(p._on), ctx.spot(p._on)) : (v) => v; // a flow a container placed
    const via = (p.via || []).map(([x, y]) => on({ x, y }));
    const pts = via.length ? [a, ...via, b] : p.route === 'elbow' ? elbow(a, na, b, nb) : [a, b], n = pts.length;
    const d = rounded(pts, p.corner || 0);
    return { d, a, b, ta: [pts[0].x - pts[1].x, pts[0].y - pts[1].y], tb: [b.x - pts[n - 2].x, b.y - pts[n - 2].y] };
  };

  R.element('connector', {
    build(node, el) {
      const g = svgEl('svg', { width: '100%', height: '100%' });
      g.style.cssText = 'position:absolute;inset:0;overflow:visible';
      const line = svgEl('path', { fill: 'none', 'stroke-linejoin': 'round' });
      const heads = { start: svgEl('path'), end: svgEl('path') };
      g.append(line, heads.start, heads.end);
      node.appendChild(g);
      let label = null;
      if (el.label != null) {
        label = document.createElement('div');
        label.style.cssText = 'position:absolute;left:0;top:0;transform:translate(-50%,-50%);white-space:pre;'
          + 'padding:2px 8px;border-radius:6px;background:var(--panel);color:var(--ink);font-family:var(--font-ui);font-size:22px';
        label.textContent = el.label;
        node.appendChild(label);
      }
      const arrow = el.arrow || 'end';
      return {
        fit: (anchors, c) => [0, 0, c.W, c.H],
        update(st, t, ctx) {
          const p = st.props, { d, a, b, ta, tb: tb2 } = R.connectorPath(p, ctx);
          const colour = paint(p.stroke != null ? p.stroke : p._emph && p._emph[0], 'var(--ink)'), width = R.tween.width(st, p['stroke-width'] != null ? p['stroke-width'] : 2);
          line.setAttribute('d', d);
          line.style.stroke = colour;
          line.style.strokeWidth = String(width);
          // drawn share of the length: draw grows it from its start, or its end with reverse
          const L = line.getTotalLength(), dr = p.draw, rev = p.drawFrom === 'end';
          if (dr == null) {
            line.style.strokeDasharray = p.dash ? p.dash.join(' ') : '';
            line.style.strokeDashoffset = '';
          } else {
            line.style.strokeDasharray = rev ? '0 ' + (L * (1 - dr)) + ' ' + partial(L * dr, L, p.dash) : partial(L * dr, L, p.dash);
            line.style.strokeDashoffset = '';
          }
          g.style.visibility = dr != null && dr <= 0 ? 'hidden' : '';
          // a head shows once the stroke reaches its end of the path
          const reached = { start: dr == null || dr > 0 && (!rev || dr >= 1), end: dr == null || dr > 0 && (rev || dr >= 1) };
          const size = HEAD * width / 2;
          for (const [end, tip, dir] of [['start', a, ta], ['end', b, tb2]]) {
            const h = heads[end], len = Math.hypot(dir[0], dir[1]) || 1, ux = dir[0] / len, uy = dir[1] / len;
            const on = (arrow === end || arrow === 'both') && reached[end];
            h.style.display = on ? '' : 'none';
            if (!on) continue;
            const bx = tip.x - ux * size, by = tip.y - uy * size, px = -uy * size / 2, py = ux * size / 2;
            h.setAttribute('d', 'M' + tip.x + ' ' + tip.y + 'L' + (bx + px) + ' ' + (by + py) + 'L' + (bx - px) + ' ' + (by - py) + 'Z');
            h.style.fill = colour;
            h.style.stroke = 'none';
          }
          if (label) {
            const m = line.getPointAtLength(L / 2);
            label.style.left = m.x + 'px';
            label.style.top = m.y + 'px';
            label.style.visibility = dr == null || dr >= 0.5 ? '' : 'hidden';
          }
        },
      };
    },
  });

  R.element('flow', {
    build() { throw new Error('flow: expand it with reelspec resolve before load'); },
  });

  // A block of a style (kits.py): its items' own design space, scaled to its box (canvas.js `space`).
  R.element('block', {
    space: true,
    build(node, el) {
      const content = document.createElement('div');
      content.style.cssText = 'position:absolute;transform-origin:0 0;width:' + Number(el.size[0]) + 'px;height:' + Number(el.size[1]) + 'px';
      node.appendChild(content);
      return { content };
    },
  });

  R.element('group', {
    holds: 'items',
    build(node, el) {
      if (el.clip) { node.style.overflow = 'hidden'; node.dataset.window = ''; } // measure(): `shown`
      const content = document.createElement('div');
      content.style.cssText = 'position:absolute;left:0;top:0';
      node.appendChild(content);
      const at = el.at && el.at.length === 4 ? el.at.map(Number) : null;
      const offset = (x, y) => { content.style.left = -x + 'px'; content.style.top = -y + 'px'; };
      if (at) offset(at[0], at[1]); // before the items are measured: they keep their places
      return {
        content,
        // its box: its own at, else the union of its items' boxes
        fit(anchors) {
          if (at) return null;
          const bs = anchors.items, l = Math.min(...bs.map((b) => b.x)), t = Math.min(...bs.map((b) => b.y));
          offset(l, t);
          return [l, t, Math.max(...bs.map((b) => b.x + b.w)) - l, Math.max(...bs.map((b) => b.y + b.h)) - t];
        },
        update(st) { content.style.transform = st.props._shift ? 'translateX(' + st.props._shift + 'px)' : ''; },
      };
    },
  });
})();
