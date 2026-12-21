// Story elements I (v0.7 R49; see elements_story.py): kpi, growth, timeline. Each frame is
// drawn from the element's props and t alone (no state from an earlier frame), with palette
// roles only (--ac, --ac2, --ink, --dim, --line, --bg). Text goes in by textContent; the
// locale is checked again before Intl (elements_story.py refuses it first).
//
// Sizes: kpi and timeline take their content's size, so a grid or stack stretches them and a
// row gives them their natural width; the layout pass draws them at their last frame first,
// and a kpi keeps room for the wider of its `from` and `value` text. growth fills its box
// (at least 480 x 300 when flowed; 640 x 400 at [x, y]). Hooks for tests: [data-kpi-value],
// [data-kpi-trend], [data-kpi-delta], [data-growth-pulse], [data-growth-note],
// [data-milestone] (past | now | next) with its [data-dot].
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const LOCALE = /^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$/;
  const DIM_TEXT = 'var(--dim-text, var(--dim))';
  const SCALE = 'var(--type-scale, 1)';
  const out = R.tween.ease('out'), pop = R.tween.ease('spring');
  const finite = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d);
  // progress of a motion that starts at a and lasts d s (a step at a when d is 0)
  const prog = (t, a, d) => (d <= 0 ? +(t >= a) : clamp((t - a) / d));
  const box = (el) => !!(el.at && el.at.length === 4); // given w and h: fill them
  const div = (parent, css, data) => {
    const d = parent.appendChild(document.createElement('div'));
    d.style.cssText = css;
    if (data) d.dataset[data] = '';
    return d;
  };
  const svgEl = (parent, tag, attrs) => {
    const e = parent.appendChild(document.createElementNS(SVGNS, tag));
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  };
  const decimals = (v) => Math.min(6, (String(v).split('.')[1] || '').length);
  function numberFormat(locale, d, extra) {
    const opts = { minimumFractionDigits: d, maximumFractionDigits: d, ...extra };
    try { return new Intl.NumberFormat(LOCALE.test(locale || '') ? locale : 'en-US', opts); } catch (e) { return new Intl.NumberFormat('en-US', opts); }
  }

  // ---- kpi: count-up, then the trend arrow and delta come in
  const ARROWS = { up: '12,3 22,19 2,19', down: '2,5 22,5 12,21', flat: '4,3 21,12 4,21' };
  const TREND = { up: 'var(--ac)', down: 'var(--ac2)', flat: DIM_TEXT };
  const TREND_IN = 0.4; // s

  R.element('kpi', {
    build(node, el) {
      const root = div(node, 'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;box-sizing:border-box;'
        + 'text-align:center;color:var(--ink);font-family:var(--font-heading);width:100%;height:100%', 'box');
      const line = div(root, 'display:flex;flex-wrap:wrap;align-items:baseline;justify-content:center;gap:4px 14px;white-space:pre'); // the trend wraps under a narrow cell's value
      // the shown value over a hidden copy of the widest text, so the box never grows with t
      const num = div(line, 'display:grid;font-size:calc(72px * ' + SCALE + ');font-weight:800;line-height:1.05;letter-spacing:-1px;font-variant-numeric:tabular-nums');
      const ghost = div(num, 'grid-area:1/1;visibility:hidden');
      const shown = div(num, 'grid-area:1/1', 'kpiValue');
      const d = Math.max(decimals(finite(el.value, 0)), decimals(finite(el.from, 0)));
      const fmt = numberFormat(el.format, d);
      const text = (v) => (el.prefix || '') + fmt.format(v) + (el.suffix || '');
      const [a, b] = [text(finite(el.from, 0)), text(finite(el.value, 0))];
      ghost.textContent = a.length > b.length ? a : b;
      let trend = null;
      if (el.trend || el.delta != null) {
        const colour = TREND[el.trend] || TREND.flat;
        trend = div(line, 'display:inline-flex;align-items:center;gap:6px;font:600 calc(26px * ' + SCALE + ') var(--font-ui);color:' + colour, 'kpiTrend');
        if (ARROWS[el.trend]) {
          const svg = svgEl(trend, 'svg', { width: 22, height: 22, viewBox: '0 0 24 24' });
          svgEl(svg, 'polygon', { points: ARROWS[el.trend], fill: 'currentColor' });
        }
        if (el.delta != null) {
          const delta = div(trend, '', 'kpiDelta');
          delta.textContent = typeof el.delta === 'number' ? numberFormat(el.format, decimals(el.delta), { signDisplay: 'exceptZero' }).format(el.delta) : el.delta;
        }
      }
      if (el.label != null) {
        const label = div(root, 'font:500 calc(22px * ' + SCALE + ') var(--font-ui);color:' + DIM_TEXT + ';white-space:pre');
        label.textContent = el.label;
      }
      return {
        update(st, t) {
          const p = st.props, from = finite(p.from, 0), to = finite(p.value, 0);
          const start = p.start || 0, dur = p.dur != null ? p.dur : 1.2;
          const k = out(prog(t, start, dur));
          shown.textContent = text(k >= 1 ? to : from + (to - from) * k);
          if (!trend) return;
          const q = out(prog(t, start + dur, TREND_IN));
          trend.style.opacity = q;
          trend.style.transform = 'translateY(' + (1 - q) * 12 + 'px)';
        },
      };
    },
  });

  // ---- growth: chart (R.chartDef) draws the series; the last point pulses, the note fades in
  const KIND = { line: 'line', area: 'area', bar: 'column' };
  const PULSE = 1.2; // s per pulse
  const NOTE_IN = 0.4;

  // The value axis: 0 (or the lowest value) to a round end a tenth above the highest, in
  // steps of 1, 2, 2.5 or 5 x 10^k, about four of them (chart's own end can double the top).
  function axis(values) {
    const lo = Math.min(0, ...values), span = (Math.max(...values) * 1.1 - lo) || 1;
    const e = Math.pow(10, Math.floor(Math.log10(span / 4)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= span / 4 - 1e-9);
    const ticks = Math.max(1, Math.min(10, Math.ceil(span / step - 1e-9)));
    return [lo, lo + ticks * step, ticks];
  }

  R.element('growth', {
    build(node, el, ctx, ptr) {
      const size = box(el) ? 'width:100%;height:100%' : el.at ? 'width:640px;height:400px' : 'width:100%;height:100%;min-width:480px;min-height:300px';
      const root = div(node, 'position:relative;box-sizing:border-box;' + size, 'box');
      const chart = R.chartDef.build(root, el, ctx, ptr);
      const over = svgEl(root, 'svg', { width: '100%', height: '100%' });
      over.style.cssText = 'position:absolute;inset:0;overflow:visible;pointer-events:none';
      const labelPtr = ptr + '/labels/';
      return {
        update(st, t, actx) {
          const p = st.props, series = p.series || [], n = series.length;
          const bars = p.kind === 'bar', start = p.start || 0, dur = p.dur != null ? p.dur : 1.2;
          const last = p.highlight !== false;
          const lag = bars && n > 1 ? dur * 0.5 / (n - 1) : 0;
          const values = series.map((s) => finite(s[1], 0)), [lo, hi, ticks] = axis(values);
          chart.update({ ...st, props: {
            kind: KIND[p.kind] || 'line', data: values, axes: { y: [lo, hi], ticks }, labels: series.map((s) => String(s[0])),
            reveal: bars ? 'rise' : 'sweep', start, dur: bars ? dur - lag * (n - 1) : dur, stagger: lag, highlight: last ? n - 1 : undefined,
          } }, t, actx);
          for (const label of root.querySelectorAll('text[data-pointer]')) {
            const ptrOf = label.dataset.pointer;
            if (ptrOf.startsWith(labelPtr)) label.dataset.pointer = ptr + '/series/' + ptrOf.slice(labelPtr.length) + '/0';
          }
          over.replaceChildren();
          const w = root.clientWidth, h = root.clientHeight;
          over.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
          if (t < start + dur) return; // pulse and note once drawn
          // the last point: the end of the line's path, or the top of the last column
          let x, y;
          if (bars) {
            const b = root.querySelector('[data-bar="0-' + (n - 1) + '"]').getBBox();
            [x, y] = [b.x + b.width / 2, b.y];
          } else {
            const d = root.querySelector('[data-series="0"]').getAttribute('d');
            [x, y] = d.slice(d.lastIndexOf(d.includes('L') ? 'L' : 'M') + 1).split(' ').map(Number);
          }
          if (last) {
            const phase = ((t - start - dur) % PULSE) / PULSE;
            svgEl(over, 'circle', { 'data-growth-pulse': '', cx: x, cy: y, r: 10 + 22 * out(phase), fill: 'none',
              stroke: 'var(--ac)', 'stroke-width': 3, opacity: 0.7 * (1 - phase) });
            svgEl(over, 'circle', { cx: x, cy: y, r: 7, fill: 'var(--ac)' });
          }
          if (p.note != null) {
            const below = y - 30 < 24;
            const note = svgEl(over, 'text', { 'data-growth-note': '', 'data-pointer': ptr + '/note', x: x - 14, y: below ? y + 44 : y - 22,
              'text-anchor': 'end', fill: 'var(--ac)', 'font-family': 'var(--font-ui)', 'font-weight': 700, 'font-size': 26,
              opacity: out(prog(t, start + dur, NOTE_IN)) });
            note.textContent = p.note;
          }
        },
      };
    },
  });

  // ---- timeline: the line draws over dur, milestone k pops when the line reaches it
  const POP = 0.45; // s
  const RING = 1.4; // s per pulse of the now ring
  const DOT = 24;

  R.element('timeline', {
    build(node, el) {
      const items = el.items || [], n = items.length, vertical = el.orient === 'vertical';
      const now = Number.isInteger(el.now) && el.now >= 0 && el.now < n ? el.now : n - 1; // elements_story.py refuses others
      const root = div(node, 'position:relative;box-sizing:border-box;color:var(--ink);font-family:var(--font-heading);display:grid;'
        + (vertical ? 'grid-template-columns:minmax(0,1fr);row-gap:18px;' : 'grid-template-columns:repeat(' + n + ',minmax(150px,1fr));column-gap:16px;')
        + 'width:100%;height:100%;align-content:center', 'box');
      // the line under the dots: a track to `now` in accent, then the rest dimmed
      const line = div(root, 'position:absolute;display:flex;flex-direction:' + (vertical ? 'column' : 'row') + ';transform-origin:0 0');
      const done = div(line, 'flex:0 0 auto;background:var(--ac)');
      const rest = div(line, 'flex:1 1 auto;background:var(--dim);opacity:.45');
      const marks = items.map((it, k) => {
        const state = k < now ? 'past' : k === now ? 'now' : 'next';
        const item = div(root, vertical ? 'display:grid;grid-template-columns:' + DOT + 'px minmax(0,1fr);column-gap:18px;align-items:start'
          : 'display:flex;flex-direction:column;align-items:center;text-align:center');
        item.dataset.milestone = state;
        const cell = div(item, 'position:relative;width:' + DOT + 'px;height:' + DOT + 'px;' + (vertical ? 'margin-top:2px' : 'order:1;margin:8px 0'));
        const ring = state === 'now' ? div(cell, 'position:absolute;inset:-8px;border-radius:50%;border:3px solid var(--ac)') : null;
        const dot = div(cell, 'position:absolute;inset:0;box-sizing:border-box;border-radius:50%;'
          + (state === 'next' ? 'background:var(--bg);border:3px solid var(--dim)' : 'background:var(--ac)'), 'dot');
        const words = div(item, vertical ? 'display:flex;flex-direction:column;gap:4px;align-items:start' : 'display:contents');
        const date = div(words, 'font:600 calc(18px * ' + SCALE + ')/28px var(--font-ui);color:' + (state === 'now' ? 'var(--ac)' : DIM_TEXT) + ';white-space:pre;order:0');
        date.textContent = it.date != null ? String(it.date) : '';
        const title = div(words, 'font-size:calc(24px * ' + SCALE + ');font-weight:700;line-height:1.2;order:2;max-width:260px' + (state === 'next' ? ';color:' + DIM_TEXT : ''));
        title.textContent = it.title;
        const texts = [date, title];
        if (it.text != null) {
          const body = div(words, 'font:400 calc(18px * ' + SCALE + ')/1.35 var(--font-body);color:' + DIM_TEXT + ';order:3;max-width:' + (vertical ? 420 : 240) + 'px;margin-top:2px');
          body.textContent = it.text;
          texts.push(body);
        }
        return { cell, dot, ring, texts };
      });
      return {
        update(st, t) {
          const p = st.props, start = p.start || 0, dur = p.dur != null ? p.dur : 0.5 + 0.35 * n;
          // the line from the first dot's centre to the last's (offsets ignore transforms)
          const c = marks.map((m) => [m.cell.offsetLeft + DOT / 2, m.cell.offsetTop + DOT / 2]);
          const [x0, y0] = c[0], [x1, y1] = c[n - 1], len = vertical ? y1 - y0 : x1 - x0;
          const upto = (vertical ? c[now][1] - y0 : c[now][0] - x0);
          Object.assign(line.style, vertical ? { left: x0 - 2 + 'px', top: y0 + 'px', width: '4px', height: len + 'px' }
            : { left: x0 + 'px', top: y0 - 2 + 'px', width: len + 'px', height: '4px' });
          done.style[vertical ? 'height' : 'width'] = upto + 'px';
          const drawn = prog(t, start, dur);
          line.style.transform = (vertical ? 'scaleY(' : 'scaleX(') + drawn + ')';
          marks.forEach((m, k) => {
            const at = start + dur * (n > 1 ? k / (n - 1) : 0), q = prog(t, at, POP);
            m.dot.style.transform = 'scale(' + (q > 0 ? pop(q) : 0) + ')';
            for (const x of m.texts) { x.style.opacity = q; x.style.transform = 'translateY(' + (1 - q) * 10 + 'px)'; }
            if (!m.ring) return;
            const end = start + dur + POP, phase = t < end ? 0 : ((t - end) % RING) / RING;
            m.ring.style.opacity = t < end ? 0 : 0.6 * (1 - phase);
            m.ring.style.transform = 'scale(' + (1 + 0.5 * out(phase)) + ')';
          });
        },
      };
    },
  });
})();
