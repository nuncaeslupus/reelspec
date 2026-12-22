// chart (R26, X3-a): bars, columns, lines and areas drawn as SVG in the element's box, with
// no chart library. Every frame redraws it from its props and t: reveal progress is
// ease((t - start - k x stagger) / dur) for item k (a series for sweep and for rise on lines,
// a bar for rise on bars), so nothing depends on an earlier frame. sweep clips each series
// from the plot's left; rise scales values from the baseline. The ref line's value is the
// `<id>.ref` chart-ref element's props.y this frame (animate `to: {y}` tweens it), else
// props.ref.y. Hooks for tests: [data-plot] (the plot area), [data-bar], [data-ref],
// [data-chart-tip] (not data-tip: that marks a cursor's tip).
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (parent, tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return parent.appendChild(e);
  };
  const PALETTE = ['var(--ac)', 'var(--ac2)', 'var(--ink)', 'var(--dim)'];
  const DIM = 0.3; // opacity of what a highlight leaves out
  const FONT = 18;
  let clips = 0; // clipPath ids, unique in the page

  // A rounded-up axis end: 1, 2, 2.5 or 5 x 10^k.
  const nice = (v) => {
    if (v <= 0) return 0;
    const e = Math.pow(10, Math.floor(Math.log10(v)));
    return [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= v - 1e-9);
  };
  const seriesOf = (data) => (Array.isArray(data) ? [{ data }] : data.series);

  // The y of a polyline at x (pts sorted by x), or null outside it.
  function yAt(pts, x) {
    if (!pts.length || x < pts[0][0] - 1e-6) return null;
    for (let i = 1; i < pts.length; i++) {
      const [a, b] = [pts[i - 1], pts[i]];
      if (x <= b[0]) return b[0] === a[0] ? b[1] : a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
    }
    return pts[pts.length - 1][1];
  }

  R.element('chart', R.chartDef = { // R.chartDef: what presets over chart build on (story.js growth)
    size: [640, 400],
    build(node, el, ctx, ptr) {
      const svg = svgEl(node, 'svg', { width: '100%', height: '100%' });
      svg.style.cssText = 'position:absolute;inset:0;overflow:visible';
      const id = 'reelspec-chart-clip-' + (clips++);
      return {
        update(st, t, ctx) {
          const p = st.props, w = node.clientWidth, h = node.clientHeight;
          svg.replaceChildren();
          svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
          const kind = p.kind || 'column', flip = kind === 'bar', bars = flip || kind === 'column';
          const series = seriesOf(p.data), ns = series.length, n = Math.max(...series.map((s) => s.data.length));
          const axes = p.axes !== false, ax = (axes && p.axes) || {};
          const all = series.flatMap((s) => s.data);
          const [lo, hi] = ax.y || [Math.min(0, ...all), nice(Math.max(0, ...all)) || 1];
          const ink = { fill: 'var(--dim-text, var(--dim))', 'font-family': 'var(--font-ui)', 'font-size': FONT };
          const ticks = ax.ticks || 4, tickAt = (i) => lo + (hi - lo) * i / ticks;
          const tickText = (v) => (el._tick ? el._tick(+v.toFixed(2)) : String(+v.toFixed(2))); // `_tick`: a preset's number format
          const pad = axes ? (flip ? { l: 72, r: 16, t: 12, b: 36 } : { l: 56, r: 16, t: 12, b: 36 }) : { l: 8, r: 8, t: 8, b: 8 };
          if (axes && el._tick && !flip) { // formatted values run longer: make room for the widest
            const probe = svgEl(svg, 'text', ink), widths = [];
            for (let i = 0; i <= ticks; i++) { probe.textContent = tickText(tickAt(i)); widths.push(probe.getComputedTextLength()); }
            probe.remove();
            pad.l = Math.max(pad.l, Math.ceil(Math.max(...widths)) + 14); // 10 to the plot, 4 to the edge
          }
          const plot = { x: pad.l, y: pad.t, w: Math.max(1, w - pad.l - pad.r), h: Math.max(1, h - pad.t - pad.b) };
          svgEl(svg, 'rect', { 'data-plot': '', x: plot.x, y: plot.y, width: plot.w, height: plot.h, fill: 'none', stroke: 'none' });
          // value -> px along the value axis (y up, or x right on a bar chart); category -> centre
          const share = (v) => (v - lo) / (hi - lo);
          const val = (v) => (flip ? plot.x + plot.w * share(v) : plot.y + plot.h * (1 - share(v)));
          const band = (flip ? plot.h : plot.w) / n;
          const cat = (i) => (bars ? (flip ? plot.y : plot.x) + band * (i + 0.5)
            : plot.x + (n > 1 ? plot.w * i / (n - 1) : plot.w / 2));
          const base = clamp(0, Math.min(lo, hi), Math.max(lo, hi));
          const dur = p.dur != null ? p.dur : 1, lag = p.stagger || 0, ease = R.tween.ease(p.ease || 'out');
          const prog = (k) => (!p.reveal ? 1 : dur <= 0 ? +(t >= (p.start || 0) + k * lag)
            : ease(clamp((t - (p.start || 0) - k * lag) / dur)));
          const colour = (s, j) => R.paint(s.color, PALETTE[j % PALETTE.length]);
          const hl = p.highlight;
          const seriesDim = (s) => (typeof hl === 'string' && s.name !== hl ? DIM : 1);

          if (axes) {
            for (let i = 0; i <= ticks; i++) {
              const v = tickAt(i), q = val(v);
              const line = flip ? { x1: q, x2: q, y1: plot.y, y2: plot.y + plot.h } : { x1: plot.x, x2: plot.x + plot.w, y1: q, y2: q };
              svgEl(svg, 'line', { ...line, stroke: 'var(--line)', 'stroke-width': 1 });
              const label = svgEl(svg, 'text', flip ? { ...ink, x: q, y: plot.y + plot.h + 26, 'text-anchor': 'middle' }
                : { ...ink, x: plot.x - 10, y: q + 6, 'text-anchor': 'end' });
              label.textContent = tickText(v);
            }
            (p.labels || []).slice(0, n).forEach((text, i) => {
              const label = svgEl(svg, 'text', flip ? { ...ink, x: plot.x - 10, y: cat(i) + 6, 'text-anchor': 'end' }
                : { ...ink, x: cat(i), y: plot.y + plot.h + 26, 'text-anchor': 'middle' });
              label.textContent = text;
              label.dataset.pointer = ptr + '/labels/' + i; // measured, like HTML text
            });
          }

          series.forEach((s, j) => {
            const g = svgEl(svg, 'g', { opacity: seriesDim(s) });
            const fill = colour(s, j);
            if (p.reveal === 'sweep') {
              // done: unclipped (line caps and dots past the plot's edges show)
              const k = prog(j), r = k >= 1 ? { x: -w, width: 3 * w } : { x: plot.x, width: plot.w * k };
              svgEl(svgEl(svg, 'clipPath', { id: id + '-' + j }), 'rect', { ...r, y: -h, height: 3 * h });
              g.setAttribute('clip-path', 'url(#' + id + '-' + j + ')');
            }
            const rise = (k) => (p.reveal === 'rise' ? prog(k) : 1);
            if (bars) {
              const thick = band * 0.7 / ns;
              s.data.forEach((v, i) => {
                const now = base + (v - base) * rise(i * ns + j), a = val(base), b = val(now);
                const off = cat(i) - band * 0.35 + thick * j;
                const r = flip ? { x: Math.min(a, b), y: off, width: Math.abs(b - a), height: thick }
                  : { x: off, y: Math.min(a, b), width: thick, height: Math.abs(b - a) };
                svgEl(g, 'rect', { 'data-bar': j + '-' + i, ...r, fill, opacity: typeof hl === 'number' && hl !== i ? DIM : 1 });
              });
              return;
            }
            const k = rise(j);
            const pts = s.data.map((v, i) => [cat(i), val(base + (v - base) * k)]);
            const d = pts.map(([x, y], i) => (i ? 'L' : 'M') + x + ' ' + y).join('');
            if (kind === 'area') {
              const y0 = val(base);
              svgEl(g, 'path', { d: d + 'L' + pts[pts.length - 1][0] + ' ' + y0 + 'L' + pts[0][0] + ' ' + y0 + 'Z', fill, 'fill-opacity': 0.25, stroke: 'none' });
            }
            svgEl(g, 'path', { 'data-series': j, d, fill: 'none', stroke: fill, 'stroke-width': 4, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
            if (typeof hl === 'number' && pts[hl]) svgEl(g, 'circle', { cx: pts[hl][0], cy: pts[hl][1], r: 8, fill: 'var(--bg)', stroke: fill, 'stroke-width': 4 });
            if (!p.tip) return;
            // the tip: at the sweep's edge, else the last point
            const sw = p.reveal === 'sweep' ? prog(j) : 1;
            const x = sw >= 1 ? pts[pts.length - 1][0] : plot.x + plot.w * sw, y = yAt(pts, x);
            if (sw <= 0 || y == null) return;
            const tip = svgEl(svg, 'g', { 'data-chart-tip': j, opacity: seriesDim(s) });
            svgEl(tip, 'circle', { cx: x, cy: y, r: 16, fill, 'fill-opacity': 0.25 });
            svgEl(tip, 'circle', { cx: x, cy: y, r: 6, fill });
          });

          const ref = p.id ? ctx.state(p.id + '.ref') : null;
          const rp = ref ? ref.props : p.ref;
          if (rp) {
            const q = val(rp.y), stroke = R.paint(rp.color, 'var(--ink)');
            const line = flip ? { x1: q, x2: q, y1: plot.y, y2: plot.y + plot.h } : { x1: plot.x, x2: plot.x + plot.w, y1: q, y2: q };
            svgEl(svg, 'line', { 'data-ref': '', ...line, stroke, 'stroke-width': 2, 'stroke-dasharray': (rp.dash || [8, 6]).join(' ') });
            if (rp.label != null) {
              const label = svgEl(svg, 'text', { ...ink, fill: stroke, 'text-anchor': flip ? 'end' : 'start',
                x: flip ? q - 8 : plot.x + 8, y: flip ? plot.y + FONT : q - 8 }); // left: tips sit at the right end
              label.textContent = rp.label;
            }
          }
        },
      };
    },
  });

  // chart-ref: the ref line of a chart, as a target (made at resolve); the chart draws it.
  R.element('chart-ref', { build() {} });
})();
