// Annotation elements: arrow, callout, balloon, highlight, badge, footnote, cursor.
// Targeted ones return fit(anchors, ctx) -> [x, y, w, h]: the engine (canvas.js) passes the
// boxes of their `targets` fields once the scene is laid out, so a frame still depends on t
// alone. st.props.text (typewriter) and st.props.draw (0..1, draw) come from actions/basic.js;
// a cursor's moves, presses and ripple from actions/cursor.js.
'use strict';
(() => {
  const R = window.reelspec;
  const { paint, onPaint } = R;
  const { clamp } = R.util;
  const FILL = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
  const SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };
  const centre = (b) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });

  // Draw progress d (undefined: drawn): strokes trace along their path, fills fade in.
  function trace(root, d, shapes) {
    const on = d != null;
    root.style.visibility = on && d <= 0 ? 'hidden' : '';
    for (const g of shapes) {
      if (on) g.setAttribute('pathLength', '1'); else g.removeAttribute('pathLength');
      g.style.strokeDasharray = on ? '1 1' : '';
      g.style.strokeDashoffset = on ? String(1 - d) : '';
    }
  }

  // Where the segment from box b's centre towards point p leaves b, `gap` px further on.
  function edge(b, p, gap) {
    const c = centre(b), dx = p.x - c.x, dy = p.y - c.y, len = Math.hypot(dx, dy);
    if (!(b.w || b.h) || !len) return c;
    const s = Math.min(dx ? b.w / 2 / Math.abs(dx) : Infinity, dy ? b.h / 2 / Math.abs(dy) : Infinity);
    if (s >= 1) return c; // p is inside b
    return { x: c.x + dx * s + (dx / len) * gap, y: c.y + dy * s + (dy / len) * gap };
  }

  R.element('arrow', {
    targets: ['from', 'to'],
    build(node, el) {
      const w = el.width || 4, color = paint(el.color, 'var(--ac)');
      const g = svgEl('svg'); g.style.cssText = FILL + ';overflow:visible';
      let headAt = null; // width -> the head's path
      const shift = svgEl('g');
      const style = { fill: 'none', stroke: color, 'stroke-width': w, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' };
      const line = svgEl('path', style), head = svgEl('path', style);
      shift.append(line, head); g.appendChild(shift); node.appendChild(g);
      return {
        fit(a) {
          const p = edge(a.from, centre(a.to), 8), q = edge(a.to, centre(a.from), 8);
          const dx = q.x - p.x, dy = q.y - p.y, len = Math.hypot(dx, dy) || 1, nx = -dy / len, ny = dx / len;
          const along = (f, n) => ({ x: p.x + dx * f + nx * len * n, y: p.y + dy * f + ny * len * n });
          let pts, d;
          if (el.kind === 'curved') {
            const c = along(0.5, 0.25);
            pts = [p, c, q]; d = 'M' + p.x + ' ' + p.y + 'Q' + c.x + ' ' + c.y + ' ' + q.x + ' ' + q.y;
          } else if (el.kind === 'hand') {
            const c1 = along(0.3, 0.08), c2 = along(0.7, -0.05);
            pts = [p, c1, c2, q]; d = 'M' + p.x + ' ' + p.y + 'C' + [c1, c2, q].map((v) => v.x + ' ' + v.y).join(' ');
          } else {
            pts = [p, q]; d = 'M' + p.x + ' ' + p.y + 'L' + q.x + ' ' + q.y;
          }
          const c = pts[pts.length - 2], ux0 = q.x - c.x, uy0 = q.y - c.y, ul = Math.hypot(ux0, uy0) || 1;
          const ux = ux0 / ul, uy = uy0 / ul, wing = (sgn, hl = 10 + 2 * w) => {
            const a2 = Math.PI - 0.45 * sgn, cs = Math.cos(a2), sn = Math.sin(a2);
            return { x: q.x + hl * (ux * cs - uy * sn), y: q.y + hl * (ux * sn + uy * cs) };
          };
          const l = wing(1), r = wing(-1);
          const all = [...pts, l, r], m = w;
          const x0 = Math.min(...all.map((v) => v.x)) - m, y0 = Math.min(...all.map((v) => v.y)) - m;
          const x1 = Math.max(...all.map((v) => v.x)) + m, y1 = Math.max(...all.map((v) => v.y)) + m;
          line.setAttribute('d', d);
          headAt = (px) => { const [a1, b1] = [wing(1, 10 + 2 * px), wing(-1, 10 + 2 * px)]; return 'M' + a1.x + ' ' + a1.y + 'L' + q.x + ' ' + q.y + 'L' + b1.x + ' ' + b1.y; };
          head.setAttribute('d', headAt(w));
          shift.setAttribute('transform', 'translate(' + -x0 + ',' + -y0 + ')');
          return [x0, y0, x1 - x0, y1 - y0];
        },
        update(st) {
          const d = st.props.draw, px = R.tween.width(st, w);
          for (const n of [line, head]) n.setAttribute('stroke-width', px);
          if (headAt) head.setAttribute('d', headAt(px));
          trace(g, d, [line]);
          trace(head, d == null ? d : clamp((d - 0.8) / 0.2), [head]);
        },
      };
    },
  });

  // A text label beside its target (`side`), joined to it by what
  // `joint` returns, called with the line's width at each frame; `gapOf(el)` px apart.
  function label(name, css, gapOf, lineWidth, joint) {
    R.element(name, {
      targets: ['target'],
      build(node, el) {
        const box = document.createElement('div');
        box.style.cssText = 'position:relative;white-space:pre;font-family:var(--font-ui);font-size:' + (el.size || 22) + 'px;line-height:1.25;' + css(el, (el.size || 22) / 22);
        box.textContent = el.text;
        const g = svgEl('svg'); g.style.cssText = FILL;
        node.append(g, box);
        let line = null; // width -> draws the joint's line that wide
        return {
          fit(a, { W, H }) {
            const t = a.target;
            if (!t) return null;
            const w = box.offsetWidth, h = box.offsetHeight, side = el.side || 'top', c = centre(t), gap = gapOf(el);
            let x = side === 'left' ? t.x - gap - w : side === 'right' ? t.x + t.w + gap : c.x - w / 2;
            let y = side === 'top' ? t.y - gap - h : side === 'bottom' ? t.y + t.h + gap : c.y - h / 2;
            box.style.background = paint(el.color, name === 'callout' ? 'var(--ac)' : 'var(--panel)'); // an outline clears it
            // beside a target near the frame's edge it slides along, and its line stays on the target
            let off = 0;
            if (name === 'callout' && side in { top: 1, bottom: 1 }) { const to = within(x, w, c.x, W); off = x - to; x = to; }
            else if (name === 'callout') { const to = within(y, h, c.y, H); off = y - to; y = to; }
            line = joint({ g, side, w, h, gap, off, bg: getComputedStyle(box).backgroundColor, el, box });
            return [x, y, w, h];
          },
          update(st) { box.textContent = st.props.text; if (line) line(R.tween.width(st, el.width != null ? el.width : el.voice ? 3 * (el.size || 22) / 22 : lineWidth)); },
        };
      },
    });
  }
  // Where a label `long` px begins so that it stays in the frame, EDGE px from its side; a
  // target out there, or a label as long as the frame, leaves it where it is.
  const EDGE = 16;
  const within = (from, long, target, size) => (target < 0 || target > size || long > size - 2 * EDGE ? from : Math.min(size - EDGE - long, Math.max(EDGE, from)));
  // The point on a w x h box's `side` edge, and the point `gap` beyond it.
  function ends(side, w, h, gap) {
    const v = { top: [w / 2, 0, 0, -1], bottom: [w / 2, h, 0, 1], left: [0, h / 2, -1, 0], right: [w, h / 2, 1, 0] }[side];
    return [{ x: v[0], y: v[1] }, { x: v[0] + v[2] * gap, y: v[1] + v[3] * gap }, v];
  }
  // The joint faces the target: it sits on the label's edge opposite `side`.
  const FACING = { top: 'bottom', bottom: 'top', left: 'right', right: 'left' };
  const CALLOUT_GAP = 18, BALLOON_GAP = 14, CALLOUT_LINE = 3, CLEAR = 4;

  // The line's round end stops CLEAR px before the target; the label of a line thicker than
  // usual stands off by as much more, so there is still a line to see.
  label('callout', (el, k) => 'padding:' + 8 * k + 'px ' + 14 * k + 'px;border-radius:' + 10 * k + 'px;color:' + onPaint(paint(el.color, 'var(--ac)')) + ';background:' + paint(el.color, 'var(--ac)'), (el) => CALLOUT_GAP + Math.max(0, (el.width || 0) - CALLOUT_LINE), CALLOUT_LINE, ({ g, side, w, h, gap, off, bg }) => {
    const s = g.appendChild(svgEl('line', { stroke: bg, 'stroke-linecap': 'round' }));
    return (px) => {
      const [p, q, v] = ends(FACING[side], w, h, Math.max(0, gap - CLEAR - px / 2));
      const half = (v[3] ? w : h) / 2 - px, along = Math.max(-half, Math.min(half, off)); // on its edge
      for (const at of [p, q]) at[v[3] ? 'x' : 'y'] += along;
      for (const [k, v] of Object.entries({ x1: p.x, y1: p.y, x2: q.x, y2: q.y, 'stroke-width': px })) s.setAttribute(k, v);
    };
  });
  // A balloon with a `voice`: a cloud, a burst, a dashed, a jagged or a wavy line round the text,
  // and its own way to the target.
  const VOICE_GAP = 50;
  function voiced({ g, side, gap, el, box }) {
    const k = (el.size || 22) / 22, facing = FACING[side], ink = { stroke: paint(el.stroke, 'var(--ink)'), 'stroke-linejoin': 'round', 'stroke-linecap': 'round' };
    const fill = paint(el.color, 'var(--panel)'), way = g.appendChild(svgEl('path', { fill, ...ink })), whole = g.appendChild(svgEl('path', { fill, ...ink })), open = g.appendChild(svgEl('path', { fill })); // `open`: the tail again, over the box's line where it leaves it
    box.style.background = 'transparent'; box.style.textAlign = 'center';
    const f = (v) => Math.round(v * 100) / 100, P = (q) => f(q[0]) + ' ' + f(q[1]);
    // `n` points at even steps round a soft box, clockwise from its top, each with its way out
    const round = (w, h, n) => {
      const at = (a) => { const c = Math.cos(a), s = Math.sin(a), e = 0.55; return [w / 2 * (1 + Math.sign(c) * Math.abs(c) ** e), h / 2 * (1 + Math.sign(s) * Math.abs(s) ** e)]; };
      const fine = Array.from({ length: 721 }, (_, i) => at(-Math.PI / 2 + (i / 720) * 2 * Math.PI)), far = [0];
      for (let i = 1; i < fine.length; i++) far.push(far[i - 1] + Math.hypot(fine[i][0] - fine[i - 1][0], fine[i][1] - fine[i - 1][1]));
      const out = [];
      for (let i = 0, j = 0; i < n; i++) { while (far[j + 1] < (i / n) * far[720]) j++; out.push(fine[j]); }
      return out.map((q, i) => { const a = out[(i + n - 1) % n], b = out[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [q, [(b[1] - a[1]) / l, -(b[0] - a[0]) / l]]; });
    };
    const shape = (w, h) => {
      const n = (px) => 2 * Math.max(5, Math.round((w + h) / (px * k))), out = ([q, v], d) => [q[0] + v[0] * d * k, q[1] + v[1] * d * k];
      if (el.voice === 'thought') { const q = round(w, h, n(48)).map((p) => p[0]); return 'M' + P(q[0]) + [...q.slice(1), q[0]].map((p, i) => { const r = f(Math.hypot(p[0] - q[i][0], p[1] - q[i][1]) * 0.56); return 'A' + r + ' ' + r + ' 0 0 1 ' + P(p); }).join('') + 'Z'; }
      if (el.voice === 'shout') return 'M' + round(w, h, n(30)).map((p, i) => P(out(p, i % 2 ? -1 : 13 + 9 * R.util.rnd(i)))).join('L') + 'Z';
      if (el.voice === 'radio') return 'M' + round(w, h, n(16)).map((p, i) => P(out(p, i % 2 ? 0 : 7))).join('L') + 'Z';
      if (el.voice === 'weak') { const q = round(w, h, n(18)).map((p, i) => out(p, i % 2 ? 0 : 6)), mid = (i) => { const a = q[i % q.length], b = q[(i + 1) % q.length]; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; }; return 'M' + P(mid(0)) + q.map((_, i) => 'Q' + P(q[(i + 1) % q.length]) + ' ' + P(mid(i + 1))).join('') + 'Z'; }
      const r = Math.min(18 * k, w / 2, h / 2); // a whisper: the plain box
      return `M${r} 0H${w - r}A${r} ${r} 0 0 1 ${w} ${r}V${h - r}A${r} ${r} 0 0 1 ${w - r} ${h}H${r}A${r} ${r} 0 0 1 0 ${h - r}V${r}A${r} ${r} 0 0 1 ${r} 0Z`;
    };
    const tail = (w, h, px, less = 0) => {
      const [p, q, v] = ends(facing, w, h, gap - 2 - px), along = [v[3] ? 1 : 0, v[2] ? 1 : 0], deep = Math.min(14 * k, (v[3] ? h : w) / 2);
      const from = (a, b) => [p.x + along[0] * a * k + (q.x - p.x) * b, p.y + along[1] * a * k + (q.y - p.y) * b], base = (a) => { const to = a * k - Math.sign(a) * less; return [p.x - v[2] * deep + along[0] * to, p.y - v[3] * deep + along[1] * to]; }, tip = [q.x - v[2] * 2 * less, q.y - v[3] * 2 * less];
      if (el.voice === 'thought') return less ? '' : [[0.4, 8], [0.72, 5], [0.95, 3]].map(([b, r]) => { const c = from(0, b), R = r * k; return `M${P([c[0] - R, c[1]])}a${R} ${R} 0 1 0 ${2 * R} 0a${R} ${R} 0 1 0 ${-2 * R} 0Z`; }).join('');
      if (el.voice === 'radio') return 'M' + [base(-9), from(-2, 0.6), from(-10, 0.52), tip, from(7, 0.42), from(-1, 0.5), base(9)].map(P).join('L');
      return 'M' + [base(-13), tip, base(13)].map(P).join('L');
    };
    let last = '';
    return (px) => {
      const w = box.offsetWidth, h = box.offsetHeight, now = [w, h, px].join();
      if (now === last) return;
      last = now;
      whole.setAttribute('d', shape(w, h)); way.setAttribute('d', tail(w, h, px)); open.setAttribute('d', tail(w, h, px, Math.max(px / 2, 0.01)));
      for (const n of [whole, way]) { n.setAttribute('stroke-width', px); if (el.voice === 'whisper') n.setAttribute('stroke-dasharray', 7 * k + ' ' + 7 * k); }
    };
  }
  label('balloon', (el, k) => 'padding:' + (el.voice ? 20 : 12) * k + 'px ' + (el.voice ? 28 : 18) * k + 'px;border-radius:' + 18 * k + 'px;color:var(--ink);background:' + paint(el.color, 'var(--panel)'), (el) => (el.voice ? VOICE_GAP * (el.size || 22) / 22 : BALLOON_GAP) + (el.width || 0), 0, (place) => {
    const { g, side, w, h, gap, bg, el, box } = place;
    if (el.voice) return voiced(place);
    const facing = FACING[side], [p, q, v] = ends(facing, w, h, gap - 2), sx = v[3] ? 10 : 0, sy = v[2] ? 10 : 0;
    const pts = [[p.x - sx - v[2], p.y - sy - v[3]], [q.x, q.y], [p.x + sx - v[2], p.y + sy - v[3]]];
    const tail = svgEl('polygon', { points: pts.map((x) => x.join(',')).join(' '), fill: bg });
    // with an outline, one path is the box, the tail and the line round both; the text's box
    // is clear, so a see-through colour or a text still being typed shows nothing under it
    const whole = svgEl('path', { fill: bg, stroke: paint(el.stroke, 'var(--ink)'), 'stroke-linejoin': 'round' });
    const long = v[3] ? w : h, r = Math.max(0, Math.min(18 * (el.size || 22) / 22, w / 2, h / 2, long / 2 - 6)), half = Math.min(10, long / 2 - r);
    const one = (x, y) => x + ' ' + y, arc = (x, y) => 'A' + r + ' ' + r + ' 0 0 1 ' + one(x, y);
    // `tall`: the box, grown by a longer text (it covers a tail under it); the tail's tip
    // keeps clear of the target whatever the line's width
    const outline = (tall, px) => {
      const [, tip] = ends(facing, w, h, Math.max(4, gap - 2 - px / 2 - Math.min(2, px / 2)));
      const at = { top: [one(p.x - half, 0), one(p.x + half, 0)], right: [one(w, p.y - half), one(w, p.y + half)],
        bottom: [one(p.x + half, h), one(p.x - half, h)], left: [one(0, p.y + half), one(0, p.y - half)] }[facing];
      const via = (edge) => (edge === facing && !(edge === 'bottom' && tall > h) ? 'L' + at[0] + 'L' + one(tip.x, tip.y) + 'L' + at[1] : '');
      return 'M' + one(r, 0) + via('top') + 'L' + one(w - r, 0) + arc(w, r) + via('right') + 'L' + one(w, tall - r) + arc(w - r, tall)
        + via('bottom') + 'L' + one(r, tall) + arc(0, tall - r) + via('left') + 'L' + one(0, r) + arc(r, 0) + 'Z';
    };
    g.append(tail, whole);
    return (px) => {
      const on = px > 0;
      tail.style.display = on ? 'none' : ''; whole.style.display = on ? '' : 'none';
      box.style.background = on ? 'transparent' : paint(el.color, 'var(--panel)');
      if (!on) return;
      whole.setAttribute('stroke-width', px);
      whole.setAttribute('d', outline(Math.max(h, box.offsetHeight), px));
    };
  });

  R.element('highlight', {
    size: [200, 80],
    targets: ['target'],
    build(node, el, ctx, ptr) {
      const lineWidth = el.width || (el.hand ? 6 : 4), kind = el.kind || 'box', pad = el.pad != null ? el.pad : 6, color = paint(el.color, 'var(--ac)');
      if (kind === 'spotlight') {
        const d = document.createElement('div');
        d.style.cssText = 'position:absolute;inset:-' + pad + 'px;border-radius:12px;box-shadow:0 0 0 4000px rgba(0,0,0,.55)';
        d.dataset.veil = '0 0 0 4000px rgba(0,0,0,.55)';
        node.appendChild(d);
        return { update(st) { d.style.opacity = st.props.draw != null ? st.props.draw : 1; } };
      }
      const g = svgEl('svg');
      // around the target: pad px (a circle also 8% / 20% wider / taller; a marker 3 px at most)
      const [fx, fy, p] = kind === 'circle' ? [8, 20, pad] : [0, 0, kind === 'marker' ? Math.min(pad, 3) : pad];
      g.style.cssText = 'position:absolute;overflow:visible;left:calc(-' + fx + '% - ' + p + 'px);top:calc(-' + fy + '% - ' + p + 'px);'
        + 'width:calc(' + (100 + 2 * fx) + '% + ' + 2 * p + 'px);height:calc(' + (100 + 2 * fy) + '% + ' + 2 * p + 'px)';
      const [line, follow] = el.hand && kind !== 'marker' ? R.handLine(kind === 'circle' ? 'ellipse' : 'rect', R.handName(el, ctx, ptr)) : [];
      const s = line || (kind === 'circle'
        ? svgEl('ellipse', { cx: '50%', cy: '50%', rx: '50%', ry: '50%' })
        : svgEl('rect', { width: '100%', height: '100%', rx: kind === 'marker' ? 4 : 10 }));
      if (kind === 'marker') { s.style.fill = color; s.style.fillOpacity = '0.35'; } else {
        s.style.fill = 'none'; s.style.stroke = color; s.style.strokeWidth = String(lineWidth);
      }
      g.appendChild(s); node.appendChild(g);
      return {
        update(st) {
          const d = st.props.draw;
          if (kind !== 'marker') s.style.strokeWidth = String(R.tween.width(st, lineWidth));
          if (follow) {
            const own = [node.offsetWidth, node.offsetHeight], [w, h] = st.size ? R.tween.size(st.size, own) : own;
            follow(w * (1 + fx / 50) + 2 * p, h * (1 + fy / 50) + 2 * p);
          }
          if (kind === 'marker') g.style.clipPath = d != null ? 'inset(0 ' + (1 - d) * 100 + '% 0 0)' : '';
          else trace(g, d, [s]);
        },
      };
    },
  });

  R.element('badge', {
    targets: ['target'],
    build(node, el) {
      const b = document.createElement('div');
      b.style.cssText = 'white-space:pre;font-family:var(--font-ui);font-size:16px;font-weight:700;line-height:1.3;padding:3px 10px;border-radius:999px;color:' + onPaint(paint(el.color, 'var(--ac2)')) + ';background:' + paint(el.color, 'var(--ac2)');
      b.textContent = el.text; node.appendChild(b);
      return {
        fit(a) {
          const t = a.target;
          if (!t) return null;
          const corner = el.corner || 'top-right', w = b.offsetWidth, h = b.offsetHeight;
          const x = corner.endsWith('left') ? t.x : t.x + t.w, y = corner.startsWith('top') ? t.y : t.y + t.h;
          return [x - w / 2, y - h / 2, w, h];
        },
      };
    },
  });

  const FOOT_MARGIN = 16;
  R.element('footnote', {
    fixed: true,
    build(node, el) {
      const x = document.createElement('div');
      x.style.cssText = 'white-space:pre-wrap;font-family:var(--font-body);line-height:1.3;color:var(--dim);font-size:' + (el.size || 16) + 'px;text-align:' + (el.align || 'left');
      x.textContent = el.text; node.appendChild(x);
      return {
        fit(a, c) {
          if (el.at) return null;
          const w = Math.max(0, c.safe.w - 2 * FOOT_MARGIN);
          node.style.width = w + 'px';
          const h = x.offsetHeight;
          return [c.safe.x + FOOT_MARGIN, c.safe.y + c.safe.h - FOOT_MARGIN - h, w, h];
        },
        update(st) { x.textContent = st.props.text; },
      };
    },
  });

  // Cursor drawings (24-ish unit paths at 1:1 px); tip: the hot spot in the drawing.
  const CURSORS = {
    pointer: { size: [32, 32], tip: [3, 2], svg: '<path d="M3 2V24L8.6 18.8L12.5 28L16.3 26.4L12.4 17.3H20Z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/>' },
    hand: {
      size: [32, 32], tip: [11, 2.5],
      svg: '<path d="M11 2.5a2 2 0 0 1 2 2V13h.6V10a2 2 0 0 1 4 0v4h.4v-2.6a2 2 0 0 1 4 0V20c0 5-3 9-8 9h-2c-3 0-5-2-6.6-4.6L3 19.6a2 2 0 0 1 3.3-2.3L9 20V4.5a2 2 0 0 1 2-2z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/>',
    },
    touch: { size: [40, 40], tip: [20, 20], svg: '<circle cx="20" cy="20" r="14" fill="rgba(255,255,255,.35)" stroke="#fff" stroke-width="2.5"/><circle cx="20" cy="20" r="4" fill="rgba(255,255,255,.85)"/>' },
  };
  R.element('cursor', {
    size: [32, 32],
    targets: ['target'],
    build(node, el) {
      const c = CURSORS[el.kind || 'pointer'];
      const g = svgEl('svg', { width: c.size[0], height: c.size[1], viewBox: '0 0 ' + c.size.join(' ') });
      g.style.cssText = 'position:absolute;left:0;top:0;overflow:visible;filter:drop-shadow(0 1px 2px rgba(0,0,0,.4))';
      g.innerHTML = c.svg; // fixed drawings above, never board text
      const tip = document.createElement('i');
      tip.dataset.tip = '';
      tip.style.cssText = 'position:absolute;width:0;height:0;left:' + c.tip[0] + 'px;top:' + c.tip[1] + 'px';
      // a click's ripple (props._ripple 0..1 sized by props._ring, actions/cursor.js) around the tip
      const ring = document.createElement('i');
      ring.style.cssText = 'position:absolute;border-radius:50%;border:3px solid rgba(255,255,255,.9);box-shadow:0 0 0 1px rgba(0,0,0,.25);visibility:hidden';
      node.append(ring, g, tip);
      node.style.transformOrigin = c.tip[0] + 'px ' + c.tip[1] + 'px'; // presses shrink about the tip
      return {
        fit(a, ctx) {
          const p = a.target ? centre(a.target) : { x: ctx.at[0], y: ctx.at[1] };
          return [p.x - c.tip[0], p.y - c.tip[1], c.size[0], c.size[1]];
        },
        home: (b) => [b.x + c.tip[0], b.y + c.tip[1]],
        update(st) {
          const r = st.props._ripple;
          ring.style.visibility = r > 0 && r < 1 ? '' : 'hidden';
          if (!(r > 0 && r < 1)) return;
          const d = 8 + 40 * r * (st.props._ring || 1);
          ring.style.cssText += ';left:' + (c.tip[0] - d / 2) + 'px;top:' + (c.tip[1] - d / 2) + 'px;width:' + d + 'px;height:' + d + 'px;opacity:' + (1 - r);
        },
      };
    },
  });
})();
