// drawspec diagrams (v0.7 R50; see elements_diagram.py): el._svg is drawspec's SVG, checked
// for embedding safety in Python; it is parsed as XML (never innerHTML) and script, foreign
// objects, event handlers and outside links are dropped again before it joins the page.
// Strokes are currentColor (--ink); text takes the board's fonts (mono -> --font-code, serif
// -> --font-heading, else --font-body). el._steps lists the data-id groups shown together;
// step k starts at start + k * dur / steps and fades in over FADE s (or the step, if shorter);
// an edge's solid paths also draw on. Every [data-id] match of an id is revealed (an edge's
// label is a second group).
// weight: bold (its strokes and sizes come in the SVG): bold text and edges with a soft shadow,
// closed shapes on a translucent fill, both in the ground's colour (unseen on the ground,
// legible over footage in a .mov); each set of a venn (el._sets) takes a colour of SETS, its
// circle filled with a tint of it. parts() gives canvas.js the groups behind `<id>#<part>` targets.
// el.enter: fade, or each piece over its whole step: `draw` traces its lines, `grow` grows it
// from el._bases (else its middle). el.colors: a piece's own colour. el._cut: the pieces the
// timeline moves, each a `diagram-piece` element (below), out of the drawing in layers.
// Size: the box given by `at` [x, y, w, h], else el._size (the SVG's aspect, at most 960 x 560).
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const FADE = 0.4; // s
  const EDGE = /->/;
  const SETS = ['var(--ac)', 'var(--ac2)', 'var(--n)', 'var(--s)'];

  function clean(svg) {
    for (const n of svg.querySelectorAll('script, foreignObject')) n.remove();
    for (const n of [svg, ...svg.querySelectorAll('*')]) {
      for (const a of [...n.attributes]) {
        const v = a.value.trim();
        if (/^on/i.test(a.name) || (/href$/i.test(a.name) && !v.startsWith('#'))) n.removeAttribute(a.name);
      }
    }
  }

  function font(text) {
    const f = text.getAttribute('font-family') || '';
    return /mono/i.test(f) ? 'var(--font-code)' : /serif/i.test(f) && !/sans/i.test(f) ? 'var(--font-heading)' : 'var(--font-body)';
  }

  const SHAPES = 'path, rect, ellipse, circle, polygon, polyline, line';
  const AIR = 4; // px round a piece's box, for its line's own width

  // A piece in colour c: its lines, its arrow heads and what is filled; an empty shape or a pattern gets a tint.
  function coloured(g, c) {
    for (const n of g.querySelectorAll(SHAPES)) {
      if (n.getAttribute('stroke') !== 'none') n.style.stroke = c;
      const fill = n.getAttribute('fill') || '';
      if (fill !== 'none' && !fill.startsWith('url')) n.style.fill = c;
      else if (!('line' in n.dataset)) n.style.fill = 'color-mix(in srgb, ' + c + (fill === 'none' ? ' 16%' : ' 45%') + ', transparent)'; // a pattern
    }
  }

  // The drawing cut in layers: each piece of `ids` alone in a copy of the svg, at its own depth.
  // Returns id -> its layers; every layer keeps the whole viewBox, so nothing moves.
  function cut(svg, groups, ids) {
    const cuts = new Map(ids.map((id) => [id, []]));
    let layer = svg;
    for (const top of [...svg.children]) {
      const inside = ids.flatMap((id) => (groups.get(id) || []).filter((g) => top.contains(g)).map((g) => [id, g]));
      if (layer !== svg) layer.appendChild(top);
      for (const [id, g] of inside) {
        const own = svg.cloneNode(false);
        let shell = own;
        const above = [];
        for (let p = g.parentElement; p && p !== top.parentElement; p = p.parentElement) above.unshift(p);
        for (const p of above) { const c = p.cloneNode(false); delete c.dataset.id; shell = shell.appendChild(c); }
        g.dataset.cut = '';
        shell.appendChild(g);
        layer.after(own);
        cuts.get(id).push(own);
        layer = own.parentElement.insertBefore(svg.cloneNode(false), own.nextSibling);
      }
    }
    if (ids.length) {
      svg.parentElement.style.position = 'relative'; // the layers' own frame, whatever box the diagram is in
      for (const s of svg.parentElement.children) s.style.cssText += ';position:absolute;left:0;top:0';
    }
    return cuts;
  }

  // The piece drawn to share d (null: whole): lines are traced, dashed ones dash by dash; fills,
  // arrow heads and words come in as the line ends.
  const long = new WeakMap(); // a shape's length
  function traced(g, d, back) {
    g.style.visibility = d != null && d <= 0 ? 'hidden' : '';
    const late = d == null ? '' : String(clamp(d * 2 - 1));
    for (const t of g.querySelectorAll('text, image')) t.style.opacity = late;
    for (const n of g.querySelectorAll(SHAPES)) {
      if ('head' in n.dataset) { n.style.opacity = d == null ? '' : String(clamp(d * 5 - 4)); continue; }
      if (d == null) { n.style.strokeDasharray = n.style.strokeDashoffset = n.style.fillOpacity = ''; continue; }
      if (!long.has(n)) long.set(n, n.getTotalLength());
      const len = long.get(n), on = len * d, dash = (n.getAttribute('stroke-dasharray') || '').split(/[\s,]+/).map(Number).filter((v) => v > 0);
      n.style.fillOpacity = String((+n.getAttribute('fill-opacity') || 1) * clamp(d * 2 - 1));
      if (dash.length < 2 || back) {
        n.style.strokeDasharray = on + ' ' + (len + 1);
        n.style.strokeDashoffset = back ? String(on - len) : '0';
        continue;
      }
      const list = [];
      for (let at = 0, i = 0; at < on; at += dash[i % dash.length], i += 1) list.push(Math.min(dash[i % dash.length], on - at));
      if (list.length % 2 === 0) list.push(0);
      n.style.strokeDasharray = [...list, len + 1].join(' ');
    }
  }

  // The piece grown to share k (null: whole): from `base`, two points of a bar's side or a
  // share's centre, else from its own middle; its words come in as it ends.
  function grown(g, k, base) {
    g.style.visibility = k != null && k <= 0 ? 'hidden' : '';
    for (const t of g.querySelectorAll('text, image')) t.style.opacity = k == null ? '' : String(clamp(k * 2 - 1));
    const shapes = [...g.querySelectorAll(SHAPES)];
    if (k == null) { for (const n of shapes) n.removeAttribute('transform'); return; }
    let at = base;
    if (!at) {
      const bs = shapes.map((n) => n.getBBox()), l = Math.min(...bs.map((b) => b.x)), t = Math.min(...bs.map((b) => b.y));
      at = [[(l + Math.max(...bs.map((b) => b.x + b.width))) / 2, (t + Math.max(...bs.map((b) => b.y + b.height))) / 2]];
    }
    const [p, q] = at, flat = q && Math.abs(p[1] - q[1]) < 0.01, upright = q && Math.abs(p[0] - q[0]) < 0.01;
    const by = Math.max(k, 1e-4), sx = flat ? 1 : by, sy = upright ? 1 : by;
    for (const n of shapes) n.setAttribute('transform', 'translate(' + p.join(' ') + ') scale(' + sx + ' ' + sy + ') translate(' + -p[0] + ' ' + -p[1] + ')');
  }

  R.element('diagram', {
    span: (el) => (+el.start || 0) + (+el.dur || 0),
    build(node, el) {
      const root = node.appendChild(document.createElement('div'));
      const boxed = el.at && el.at.length === 4, [w, h] = el._size || [960, 560];
      root.style.cssText = 'color:var(--ink);' + (boxed ? 'width:100%;height:100%' : 'width:' + w + 'px;height:' + h + 'px');
      if (!el._svg) return {};
      const doc = new DOMParser().parseFromString(el._svg, 'image/svg+xml');
      if (doc.documentElement.namespaceURI !== 'http://www.w3.org/2000/svg') return {};
      const svg = document.importNode(doc.documentElement, true);
      clean(svg); // before it joins the page
      root.appendChild(svg);
      svg.style.cssText = 'display:block;width:100%;height:100%;overflow:visible';
      for (const t of svg.querySelectorAll('text')) t.style.fontFamily = font(t);
      const groups = new Map();
      for (const g of svg.querySelectorAll('[data-id]')) {
        if (!groups.has(g.dataset.id)) groups.set(g.dataset.id, []);
        groups.get(g.dataset.id).push(g);
      }
      const bold = el.weight === 'bold';
      if (bold) {
        for (const t of svg.querySelectorAll('text')) t.style.cssText += ';font-weight:700;filter:drop-shadow(0 0 .14em var(--bg))';
        for (const [id, gs] of groups) if (EDGE.test(id)) for (const g of gs) g.style.filter = 'drop-shadow(0 0 2px var(--bg))';
        // closed shapes get a translucent ground of their own, so the words in them read on any footage
        for (const c of svg.querySelectorAll('[data-id] :is(rect, ellipse, circle, polygon)[fill=none]')) c.style.fill = 'color-mix(in srgb, var(--bg) 60%, transparent)';
      }
      // a set's tint stays where its circle was; the lines go above every tint, none dimmed by another
      const OUTLINE = 'ellipse, circle, path, polygon'; // three sets; four, or a sketch's strokes
      const sets = (el._sets || []).map((id) => (groups.get(id) || []).find((g) => g.querySelector(OUTLINE)));
      let last = sets.filter(Boolean).pop();
      sets.forEach((g, k) => {
        if (!g) return;
        const line = g.cloneNode(false), shapes = [...g.querySelectorAll(OUTLINE)];
        for (const c of shapes) line.appendChild(c.cloneNode(false)).style.cssText = 'fill:none;stroke:' + SETS[k];
        for (const c of shapes) c.style.cssText = 'stroke:none;fill:none';
        shapes[0].style.cssText = 'stroke:none;fill:color-mix(in srgb, color-mix(in srgb, ' + SETS[k] + ' 55%, var(--bg)) 50%, transparent)';
        last.after(line); last = line;
        groups.get(g.dataset.id).push(line);
      });
      // under a hand's strokes, each shape's own border: unseen, it holds a colour inside them
      for (const [id, shapes] of Object.entries(el._outlines || {})) {
        for (const at of groups.has(id) ? shapes : []) {
          const u = document.createElementNS(svg.namespaceURI, 'path');
          for (const [k, v] of Object.entries({ d: 'M' + at.map((q) => q.join(' ')).join('L') + 'Z', fill: 'none', stroke: 'none', 'data-under': '' })) u.setAttribute(k, v);
          groups.get(id)[0].prepend(u);
        }
      }
      const cs = (n, a) => n.getAttribute(a);
      for (const n of svg.querySelectorAll('[data-id] :is(path, polygon)')) {
        if (cs(n, 'fill') === 'none' && n.matches('path') && !/z\s*$/i.test(cs(n, 'd'))) n.dataset.line = '';
        else if (n.matches('polygon') && EDGE.test(n.closest('[data-id]').dataset.id)) n.dataset.head = '';
      }
      for (const [id, c] of Object.entries(el.colors || {})) for (const g of groups.get(id) || []) coloured(g, R.paint(c));
      node.cuts = cut(svg, groups, el._cut || []);
      const edgeOf = (id) => EDGE.test(id), how = el.enter || 'fade', bases = el._bases || {};
      const steps = (el._steps || []).map((ids) => ids.flatMap((id) => (groups.get(id) || []).map((g) => ({ g, id, edge: edgeOf(id) }))));
      const solid = (p) => !p.getAttribute('stroke-dasharray') && p.getAttribute('stroke') !== 'none';
      let lengths = null; // an edge path's length, measured on first use (needs the page)
      return {
        parts: () => groups,
        update(st, t) {
          const start = +el.start || 0, each = steps.length ? (+el.dur || 0) / steps.length : 0;
          const fade = how === 'fade' ? Math.min(FADE, each) : each, ease = el.ease != null || how !== 'fade' ? R.tween.ease(el.ease ?? 'in-out') : null;
          if (!lengths) lengths = new Map(steps.flat().filter((x) => x.edge).flatMap((x) => [...x.g.querySelectorAll('path')].filter(solid).map((p) => [p, p.getTotalLength()])));
          steps.forEach((step, k) => {
            const a = start + k * each, q = fade > 0 ? clamp((t - a) / fade) : +(t >= a), p = ease ? ease(q) : q;
            for (const { g, id, edge } of step) {
              if (how !== 'fade') { if (how === 'grow' && !edge) grown(g, q < 1 ? p : null, bases[id]); else traced(g, q < 1 ? p : null); continue; }
              g.style.opacity = String(p);
              if (!edge) continue;
              for (const path of g.querySelectorAll('path')) {
                const len = lengths.get(path);
                if (len == null) continue;
                path.style.strokeDasharray = p < 1 ? len + ' ' + len : '';
                path.style.strokeDashoffset = p < 1 ? String(len * (1 - p)) : '';
              }
            }
          });
        },
      };
    },
  });

  // One piece of a diagram (`_cut` in elements_diagram.py), an element of its own that every
  // action moves: its groups, taken out of the diagram's drawing at their own depth.
  R.element('diagram-piece', {
    build(node, el) {
      const holder = node.parentElement, root = holder.firstElementChild;
      const spots = (holder.cuts && holder.cuts.get(el.part)) || [];
      const nodes = spots.map((spot, k) => {
        const n = k ? node.cloneNode(false) : node;
        if (k) delete n.dataset.el;
        spot.before(n);
        n.appendChild(spot);
        n.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%';
        n.dataset.piece = '';
        return n;
      });
      const groups = spots.flatMap((s) => [...s.querySelectorAll('[data-cut]')]);
      let lines = null; // [a shape with a line, its width in the drawing's own units]
      return {
        twins: nodes.slice(1),
        // every node takes the piece's own box, so it grows and turns about its own centre
        // (in whole px, so that the drawing falls where it did uncut)
        lay() {
          // a second pass measures afresh, with nothing moved, scaled or turned
          for (const n of [...nodes, ...spots]) Object.assign(n.style, { left: '0px', top: '0px', transform: '' });
          const turned = [];
          for (let n = holder; n; n = n.parentElement) if (n.style.transform) { turned.push([n, n.style.transform]); n.style.transform = ''; }
          const cs = getComputedStyle(root), W = parseFloat(cs.width), H = parseFloat(cs.height), o = root.getBoundingClientRect(), z = o.width / W || 1;
          const rs = groups.map((g) => g.getBoundingClientRect());
          const l = Math.floor((Math.min(...rs.map((r) => r.left)) - o.left) / z - AIR), t = Math.floor((Math.min(...rs.map((r) => r.top)) - o.top) / z - AIR);
          const w = Math.ceil((Math.max(...rs.map((r) => r.right)) - o.left) / z + AIR) - l, h = Math.ceil((Math.max(...rs.map((r) => r.bottom)) - o.top) / z + AIR) - t;
          nodes.forEach((n, k) => {
            Object.assign(n.style, { left: l + 'px', top: t + 'px', width: w + 'px', height: h + 'px' });
            Object.assign(spots[k].style, { left: -l + 'px', top: -t + 'px', width: W + 'px', height: H + 'px' });
          });
          for (const [n, was] of turned) n.style.transform = was;
        },
        update(st) {
          const d = st.props.draw;
          if (d !== undefined) for (const g of groups) traced(g, d < 1 ? d : null, st.props.drawFrom === 'end');
          if (!lines) lines = groups.flatMap((g) => [...g.querySelectorAll('[stroke-width]')]).filter((n) => n.getAttribute('stroke') !== 'none').map((n) => [n, +n.getAttribute('stroke-width')]);
          const box = root.firstElementChild.viewBox.baseVal, k = Math.min(root.offsetWidth / box.width, root.offsetHeight / box.height) || 1;
          for (const [n, own] of lines) n.style.strokeWidth = st.width === undefined ? '' : String(R.tween.width(st, own * k) / k);
        },
      };
    },
  });
})();
