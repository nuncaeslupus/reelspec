// Basic canvas elements: text, image, svg, html, shape, icon, logo, kbd.
// Each draws inside its node (the node itself carries the engine's transforms), and its
// update(st) sets every style it touches from st alone, so a frame depends on t only.
// st.props.text (typewriter) and st.props.draw (0..1, draw) come from actions/basic.js.
// Shapes and svg take `dash`, `stroke`, `stroke-width` and `fill: none`; a shape's
// `fill: shimmer` is a gradient band that sweeps across it every SHIMMER s, its phase from t.
'use strict';
(() => {
  const R = window.reelspec;
  const { paint } = R;
  const FILL = 'position:absolute;inset:0;width:100%;height:100%';
  const GEOMETRY = 'path, line, polyline, polygon, rect, circle, ellipse';
  const ICONS = {
    check: 'M5 12l5 5L20 7',
    x: 'M6 6l12 12M18 6L6 18',
    plus: 'M12 5v14M5 12h14',
    minus: 'M5 12h14',
    'arrow-right': 'M5 12h14M13 6l6 6-6 6',
    'arrow-left': 'M19 12H5M11 6l-6 6 6 6',
    'arrow-up': 'M12 19V5M6 11l6-6 6 6',
    'arrow-down': 'M12 5v14M6 13l6 6 6-6',
    'chevron-right': 'M9 6l6 6-6 6',
    search: 'M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13M15.5 15.5L20 20',
    star: 'M12 3l2.8 5.8 6.2.9-4.5 4.4 1.1 6.2L12 17.4l-5.6 2.9 1.1-6.2L3 9.7l6.2-.9z',
    heart: 'M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z',
    user: 'M12 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6',
    mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
    lock: 'M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3',
    file: 'M6 3h8l4 4v14H6zM14 3v4h4',
    folder: 'M3 6h6l2 2h10v11H3z',
    play: 'M7 5l12 7-12 7z',
    info: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 11v6M12 7.5v.5',
    alert: 'M12 3l10 18H2zM12 10v5M12 18v.5',
    link: 'M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1',
    clock: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7v5l3 3',
    send: 'M4 12l16-8-6 16-3-7z',
  };
  const SHIMMER = 1.5;
  let shimmers = 0; // gradient ids, unique on the page
  const SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  };

  // A resolved asset ({src} | {svg} | {html} | {text}) filling its box.
  function asset(a, fit, radius) {
    if (!a) throw new Error('element asset missing');
    const d = document.createElement('div');
    d.style.cssText = FILL + ';overflow:hidden;border-radius:' + (radius || 0) + 'px';
    if (a.src) {
      const i = new Image(); i.src = a.src;
      i.style.cssText = 'width:100%;height:100%;display:block;object-fit:' + (fit || 'cover');
      d.appendChild(i);
    } else if (a.svg) {
      d.innerHTML = a.svg; R.util.svgFit(d.querySelector('svg'), 'width:100%;height:100%;overflow:visible');
    } else if (a.text != null) {
      const x = document.createElement('pre'); x.textContent = a.text; d.appendChild(x);
    } else {
      d.innerHTML = a.html || '';
    }
    return d;
  }

  // Draw progress d (undefined: drawn) on every geometry node under root: strokes trace
  // along their path, fills fade in; nothing shows at d = 0 (not even a round cap).
  function drawn(root, d, shapes) {
    const on = d != null;
    root.style.visibility = on && d <= 0 ? 'hidden' : '';
    for (const g of shapes) {
      if (on) g.setAttribute('pathLength', '1'); else g.removeAttribute('pathLength');
      g.style.strokeDasharray = on ? '1 1' : '';
      g.style.strokeDashoffset = on ? String(1 - d) : '';
      g.style.fillOpacity = on ? String(d) : '';
    }
  }

  // A dashed stroke [on, off] on shapes once any draw has finished (a draw dashes them itself).
  function dashed(shapes, dash, d) {
    if (!dash || d < 1) return;
    for (const g of shapes) {
      g.removeAttribute('pathLength');
      g.style.strokeDasharray = dash.join(' ');
      g.style.strokeDashoffset = '';
    }
  }

  // The shimmer fill inside svg g: a paint url whose band sits at phase (t / SHIMMER) mod 1.
  function shimmer(g) {
    const grad = svgEl('linearGradient', { id: 'rs-shimmer-' + ++shimmers });
    for (const [offset, c] of [[0.3, '--line'], [0.5, '--panel'], [0.7, '--line']]) {
      const stop = grad.appendChild(svgEl('stop', { offset }));
      stop.style.stopColor = 'var(' + c + ')';
    }
    g.appendChild(svgEl('defs', {})).appendChild(grad);
    return (t) => {
      grad.setAttribute('gradientTransform', 'translate(' + (2 * ((t / SHIMMER) % 1) - 1) + ' 0)');
      return 'url(#' + grad.id + ')';
    };
  }

  // A text's letter spacing, outline and shadow. The outline is painted under the letters, at
  // twice its width because half of it falls inside them.
  function look(x, el) {
    const o = el.outline, s = el.shadow === true ? {} : el.shadow;
    Object.assign(x.style, {
      lineHeight: el.leading || 1.25,
      letterSpacing: el.spacing ? el.spacing + 'px' : '',
      webkitTextStroke: o ? 2 * o.width + 'px ' + paint(o.color, 'var(--bg)') : '',
      paintOrder: o ? 'stroke fill' : '',
      strokeLinejoin: o ? 'round' : '',
      // a filter, not text-shadow: text not read yet (reveal.js) and an outline cast theirs right
      filter: s ? 'drop-shadow(' + (s.x || 0) + 'px ' + (s.y != null ? s.y : 4) + 'px ' + (s.blur != null ? s.blur : 12) / 2 + 'px ' + paint(s.color, 'rgba(0,0,0,.45)') + ')' : '',
    });
  }
  const LOOKS = ['spacing', 'leading', 'outline', 'shadow', 'words'];
  // Where `words` stand in a text: [start, end, word], whole words only, the longest first
  // where two overlap. A letter of a script written without spaces (UNSPACED) bounds no word,
  // on either side. canvas.py `lost_words` finds them by the same rule.
  const UNSPACED = '[\\p{Script=Han}\\p{Script=Hiragana}\\p{Script=Katakana}\\p{Script=Thai}\\p{Script=Lao}\\p{Script=Khmer}\\p{Script=Myanmar}ーｰﾞﾟ]';
  const LETTER = '(?!' + UNSPACED + ')[\\p{L}\\p{M}\\p{N}_]', BOUND = new RegExp('^' + LETTER, 'u');
  function spots(text, words) {
    const keys = Object.keys(words).filter(Boolean).sort((a, b) => b.length - a.length);
    if (!keys.length) return [];
    const one = (w) => (BOUND.test(w) ? '(?<!' + LETTER + ')' : '') + w.replace(/[\\^$.*+?()[\]{}|/]/g, '\\$&') + (BOUND.test([...w].at(-1)) ? '(?!' + LETTER + ')' : '');
    return [...text.matchAll(new RegExp(keys.map(one).join('|'), 'gu'))].map((m) => [m.index, m.index + m[0].length, m[0]]);
  }
  // Writes a text into x, its `words` in spans. A text being typed takes them from the whole
  // text, so a word has its look from its first letter.
  function fill(x, text, el, first = el.text) {
    text = String(text);
    if (!el.words) { x.textContent = text; return; }
    const whole = String(first), full = whole.startsWith(text) ? whole : text;
    let at = 0;
    const out = [];
    for (const [a, b, w] of spots(full, el.words)) {
      if (a >= text.length) break;
      if (a > at) out.push(text.slice(at, a));
      const s = document.createElement('span'), { color, weight } = el.words[w];
      if (color) s.style.color = s.style.webkitTextFillColor = paint(color);
      if (weight) s.style.fontWeight = weight;
      s.dataset.word = w;
      s.textContent = text.slice(a, b);
      out.push(s);
      at = b;
    }
    x.replaceChildren(...out, text.slice(at));
  }

  R.element('text', {
    build(node, el) {
      const x = document.createElement('div'), boxed = el.at && el.at.length === 4;
      x.style.cssText = 'font-family:var(--font-' + (el.font || 'body') + ');font-size:' + (el.size || 32) + 'px;'
        + 'font-weight:' + (el.weight || 400) + ';line-height:1.25;text-align:' + (el.align || 'left') + ';'
        + 'white-space:' + (boxed ? 'pre-wrap;height:100%' : el._wrap ? 'pre-wrap;text-wrap:balance' : 'pre');
      if (!R.gradient.is(el.color)) x.style.color = paint(el.color, 'var(--ink)');
      look(x, el);
      fill(x, el.text, el); // real layout box before the first seek; update() overrides
      if (el._wrap) x.dataset.wrap = ''; // a word too wide for its line shrinks (i18n.js)
      x.dataset.read = ''; // revealed as read (reveal.js), unless an action types it
      node.appendChild(x);
      // set only on change: the text node stays, so reveal.js's ranges on it stay valid
      const looks = (p) => (LOOKS.some((k) => p[k] != null) ? JSON.stringify(LOOKS.map((k) => p[k])) : '');
      let drawn = looks(el), words = JSON.stringify(el.words), ramp = R.gradient.is(el.color); // ramp: its colour is, or was, a gradient's
      return {
        update(st) {
          const p = st.props, now = looks(p); // `set` may change them
          if (now !== drawn) look(x, p);
          const own = JSON.stringify(p.words);
          // only when it reads otherwise: reveal.js holds on to its text nodes
          if (own !== words || x.textContent !== String(p.text)) {
            fill(x, p.text, p, el.text);
            window.reelspec.reveal.refill(x);
          }
          if (R.gradient.is(p.color)) { R.gradient.text(x, p.color, node); ramp = true; }
          else if (ramp) { R.gradient.text(x, null); x.style.color = paint(p.color, 'var(--ink)'); }
          [drawn, words] = [now, own];
        },
      };
    },
  });

  R.element('image', {
    size: [320, 200],
    build(node, el, ctx) {
      if (el.focal || el.kenburns || el.tint) return R.media.picture(node, el, ctx); // elements/media.js
      node.appendChild(asset(el.src, el.fit, el.radius));
    },
  });

  // a colour, however it is written
  const seen = new Map();
  const solid = (c) => { if (!seen.has(c)) seen.set(c, CSS.supports('color', c) ? R.tween.rgba(c, document.body).join(',') : c); return seen.get(c); };

  R.element('svg', {
    size: [200, 200],
    build(node, el) {
      const a = asset(el.src, 'contain');
      node.appendChild(a);
      // a block, so a box only a few px tall is not pushed down out of it by the line's strut
      for (const g of a.querySelectorAll(':scope > svg')) g.style.display = 'block';
      const shapes = [...a.querySelectorAll(GEOMETRY)];
      for (const s of shapes) {
        if (el.fill != null) s.style.fill = paint(el.fill);
        if (el.stroke != null) s.style.stroke = paint(el.stroke);
        if (el['stroke-width'] != null) s.style.strokeWidth = String(el['stroke-width']);
      }
      if (el.colors) { // each colour of the drawing, wherever it is, by another
        const to = new Map(Object.entries(el.colors).map(([from, c]) => [solid(from), paint(c)]));
        const all = [...a.querySelectorAll('*')].map((s) => [s, getComputedStyle(s)]).map(([s, cs]) => [s, ['fill', 'stroke', 'stop-color'].map((k) => [k, solid(cs.getPropertyValue(k))])]);
        for (const [s, of] of all) for (const [k, c] of of) if (to.has(c)) s.style.setProperty(k, to.get(c));
      }
      const own = shapes.map((s) => s.style.strokeWidth);
      const pic = a.querySelector('svg'), box = pic && pic.viewBox.baseVal;
      // px on the page for a unit of the shape: as measured at the element's own size, times
      // how much `animate` grows the picture (it sizes the node after this)
      const unit = (s, st) => {
        if (getComputedStyle(s).vectorEffect === 'non-scaling-stroke') return 1; // already px
        const m = s.getCTM(), one = m ? Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) : 1;
        if (!st.size || !box || !(box.width > 0 && box.height > 0)) return one;
        const own = [node.offsetWidth, node.offsetHeight], fit = pic.preserveAspectRatio.baseVal;
        const meet = ([w, h]) => {
          const [x, y] = [w / box.width, h / box.height];
          return fit.align === 1 ? Math.sqrt(x * y) : fit.meetOrSlice === 2 ? Math.max(x, y) : Math.min(x, y); // 1: none
        };
        return one * (meet(own) > 0 ? meet(R.tween.size(st.size, own)) / meet(own) : 1);
      };
      return {
        update(st) {
          drawn(a, st.props.draw, shapes); dashed(shapes, el.dash, st.props.draw);
          shapes.forEach((s, i) => { s.style.strokeWidth = own[i]; });
          if (st.width === undefined) return;
          for (const s of shapes) {
            const px = unit(s, st);
            if (px > 0) s.style.strokeWidth = String(R.tween.width(st, (parseFloat(getComputedStyle(s).strokeWidth) || 0) * px) / px);
          }
        },
      };
    },
  });

  R.element('html', {
    size: [320, 200],
    build(node, el) { node.appendChild(asset(el.src)); },
  });

  // A w x h rectangle or ellipse as one pen line by hand: sides that bow, corners a little off,
  // the end run past the start. Its form comes from `name` alone, so every frame has the same.
  R.handPath = (kind, w, h, name) => {
    if (!(w > 0 && h > 0)) return ''; // no box, no line
    let k = [...String(name)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);
    const off = (r) => (R.util.rnd(k++) * 2 - 1) * r;
    const j = Math.max(2, Math.min(10, Math.min(w, h) * 0.045));
    const f = (v) => Math.round(v * 100) / 100, P = (x, y) => f(x) + ' ' + f(y);
    if (kind === 'ellipse') {
      const N = 14, turn = Math.PI * 2 + 0.4 + off(0.3), from = -1.8 + off(1.3), a = off(1), b = off(1);
      const drift = 2.6 + off(1.4), lean = 1.4 + off(0.8), tilt = off(0.16);
      const at = (i) => {
        const u = i / N, q = from + turn * u, r = 1 + (j / Math.min(w, h)) * (lean * Math.sin(q + 3 * a) + 1.2 * Math.sin(2 * q + 3 * b) + drift * (u - 0.5));
        return [w / 2 + (w / 2) * r * Math.cos(q), h / 2 + (h / 2) * r * Math.sin(q + tilt)];
      };
      let d = 'M' + P(...at(0));
      for (let i = 0; i < N; i++) { // Catmull-Rom through the points
        const [p0, p1, p2, p3] = [i - 1, i, i + 1, i + 2].map(at);
        d += 'C' + [[p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6], [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6], p2].map((p) => P(...p)).join(' ');
      }
      return d;
    }
    const c = [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y]) => [x + off(j), y + off(j)]);
    const first = Math.floor(R.util.rnd(k++) * 4), back = [[1, 0], [0, 1], [-1, 0], [0, -1]]; // the corner it starts at, clockwise
    c.push(...c.splice(0, first));
    const run = () => j * (1.1 + off(0.8)); // how far the pen starts before the corner, and ends past it
    const [ax, ay] = back[first], [bx, by] = back[(first + 3) % 4], [sx, sy] = c[0], [p0, p1] = [run(), run()];
    c.push([sx + bx * p1 + ax * off(j), sy + by * p1 + ay * off(j)]);
    let d = 'M' + P(sx - ax * p0 + bx * off(j), sy - ay * p0 + by * off(j));
    c.slice(1).forEach(([x, y], i) => {
      const [px, py] = c[i], nx = (y - py) / (Math.hypot(x - px, y - py) || 1), ny = (px - x) / (Math.hypot(x - px, y - py) || 1);
      const [m, n] = [off(j * 1.2), off(j * 1.2)]; // how far the side bows, a third and two thirds along
      d += (i ? '' : 'L' + P(px, py)) + 'C' + [[px + (x - px) / 3 + nx * m, py + (y - py) / 3 + ny * m], [px + ((x - px) * 2) / 3 + nx * n, py + ((y - py) * 2) / 3 + ny * n], [x, y]].map((p) => P(...p)).join(' ');
    });
    return d;
  };
  // Which form a hand line takes: another in each video, scene and element, and with `seed`.
  R.handName = (el, ctx, ptr) => [ctx.title, String(ptr).split('/')[2], el.id || ptr, el.seed || 0].join('|');
  // A path that follows its box: call the result with the node on each update.
  // Straight sides through corners as pen lines: each bows a little and meets the next one a
  // little off its corner; the last runs past the first of a closed form.
  R.handSides = (corners, open, name) => {
    let k = [...String(name)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);
    const off = (r) => (R.util.rnd(k++) * 2 - 1) * r, P = (x, y) => Math.round(x * 100) / 100 + ' ' + Math.round(y * 100) / 100;
    const pts = open ? corners : [...corners, corners[0]];
    const long = pts.slice(1).map(([x, y], i) => Math.hypot(x - pts[i][0], y - pts[i][1])), j = Math.max(1.5, Math.min(10, Math.min(...long) * 0.06));
    const c = pts.map(([x, y]) => [x + off(j), y + off(j)]);
    if (!open) { const n = c.length - 1, [dx, dy] = [c[n][0] - c[n - 1][0], c[n][1] - c[n - 1][1]], l = Math.hypot(dx, dy) || 1; c[n] = [c[n][0] + dx / l * j, c[n][1] + dy / l * j]; }
    return 'M' + P(...c[0]) + c.slice(1).map(([x, y], i) => {
      const [px, py] = c[i], l = Math.hypot(x - px, y - py) || 1, [nx, ny] = [(y - py) / l, (px - x) / l], b = Math.min(10, l * 0.045), [m, n] = [off(b), off(b)];
      return 'C' + [P(px + (x - px) / 3 + nx * m, py + (y - py) / 3 + ny * m), P(px + (x - px) * 2 / 3 + nx * n, py + (y - py) * 2 / 3 + ny * n), P(x, y)].join(' ');
    }).join('');
  };
  R.handLine = (kind, name) => {
    const s = svgEl('path', { 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
    let size = '';
    return [s, (w, h) => { if (size !== (size = w + 'x' + h)) s.setAttribute('d', R.handPath(kind, w, h, name)); }];
  };

  R.element('shape', {
    size: [160, 100],
    build(node, el, ctx, ptr) {
      const g = svgEl('svg', { width: '100%', height: '100%' });
      g.style.cssText = FILL + ';overflow:visible';
      const free = el.kind != null && el.kind !== 'rect' && el.kind !== 'ellipse';
      const [line0, follow] = el.hand && !free ? R.handLine(el.kind, R.handName(el, ctx, ptr)) : [];
      const s = line0 || (free ? svgEl('path', el.hand ? { 'stroke-linecap': 'round', 'stroke-linejoin': 'round' } : {}) : null) || (el.kind === 'ellipse'
        ? svgEl('ellipse', { cx: '50%', cy: '50%', rx: '50%', ry: '50%' })
        : svgEl('rect', { width: '100%', height: '100%', rx: el.radius || 0 }));
      s.dataset.outline = ''; // what a morph with `outline` follows (outlines.js)
      g.appendChild(s); node.appendChild(g);
      let form = null, k = 1; // k: a path's own units to px
      function shaped(p, w, h) { // a free kind, drawn again only when it changes
        const key = JSON.stringify([w, h, p.from, p.to, p.sides, p.points, p.inner, p.path, p.fill === 'none' || p.fill == null]);
        if (key === form || !(w > 0 && h > 0)) return;
        form = key;
        const o = R.outline(el.kind, p, w, h);
        if (o) {
          s.setAttribute('d', o.d || (el.hand ? R.handSides(o.corners, o.open, R.handName(el, ctx, ptr)) : R.pathOf(o.corners, o.open)));
          s._outline = el.hand ? null : o;
          return;
        }
        s.setAttribute('d', p.path || '');
        const b = s.getBBox(), fit = Math.min(b.width ? w / b.width : Infinity, b.height ? h / b.height : Infinity);
        k = Number.isFinite(fit) ? fit : 1;
        s._outline = { k, x: w / 2 - (b.x + b.width / 2) * k, y: h / 2 - (b.y + b.height / 2) * k };
        s.setAttribute('transform', 'translate(' + s._outline.x + ' ' + s._outline.y + ') scale(' + k + ')');
      }
      let made = null; // its texture
      let glint = null; // the shimmer gradient, made when the fill first is `shimmer`
      return {
        update(st, t) {
          if (follow || free) {
            const own = [node.offsetWidth, node.offsetHeight], box = st.size ? R.tween.size(st.size, own) : own; // `animate` sizes the node after this
            if (free) shaped(st.props, ...box); else follow(...box);
          }
          const pen = el.hand || el.kind === 'line' || (el.kind === 'arc' && (st.props.fill ?? 'none') === 'none'); // a line of its own, and no fill
          const { fill: f = pen ? 'none' : undefined, draw: d, dash } = st.props, width = st.props['stroke-width'] ?? st.props.width;
          const flat = () => { // the shape's own box, in its own units
            if (s.tagName !== 'path') { const [w, h] = st.size ? R.tween.size(st.size, [node.offsetWidth, node.offsetHeight]) : [node.offsetWidth, node.offsetHeight]; return [0, 0, w, h]; }
            const b = s.getBBox(); return [b.x, b.y, b.width, b.height];
          };
          s._gradient = null;
          const fill = R.gradient.is(f) ? R.gradient.svg(s, f, flat()) : f === 'shimmer' ? (glint ||= shimmer(g))(t) : paint(f, 'var(--ac)');
          const stroke = paint(st.props.stroke, pen ? 'var(--ac)' : null), line = stroke || (d != null ? fill : null);
          s.style.fill = fill;
          s.style.stroke = line || 'none';
          s.style.strokeWidth = line ? String(R.tween.width(st, width != null ? width : pen ? 6 : 2) / k) : '';
          drawn(g, d, [s]);
          dashed([s], k === 1 ? dash : dash && dash.map((v) => v / k), d);
          if (el._texture) {
            const [w, h] = st.size ? R.tween.size(st.size, [node.offsetWidth, node.offsetHeight]) : [node.offsetWidth, node.offsetHeight];
            (made ||= R.texture.over(node, el._texture, el._texture.seed ?? 1))(t, w, h, inside(s, w, h, el.radius || 0), el.kind === 'path' ? s._outline : null, fill === 'none' || fill === 'transparent' ? 0 : d, line ? parseFloat(s.style.strokeWidth) : 0); // it lies over the fill
          }
        },
      };
    },
  });
  // A shape's outline as path data, in px of its own box.
  function inside(s, w, h, radius) {
    if (s.tagName === 'ellipse') return `M0 ${h / 2}a${w / 2} ${h / 2} 0 1 0 ${w} 0a${w / 2} ${h / 2} 0 1 0 ${-w} 0Z`;
    const x = Math.min(radius, w / 2), y = Math.min(radius, h / 2), turn = `A${x} ${y} 0 0 1 `; // each side by itself, as a rect does
    if (s.tagName === 'rect') return `M${x} 0H${w - x}${turn}${w} ${y}V${h - y}${turn}${w - x} ${h}H${x}${turn}0 ${h - y}V${y}${turn}${x} 0Z`;
    return s.getAttribute('d');
  }

  // An icon's SVG nodes (24-unit viewBox) by name, for elements that draw icons inside their
  // own SVG (run.js): the built-in paths, else those the board brings (`_icons`, icons.py); null when unknown.
  R.iconNodes = (name) => {
    const more = R.icons || {};
    if (ICONS[name]) return [svgEl('path', { d: ICONS[name] })];
    return more[name] ? more[name].map(([tag, a]) => svgEl(tag, a)) : null;
  };

  R.element('icon', {
    size: [48, 48],
    build(node, el) {
      const ps = R.iconNodes(el.name);
      if (!ps) throw new Error('unknown icon ' + JSON.stringify(el.name));
      const g = svgEl('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      g.style.cssText = FILL + ';overflow:visible';
      g.style.color = paint(el.color, 'var(--ink)');
      g.append(...ps); node.appendChild(g);
      return {
        update(st) {
          drawn(g, st.props.draw, ps);
          if (el.width == null && st.width === undefined) { g.setAttribute('stroke-width', 2); return; }
          const px = Math.min(...R.tween.size(st.size, [node.offsetWidth, node.offsetHeight])) / 24; // of a viewBox unit
          g.setAttribute('stroke-width', px > 0 ? R.tween.width(st, el.width != null ? el.width : 2 * px) / px : 2);
        },
      };
    },
  });

  R.element('logo', {
    size: [240, 64],
    build(node, el) {
      if (el.src) { node.appendChild(asset(el.src, 'contain')); return; }
      if (!el.text) throw new Error('logo needs src or text');
      const row = document.createElement('div');
      row.style.cssText = FILL + ';display:flex;align-items:center;gap:.4em;font-family:var(--font-heading);font-size:32px;font-weight:800;letter-spacing:-.5px';
      row.style.color = paint(el.color, 'var(--ink)');
      if (el.mark) {
        const m = document.createElement('span');
        m.style.cssText = 'display:inline-flex;align-items:center;justify-content:center;width:1.5em;height:1.5em;border-radius:.35em;background:var(--ac);color:' + R.onPaint('var(--ac)');
        m.textContent = el.mark; row.appendChild(m);
      }
      const w = document.createElement('span'); w.textContent = el.text; row.appendChild(w);
      node.appendChild(row);
    },
  });

  R.element('kbd', {
    build(node, el) {
      const row = document.createElement('div');
      row.style.cssText = 'display:flex;gap:8px;align-items:center;white-space:pre;font-size:' + (el.size || 28) + 'px';
      for (const k of el.keys) { const c = document.createElement('kbd'); c.textContent = k; row.appendChild(c); }
      node.appendChild(row);
    },
  });
})();
