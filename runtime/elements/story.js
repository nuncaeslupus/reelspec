// Story elements (v0.7 R49; see elements_story.py): kpi, growth, timeline (I); quote, team,
// logo-wall, feature-grid, before-after, cta (II). Each frame is
// drawn from the element's props and t alone (no state from an earlier frame), with palette
// roles only (--ac, --ac2, --ink, --dim, --line, --bg). Text goes in by textContent; the
// locale is checked again before Intl (elements_story.py refuses it first).
//
// Sizes: kpi and timeline take their content's size, so a grid or stack stretches them and a
// row gives them their natural width; the layout pass draws them at their last frame first,
// and a kpi keeps room for the wider of its `from` and `value` text. growth fills its box
// (at least 360 x 300 when flowed; 640 x 400 at [x, y]). Hooks for tests: [data-kpi-value],
// [data-kpi-trend], [data-kpi-delta], [data-growth-pulse], [data-growth-note], [data-growth-value],
// [data-milestone] (past | now | next) with its [data-dot].
//
// II: pictures arrive as {src: asset, fit?, focal?} (elements_story.prepare) and are drawn by
// R.media.picture; padding and gaps are the element's `_pad` and `_gap` (the density part).
// Cards (team, feature-grid) and logo cells sit at most `cols` to a line, shrinking to the box
// and then wrapping (grid()); quote and cta take their
// content's size; before-after fills its box like growth; a marquee logo-wall fills its
// width. Hooks: [data-quote-word], [data-quote-author], [data-person] with [data-photo] or
// [data-initials] and [data-person-name], [data-logo], [data-marquee], [data-feature],
// [data-wipe] (before | after), [data-wipe-handle], [data-wipe-label], [data-cta-button],
// [data-cta-url].
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const LOCALE = /^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$/;
  const DIM_TEXT = 'var(--dim-text, var(--dim))';
  const SCALE = 'var(--type-scale, 1)';
  const out = R.tween.ease('out'), pop = R.tween.ease('spring');
  // the element's `ease`, else the one its motion has always had; pulses keep their own
  const easeOf = (p, own = out) => (p.ease != null ? R.tween.ease(p.ease) : own);
  // the share of the time at which an ease first gets to `share` of the way
  const reach = (ease, share) => { let i = 0; while (i < 400 && ease(i / 400) < share) i++; return i / 400; };
  const finite = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d);
  // progress of a motion that starts at a and lasts d s (a step at a when d is 0)
  const prog = (t, a, d) => (d <= 0 ? +(t >= a) : clamp((t - a) / d));
  const box = (el) => !!(el.at && el.at.length === 4); // given w and h: fill them
  const pad = (el) => finite(el._pad, 24), gapOf = (el) => finite(el._gap, 24);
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

  const FIGURES = R.uikit.FIGURES;

  R.element('kpi', {
    build(node, el) {
      const root = div(node, 'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;box-sizing:border-box;padding:' + pad(el) / 2 + 'px ' + pad(el) + 'px;'
        + 'text-align:center;color:var(--ink);font-family:var(--font-heading);width:100%;height:100%', 'box');
      const line = div(root, 'display:flex;flex-wrap:wrap;align-items:baseline;justify-content:center;gap:4px 14px;white-space:pre'); // the trend wraps under a narrow cell's value
      // the shown value over a hidden copy of the widest text, so the box never grows with t
      const num = div(line, 'display:grid;font-size:calc(72px * ' + SCALE + ');font-weight:800;line-height:1.05;letter-spacing:-1px;' + FIGURES);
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
          const ease = easeOf(p), k = ease(prog(t, start, dur));
          shown.textContent = text(prog(t, start, dur) >= 1 ? to : from + (to - from) * k);
          if (!trend) return;
          const q = ease(prog(t, start + dur, TREND_IN));
          trend.style.opacity = q;
          trend.style.transform = 'translateY(' + (1 - q) * 12 + 'px)';
        },
      };
    },
  });

  // ---- growth: chart (R.chartDef) draws the series; each value is written on its bar (or on
  // the last point of a line or area) as it is drawn; the last point pulses, the note fades in.
  // On bars the pulse sits past the value (above it, or below a negative one), clear of the
  // bar, and the axis leaves room for both.
  const KIND = { line: 'line', area: 'area', bar: 'column' };
  const PULSE = 1.2; // s per pulse
  const NOTE_IN = 0.4;
  const VALUE_PX = 24, LIFT = 10; // a value's font size and its gap above the bar or point
  const VALUE_MIN = 14, VALUE_AIR = 8; // bars too close for every value at VALUE_MIN show the last one's; px between two values
  const PLOT_PAD = [12, 36]; // chart.js's plot padding above and below, with axes

  // The value axis over [from, to] (which holds 0): round ends, 0 on a tick, in steps of
  // 1, 2, 2.5 or 5 x 10^k, about four of them, or six across 0 (chart's own end can double the top).
  function axis(from, to) {
    if (to === from) to = 1; // all zero
    const least = (to - from) / (from < 0 && to > 0 ? 6 : 4), e = Math.pow(10, Math.floor(Math.log10(least)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= least - 1e-9);
    const below = Math.ceil(-from / step - 1e-9), above = Math.max(below ? 0 : 1, Math.ceil(to / step - 1e-9));
    return [below ? -below * step : 0, above * step, below + above];
  }

  R.element('growth', {
    build(node, el, ctx, ptr) {
      const size = box(el) ? 'width:100%;height:100%' : el.at ? 'width:640px;height:400px' : 'width:100%;height:100%;min-width:360px;min-height:300px';
      const root = div(node, 'position:relative;box-sizing:border-box;' + size, 'box');
      const _tick = (v) => numberFormat(el.format, decimals(v)).format(v); // the axis groups digits as the values do
      const chart = R.chartDef.build(root, { ...el, _tick }, ctx, ptr);
      const over = svgEl(root, 'svg', { width: '100%', height: '100%' });
      over.style.cssText = 'position:absolute;inset:0;overflow:visible;pointer-events:none';
      const labelPtr = ptr + '/labels/';
      const values = (el.series || []).map((s) => finite(s[1], 0)), shown = el.values !== false;
      const fmt = numberFormat(el.format, Math.max(0, ...values.map(decimals)));
      const valueText = (v) => (el.prefix || '') + fmt.format(v) + (el.suffix || '');
      const label = (x, y, k, text, attrs) => {
        const e = svgEl(over, 'text', { x, y, 'font-family': 'var(--font-ui)', 'font-weight': 700, 'font-size': VALUE_PX, ...attrs });
        e.textContent = text;
        if (k != null) { e.dataset.growthValue = ''; e.dataset.pointer = ptr + '/series/' + k + '/1'; }
        return e;
      };
      return {
        update(st, t, actx) {
          const p = st.props, n = values.length;
          const bars = p.kind === 'bar', start = p.start || 0, dur = p.dur != null ? p.dur : 1.2;
          const last = p.highlight !== false;
          const lag = bars && n > 1 ? dur * 0.5 / (n - 1) : 0, rise = dur - lag * (n - 1);
          const w = root.clientWidth, h = root.clientHeight;
          // room past the highest and lowest values for what is written there and the pulse, so
          // neither leaves the plot: on bars the value and the last one's pulse, on a line its
          // value and the note
          const said = (shown ? 1 : 0) + (p.note != null ? 1 : 0), plotH = h - PLOT_PAD[0] - PLOT_PAD[1];
          const top = Math.max(0, ...values), bottom = Math.min(0, ...values), sunk = values[n - 1] < 0;
          const onBar = (pulsed) => (shown ? LIFT + VALUE_PX : 0) + (last && pulsed ? 46 : 0);
          const over0 = Math.max(0, (bars ? (top > 0 ? onBar(!sunk) : 0) : said ? 12 + 30 * said : 0) - PLOT_PAD[0]);
          const under0 = bars && bottom < 0 ? onBar(sunk) : 0; // the category labels take the padding below
          const room = Math.min(over0 + under0, plotH / 2), k = room > 0 ? room / (over0 + under0) : 0; // at most half the plot
          const unit = k * (top - bottom) / Math.max(plotH - room, 1); // value per px of that room
          const [lo, hi, ticks] = axis(bottom - under0 * unit, Math.max(top * 1.1, top + over0 * unit));
          chart.update({ ...st, props: {
            kind: KIND[p.kind] || 'line', data: values, axes: { y: [lo, hi], ticks }, labels: (p.series || []).map((s) => String(s[0])),
            reveal: bars ? 'rise' : 'sweep', start, dur: bars ? rise : dur, ease: p.ease, stagger: lag, highlight: last ? n - 1 : undefined,
          } }, t, actx);
          for (const lab of root.querySelectorAll('text[data-pointer]')) {
            const ptrOf = lab.dataset.pointer;
            if (ptrOf.startsWith(labelPtr)) lab.dataset.pointer = ptr + '/series/' + ptrOf.slice(labelPtr.length) + '/0';
          }
          over.replaceChildren();
          over.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
          // each bar's value, in as its bar stops rising; the last in accent
          const tops = bars ? values.map((_, k) => root.querySelector('[data-bar="0-' + k + '"]').getBBox()) : [];
          if (bars && shown) {
            const mid = (b) => b.x + b.width / 2;
            const drawn = tops.map((b, k) => label(mid(b), values[k] < 0 ? b.y + b.height + LIFT + VALUE_PX * 0.7 : b.y - LIFT, k, valueText(values[k]), {
              'text-anchor': 'middle', fill: k === n - 1 && last ? 'var(--ac)' : DIM_TEXT, opacity: easeOf(p)(prog(t, start + lag * k + rise, NOTE_IN)) }));
            // one size for all: the largest that keeps the widest value within a bar's pitch
            const widest = Math.max(...drawn.map((e) => e.getComputedTextLength())), pitch = n > 1 ? mid(tops[1]) - mid(tops[0]) : w;
            const px = Math.min(VALUE_PX, VALUE_PX * (pitch - VALUE_AIR) / widest);
            if (px < VALUE_MIN) drawn.slice(0, -1).forEach((e) => e.remove());
            else drawn.forEach((e) => e.setAttribute('font-size', px));
          }
          if (t < start + dur) return; // the line's value, pulse and note once drawn
          // the last point: the end of the line's path, or past the last column (and its value)
          let x, y;
          if (bars) {
            const b = tops[n - 1], off = (shown ? LIFT + VALUE_PX : 0) + 24;
            [x, y] = [b.x + b.width / 2, sunk ? b.y + b.height + off : b.y - off];
          } else {
            const d = root.querySelector('[data-series="0"]').getAttribute('d');
            [x, y] = d.slice(d.lastIndexOf(d.includes('L') ? 'L' : 'M') + 1).split(' ').map(Number);
          }
          if (last) {
            const phase = ((t - start - dur) % PULSE) / PULSE, grow = bars ? 12 : 22;
            svgEl(over, 'circle', { 'data-growth-pulse': '', cx: x, cy: y, r: (bars ? 8 : 10) + grow * out(phase), fill: 'none',
              stroke: 'var(--ac)', 'stroke-width': 3, opacity: 0.7 * (1 - phase) });
            svgEl(over, 'circle', { cx: x, cy: y, r: bars ? 6 : 7, fill: 'var(--ac)' });
          }
          // beside the point (line, area: its value, then the note above it), or left of the pulse (bars)
          const a = easeOf(p)(prog(t, start + dur, NOTE_IN)), lines = [];
          if (!bars && shown) lines.push([n - 1, valueText(values[n - 1])]);
          if (p.note != null) lines.push([null, p.note]);
          const below = !bars && y - 30 * lines.length < 24;
          lines.forEach(([k, text], j) => {
            const ty = bars ? y + 9 : below ? y + 44 + 30 * j : y - 22 - 30 * j;
            const e = label(bars ? x - 22 : x - 14, ty, k, text, { 'text-anchor': 'end', fill: 'var(--ac)', 'font-size': 26, opacity: a });
            if (k == null) { e.dataset.growthNote = ''; e.dataset.pointer = ptr + '/note'; }
          });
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
      const root = div(node, 'position:relative;box-sizing:border-box;padding:' + pad(el) + 'px;color:var(--ink);font-family:var(--font-heading);display:grid;'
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
        const ec = (el._emph && el._emph[k]) || null, c = ec || 'var(--ac)'; // emphasis.py
        const ring = state === 'now' ? div(cell, 'position:absolute;inset:-8px;border-radius:50%;border:3px solid ' + c) : null;
        const dot = div(cell, 'position:absolute;inset:0;box-sizing:border-box;border-radius:50%;'
          + (state === 'next' ? 'background:var(--bg);border:3px solid ' + (ec || 'var(--dim)') : 'background:' + c), 'dot');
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
          const ease = p.ease != null ? easeOf(p) : null, drawn = ease ? ease(prog(t, start, dur)) : prog(t, start, dur);
          line.style.transform = (vertical ? 'scaleY(' : 'scaleX(') + drawn + ')';
          marks.forEach((m, k) => {
            const share = n > 1 ? k / (n - 1) : 0, at = start + dur * (ease ? reach(ease, share) : share), q = prog(t, at, POP);
            m.dot.style.transform = 'scale(' + (q > 0 ? easeOf(p, pop)(q) : 0) + ')';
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

  // ---- Story elements II
  const FADE = 0.4; // s
  const CARD = 'box-sizing:border-box;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius,16px)';
  // a picture field ({src: asset, fit?, focal?}) drawn into `parent` (sized by its CSS)
  function picture(parent, pic, ctx, fit, radius) {
    const p = R.media.picture(parent, { type: 'image', src: pic.src, fit: pic.fit || fit, focal: pic.focal, radius }, ctx);
    p.update(null, 0); // a still: show its one frame
  }
  // `n` cells, at most `cols` to a line, centred: `cols` cells of `minW` wide where the box is
  // sized by them (a row), up to `maxW` in a wider one; in a narrower box (a page slot, a split)
  // the cells shrink to `floor`, then wrap to more lines, so the cards fit the box. A strut holds
  // the natural width, so long card text never widens it. Returns [root, cell(css, data) -> a new cell].
  function grid(node, el, n, most, minW, floor, maxW = minW) {
    const cols = Math.max(1, Math.min(Number.isInteger(el.cols) ? el.cols : Math.min(n, most), n)), gap = gapOf(el);
    const lane = (cols - 1) * gap;
    div(node, 'height:0;max-width:100%;width:' + (cols * minW + lane) + 'px');
    const root = div(node, 'contain:inline-size;display:flex;flex-wrap:wrap;justify-content:center;align-content:center;box-sizing:border-box;'
      + 'width:100%;max-width:' + (cols * maxW + lane) + 'px;height:100%;margin:0 auto;gap:' + gap + 'px', 'box');
    const cell = (css, data) => div(root, css + ';box-sizing:border-box;flex:1 1 ' + floor + 'px;min-width:' + floor + 'px;'
      + 'max-width:calc((100% - ' + lane + 'px) / ' + cols + ')', data);
    return [root, cell];
  }
  // cards in turn: card k comes in at start + lag * k, all in by start + dur
  function stagger(cards, p, t, dflt) {
    const n = cards.length, start = p.start || 0, dur = p.dur != null ? p.dur : dflt;
    const lag = n > 1 ? Math.max(0, dur - FADE) / (n - 1) : 0;
    cards.forEach((c, k) => {
      const q = easeOf(p)(prog(t, start + lag * k, FADE));
      c.style.opacity = q;
      c.style.transform = 'translateY(' + (1 - q) * 16 + 'px) scale(' + (0.96 + 0.04 * q) + ')';
    });
  }
  const text = (parent, css, value, data) => { const d = div(parent, css, data); d.textContent = value; return d; };

  // ---- quote: the words come in one by one, then the author row fades in
  R.element('quote', {
    build(node, el, ctx) {
      const root = div(node, 'display:flex;flex-direction:column;gap:16px;box-sizing:border-box;padding:' + pad(el) + 'px;'
        + 'color:var(--ink);width:100%;height:100%;justify-content:center;' + (el.at && el.at.length === 4 ? '' : 'max-width:' + (720 + 2 * pad(el)) + 'px'), 'box');
      text(root, 'font:800 calc(96px * ' + SCALE + ')/0.6 var(--font-heading);color:var(--ac);height:48px', '\u201c');
      const body = div(root, 'font:600 calc(40px * ' + SCALE + ')/1.3 var(--font-heading)');
      const words = String(el.text).split(/\s+/).filter(Boolean).map((w, k) => {
        if (k) body.appendChild(document.createTextNode(' '));
        const s = body.appendChild(document.createElement('span'));
        s.textContent = w; s.dataset.quoteWord = '';
        return s;
      });
      let author = null;
      if (el.author != null || el.role != null || el.avatar) {
        author = div(root, 'display:flex;align-items:center;gap:16px;margin-top:8px', 'quoteAuthor');
        if (el.avatar && el.avatar.src) picture(div(author, 'position:relative;flex:0 0 auto;width:64px;height:64px'), el.avatar, ctx, 'cover', 999);
        const who = div(author, 'display:flex;flex-direction:column;gap:2px');
        if (el.author != null) text(who, 'font:700 calc(22px * ' + SCALE + ') var(--font-ui)', el.author);
        if (el.role != null) text(who, 'font:500 calc(18px * ' + SCALE + ') var(--font-ui);color:' + DIM_TEXT, el.role);
      }
      return {
        update(st, t) {
          const p = st.props, start = p.start || 0, n = words.length;
          const dur = p.dur != null ? p.dur : 0.3 + 0.12 * n, word = Math.min(0.25, dur);
          words.forEach((w, k) => { w.style.opacity = easeOf(p)(prog(t, start + (n > 1 ? (dur - word) * k / (n - 1) : 0), word)); });
          if (author) author.style.opacity = easeOf(p)(prog(t, start + dur, FADE));
        },
      };
    },
  });

  // ---- team: person cards staggered in; initials when there is no photo
  const initials = (name) => {
    const w = String(name).trim().split(/\s+/).filter(Boolean), first = (s) => Array.from(s)[0] || '';
    return (first(w[0] || '') + (w.length > 1 ? first(w[w.length - 1]) : '')).toUpperCase();
  };
  const FACE = 112; // px, a photo or the initials
  R.element('team', {
    build(node, el, ctx) {
      const people = el.people || [], [root, cell] = grid(node, el, people.length, 4, 200, FACE + 2 * pad(el), 340);
      const cards = people.map((person) => {
        const card = cell(CARD + ';display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;padding:' + pad(el) + 'px', 'person');
        const face = div(card, 'position:relative;width:' + FACE + 'px;height:' + FACE + 'px;margin-bottom:6px;border-radius:50%;overflow:hidden;flex:0 0 auto');
        if (person.photo && person.photo.src) { face.dataset.photo = ''; picture(face, person.photo, ctx, 'cover', 999); }
        else {
          face.style.cssText += ';display:flex;align-items:center;justify-content:center;background:var(--ac);color:' + R.onPaint('var(--ac)')
            + ';font:800 calc(40px * ' + SCALE + ') var(--font-heading)';
          face.dataset.initials = '';
          face.textContent = initials(person.name);
        }
        text(card, 'font:700 calc(24px * ' + SCALE + ')/1.25 var(--font-heading)', person.name, 'personName');
        if (person.role != null) text(card, 'font:500 calc(18px * ' + SCALE + ')/1.3 var(--font-ui);color:' + DIM_TEXT, person.role);
        return card;
      });
      root.style.color = 'var(--ink)';
      return { update(st, t) { stagger(cards, st.props, t, 0.5 + 0.15 * (cards.length - 1)); } };
    },
  });

  // ---- logo-wall: the given logos in a grid, staggered in, or one row scrolling left
  const LOGO = [180, 72], LOGO_MIN = 112, MARQUEE_W = 2400; // a marquee repeats its logos past this width
  R.element('logo-wall', {
    build(node, el, ctx) {
      const logos = el.logos || [], gap = gapOf(el), cellPad = pad(el) / 2;
      const cell = (parent) => {
        const c = div(parent, 'position:relative;box-sizing:content-box;flex:0 0 auto;min-width:' + LOGO[0] + 'px;height:' + LOGO[1] + 'px;padding:' + cellPad + 'px', 'logo');
        return c;
      };
      if (!el.marquee) {
        const [, gridCell] = grid(node, el, logos.length, 5, LOGO[0] + 2 * cellPad, LOGO_MIN + 2 * cellPad);
        const css = 'position:relative;height:' + (LOGO[1] + 2 * cellPad) + 'px;padding:' + cellPad + 'px';
        const cells = logos.map((pic) => { const c = gridCell(css, 'logo'); if (pic && pic.src) picture(c, pic, ctx, 'contain', 0); return c; });
        return { update(st, t) { stagger(cells, st.props, t, 0.5 + 0.1 * (cells.length - 1)); } };
      }
      const root = div(node, 'position:relative;overflow:hidden;box-sizing:border-box;width:100%;height:100%;display:flex;align-items:center;'
        + (el.at && el.at.length === 4 ? '' : 'min-width:960px;') + 'min-height:' + (LOGO[1] + 2 * cellPad + 2 * pad(el)) + 'px', 'box');
      const track = div(root, 'display:flex;gap:' + gap + 'px;will-change:transform', 'marquee');
      const set = logos.length * (LOGO[0] + 2 * cellPad + gap);
      for (let k = 0; k * set < MARQUEE_W + set; k++) {
        for (const pic of logos) { const c = cell(track); if (pic && pic.src) picture(c, pic, ctx, 'contain', 0); }
      }
      return {
        update(st, t) {
          const p = st.props, start = p.start || 0, speed = finite(p.speed, 60);
          track.style.transform = 'translateX(' + -((speed * Math.max(0, t - start)) % set) + 'px)';
          root.style.opacity = easeOf(p)(prog(t, start, FADE));
        },
      };
    },
  });

  // ---- feature-grid: icon, title and text cards staggered in
  R.element('feature-grid', {
    build(node, el) {
      const items = el.items || [], [root, cell] = grid(node, el, items.length, 3, 260, 200, 440);
      root.style.color = 'var(--ink)';
      const cards = items.map((it, k) => {
        // emphasis.py: a colour per card (series) or for one card (accent): its icon tile, top edge and tint
        const ec = (el._emph && el._emph[k]) || null, c = ec || 'var(--ac)';
        const card = cell(CARD + ';display:flex;flex-direction:column;gap:8px;padding:' + pad(el) + 'px'
          + (ec ? ';border-top:6px solid ' + ec + ';background:color-mix(in srgb,' + ec + ' ' + (el.emphasis === 'accent' ? 16 : 7) + '%,var(--panel))' : ''), 'feature');
        if (it.icon) {
          const tile = div(card, 'width:52px;height:52px;margin-bottom:8px;border-radius:14px;display:flex;align-items:center;justify-content:center;'
            + 'background:color-mix(in srgb,' + c + ' 16%,transparent);color:' + c);
          const svg = svgEl(tile, 'svg', { width: 28, height: 28, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
            'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
          for (const n of R.iconNodes(it.icon) || []) svg.appendChild(n);
        }
        text(card, 'font:700 calc(26px * ' + SCALE + ')/1.25 var(--font-heading)', it.title);
        if (it.text != null) text(card, 'font:400 calc(18px * ' + SCALE + ')/1.4 var(--font-body);color:' + DIM_TEXT, it.text);
        return card;
      });
      return { update(st, t) { stagger(cards, st.props, t, 0.5 + 0.15 * (cards.length - 1)); } };
    },
  });

  // ---- before-after: the handle wipes from the right edge to `split`; `after` shows right of it
  // A side given as {id} masks that element instead, in its own (untransformed) coordinates.
  const restX = (n) => { let x = 0; for (; n; n = n.offsetParent) x += n.offsetLeft; return x; };
  R.element('before-after', {
    build(node, el, ctx) {
      const size = box(el) ? 'width:100%;height:100%' : el.at ? 'width:640px;height:400px' : 'width:100%;height:100%;min-width:480px;min-height:300px';
      const root = div(node, 'position:relative;overflow:hidden;box-sizing:border-box;border-radius:var(--radius,16px);' + size, 'box');
      const sides = ['before', 'after'].map((key) => {
        const side = el[key] || {};
        if (side.id != null) return { key, ref: side.id };
        const layer = div(root, 'position:absolute;inset:0');
        layer.dataset.wipe = key;
        if (side.src) picture(layer, side, ctx, 'cover', 0);
        return { key, layer };
      });
      const handle = div(root, 'position:absolute;top:0;bottom:0;width:4px;margin-left:-2px;background:var(--bg);box-shadow:0 0 12px var(--shadow,rgba(0,0,0,.3))', 'wipeHandle');
      const knob = div(handle, 'position:absolute;top:50%;left:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:var(--ac);'
        + 'display:flex;align-items:center;justify-content:center;color:' + R.onPaint('var(--ac)'));
      const arrows = svgEl(knob, 'svg', { width: 24, height: 24, viewBox: '0 0 24 24', fill: 'currentColor' });
      svgEl(arrows, 'polygon', { points: '2,12 9,6 9,18' });
      svgEl(arrows, 'polygon', { points: '22,12 15,6 15,18' });
      const labels = (el.labels || []).map((l, k) => text(root, 'position:absolute;top:' + pad(el) / 2 + 'px;' + (k ? 'right' : 'left') + ':' + pad(el) / 2 + 'px;'
        + 'padding:6px 14px;border-radius:999px;background:color-mix(in srgb,var(--bg) 78%,transparent);color:var(--ink);font:600 calc(18px * ' + SCALE + ') var(--font-ui)', l, 'wipeLabel'));
      return {
        update(st, t) {
          const p = st.props, start = p.start || 0, dur = p.dur != null ? p.dur : 1.2;
          const split = clamp(finite(p.split, 0.5)), q = easeOf(p)(prog(t, start, dur));
          const x = Math.round((1 - (1 - split) * q) * 1e5) / 1e3; // % of the width
          handle.style.left = x + '%';
          for (const s of sides) {
            if (s.layer) { if (s.key === 'after') s.layer.style.clipPath = 'inset(0 0 0 ' + x + '%)'; continue; }
            const target = document.querySelector('[data-el="' + CSS.escape(s.ref) + '"]');
            if (!target) continue;
            const at = restX(root) + root.offsetWidth * x / 100 - restX(target);
            const mask = s.key === 'before' ? 'linear-gradient(to right,#000 ' + at + 'px,transparent ' + at + 'px)'
              : 'linear-gradient(to right,transparent ' + at + 'px,#000 ' + at + 'px)';
            target.style.maskImage = mask;
            target.style.webkitMaskImage = mask;
          }
          const fade = easeOf(p)(prog(t, start, FADE));
          handle.style.opacity = fade;
          for (const l of labels) l.style.opacity = fade;
        },
      };
    },
  });

  // ---- cta: the text rises in, the button pops then pulses, the url fades in
  const CTA_PULSE = 1.2; // s per pulse
  R.element('cta', {
    build(node, el) {
      const root = div(node, 'display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:20px;box-sizing:border-box;'
        + 'padding:' + pad(el) * 1.5 + 'px;color:var(--ink);width:100%;height:100%', 'box');
      const head = text(root, 'font:800 calc(48px * ' + SCALE + ')/1.15 var(--font-heading);letter-spacing:-.5px', el.text);
      const button = text(root, 'margin-top:4px;padding:18px 40px;border-radius:999px;background:var(--ac);color:' + R.onPaint('var(--ac)')
        + ';font:700 calc(26px * ' + SCALE + ') var(--font-ui);white-space:pre;box-shadow:0 10px 30px color-mix(in srgb,var(--ac) 35%,transparent)', el.button, 'ctaButton');
      const url = el.url != null ? text(root, 'font:500 calc(24px * ' + SCALE + ') var(--font-ui);color:' + DIM_TEXT, el.url, 'ctaUrl') : null;
      return {
        update(st, t) {
          const p = st.props, start = p.start || 0, dur = p.dur != null ? p.dur : 0.8;
          const a = easeOf(p)(prog(t, start, dur * 0.6));
          head.style.opacity = a;
          head.style.transform = 'translateY(' + (1 - a) * 18 + 'px)';
          const at = start + dur * 0.4, b = prog(t, at, POP), end = at + POP;
          const phase = t < end ? 0 : ((t - end) % CTA_PULSE) / CTA_PULSE;
          button.style.transform = 'scale(' + (b > 0 ? easeOf(p, pop)(b) : 0) * (1 + 0.06 * (0.5 - 0.5 * Math.cos(2 * Math.PI * phase))) + ')';
          if (url) url.style.opacity = easeOf(p)(prog(t, start + dur, FADE));
        },
      };
    },
  });
})();
