// UI kit elements (R19, R31): composer, bubble, button, card, list, modal, popup, consent,
// toast, checklist, connector-row, table, stepper, search, tooltip. Each builds its static parts once and redraws its
// changing parts from st.props alone (only when they changed), so a frame depends on t only.
// card, modal and popup return a content box for elements placed `in` them. Row state
// (_k: open height, _t: check) and a switch's _t come from actions/inplace.js.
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
  // A big number: the heading font, its digits of one height on the baseline and one width.
  const FIGURES = 'font-family:var(--font-figures, var(--font-heading));font-variant-numeric:lining-nums tabular-nums';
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
  const ON_AC = 'var(--on-ac, #fff)'; // a mark on a control filled with the accent (themeVars)
  const check = (t, color) => '<svg viewBox="0 0 24 24" style="width:100%;height:100%;display:block"><path d="' + CHECK + '" pathLength="1" fill="none" '
    + 'stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1 1" stroke-dashoffset="' + (1 - t) + '"/></svg>';
  const rowOf = (x) => (typeof x === 'string' ? { text: x } : x);
  // A colour field (theme token or CSS colour) as CSS, safe inside a style attribute.
  const paint = (v, fallback) => esc(R.paint(v, fallback)).replace(/"/g, "&quot;");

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
  // The input: `after` (a send button) at its right end.
  const composer = (p, after) => sent(p) + tag(
    'height:100%;display:flex;align-items:center;padding:0 20px;font-size:20px;' + PANEL + ';border-radius:16px',
    (p.text ? '<span data-field="text" style="white-space:pre;overflow:hidden">' + esc(p.text) + '</span>'
      : '<span style="color:var(--dim)">' + esc(p.placeholder || '') + '</span>') + (after || ''),
  );
  whole('composer', [560, 64], (p) => composer(p));

  const LENS = '<svg data-magnifier viewBox="0 0 24 24" style="width:20px;height:20px;flex:none;margin-right:10px;color:var(--dim)" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>';
  whole('search', [400, 48], (p) => tag(
    'height:100%;display:flex;align-items:center;padding:0 16px;font-size:18px;' + PANEL + ';border-radius:24px',
    LENS + (p.text ? '<span data-field="text" style="white-space:pre;overflow:hidden">' + esc(p.text) + '</span>'
      : '<span style="color:var(--dim)">' + esc(p.placeholder || '') + '</span>'),
  ));

  whole('bubble', null, (p) => {
    const user = (p.from || 'user') === 'user';
    const fill = p.color != null && paint(p.color);
    const look = (fill ? 'background:' + fill + ';color:' + R.onPaint(fill) : user ? 'background:var(--me);color:' + R.onPaint('var(--me)') : PANEL)
      + (user ? ';border-bottom-right-radius:6px' : ';border-radius:20px;border-bottom-left-radius:6px');
    return tag('height:100%;display:flex;align-items:flex-start;justify-content:' + (user ? 'flex-end' : 'flex-start'),
      tag('max-width:520px;padding:12px 18px;border-radius:20px;font-size:20px;line-height:1.35;white-space:pre-wrap;' + look, esc(p.text)));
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
  const heading = (p, size = '20px') => (p.title ? tag('font-size:' + size + ';font-weight:650', esc(p.title)) : '')
    + (p.text ? tag('margin-top:4px;font-size:16px;line-height:1.4;color:var(--dim)', esc(p.text)) : '');

  // `stack: n` draws n panels peeking out below it; placed by `at: [x, y]` alone, it fits
  // its height to its heading and the bottom of the elements `in` it.
  const PEEK = 8, FOOT = 16;
  kit('card', [320, 200], (node, el) => {
    node.dataset.card = '';
    for (let i = Math.min(el.stack || 0, 4); i > 0; i--) {
      div('position:absolute;left:' + PEEK * 1.5 * i + 'px;right:' + PEEK * 1.5 * i + 'px;top:0;bottom:-' + PEEK * i + 'px;' + PANEL
        + ';opacity:' + (1 - 0.25 * i), node).dataset.stack = '';
    }
    const box = div(VIEW + ';display:flex;flex-direction:column;overflow:hidden;' + PANEL + ';box-shadow:' + SHADOW, node);
    // A flow node (elements_flow.py sets `_node`) centres its label in the whole box.
    const head = div(el._node ? 'flex:1;display:flex;align-items:center;justify-content:center;text-align:center;padding:0 8px'
      : 'flex:none;padding:16px 18px 0', box);
    const content = div('position:relative;overflow:hidden;flex:' + (el._node ? 'none' : '1'), box);
    box.dataset.clip = content.dataset.clip = ''; // text it cuts off is E-OVERFLOW
    box.dataset.box = ''; // what `styles:` draws on (styles.js)
    const sized = !el.at || el.at.length < 4;
    return {
      content,
      // a flow node's label shrinks to a card scaled down with its flow (`--node-text`, layout.js)
      draw(p) { head.innerHTML = heading(p, el._node ? 'var(--node-text,20px)' : '20px'); },
      fit: sized && ((a, { at }) => {
        const kids = [...content.children];
        if (!kids.length) return null;
        const bottom = Math.max(...kids.map((k) => k.offsetTop + k.offsetHeight));
        return [at[0], at[1], node.offsetWidth, head.offsetHeight + bottom + FOOT];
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
    box.dataset.veil = scrim ? '' : '0 0 0 4000px ' + veil; // dims as a whole while a soft wipe shows the box
    if (scrim) scrim.dataset.scrim = '';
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
    win.dataset.popup = '';
    const bar = div('flex:none;display:flex;align-items:center;gap:10px;min-height:40px;padding:6px 12px;box-sizing:border-box;font-size:13px;'
      + 'background:rgba(127,127,127,.14);border-bottom:1px solid ' + LINE, win);
    const content = div('position:relative;flex:1;overflow:hidden', win);
    const dots = ['#ff5f57', '#febc2e', '#28c840'].map((c) => '<span style="width:10px;height:10px;border-radius:50%;flex:none;background:' + c + '"></span>').join('');
    return {
      content,
      draw(p) {
        bar.innerHTML = dots + (p.title ? '<b data-title style="flex:0 1 auto;min-width:0;line-height:1.25;overflow-wrap:anywhere">' + esc(p.title) + '</b>' : '')
          + tag('flex:1 0 96px;display:flex;align-items:center;gap:6px;min-width:0;padding:4px 10px;border-radius:6px;background:var(--bg);color:var(--dim);white-space:nowrap;overflow:hidden',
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

  // Rows of fixed height; each opens to _k of it (sliding the rows below). bare: no panel
  // and no rules between rows (a stepper's).
  // emphasis (emphasis.py): `_emph` holds a colour or null per row; `accent` also tints its row.
  const emph = (p, i) => (p._emph && p._emph[i]) || null;
  // `size`: the text's px (17); the row, its marks and their gaps grow with it.
  const grown = (p) => (p.size || 17) / 17;
  const rows = (p, inner, bare) => '<div data-clip style="height:100%;overflow:hidden;' + (bare ? '' : PANEL) + '">' + (p.items || []).map((x, i, all) => {
    const z = grown(p), r = rowOf(x), k = r._k != null ? r._k : 1, e = p.emphasis === 'accent' && emph(p, i);
    return '<div data-row style="height:' + ROW * z * k + 'px;opacity:' + k + ';overflow:hidden">'
      + tag('height:' + ROW * z + 'px;display:flex;align-items:center;gap:' + 12 * z + 'px;padding:0 ' + 16 * z + 'px;font-size:' + 17 * z + 'px;'
        + (i && !bare ? 'border-top:1px solid ' + LINE + ';' : '')
        + (e ? 'background:color-mix(in srgb, ' + e + ' 16%, transparent);font-weight:600' : ''), inner(r, i, all.length)) + '</div>';
  }).join('') + '</div>';
  const meta = (r, z) => (r.meta ? '<span style="margin-left:auto;color:var(--dim);font-size:' + 15 * z + 'px">' + esc(r.meta) + '</span>' : '');
  const text = (r, css) => '<span data-text style="white-space:pre;' + (css || '') + '">' + esc(r.text) + '</span>';
  // A row's marker colour: its own, else its emphasis, else the element's.
  const marker = (p, r, fallback, i) => paint(r.color != null ? r.color : emph(p, i) || p.color, fallback);
  whole('list', null, (p) => rows(p, (r, i) => (r.color != null || p.color != null || emph(p, i)
    ? '<span style="width:' + (emph(p, i) ? 6 * grown(p) + 'px;height:' + 24 * grown(p) + 'px;border-radius:' + 3 * grown(p) + 'px' : 10 * grown(p) + 'px;height:' + 10 * grown(p) + 'px;border-radius:50%') + ';flex:none;background:'
      + marker(p, r, null, i) + '"></span>' : '') + text(r) + meta(r, grown(p))));

  whole('checklist', null, (p) => rows(p, (r) => {
    const t = r._t != null ? r._t : r.done ? 1 : 0, c = marker(p, r, 'var(--ac)'), z = grown(p);
    const box = tag('width:' + 20 * z + 'px;height:' + 20 * z + 'px;flex:none;box-sizing:border-box;border-radius:' + 6 * z + 'px;padding:' + 2 * z + 'px;border:' + 2 * z + 'px solid '
      + (t > 0 ? c : LINE) + ';background:color-mix(in srgb, ' + c + ' ' + Math.round(t * 100) + '%, transparent);--mark:var(--brand-ground) ' + R.onPaint(c), check(t, 'var(--mark, #fff)'));
    return box + text(r, r.done && p.style !== 'select' ? 'color:var(--dim);text-decoration:line-through' : '') + meta(r, z);
  }));

  // A timeline: date, a dot on a line joining the rows (filled as the step is done), text.
  whole('stepper', null, (p) => rows(p, (r, i, n) => {
    const t = r._t != null ? r._t : r.done ? 1 : 0, c = marker(p, r, 'var(--ac)', i);
    const line = 'position:absolute;left:8px;width:2px;background:' + LINE + ';';
    const rail = '<div style="position:relative;align-self:stretch;width:18px;flex:none">'
      + (i ? '<span style="' + line + 'top:0;height:50%"></span>' : '') + (i < n - 1 ? '<span style="' + line + 'top:50%;bottom:0"></span>' : '')
      + '<span data-dot style="position:absolute;left:1px;top:calc(50% - 8px);width:16px;height:16px;box-sizing:border-box;border-radius:50%;'
      + 'border:2px solid ' + c + ';background:color-mix(in srgb, ' + c + ' ' + Math.round(t * 100) + '%, var(--panel))"></span></div>';
    return '<span style="width:56px;flex:none;color:var(--dim);font-size:15px;white-space:pre">' + esc(r.date || '') + '</span>' + rail + text(r);
  }, true));

  // A table: a heading row over fixed-height rows of cells, `highlight` tinting one row.
  whole('table', [440, 200], (p) => {
    const cols = Math.max((p.columns || []).length, ...(p.rows || []).map((r) => r.length), 1);
    const line = (cells, i, css) => '<div' + (i === p.highlight ? ' data-hi' : '') + ' style="display:grid;grid-template-columns:repeat(' + cols + ',minmax(0,1fr));'
      + 'height:40px;align-items:center;padding:0 16px;gap:12px;' + (i >= 0 ? 'border-top:1px solid ' + LINE + ';' : '')
      + (i === p.highlight ? 'background:color-mix(in srgb, var(--ac) 18%, transparent);' : '') + css + '">'
      + cells.map((c, j) => '<span data-cell="' + i + ',' + j + '" style="white-space:pre;overflow:hidden;text-overflow:ellipsis">' + esc(String(c)) + '</span>').join('') + '</div>';
    return '<div data-clip style="height:100%;overflow:hidden;font-size:16px;' + PANEL + '">'
      + (p.columns ? line(p.columns, -1, 'font-weight:650;color:var(--dim);font-size:14px') : '')
      + (p.rows || []).map((r, i) => line(r, i, '')).join('') + '</div>';
  });

  whole('connector-row', [440, 64], (p) => {
    const t = p._t != null ? p._t : p.on ? 1 : 0;
    const mark = tag('width:40px;height:40px;flex:none;border-radius:10px;display:flex;align-items:center;justify-content:center;'
      + 'font-size:20px;font-weight:700;color:' + R.onPaint('var(--ac)') + ';background:var(--ac)', esc(p.mark || (p.name || '?').charAt(0).toUpperCase()));
    const words = tag('flex:1;min-width:0', tag('font-size:17px;font-weight:600;white-space:pre', esc(p.name))
      + (p.text ? tag('font-size:14px;color:var(--dim);white-space:pre;overflow:hidden;text-overflow:ellipsis', esc(p.text)) : ''));
    const knob = '<span style="position:absolute;top:3px;left:' + (3 + 18 * t) + 'px;width:20px;height:20px;border-radius:50%;background:' + (t > 0.5 ? ON_AC : '#fff') + ';box-shadow:0 1px 3px rgba(0,0,0,.3)"></span>';
    if (p.button) {
      const b = tag('display:inline-flex;align-items:center;padding:7px 16px;border-radius:10px;font-size:15px;font-weight:600;white-space:pre;flex:none;'
        + 'border:1.5px solid var(--ac);background:color-mix(in srgb, var(--ac) ' + Math.round(t * 100) + '%, transparent);'
        + 'color:color-mix(in srgb, ' + R.onPaint('var(--ac)') + ' ' + Math.round(t * 100) + '%, var(--ink))', esc(p.button));
      return tag('height:100%;display:flex;align-items:center;gap:14px;padding:0 16px;' + PANEL, mark + words + b);
    }
    const sw = '<div data-switch style="position:relative;width:44px;height:26px;flex:none;border-radius:13px;'
      + 'background:color-mix(in srgb, var(--ac) ' + Math.round(t * 100) + '%, rgba(127,127,127,.45))">' + knob + '</div>';
    return tag('height:100%;display:flex;align-items:center;gap:14px;padding:0 16px;' + PANEL, mark + words + sw);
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

  R.uikit = { div, tag, kit, whole, composer, check, PANEL, LINE, SHADOW, VIEW, OK, BAD, FIGURES, inked };
})();
