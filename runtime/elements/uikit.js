// UI kit elements (R19, R31): composer, search, bubble, button, card, list, modal, popup,
// consent, toast, checklist, table, stepper, connector-row, tooltip. Each builds its static
// parts once and redraws its changing parts from st.props alone (only when they changed), so
// a frame depends on t only. card, modal and popup return a content box for elements placed
// `in` them. Row state (_k: open height, _t: check) and a switch's _t come from
// actions/inplace.js.
'use strict';
(() => {
  const R = window.reelspec;
  const { esc } = R.util;
  const FILL = 'position:absolute;inset:0';
  const VIEW = 'position:relative;width:100%;height:100%;box-sizing:border-box;font-family:var(--font-ui);color:var(--ink)';
  const LINE = 'var(--line, rgba(127,127,127,.28))';
  const PANEL = 'background:var(--panel);border:1px solid ' + LINE + ';border-radius:14px';
  const SHADOW = '0 18px 44px rgba(0,0,0,.3)';
  const ROW = 48; // fixed row height, so rows slide by exact px
  const OK = '#22a06b', BAD = '#e5484d';
  // A signal colour as text: mixed toward the ink, so it reads on light and dark surfaces alike.
  const inked = (c) => 'color-mix(in srgb, ' + c + ' 60%, var(--ink))';
  const CHECK = 'M5 12l5 5L20 7';

  const div = (css, parent) => {
    const d = document.createElement('div');
    d.style.cssText = css;
    if (parent) parent.appendChild(d);
    return d;
  };
  const tag = (css, html) => '<div style="' + css + '">' + html + '</div>';
  const check = (t, color) => '<svg viewBox="0 0 24 24" style="width:100%;height:100%;display:block"><path d="' + CHECK + '" pathLength="1" fill="none" '
    + 'stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1 1" stroke-dashoffset="' + (1 - t) + '"/></svg>';
  const rowOf = (x) => (typeof x === 'string' ? { text: x } : x);

  // An element whose parts redraw from props: build(node, el) -> {draw(props), content?,
  // follow?(st, ctx): every frame, for parts placed from other elements' state}.
  function kit(name, size, build, extra) {
    R.element(name, {
      size,
      ...extra,
      build(node, el) {
        const made = build(node, el);
        let key = null;
        const draw = (p) => { const k = JSON.stringify(p); if (k !== key) { key = k; made.draw(p); } };
        draw(el); // a real layout box before the first seek
        return { ...made, update(st, t, ctx) { draw(st.props); if (made.follow) made.follow(st, ctx); } };
      },
    });
  }
  // An element drawn whole from props by html(props).
  const whole = (name, size, html, extra) => kit(name, size, (node) => {
    const v = div(VIEW, node);
    return { draw(p) { v.innerHTML = html(p); } };
  }, extra);

  // Sent texts (`send`, actions/ai.js: props._sent = [{text, k}]) as user bubbles stacked
  // above the input; each rises in as k goes 0..1, its row opening to k of its height.
  const sent = (p) => (p._sent ? tag('position:absolute;right:0;bottom:calc(100% + 12px);display:flex;flex-direction:column;align-items:flex-end',
    p._sent.map(({ text, k }) => tag('display:grid;grid-template-rows:' + k + 'fr;justify-items:end',
      tag('min-height:0;overflow:hidden', '<div data-sent style="margin-top:10px;max-width:520px;padding:12px 18px;border-radius:20px;border-bottom-right-radius:6px;'
        + 'background:var(--me);color:' + R.onPaint('var(--me)') + ';font-size:20px;line-height:1.35;white-space:pre-wrap;opacity:' + k + ';transform:translateY(' + 40 * (1 - k) + 'px)">' + esc(text) + '</div>'))).join('')) : '');
  // A field's typed `text` (what `type` fills), else its dimmed placeholder.
  const typed = (p) => (p.text ? '<span data-field="text" style="white-space:pre;overflow:hidden">' + esc(p.text) + '</span>'
    : '<span style="color:var(--dim)">' + esc(p.placeholder || '') + '</span>');
  // The input: `after` (a send button) at its right end.
  const composer = (p, after) => sent(p) + tag(
    'height:100%;display:flex;align-items:center;padding:0 20px;font-size:20px;' + PANEL + ';border-radius:16px',
    typed(p) + (after || ''),
  );
  whole('composer', [560, 64], (p) => composer(p));

  const MAGNIFIER = '<svg viewBox="0 0 24 24" style="width:20px;height:20px;flex:none;color:var(--dim)" fill="none" stroke="currentColor" stroke-width="2.2" '
    + 'stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>';
  whole('search', [400, 52], (p) => tag('height:100%;display:flex;align-items:center;gap:10px;padding:0 16px;font-size:18px;white-space:pre;' + PANEL + ';border-radius:12px',
    MAGNIFIER + typed(p)));

  whole('bubble', null, (p) => {
    const user = (p.from || 'user') === 'user', fill = p.color != null ? R.paint(p.color) : user ? 'var(--me)' : null;
    const corner = user ? ';border-bottom-right-radius:6px' : ';border-radius:20px;border-bottom-left-radius:6px';
    const look = fill ? 'background:' + fill + ';color:' + R.onPaint(fill) + corner : PANEL + corner;
    return tag('height:100%;display:flex;align-items:flex-start;justify-content:' + (user ? 'flex-end' : 'flex-start'),
      '<div data-bubble style="max-width:520px;padding:12px 18px;border-radius:20px;font-size:20px;line-height:1.35;white-space:pre-wrap;' + look + '">' + esc(p.text) + '</div>');
  });

  const BUTTONS = {
    primary: 'background:var(--ac);color:' + R.onPaint('var(--ac)') + ';border:1.5px solid var(--ac)',
    secondary: 'background:transparent;color:var(--ink);border:1.5px solid var(--ac)',
    ghost: 'background:transparent;color:var(--ink);border:1.5px solid transparent',
  };
  const button = (text, kind) => tag('display:inline-flex;align-items:center;justify-content:center;padding:9px 20px;border-radius:10px;'
    + 'font-size:17px;font-weight:600;white-space:pre;' + BUTTONS[kind || 'primary'], esc(text));
  // A layer of its own: under anything moving over it, its edges would otherwise re-raster
  // partially, so a frame would depend on the frames seeked before it.
  kit('button', null, (node) => {
    node.style.willChange = 'transform';
    const v = div(VIEW, node);
    return { draw(p) { v.innerHTML = tag('height:100%;display:flex;align-items:center;justify-content:center', button(p.text, p.kind)); } };
  });

  // card, modal, popup: a body whose head (and foot) redraw, around a fixed content box.
  const heading = (p) => (p.title ? tag('font-size:20px;font-weight:650', esc(p.title)) : '')
    + (p.text ? tag('margin-top:4px;font-size:16px;line-height:1.4;color:var(--dim)', esc(p.text)) : '');

  // `stack: n` draws n - 1 cards behind, each lower and narrower (a layer after the box, which
  // stays the first child that animate's fill tints); with `at: [x, y]` the card's height fits
  // its head and the rows placed `in` it (read once, at layout).
  const STEP = 8;
  kit('card', [320, 200], (node, el) => {
    let under = null;
    const box = div(VIEW + ';display:flex;flex-direction:column;overflow:hidden;' + PANEL + ';box-shadow:' + SHADOW, node);
    const head = div('flex:none;padding:16px 18px 0', box);
    const content = div('position:relative;flex:1;overflow:hidden', box);
    box.dataset.clip = content.dataset.clip = ''; // text it cuts off is E-OVERFLOW
    const sized = !el.at || el.at.length < 4;
    return {
      content,
      draw(p) {
        head.innerHTML = heading(p);
        const n = Math.max(1, p.stack || 1);
        if (n > 1 && !under) { under = div(FILL, node); box.style.zIndex = 1; }
        if (under) under.innerHTML = Array.from({ length: n - 1 }, (_, j) => n - 1 - j).map((i) => '<div data-stack style="position:absolute;left:' + 2 * STEP * i
          + 'px;right:' + 2 * STEP * i + 'px;top:' + STEP * i + 'px;bottom:' + -STEP * i + 'px;' + PANEL + ';filter:brightness(' + (1 - 0.08 * i) + ')"></div>').join('');
      },
      fit: sized && ((a, o) => {
        const rows = [...content.children].reduce((m, c) => Math.max(m, c.offsetTop + c.offsetHeight), 0);
        return [o.at[0], o.at[1], node.offsetWidth, head.offsetHeight + rows + (rows ? 16 : 18)];
      }),
    };
  });

  // A modal dims all behind it, or with `scope` only that element's box at t (a layer under
  // it, placed from both boxes this frame).
  kit('modal', [480, 280], (node, el) => {
    const dim = el.dim != null ? el.dim : 0.45, veil = 'rgba(0,0,0,' + dim + ')';
    const scrim = el.scope ? div('position:absolute;background:' + veil, node) : null;
    const box = div(VIEW + ';display:flex;flex-direction:column;' + PANEL + ';border-radius:16px;'
      + 'box-shadow:' + (scrim ? '' : '0 0 0 4000px ' + veil + ',') + SHADOW, node);
    const head = div('flex:none;padding:22px 24px 0', box);
    const content = div('position:relative;flex:1;margin:0 24px;overflow:hidden', box);
    const foot = div('flex:none;display:flex;justify-content:flex-end;gap:10px;padding:0 24px 20px', box);
    return {
      content,
      draw(p) {
        head.innerHTML = heading(p);
        const bs = p.buttons || [];
        foot.innerHTML = bs.map((b, i) => button(b, i === bs.length - 1 ? 'primary' : 'secondary')).join('');
      },
      follow: scrim && ((st, ctx) => {
        const b = ctx.box(el.scope), s = ctx.state(el.scope);
        const x = st.home[0] - node.offsetWidth / 2 + st.tx, y = st.home[1] - node.offsetHeight / 2 + st.ty;
        Object.assign(scrim.style, { left: b.x + s.tx - x + 'px', top: b.y + s.ty - y + 'px', width: b.w + 'px', height: b.h + 'px' });
      }),
    };
  });

  const LOCK = '<svg viewBox="0 0 24 24" style="width:12px;height:12px;flex:none" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3"/></svg>';
  kit('popup', [420, 320], (node) => {
    const win = div(VIEW + ';display:flex;flex-direction:column;overflow:hidden;' + PANEL + ';border-radius:12px;box-shadow:' + SHADOW, node);
    const bar = div('flex:none;display:flex;align-items:center;gap:10px;min-height:40px;padding:0 12px;font-size:13px;'
      + 'background:rgba(127,127,127,.14);border-bottom:1px solid ' + LINE, win);
    const content = div('position:relative;flex:1;overflow:hidden', win);
    const dots = ['#ff5f57', '#febc2e', '#28c840'].map((c) => '<span style="width:10px;height:10px;border-radius:50%;flex:none;background:' + c + '"></span>').join('');
    return {
      content,
      draw(p) {
        // a long title wraps (min-width 0) and leaves the address at least 35% of the bar
        bar.innerHTML = dots + (p.title ? '<b data-title style="min-width:0;padding:6px 0;overflow-wrap:anywhere">' + esc(p.title) + '</b>' : '')
          + tag('flex:1;display:flex;align-items:center;gap:6px;min-width:35%;padding:4px 10px;border-radius:6px;background:var(--bg);color:var(--dim);white-space:nowrap;overflow:hidden',
            LOCK + esc(p.url || ''));
      },
    };
  });

  whole('consent', [440, 320], (p) => tag(
    'height:100%;display:flex;flex-direction:column;gap:12px;padding:22px 24px;' + PANEL + ';border-radius:16px;box-shadow:' + SHADOW,
    heading(p)
      + (p.items || []).map((x) => tag('display:flex;align-items:center;gap:10px;font-size:16px',
        tag('width:18px;height:18px;flex:none', check(1, OK)) + esc(x))).join('')
      + tag('margin-top:auto;display:flex;justify-content:flex-end;gap:10px', button(p.deny || 'Cancel', 'secondary') + button(p.allow || 'Allow', 'primary')),
  ));

  const TOASTS = { info: 'var(--ac)', success: OK, error: BAD };
  whole('toast', null, (p) => tag(
    'height:100%;display:flex;align-items:center;gap:12px;padding:12px 18px;font-size:17px;white-space:pre;' + PANEL + ';border-radius:12px;box-shadow:' + SHADOW,
    '<span style="width:10px;height:10px;border-radius:50%;flex:none;background:' + TOASTS[p.kind || 'info'] + '"></span>' + esc(p.text),
  ));

  // Rows of fixed height; each opens to _k of it (sliding the rows below).
  const slid = (r, html, css) => {
    const k = r._k != null ? r._k : 1;
    return '<div data-row style="height:' + ROW * k + 'px;opacity:' + k + ';overflow:hidden' + (css || '') + '">' + html + '</div>';
  };
  const rows = (p, inner, css) => '<div data-clip style="height:100%;overflow:hidden;' + (css == null ? PANEL : css) + '">' + (p.items || []).map((x, i, all) => {
    const r = rowOf(x);
    return slid(r, tag('height:' + ROW + 'px;display:flex;align-items:center;gap:12px;padding:0 16px;font-size:17px;'
      + (i && css == null ? 'border-top:1px solid ' + LINE : ''), inner(r, i, all.length)));
  }).join('') + '</div>';
  const meta = (r) => (r.meta ? '<span style="margin-left:auto;color:var(--dim);font-size:15px">' + esc(r.meta) + '</span>' : '');
  const marker = (r) => (r.color != null ? '<span data-marker style="width:10px;height:10px;border-radius:50%;flex:none;background:' + R.paint(r.color) + '"></span>' : '');
  whole('list', null, (p) => rows(p, (r) => marker(r) + '<span data-text style="white-space:pre">' + esc(r.text) + '</span>' + meta(r)));

  whole('checklist', null, (p) => rows(p, (r) => {
    const t = r._t != null ? r._t : r.done ? 1 : 0;
    const box = tag('width:20px;height:20px;flex:none;box-sizing:border-box;border-radius:6px;padding:2px;border:2px solid '
      + (t > 0 ? 'var(--ac)' : LINE) + ';background:color-mix(in srgb, var(--ac) ' + Math.round(t * 100) + '%, transparent)', check(t, '#fff'));
    const struck = r.done && p.style !== 'select'; // a to-do strikes done rows; a selection does not
    return box + '<span data-text style="white-space:pre;' + (struck ? 'color:var(--dim);text-decoration:line-through' : '') + '">' + esc(r.text) + '</span>' + meta(r);
  }));

  // Column heads over rows of cells on one grid; rows slide like a list's (`rows`, as {cells}).
  whole('table', null, (p) => {
    const cols = p.columns || [];
    const grid = 'height:' + ROW + 'px;display:grid;grid-template-columns:repeat(' + Math.max(1, cols.length) + ', minmax(0, 1fr));align-items:center;column-gap:16px;padding:0 16px;';
    const cell = (x) => '<div data-cell style="white-space:pre;overflow:hidden;text-overflow:ellipsis">' + esc(x == null ? '' : x) + '</div>';
    const head = '<div data-head style="' + grid + 'font-size:15px;font-weight:650;color:var(--dim)">' + cols.map(cell).join('') + '</div>';
    const body = (p.rows || []).map((x, i) => {
      const r = Array.isArray(x) ? { cells: x } : rowOf(x), cells = r.cells || [r.text];
      const tint = i === p.highlight ? ';background:color-mix(in srgb, var(--ac) 18%, transparent)' : '';
      return slid(r, tag(grid + 'font-size:17px;border-top:1px solid ' + LINE, cells.map(cell).join('')), tint);
    }).join('');
    return '<div data-clip style="height:100%;overflow:hidden;' + PANEL + '">' + head + body + '</div>';
  });

  // A timeline: each row a dot on a vertical line, its date, then its text; `done` (tick) fills the dot.
  whole('stepper', null, (p) => rows(p, (r, i, n) => {
    const t = r._t != null ? r._t : r.done ? 1 : 0;
    const line = (top, bottom) => '<span style="position:absolute;left:8px;width:2px;top:' + top + ';bottom:' + bottom + ';background:' + LINE + '"></span>';
    const dot = '<div style="position:relative;width:18px;height:' + ROW + 'px;flex:none">'
      + (i ? line('0', '50%') : '') + (i < n - 1 ? line('50%', '0') : '')
      + '<span data-dot' + (r.done ? ' data-done' : '') + ' style="position:absolute;left:1px;top:' + (ROW / 2 - 8) + 'px;width:16px;height:16px;box-sizing:border-box;border-radius:50%;'
      + 'border:2px solid var(--ac);background:color-mix(in srgb, var(--ac) ' + Math.round(t * 100) + '%, var(--bg))"></span></div>';
    const date = '<span data-date style="width:84px;flex:none;color:var(--dim);font-size:15px;white-space:pre">' + esc(r.date || '') + '</span>';
    return date + dot + '<span data-text style="white-space:pre">' + esc(r.text) + '</span>';
  }, ''));

  whole('connector-row', [440, 64], (p) => {
    const t = p._t != null ? p._t : p.on ? 1 : 0;
    const mark = tag('width:40px;height:40px;flex:none;border-radius:10px;display:flex;align-items:center;justify-content:center;'
      + 'font-size:20px;font-weight:700;color:' + R.onPaint('var(--ac)') + ';background:var(--ac)', esc(p.mark || (p.name || '?').charAt(0).toUpperCase()));
    const words = tag('flex:1;min-width:0', tag('font-size:17px;font-weight:600;white-space:pre', esc(p.name))
      + (p.text ? tag('font-size:14px;color:var(--dim);white-space:pre;overflow:hidden;text-overflow:ellipsis', esc(p.text)) : ''));
    const knob = '<span style="position:absolute;top:3px;left:' + (3 + 18 * t) + 'px;width:20px;height:20px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.3)"></span>';
    const sw = '<div data-switch style="position:relative;width:44px;height:26px;flex:none;border-radius:13px;'
      + 'background:color-mix(in srgb, var(--ac) ' + Math.round(t * 100) + '%, rgba(127,127,127,.45))">' + knob + '</div>';
    const end = p.button != null ? '<div data-button style="flex:none">' + button(p.button, 'secondary') + '</div>' : sw;
    return tag('height:100%;display:flex;align-items:center;gap:14px;padding:0 16px;' + PANEL, mark + words + end);
  });

  // A dark label beside its target (`side`), its notch pointing at it.
  const GAP = 10;
  const MID = 'calc(50% - 5px)';
  const NOTCH = { top: 'left:' + MID + ';bottom:-5px', bottom: 'left:' + MID + ';top:-5px', left: 'top:' + MID + ';right:-5px', right: 'top:' + MID + ';left:-5px' };
  kit('tooltip', null, (node, el) => {
    const side = el.side || 'top';
    const v = div('position:relative;display:inline-block;padding:6px 12px;border-radius:8px;background:#1d1f27;color:#fff;'
      + 'font-family:var(--font-ui);font-size:15px;white-space:pre;box-shadow:0 6px 16px rgba(0,0,0,.25)', node);
    const label = div('', v);
    div('position:absolute;width:10px;height:10px;background:#1d1f27;transform:rotate(45deg);' + NOTCH[side], v);
    let t = null; // the target's box, once laid out
    const box = () => {
      const w = v.offsetWidth, h = v.offsetHeight, cx = t.x + t.w / 2, cy = t.y + t.h / 2;
      const x = side === 'left' ? t.x - GAP - w : side === 'right' ? t.x + t.w + GAP : cx - w / 2;
      const y = side === 'top' ? t.y - GAP - h : side === 'bottom' ? t.y + t.h + GAP : cy - h / 2;
      return [x, y, w, h];
    };
    return {
      draw(p) { // new text: re-place from the label's current size
        label.textContent = p.text;
        if (t) { const ns = node.style; [ns.left, ns.top, ns.width, ns.height] = box().map((n) => n + 'px'); }
      },
      fit(a) { t = a.target || null; return t && box(); },
    };
  }, { targets: ['target'] });

  R.uikit = { div, tag, kit, whole, composer, check, PANEL, LINE, SHADOW, VIEW, OK, BAD, inked };
})();
