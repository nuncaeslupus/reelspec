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
// kind pie and donut are drawn by pie.js; scatter has numbers along x too. `stack` puts the
// series of a category on each other. A chart whose `data` an `animate` changes has the other
// data in `_states` (elements_chart.py), so its axis holds all of them and stays still.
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
  const PICK = 0.4; // seconds a picked value takes to its colour
  const DIM = 0.3; // opacity of what a highlight leaves out
  const FONT = 18, BOLD = 1.8; // `weight: bold` scales text, lines and dots, to be read over a video
  const DOT = 7, BUBBLE = 34; // radius of a point, and of the largest one that has a size
  const VALUE = 20, VALUE_AIR = 8; // a written value's font size, and px between two of them
  const LEGEND = 38; // height of the row of series names
  let clips = 0; // clipPath ids, unique in the page

  // A rounded-up axis end: 1, 2, 2.5 or 5 x 10^k.
  const nice = (v) => {
    if (v <= 0) return 0;
    const e = Math.pow(10, Math.floor(Math.log10(v)));
    return [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= v - 1e-9);
  };
  const seriesOf = (data) => (Array.isArray(data) ? [{ data }] : data.series);

  // Numbers as text, in a locale's digit groups (kpi and growth write theirs so too).
  const LOCALE = /^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$/;
  const decimals = (v) => Math.min(6, (String(v).split('.')[1] || '').length);
  function numberFormat(locale, d, extra) {
    const opts = { minimumFractionDigits: d, maximumFractionDigits: d, ...extra };
    try { return new Intl.NumberFormat(LOCALE.test(locale || '') ? locale : 'en-US', opts); } catch (e) { return new Intl.NumberFormat('en-US', opts); }
  }
  R.figures = { decimals, numberFormat };

  // The series of another state in the order `mine` has: matched by name when each name is there
  // once on both sides (`_in_order` in elements_chart.py), else as they come.
  const inOrder = (mine, other) => {
    const given = new Map(other.map((s) => [s.name, s]));
    const fits = given.size === mine.length && other.length === mine.length && mine.every((s) => s.name != null && given.has(s.name));
    return fits ? mine.map((s) => given.get(s.name)) : other;
  };

  // Data between two states of the same shape, at share k: every number on its way.
  R.mixData = function mixData(a, b, k) {
    if (typeof b === 'number') return k >= 1 || typeof a !== 'number' ? b : a + (b - a) * k;
    if (Array.isArray(b)) return b.map((v, i) => mixData(a[i], v, k));
    const to = inOrder(a.series, b.series);
    return { series: a.series.map((s, i) => ({ ...s, data: mixData(s.data, to[i].data, k) })) };
  };

  // Round axis ends about [from, to], in four to seven steps of 1, 2, 2.5 or 5 x 10^k.
  function around(from, to) {
    const step = nice((to - from) / 4 || Math.abs(to) / 4 || 1), lo = Math.floor(from / step + 1e-9) * step;
    const hi = Math.max(lo + step, Math.ceil(to / step - 1e-9) * step);
    return [lo, hi, Math.round((hi - lo) / step)];
  }
  // The sums a stack reaches, above and below 0, in each category.
  const heaps = (series) => Array.from({ length: Math.max(...series.map((s) => s.data.length)) }, (_, i) => i).flatMap((i) => {
    const vs = series.map((s) => s.data[i] || 0);
    return [vs.reduce((a, v) => a + Math.max(0, v), 0), vs.reduce((a, v) => a + Math.min(0, v), 0)];
  });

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

  // The most decimals of any number written, so a value on its way to another keeps its width.
  const places = (states) => Math.max(0, ...states.flat().flatMap((s) => s.data.flat()).filter((v) => v != null).map(decimals));
  // Black or white, whichever is read on a fill of this colour.
  const over = (fill) => 'oklch(from ' + fill + ' clamp(0, (0.62 - l) * 1000, 1) 0 0)';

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
    // bars picked out in turn; elements_run.py `self_span` says the same
    span: (el) => Math.max(0, ...Object.values(el.highlight && typeof el.highlight === 'object' ? el.highlight : {}).filter((v) => typeof v === 'object' && v.at != null).map((v) => v.at + PICK)),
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
          const series = seriesOf(p.data), n = Math.max(...series.map((s) => s.data.length));
          const states = p._states ? [el.data, ...p._states].map((d) => inOrder(series, seriesOf(d))) : [series]; // every data it is ever given
          const said = places(states), dots = kind === 'scatter', stack = p.stack === true && bars, ns = stack ? 1 : series.length;
          const axes = p.axes !== false, ax = (axes && p.axes) || {};
          const all = states.flatMap((ss) => (stack ? heaps(ss) : ss.flatMap((s) => (dots ? s.data.map((q) => q[1]) : s.data)))).filter((v) => v != null);
          const round = kind === 'pie' || kind === 'donut';
          const worded = p.format != null || p.prefix != null || p.suffix != null;
          const fresh = stack || p._states || p.values || p.legend || worded; // charts of before keep the axis they had
          const auto = dots ? around(Math.min(...all), Math.max(...all)) : fresh ? around(Math.min(0, ...all), Math.max(0, ...all)) : [Math.min(0, ...all), nice(Math.max(0, ...all)) || 1];
          const [lo, hi, steps] = ax.y || p._y || auto;
          const xs = dots ? states.flatMap((ss) => ss.flatMap((s) => s.data.map((q) => q[0]))) : [];
          const [xlo, xhi, xsteps] = ax.x || (dots ? around(Math.min(...xs), Math.max(...xs)) : [0, 1]);
          const big = p.weight === 'bold' ? BOLD : 1, px = (v) => v * (p.text_size ? p.text_size / FONT : big);
          const ink = { fill: 'var(--dim-text, var(--dim))', 'font-family': 'var(--font-ui)', 'font-size': px(FONT), ...(big > 1 ? { 'font-weight': 700 } : {}) };
          const ticks = ax.ticks || steps || 4, tickAt = (i) => lo + (hi - lo) * i / ticks;
          const number = (v, d) => (p.format != null ? numberFormat(p.format, d).format(v) : v.toFixed(d));
          const saying = (v) => (p.prefix || '') + number(v, said) + (p.suffix || '');
          const fine = (v, step) => number(v, decimals(+v.toFixed(decimals(+step.toPrecision(3))))); // as many decimals as its steps need
          const tickText = (v) => (fresh || dots ? (p.prefix || '') + fine(v, (hi - lo) / ticks) + (p.suffix || '') : el._tick ? el._tick(+v.toFixed(2)) : p.domain ? brief(v, hi - lo) : String(+v.toFixed(2))); // `_tick`: a preset's number format
          const dur = p.dur != null ? p.dur : 1, lag = p.stagger || 0, ease = R.tween.ease(p.ease || 'out');
          const prog = (k) => { // done is exactly 1, whatever the ease rounds to at its end
            if (!p.reveal) return 1;
            const x = dur <= 0 ? +(t >= (p.start || 0) + k * lag) : clamp((t - (p.start || 0) - k * lag) / dur);
            return x >= 1 || dur <= 0 ? x : ease(x);
          };
          const named = typeof p.highlight === 'string' && series.some((s) => s.name === p.highlight);
          const hl = !named && (p.highlight === 'min' || p.highlight === 'max') ? extreme(series[0].data.map((v) => (dots ? v[1] : v)), p.highlight) : p.highlight;
          if (round) {
            const i = typeof hl === 'string' ? (p.labels || []).indexOf(hl) : hl, pulled = i >= 0 ? i : null;
            const made = R.pie(svg, p, { svgEl, w, h, px, ink, prog, saying, states: states.map((ss) => ss[0].data), hl: pulled, ptr });
            marks = new Map(made.map((m, k) => [String(k), [m]]));
            for (const end of ['min', 'max']) marks.set(end, [made[extreme(series[0].data, end)]]);
            if (made[pulled]) marks.set('highlight', [made[pulled]]);
            return;
          }
          const pad = axes ? (flip ? { l: px(72), r: px(16), t: px(12), b: px(36) } : { l: px(56), r: px(16), t: px(12), b: px(36) }) : { l: 8, r: 8, t: 8, b: 8 };
          const names = p.legend ? series.filter((s) => s.name != null) : [];
          const written = { ...ink, 'font-size': px(VALUE), 'font-weight': 700, fill: 'var(--ink)' };
          const wide = (texts, attrs) => {
            const probe = svgEl(svg, 'text', attrs), most = Math.max(...texts.map((x) => { probe.textContent = x; return probe.getComputedTextLength(); }));
            probe.remove();
            return most;
          };
          // room for the values written past the bars and the line
          const spoken = p.values && !stack ? wide(states.flatMap((ss) => ss.flatMap((s) => s.data.map(saying))), written) : 0;
          const sunk = p.values && !stack && Math.min(...all) < 0 ? px(VALUE) + 8 : 0;
          if (spoken) {
            if (flip) { pad.r += spoken; if (sunk) pad.l += spoken; } else { pad.t += px(VALUE) * (bars ? 1 : 1.1 * ns); pad.b += sunk; } // lines may meet: a row for each
          }
          if (axes && (el._tick || p.domain || fresh || dots) && !flip) { // formatted or small values run longer: make room for the widest
            const probe = svgEl(svg, 'text', ink), widths = [];
            for (let i = 0; i <= ticks; i++) { probe.textContent = tickText(tickAt(i)); widths.push(probe.getComputedTextLength()); }
            probe.remove();
            pad.l = Math.max(pad.l, Math.ceil(Math.max(...widths)) + px(14)); // 10 to the plot, 4 to the edge
          }
          // the series' names, in as many rows as they need
          const keys = [];
          let row = 0, left = 0;
          // a name longer than the chart is written smaller, down to where `check` stops it
          const room = names.length ? (w - pad.l - px(22)) / wide(names.map((s) => s.name), ink) : 1;
          const small = { ...ink, 'font-size': Math.max(1, parseFloat(ink['font-size']) * Math.min(1, room)) };
          names.forEach((s) => {
            const long = px(22) + wide([s.name], small);
            if (left && pad.l + left + long > w) { row += 1; left = 0; }
            keys.push({ s, x: left, row });
            left += long + px(26);
          });
          if (keys.length) pad.t += px(LEGEND) + row * px(26);
          const plot = { x: pad.l, y: pad.t, w: Math.max(1, w - pad.l - pad.r), h: Math.max(1, h - pad.t - pad.b) };
          svgEl(svg, 'rect', { 'data-plot': '', x: plot.x, y: plot.y, width: plot.w, height: plot.h, fill: 'none', stroke: 'none' });
          // value -> px along the value axis (y up, or x right on a bar chart); category -> centre
          const share = (v) => (v - lo) / (hi - lo), along = (v) => plot.x + plot.w * (v - xlo) / (xhi - xlo);
          const val = (v) => (flip ? plot.x + plot.w * share(v) : plot.y + plot.h * (1 - share(v)));
          const band = (flip ? plot.h : plot.w) / n;
          const cat = (i) => (bars ? (flip ? plot.y : plot.x) + band * (i + 0.5)
            : plot.x + (n > 1 ? plot.w * i / (n - 1) : plot.w / 2));
          const base = clamp(0, Math.min(lo, hi), Math.max(lo, hi));
          const colour = (s, j) => R.paint(s.color, PALETTE[j % PALETTE.length]);
          const seriesDim = (s) => (typeof hl === 'string' && s.name !== hl ? DIM : 1);

          // where the first series' values stand once drawn, for the elements that point at them
          marks = new Map();
          if (!p.domain) series[0].data.forEach((v, i) => {
            if (v == null) return;
            const x = dots ? along(v[0]) : cat(i) - (bars ? band * 0.35 - band * 0.35 / ns : 0), q = val(dots ? v[1] : v), r = bars ? 1 : px(8);
            const mark = svgEl(svg, 'circle', { cx: flip ? q : x, cy: flip ? x : q, r, fill: 'none', stroke: 'none' });
            marks.set(String(i), [mark]);
            if (hl === i) marks.set('highlight', [mark]);
          });
          const ends = p.domain ? {} : Object.fromEntries(['min', 'max'].map((end) => [end, extreme(series[0].data.map((v) => (dots ? v[1] : v)), end)]));
          for (const [end, i] of Object.entries(ends)) if (marks.has(String(i))) marks.set(end, marks.get(String(i)));
          // `highlight: {max: red}`: picked values of the first series, each in its own colour from its own time
          const picks = new Map(Object.entries(hl && typeof hl === 'object' ? hl : {}).map(([key, v]) => {
            const { color, at: from } = typeof v === 'object' ? v : { color: v };
            return [key in ends ? ends[key] : +key, { fill: R.paint(color, 'var(--ac)'), k: from == null ? 1 : clamp((t - from) / PICK) }];
          }));

          if (axes) {
            for (let i = 0; i <= ticks; i++) {
              const v = tickAt(i), q = val(v);
              const line = flip ? { x1: q, x2: q, y1: plot.y, y2: plot.y + plot.h } : { x1: plot.x, x2: plot.x + plot.w, y1: q, y2: q };
              svgEl(svg, 'line', { ...line, stroke: 'var(--line)', 'stroke-width': big > 1 ? 2 : 1 });
              const label = svgEl(svg, 'text', flip ? { ...ink, x: q, y: plot.y + plot.h + px(26), 'text-anchor': 'middle' }
                : { ...ink, x: plot.x - px(10), y: q + px(6), 'text-anchor': 'end' });
              label.textContent = tickText(v);
            }
            const under = p.domain ? domainLabels(p, ticks) : dots ? Array.from({ length: (xsteps || 4) + 1 }, (_, i) => {
              const step = (xhi - xlo) / (xsteps || 4);
              return fine(xlo + step * i, step);
            }) : (p.labels || []).slice(0, n);
            under.forEach((text, i) => {
              const x = p.domain || dots ? plot.x + plot.w * (under.length > 1 ? i / (under.length - 1) : 0.5) : cat(i);
              const label = svgEl(svg, 'text', flip ? { ...ink, x: plot.x - px(10) - (sunk ? spoken : 0), y: cat(i) + px(6), 'text-anchor': 'end' }
                : { ...ink, x, y: plot.y + plot.h + px(26) + sunk, 'text-anchor': 'middle' });
              label.textContent = text;
              if (p.labels && !dots) label.dataset.pointer = ptr + '/labels/' + i; // measured, like HTML text
            });
          }

          // a formula's line past the axis ends at the plot's edge (`edge`: half a line and a bit spare)
          const edge = big > 1 ? 6 : 3;
          const tall = p.domain ? { y: plot.y - edge, height: plot.h + 2 * edge } : { y: -h, height: 3 * h };
          const at = Array.isArray(p.data) ? (_, i) => '/data/' + i : (j, i) => '/data/series/' + j + '/data/' + i;
          keys.forEach(({ s, x, row: k }) => {
            const j = series.indexOf(s), fill = colour(s, j), y = px(LEGEND) / 2 + k * px(26);
            svgEl(svg, 'rect', { x: plot.x + x, y: y - px(7), width: px(14), height: px(14), rx: px(3), fill });
            const label = svgEl(svg, 'text', { ...small, x: plot.x + x + px(22), y: y + px(6) });
            label.textContent = s.name;
            label.dataset.pointer = ptr + '/data/series/' + j + '/name';
          });
          // one size for all values: the largest that keeps the widest within a bar's or point's pitch
          const pitch = bars ? band * 0.7 / ns + (ns === 1 ? band * 0.3 : 0) : n > 1 ? plot.w / (n - 1) : plot.w;
          const saySize = Math.max(1, Math.min(px(VALUE), flip ? pitch : px(VALUE) * (pitch - VALUE_AIR) / (spoken || 1))); // `check` says when that is too small
          const say = (g, v, x, y, where, more) => {
            const e = svgEl(g, 'text', { ...written, 'font-size': saySize, 'data-value': '', x, y, 'text-anchor': 'middle', ...more });
            e.textContent = saying(v);
            e.dataset.pointer = ptr + where;
            const half = e.getComputedTextLength() / 2; // kept in the chart's box
            if (e.getAttribute('text-anchor') === 'middle') e.setAttribute('x', Math.max(half, Math.min(w - half, x)));
            return e;
          };
          const biggest = dots ? Math.max(...states.flatMap((ss) => ss.flatMap((s) => s.data.map((q) => q[2] || 0)))) : 0;
          const beside = []; // the values of lines, by category: kept apart once all are known
          const heap = Array.from({ length: n }, () => [0, 0]); // how high each stack stands, above and below 0
          let shown = 0; // dots before this series, for their stagger
          series.forEach((s, j) => {
            const g = svgEl(svg, 'g', { opacity: seriesDim(s) });
            const fill = colour(s, j);
            if (p.reveal === 'sweep' && (bars || dots)) {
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
                const k = rise(stack ? i : i * ns + j), up = +(v < 0), from = stack ? heap[i][up] : base;
                const now = stack ? from + v * k : base + (v - base) * k, a = val(from), b = val(now);
                if (stack) heap[i][up] = now;
                const off = cat(i) - band * 0.35 + thick * (stack ? 0 : j);
                const r = flip ? { x: Math.min(a, b), y: off, width: Math.abs(b - a), height: thick }
                  : { x: off, y: Math.min(a, b), width: thick, height: Math.abs(b - a) };
                svgEl(g, 'rect', { 'data-bar': j + '-' + i, ...r, fill, opacity: typeof hl === 'number' && hl !== i ? DIM : 1 });
                const pick = j ? null : picks.get(i);
                if (pick && pick.k > 0) svgEl(g, 'rect', { 'data-pick': i, ...r, fill: pick.fill, opacity: pick.k });
                if (!p.values || k <= 0) return;
                const mid = off + thick / 2, long = Math.abs(b - a), tall = Math.min(px(VALUE), thick * 0.8), even = (y) => y + saySize * 0.36;
                const opacity = typeof hl === 'number' && hl !== i ? DIM : 1;
                if (stack) { // in its piece, where it fits
                  const e = say(g, now - from, flip ? (a + b) / 2 : mid, (flip ? mid : (a + b) / 2) + tall * 0.36, at(j, i), { fill: over(fill), 'font-size': tall });
                  const wide = e.getComputedTextLength(), fits = !flip && wide > thick ? 0 : clamp((long - (flip ? wide : tall * 0.8)) / 6);
                  if (fits > 0) e.setAttribute('opacity', opacity * fits); else e.remove();
                } else if (flip) say(g, now, b + (v < 0 ? -8 : 8), even(mid), at(j, i), { 'text-anchor': v < 0 ? 'end' : 'start', opacity });
                else say(g, now, mid, v < 0 ? b + saySize + 2 : b - 8, at(j, i), { opacity });
              });
              return;
            }
            if (dots) {
              const called = [];
              s.data.forEach(([x, y, size], i) => {
                const k = rise(shown + i), r = (biggest && size != null ? BUBBLE * Math.sqrt(Math.max(0, size) / biggest) : px(DOT)) * k;
                const opacity = typeof hl === 'number' && hl !== i ? DIM : 1;
                svgEl(g, 'circle', { 'data-dot': j + '-' + i, cx: along(x), cy: val(y), r: Math.max(0, r), fill, 'fill-opacity': biggest ? 0.7 : 1, opacity });
                if (j || !p.labels || p.labels[i] == null || k <= 0) return;
                const label = svgEl(g, 'text', { ...ink, y: val(y) + px(6), opacity: opacity * Math.min(1, k) });
                called.push(label);
                label.textContent = p.labels[i];
                // at its right, or at its left for good when some state leaves no room there
                const far = Math.max(...states.map((ss) => along(ss[0].data[i][0]))) + (biggest ? BUBBLE : px(DOT)) + 8 + label.getComputedTextLength() > w;
                label.setAttribute('x', along(x) + (far ? -r - 8 : r + 8));
                if (far) label.setAttribute('text-anchor', 'end');
                label.dataset.pointer = ptr + '/labels/' + i;
              });
              g.append(...called); // over every dot
              shown += s.data.length;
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
            if (p.values) pts.forEach(([x, y], i) => {
              if (y != null && k > 0 && swept > 0 && x <= edgeX + 1e-6) {
                // above its point, or below one the line comes down to and leaves up from
                const valley = i && i < pts.length - 1 ? clamp((y - Math.max(pts[i - 1][1], pts[i + 1][1])) / 16) : 0;
                (beside[i] = beside[i] || []).push({ v: base + (s.data[i] - base) * k, x, y: y - px(14) + px(42) * valley, where: at(j, i), opacity: seriesDim(s), 'text-anchor': i ? 'middle' : 'start' });
              }
            });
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

          for (const col of beside.filter(Boolean)) {
            col.sort((a, b) => b.y - a.y);
            const own = col.map((q) => q.y), turn = p._turn ? Math.min(p._turn.k, 1 - p._turn.k) : 0;
            col.forEach((q, i) => {
              if (i) q.y = Math.min(q.y, col[i - 1].y - saySize * 1.1);
              // lines that cross while their data changes: values swap places unseen
              const gap = Math.min(...[i - 1, i + 1].filter((o) => o in own).map((o) => Math.abs(own[o] - own[i])));
              q.opacity *= Math.max(1 - 10 * Math.max(0, turn), clamp(gap / saySize * 2));
            });
            for (const { v, x, y, where, ...more } of col) say(svg, v, x, y, where, more);
          }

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
