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

  R.element('text', {
    build(node, el) {
      const x = document.createElement('div'), boxed = el.at && el.at.length === 4;
      x.style.cssText = 'font-family:var(--font-' + (el.font || 'body') + ');font-size:' + (el.size || 32) + 'px;'
        + 'font-weight:' + (el.weight || 400) + ';line-height:1.25;text-align:' + (el.align || 'left') + ';'
        + 'white-space:' + (boxed ? 'pre-wrap;height:100%' : el._wrap ? 'pre-wrap;text-wrap:balance' : 'pre');
      x.style.color = paint(el.color, 'var(--ink)');
      x.textContent = el.text; // real layout box before the first seek; update() overrides
      if (el._wrap) x.dataset.wrap = ''; // a word too wide for its line shrinks (i18n.js)
      x.dataset.read = ''; // revealed as read (reveal.js), unless an action types it
      node.appendChild(x);
      // set only on change: the text node stays, so reveal.js's ranges on it stay valid
      return { update(st) { if (x.textContent !== String(st.props.text)) x.textContent = st.props.text; } };
    },
  });

  R.element('image', {
    size: [320, 200],
    build(node, el, ctx) {
      if (el.focal || el.kenburns || el.tint) return R.media.picture(node, el, ctx); // elements/media.js
      node.appendChild(asset(el.src, el.fit, el.radius));
    },
  });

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
      return { update(st) { drawn(a, st.props.draw, shapes); dashed(shapes, el.dash, st.props.draw); } };
    },
  });

  R.element('html', {
    size: [320, 200],
    build(node, el) { node.appendChild(asset(el.src)); },
  });

  R.element('shape', {
    size: [160, 100],
    build(node, el) {
      const g = svgEl('svg', { width: '100%', height: '100%' });
      g.style.cssText = FILL + ';overflow:visible';
      const s = el.kind === 'ellipse'
        ? svgEl('ellipse', { cx: '50%', cy: '50%', rx: '50%', ry: '50%' })
        : svgEl('rect', { width: '100%', height: '100%', rx: el.radius || 0 });
      g.appendChild(s); node.appendChild(g);
      let glint = null; // the shimmer gradient, made when the fill first is `shimmer`
      return {
        update(st, t) {
          const { fill: f, draw: d, dash } = st.props, width = st.props['stroke-width'] ?? st.props.width;
          const fill = f === 'shimmer' ? (glint ||= shimmer(g))(t) : paint(f, 'var(--ac)');
          const stroke = paint(st.props.stroke, null), line = stroke || (d != null ? fill : null);
          s.style.fill = fill;
          s.style.stroke = line || 'none';
          s.style.strokeWidth = line ? String(width != null ? width : 2) : '';
          drawn(g, d, [s]);
          dashed([s], dash, d);
        },
      };
    },
  });

  // An icon's SVG nodes (24-unit viewBox) by name, for elements that draw icons inside their
  // own SVG (run.js): the built-in paths, else the vendored ones; null when unknown.
  R.iconNodes = (name) => {
    const more = R.icons || {};
    if (ICONS[name]) return [svgEl('path', { d: ICONS[name] })];
    return more[name] ? more[name].map(([tag, a]) => svgEl(tag, a)) : null;
  };

  R.element('icon', {
    size: [48, 48],
    build(node, el) {
      const more = R.icons || {}; // vendored icons as [tag, attrs] nodes (elements/people.js)
      if (!ICONS[el.name] && !more[el.name]) throw new Error('unknown icon ' + JSON.stringify(el.name) + '; icons: ' + [...Object.keys(ICONS), ...Object.keys(more)].join(', '));
      const g = svgEl('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      g.style.cssText = FILL + ';overflow:visible';
      g.style.color = paint(el.color, 'var(--ink)');
      const ps = ICONS[el.name] ? [svgEl('path', { d: ICONS[el.name] })] : more[el.name].map(([tag, a]) => svgEl(tag, a));
      g.append(...ps); node.appendChild(g);
      return { update(st) { drawn(g, st.props.draw, ps); } };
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
