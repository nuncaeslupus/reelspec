// The `periods` element (elements_periods.py): a strip of named stretches with their limits
// below. Everything comes from the props and t alone. Hooks: [data-period], [data-limit].
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const COLOURS = ['var(--ac)', 'var(--ac2)', 'var(--n)', 'var(--s)', 'var(--k)', 'var(--dim)'];
  const SIZE = 28, LIMIT = 0.75; // the texts' px, and the limits' size against them
  const AIR = 10, GAP = 3, DIM = 0.3, FADE = 0.4;

  const svgEl = (parent, tag, attrs) => {
    const e = parent.appendChild(document.createElementNS(SVGNS, tag));
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };

  R.element('periods', {
    // elements_run.py `self_span` says the same
    span: (el) => Math.max((el.start || 0) + (el.dur != null ? el.dur : 1), el.highlight != null ? (el.highlight_at || 0) + FADE : 0),
    build(node, el, ctx, ptr) {
      const svg = svgEl(node, 'svg', { width: '100%', height: '100%' });
      svg.style.cssText = 'position:absolute;inset:0;overflow:visible';
      const names = [...new Set(el.items.map((it) => it.text))]; // the same name, the same colour
      let marks = new Map();
      const drawing = {
        parts() { drawing.update({ props: el }, Infinity); return marks; }, // asked at layout
        update(st, t) {
          const p = st.props, w = node.clientWidth, h = node.clientHeight, size = p.text_size || SIZE;
          svg.replaceChildren();
          marks = new Map();
          const from = p.from || 0, last = p.items[p.items.length - 1].to;
          const small = { fill: 'var(--dim-text, var(--dim))', 'font-family': 'var(--font-ui)', 'font-size': size * LIMIT, 'font-weight': 600 };
          const said = (v) => String(+v.toFixed(4)) + (p.unit ? '\u00a0' + p.unit : '');
          const limits = [from, ...p.items.map((it) => it.to)].map((v) => {
            const e = svgEl(svg, 'text', { ...small, 'data-limit': '', 'text-anchor': 'middle' });
            e.textContent = said(v);
            return { v, e, half: e.getComputedTextLength() / 2 };
          });
          // the ends' limits stay in the box
          const left = limits[0].half, wide = Math.max(1, w - left - limits[limits.length - 1].half);
          const x = (v) => left + wide * (v - from) / (last - from), tall = Math.max(1, h - size * LIMIT * 1.7);
          const start = p.start || 0, dur = p.dur != null ? p.dur : 1;
          const q = dur > 0 ? clamp((t - start) / dur) : +(t >= start);
          const edge = left + wide * (q < 1 ? R.tween.ease(p.ease || 'in-out')(q) : 1);
          let free = -Infinity; // a limit too near the one before it goes without words
          limits.forEach(({ v, e, half }, i) => {
            const at = x(v), room = at - half >= free && (i === limits.length - 1 || at + half + AIR <= x(last) - limits[limits.length - 1].half);
            if (!room && i && i < limits.length - 1) { e.remove(); return; }
            free = at + half + AIR;
            e.setAttribute('x', at);
            e.setAttribute('y', h - size * LIMIT * 0.3);
            e.setAttribute('opacity', at <= edge + 0.5 && q > 0 ? 1 : 0);
          });
          const picked = p.highlight == null ? null : [].concat(p.highlight);
          const dim = picked ? clamp((t - (p.highlight_at || 0)) / FADE) : 0;
          p.items.forEach((it, i) => {
            const a = x(i ? p.items[i - 1].to : from), b = x(it.to), long = Math.max(1, b - a - GAP);
            const now = clamp((edge - a) / (b - a)) * long, faded = picked && !picked.includes(i) ? 1 - (1 - DIM) * dim : 1;
            const fill = R.paint(it.color, COLOURS[names.indexOf(it.text) % COLOURS.length]);
            const g = svgEl(svg, 'g', { 'data-period': i });
            const spot = svgEl(svg, 'rect', { x: a + GAP / 2, y: 0, width: long, height: h, fill: 'none', stroke: 'none' }); // with its limits, so that a label below clears them
            marks.set(String(i), [spot]);
            if (now <= 0) return;
            svgEl(g, 'rect', { x: a + GAP / 2, y: 0, width: now, height: tall, rx: Math.min(8, now / 2), opacity: faded, style: 'fill:' + fill });
            const label = svgEl(g, 'text', { 'font-family': 'var(--font-heading)', 'font-size': size, 'font-weight': 700, 'text-anchor': 'middle', x: (a + b) / 2, style: 'fill:' + (faded < 0.65 ? 'var(--ink)' : R.onPaint(fill)) });
            label.textContent = it.text;
            const fits = Math.min(1, (long - 2 * AIR) / label.getComputedTextLength()); // `check` says when that is too small
            label.setAttribute('font-size', Math.max(1, size * fits));
            label.setAttribute('y', tall / 2 + size * fits * 0.36);
            label.setAttribute('opacity', clamp((now / long - 0.6) / 0.4) * (0.4 + 0.6 * faded));
            label.dataset.pointer = ptr + '/items/' + i + '/text';
          });
        },
      };
      return drawing;
    },
  });
})();
