// chart (R26, X3-a): bars, columns, lines and areas drawn as SVG in the element's box, with
// no chart library. Every frame redraws it from its props and t: reveal progress is
// ease((t - start - k x stagger) / dur) for item k (a series for sweep and for rise on lines,
// a bar for rise on bars), so nothing depends on an earlier frame. sweep clips the bars from
// the plot's left and draws a line up to its edge (its end stays round); rise scales values from
// the baseline. The ref line's value is the
// `<id>.ref` chart-ref element's props.y this frame (animate `to: {y}` tweens it), else
// props.ref.y. Hooks for tests: [data-plot] (the plot area), [data-bar], [data-ref],
// [data-chart-tip] (not data-tip: that marks a cursor's tip).
// A chart with a `domain` draws formulas (formula.py: `data` at even points, null where a
// curve breaks; `_y` the value axis when the board gives none): numbers along x, and lines
// cut at the plot's top and bottom.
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
  const FONT = 18, BOLD = 1.8; // `weight: bold` scales text, lines and dots, to be read over a video
  let clips = 0; // clipPath ids, unique in the page

  // A rounded-up axis end: 1, 2, 2.5 or 5 x 10^k.
  const nice = (v) => {
    if (v <= 0) return 0;
    const e = Math.pow(10, Math.floor(Math.log10(v)));
    return [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= v - 1e-9);
  };
  const seriesOf = (data) => (Array.isArray(data) ? [{ data }] : data.series);

  // The stretches of pts that have a y: a curve is broken where its formula has no value.
  function runs(pts) {
    const out = [];
    pts.forEach((q, i) => {
      if (q[1] == null) return;
      if (i && pts[i - 1][1] != null) out[out.length - 1].push(q); else out.push([q]);
    });
    return out;
  }
  // v as an axis number: 2 decimals, or as many as an axis `span` long needs to tell its ticks apart.
  const brief = (v, span) => String(+v.toFixed(Math.min(12, Math.max(2, 2 - Math.floor(Math.log10(Math.abs(span) || 1))))));
  // The x axis of a chart of formulas: its labels, else numbers at even steps of the domain.
  const domainLabels = (p, ticks) => p.labels
    || Array.from({ length: ticks + 1 }, (_, i) => brief(p.domain[0] + (p.domain[1] - p.domain[0]) * i / ticks, p.domain[1] - p.domain[0]));

  // The index of the smallest or largest value (the first of equal ones).
  const extreme = (data, end) => {
    const some = data.filter((v) => v != null);
    return data.indexOf(end === 'min' ? Math.min(...some) : Math.max(...some));
  };

  // The y of a polyline at x (pts sorted by x), or null outside it.
  function yAt(pts, x) {
    if (!pts.length || x < pts[0][0] - 1e-6) return null;
    for (let i = 1; i < pts.length; i++) {
      const [a, b] = [pts[i - 1], pts[i]];
      if (x <= b[0] && (a[1] == null || b[1] == null)) return null;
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
      let marks = new Map(); // `<id>#<category index>`, `#highlight`: a value of the first series
      const drawing = {
        parts() { drawing.update({ props: el }, Infinity, { state: () => null }); return marks; }, // asked at layout, before any seek
        update(st, t, ctx) {
          const p = st.props, w = node.clientWidth, h = node.clientHeight;
          svg.replaceChildren();
          svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
          const kind = p.kind || 'column', flip = kind === 'bar', bars = flip || kind === 'column';
          const series = seriesOf(p.data), ns = series.length, n = Math.max(...series.map((s) => s.data.length));
          const axes = p.axes !== false, ax = (axes && p.axes) || {};
          const all = series.flatMap((s) => s.data).filter((v) => v != null);
          const [lo, hi] = ax.y || p._y || [Math.min(0, ...all), nice(Math.max(0, ...all)) || 1];
          const big = p.weight === 'bold' ? BOLD : 1, px = (v) => v * big;
          const ink = { fill: 'var(--dim-text, var(--dim))', 'font-family': 'var(--font-ui)', 'font-size': px(FONT), ...(big > 1 ? { 'font-weight': 700 } : {}) };
          const ticks = ax.ticks || 4, tickAt = (i) => lo + (hi - lo) * i / ticks;
          const tickText = (v) => (el._tick ? el._tick(+v.toFixed(2)) : p.domain ? brief(v, hi - lo) : String(+v.toFixed(2))); // `_tick`: a preset's number format
          const pad = axes ? (flip ? { l: px(72), r: px(16), t: px(12), b: px(36) } : { l: px(56), r: px(16), t: px(12), b: px(36) }) : { l: 8, r: 8, t: 8, b: 8 };
          if (axes && (el._tick || p.domain) && !flip) { // formatted or small values run longer: make room for the widest
            const probe = svgEl(svg, 'text', ink), widths = [];
            for (let i = 0; i <= ticks; i++) { probe.textContent = tickText(tickAt(i)); widths.push(probe.getComputedTextLength()); }
            probe.remove();
            pad.l = Math.max(pad.l, Math.ceil(Math.max(...widths)) + px(14)); // 10 to the plot, 4 to the edge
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
          const prog = (k) => { // done is exactly 1, whatever the ease rounds to at its end
            if (!p.reveal) return 1;
            const x = dur <= 0 ? +(t >= (p.start || 0) + k * lag) : clamp((t - (p.start || 0) - k * lag) / dur);
            return x >= 1 || dur <= 0 ? x : ease(x);
          };
          const colour = (s, j) => R.paint(s.color, PALETTE[j % PALETTE.length]);
          const named = typeof p.highlight === 'string' && series.some((s) => s.name === p.highlight);
          const hl = !named && (p.highlight === 'min' || p.highlight === 'max') ? extreme(series[0].data, p.highlight) : p.highlight;
          const seriesDim = (s) => (typeof hl === 'string' && s.name !== hl ? DIM : 1);

          // where the first series' values stand once drawn, for the elements that point at them
          marks = new Map();
          if (!p.domain) series[0].data.forEach((v, i) => {
            if (v == null) return;
            const x = cat(i) - (bars ? band * 0.35 - band * 0.35 / ns : 0), q = val(v), r = bars ? 1 : px(8);
            const mark = svgEl(svg, 'circle', { cx: flip ? q : x, cy: flip ? x : q, r, fill: 'none', stroke: 'none' });
            marks.set(String(i), [mark]);
            if (hl === i) marks.set('highlight', [mark]);
          });

          if (axes) {
            for (let i = 0; i <= ticks; i++) {
              const v = tickAt(i), q = val(v);
              const line = flip ? { x1: q, x2: q, y1: plot.y, y2: plot.y + plot.h } : { x1: plot.x, x2: plot.x + plot.w, y1: q, y2: q };
              svgEl(svg, 'line', { ...line, stroke: 'var(--line)', 'stroke-width': big > 1 ? 2 : 1 });
              const label = svgEl(svg, 'text', flip ? { ...ink, x: q, y: plot.y + plot.h + px(26), 'text-anchor': 'middle' }
                : { ...ink, x: plot.x - px(10), y: q + px(6), 'text-anchor': 'end' });
              label.textContent = tickText(v);
            }
            const along = p.domain ? domainLabels(p, ticks) : (p.labels || []).slice(0, n);
            along.forEach((text, i) => {
              const x = p.domain ? plot.x + plot.w * (along.length > 1 ? i / (along.length - 1) : 0.5) : cat(i);
              const label = svgEl(svg, 'text', flip ? { ...ink, x: plot.x - px(10), y: cat(i) + px(6), 'text-anchor': 'end' }
                : { ...ink, x, y: plot.y + plot.h + px(26), 'text-anchor': 'middle' });
              label.textContent = text;
              if (p.labels) label.dataset.pointer = ptr + '/labels/' + i; // measured, like HTML text
            });
          }

          // a formula's line past the axis ends at the plot's edge (`edge`: half a line and a bit spare)
          const edge = big > 1 ? 6 : 3;
          const tall = p.domain ? { y: plot.y - edge, height: plot.h + 2 * edge } : { y: -h, height: 3 * h };
          series.forEach((s, j) => {
            const g = svgEl(svg, 'g', { opacity: seriesDim(s) });
            const fill = colour(s, j);
            if (p.reveal === 'sweep' && bars) {
              // done: unclipped (line caps and dots past the plot's edges show)
              const k = prog(j), r = k >= 1 ? { x: -w, width: 3 * w } : { x: plot.x, width: plot.w * k };
              svgEl(svgEl(svg, 'clipPath', { id: id + '-' + j }), 'rect', { ...r, ...tall });
              g.setAttribute('clip-path', 'url(#' + id + '-' + j + ')');
            } else if (p.domain) {
              svgEl(svgEl(svg, 'clipPath', { id: id + '-' + j }), 'rect', { x: -w, width: 3 * w, ...tall });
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
            const pts = s.data.map((v, i) => [cat(i), v == null ? null : val(base + (v - base) * k)]);
            // a sweep draws the line up to its edge, so its end is round while it grows too
            const swept = p.reveal === 'sweep' ? prog(j) : 1, edgeX = plot.x + plot.w * swept;
            const whole = swept >= 1 || edgeX >= pts[pts.length - 1][0]; // a short series ends before the edge
            const drawn = swept <= 0 ? [] : whole ? pts : [...pts.filter((q) => q[0] < edgeX), [edgeX, yAt(pts, edgeX)]];
            const lines = runs(drawn).map((run) => run.map(([x, y], i) => (i ? 'L' : 'M') + x + ' ' + y).join(''));
            const d = lines.join('');
            if (kind === 'area') {
              const y0 = val(base);
              const under = runs(drawn).map((run, i) => lines[i] + 'L' + run[run.length - 1][0] + ' ' + y0 + 'L' + run[0][0] + ' ' + y0 + 'Z');
              svgEl(g, 'path', { d: under.join(''), fill, 'fill-opacity': 0.25, stroke: 'none' });
            }
            svgEl(g, 'path', { 'data-series': j, d, fill: 'none', stroke: fill, 'stroke-width': big > 1 ? 10 : 4, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
            if (typeof hl === 'number' && swept > 0 && pts[hl] && (swept >= 1 || pts[hl][0] <= edgeX)) svgEl(g, 'circle', { cx: pts[hl][0], cy: pts[hl][1], r: px(8), fill: 'var(--bg)', stroke: fill, 'stroke-width': px(4) });
            if (!p.tip) return;
            // the tip: at the sweep's edge, else the last point
            const sw = swept;
            let x = whole ? pts[pts.length - 1][0] : plot.x + plot.w * sw, y = yAt(pts, x);
            if (y == null) { // a formula's curve ended before here: the tip stays at its last point
              const last = pts.filter((q) => q[1] != null && q[0] <= x).pop();
              if (last) [x, y] = last;
            }
            if (sw <= 0 || y == null || (p.domain && (y < plot.y - edge || y > plot.y + plot.h + edge))) return;
            const tip = svgEl(svg, 'g', { 'data-chart-tip': j, opacity: seriesDim(s) });
            svgEl(tip, 'circle', { cx: x, cy: y, r: px(16), fill, 'fill-opacity': 0.25 });
            svgEl(tip, 'circle', { cx: x, cy: y, r: px(6), fill });
          });

          const ref = p.id ? ctx.state(p.id + '.ref') : null;
          const rp = ref ? ref.props : p.ref;
          if (rp) {
            const q = val(rp.y), stroke = R.paint(rp.color, 'var(--ink)');
            const line = flip ? { x1: q, x2: q, y1: plot.y, y2: plot.y + plot.h } : { x1: plot.x, x2: plot.x + plot.w, y1: q, y2: q };
            svgEl(svg, 'line', { 'data-ref': '', ...line, stroke, 'stroke-width': px(2), 'stroke-dasharray': (rp.dash || [px(8), px(6)]).join(' ') });
            if (rp.label != null) {
              const label = svgEl(svg, 'text', { ...ink, fill: stroke, 'text-anchor': flip ? 'end' : 'start',
                x: flip ? q - 8 : plot.x + 8, y: flip ? plot.y + px(FONT) : q - 8 }); // left: tips sit at the right end
              label.textContent = rp.label;
            }
          }
        },
      };
      return drawing;
    },
  });

  // chart-ref: the ref line of a chart, as a target (made at resolve); the chart draws it.
  R.element('chart-ref', { build() {} });
})();
