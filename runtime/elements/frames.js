// Frame elements: frame-window, frame-browser, frame-device, frame-terminal, drawn from the
// skin entry Python resolved onto the element as el._skin (src/reelspec/skins/*.yaml).
// Generic shapes only: circles, glyph strokes, rounded boxes; no images but the board's own
// screenshot (el.src). Each returns its
// content box as `content`, so elements placed `in` a frame sit inside it, with the theme's
// surface tokens (--bg, --panel, --ink, --dim, --line) set from the skin's content and ink
// colours there (`surface`), so UI kit text contrasts with its own panel. Frames are
// static: the engine's transforms on the node are their only per-frame change, except a
// device's call screen (screen: call, R32), whose timer shows floor(timer + t) as mm:ss.
'use strict';
(() => {
  const R = window.reelspec;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const GLYPHS = { min: 'M3 6h6', max: 'M3 3h6v6H3z', close: 'M3 3l6 6M9 3L3 9' };

  const div = (css, parent, text) => {
    const d = document.createElement('div');
    d.style.cssText = css;
    if (text != null) d.textContent = text;
    if (parent) parent.appendChild(d);
    return d;
  };
  const glyph = (d, color, size) => {
    const g = document.createElementNS(SVGNS, 'svg');
    g.setAttribute('viewBox', '0 0 12 12');
    g.style.cssText = 'width:' + size + 'px;height:' + size + 'px;display:block';
    const p = document.createElementNS(SVGNS, 'path');
    p.setAttribute('d', d);
    p.setAttribute('fill', 'none'); p.setAttribute('stroke', color); p.setAttribute('stroke-width', '1.2');
    p.setAttribute('stroke-linecap', 'round');
    g.appendChild(p);
    return g;
  };
  const font = (skin) => 'font-family:var(--font-' + (skin.font || 'ui') + ')';

  // Window controls: circles in the skin's colours, or min / max / close glyphs (bare or in
  // round buttons) in its ink colour.
  function controls(c, colors, h) {
    const box = div('display:flex;align-items:center;flex:none;gap:' + (c.shape === 'circle' ? 8 : 4) + 'px;padding:0 ' + (c.shape === 'glyph' ? 4 : 12) + 'px');
    ['min', 'max', 'close'].forEach((k, i) => {
      if (c.shape === 'circle') {
        const order = c.side === 'left' ? [2, 0, 1][i] : i; // close first on the left
        div('width:12px;height:12px;border-radius:50%;background:' + c.colors[order], box);
        return;
      }
      const round = c.shape === 'round';
      const b = div('display:flex;align-items:center;justify-content:center;width:' + (round ? 22 : Math.round(h * 1.4)) + 'px;height:' + (round ? 22 : h) + 'px;'
        + (round ? 'border-radius:50%;background:' + colors.line : ''), box);
      b.appendChild(glyph(GLYPHS[k], colors.ink, round ? 10 : 11));
    });
    if (c.side === 'left') box.append(...[...box.children].reverse());
    return box;
  }

  // A phone status bar: a time on the left, signal bars and a battery on the right.
  function status(bar, ink) {
    div('font-size:12px;font-weight:600;padding:0 14px;flex:1', bar, '12:00');
    const icons = div('display:flex;align-items:flex-end;gap:2px;padding:0 14px;height:11px', bar);
    for (let i = 0; i < 4; i++) div('width:3px;border-radius:1px;background:' + ink + ';height:' + (4 + i * 2) + 'px', icons);
    div('width:20px;height:9px;margin-left:5px;border:1.5px solid ' + ink + ';border-radius:3px;box-sizing:border-box;'
      + 'background:linear-gradient(90deg,' + ink + ' 70%,transparent 70%) content-box;padding:1px', icons);
  }

  // The window body: rounded, bordered, a title row of `h` px, a content box below it.
  function shell(node, skin) {
    const c = skin.colors;
    const win = div('position:absolute;inset:0;overflow:hidden;box-sizing:border-box;' + font(skin) + ';'
      + 'border-radius:' + (skin.radius || 0) + 'px;border:1px solid ' + c.line + ';background:' + c.content + ';color:' + c.ink + ';'
      + 'box-shadow:0 12px 32px rgba(0,0,0,.28)', node);
    return win;
  }
  function titlebar(win, skin, title, h) {
    const tb = skin.titlebar, c = skin.colors;
    const bar = div('position:relative;display:flex;align-items:center;flex:none;height:' + h + 'px;background:' + c.chrome + ';'
      + 'border-bottom:1px solid ' + c.line, win);
    if (tb.status) { status(bar, c.ink); return bar; }
    const ctl = tb.controls ? controls(tb.controls, c, h) : null;
    const center = tb.align === 'center';
    const label = div('font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'
      + (center ? 'position:absolute;left:25%;right:25%;text-align:center' : 'flex:1;padding:0 12px'), null, title || '');
    if (ctl && tb.controls.side === 'left') bar.append(ctl, label);
    else { bar.appendChild(label); if (ctl) { if (center) ctl.style.marginLeft = 'auto'; bar.appendChild(ctl); } }
    return bar;
  }
  // A light or dark surface's tokens: panels on it are its own colour, dim text and lines
  // mixed from its ink (70% stays above 4.5:1 on the skins' content colours).
  const surface = (bg, ink, line) => 'background:' + bg + ';color:' + ink + ';--bg:' + bg + ';--panel:' + bg + ';--ink:' + ink
    + ';--dim:color-mix(in srgb, ' + ink + ' 70%, ' + bg + ');--line:' + (line || 'color-mix(in srgb, ' + ink + ' 22%, ' + bg + ')');
  const content = (win, skin, top) => div('position:absolute;left:0;right:0;bottom:0;top:' + top + 'px;overflow:hidden;'
    + surface(skin.colors.content, skin.colors.ink, skin.colors.line), win);
  // A screenshot (el.src, trimmed in Python with trim: auto) filling the content box from
  // its top left; elements placed `in` the frame draw over it.
  const shot = (box, el) => {
    if (el.src && el.src.src) {
      const i = new Image(); i.src = el.src.src;
      i.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;object-fit:cover;object-position:left top';
      box.prepend(i);
    }
    return box;
  };

  R.element('frame-window', {
    size: [640, 400],
    build(node, el) {
      const skin = el._skin, h = skin.titlebar.height;
      const win = shell(node, skin);
      titlebar(win, skin, el.title, h);
      return { content: shot(content(win, skin, h + 1), el) };
    },
  });

  R.element('frame-terminal', {
    size: [640, 360],
    build(node, el) {
      const skin = el._skin, h = skin.titlebar.height, c = skin.colors;
      const win = shell(node, skin);
      titlebar(win, skin, el.title, h);
      const box = content(win, skin, h + 1);
      const pre = div('margin:0;padding:12px 14px;font-size:14px;line-height:1.45;white-space:pre', box);
      for (const line of el.lines || []) {
        const row = div('', pre);
        if (line.startsWith('$ ')) { div('display:inline;color:' + c.prompt, row, '$ '); row.append(line.slice(2)); } else row.textContent = line;
      }
      return { content: shot(box, el) };
    },
  });

  R.element('frame-browser', {
    size: [720, 450],
    build(node, el) {
      const skin = el._skin, os = skin.window, c = os.colors;
      const win = shell(node, os);
      const tabs = skin.tabs !== 'none', tb = os.titlebar, tbh = tb.status ? tb.height : Math.max(tb.height, 34);
      const ctl = tb.controls ? controls(tb.controls, c, 28) : null;
      if (tabs) {
        const bar = div('display:flex;align-items:flex-end;height:' + tbh + 'px;background:' + c.chrome, win);
        const r = skin.tabs === 'rounded' ? 10 : 4;
        const tab = div('font-size:12px;padding:0 14px;height:' + (tbh - 6) + 'px;line-height:' + (tbh - 6) + 'px;width:180px;margin-left:8px;'
          + 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;background:' + c.content + ';border-radius:' + r + 'px ' + r + 'px 0 0', null, el.title || 'New tab');
        if (ctl && tb.controls.side === 'left') { ctl.style.alignSelf = 'center'; bar.append(ctl, tab); } else {
          bar.appendChild(tab);
          if (ctl) { ctl.style.cssText += ';margin-left:auto;align-self:center'; bar.appendChild(ctl); }
        }
      }
      const row = div('display:flex;align-items:center;gap:8px;padding:0 10px;height:' + skin.toolbar + 'px;background:' + (tabs ? c.content : c.chrome) + ';'
        + 'border-bottom:1px solid ' + c.line, win);
      if (!tabs && ctl && tb.controls.side === 'left') row.appendChild(ctl);
      const nav = div('display:flex;gap:6px;flex:none', row);
      for (const d of ['M8 2L4 6l4 4', 'M4 2l4 4-4 4', 'M9.5 6a3.5 3.5 0 1 1-1-2.5M9 2v2H7']) nav.appendChild(glyph(d, c.ink, 14));
      const field = div('flex:1;height:' + Math.round(skin.toolbar * 0.66) + 'px;display:flex;align-items:center;padding:0 12px;font-size:13px;'
        + 'border-radius:' + skin.address.radius + 'px;background:' + (tabs ? c.chrome : c.content) + ';border:1px solid ' + c.line + ';'
        + 'justify-content:' + (skin.address.align === 'center' ? 'center' : 'flex-start') + ';white-space:nowrap;overflow:hidden', row, el.url || '');
      field.dataset.field = 'url';
      if (!tabs && ctl && tb.controls.side !== 'left') row.appendChild(ctl);
      return { content: shot(content(win, os, (tabs ? tbh : 0) + skin.toolbar + 1), el) };
    },
  });

  // A phone-call screen on a device: caller initial and name, the timer (returned), and
  // mute, keypad, speaker and end buttons; generic glyphs in a 12 px box.
  const CALL_BUTTONS = [['mute', 'M6 2v5M4 5.5a2 2 0 0 0 4 0M6 9v1.5'], ['keypad', 'M3 3h.1M6 3h.1M9 3h.1M3 6h.1M6 6h.1M9 6h.1M3 9h.1M6 9h.1M9 9h.1'],
    ['speaker', 'M2 5h2l3-2.5v7L4 7H2zM9 4.5a2.5 2.5 0 0 1 0 3']];
  function call(screen, el) {
    const pane = div('position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;padding:18% 8% 10%;box-sizing:border-box;'
      + 'background:linear-gradient(#2b3445,#11141a);color:#fff', screen);
    const name = el.caller || '';
    div('width:76px;height:76px;border-radius:50%;background:#5b6b86;display:flex;align-items:center;justify-content:center;font-size:32px;font-weight:600',
      pane, Array.from(name)[0] || '').setAttribute('aria-hidden', 'true');
    div('margin-top:14px;font-size:24px;font-weight:600;text-align:center', pane, name).dataset.call = 'caller';
    const timer = div('margin-top:6px;font-size:16px;color:#c9d1dd;font-variant-numeric:tabular-nums', pane, '00:00');
    timer.dataset.call = 'timer';
    const row = div('margin-top:auto;display:flex;gap:16px;justify-content:center', pane);
    const button = (bg, d, color, label) => {
      const b = div('width:52px;height:52px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:' + bg, null);
      b.appendChild(glyph(d, color, 24));
      b.dataset.call = label;
      return b;
    };
    for (const [label, d] of CALL_BUTTONS) row.appendChild(button('rgba(255,255,255,.18)', d, '#fff', label));
    const end = button('#e5484d', 'M2 7.5c2.5-2.5 5.5-2.5 8 0l-1.2 1.2-1.6-1V6.2a5 5 0 0 0-2.4 0v1.5l-1.6 1z', '#fff', 'end');
    end.style.marginTop = '20px';
    pane.appendChild(end);
    return timer;
  }

  R.element('frame-device', {
    size: [280, 560],
    build(node, el) {
      const s = el._skin, b = s.bezel, base = s.base || 0;
      const lid = div('position:absolute;left:' + (base ? '7%' : '0') + ';right:' + (base ? '7%' : '0') + ';top:0;bottom:' + base + 'px;'
        + 'border-radius:' + s.radius + 'px;background:' + s.color + ';box-shadow:0 14px 34px rgba(0,0,0,.3)', node);
      if (base) {
        div('position:absolute;left:0;right:0;bottom:0;height:' + base + 'px;background:' + s.color + ';'
          + 'border-radius:2px 2px ' + base + 'px ' + base + 'px;filter:brightness(1.35)', node);
      }
      const screen = div('position:absolute;inset:' + b + 'px;overflow:hidden;border-radius:' + s.screen_radius + 'px;' + surface(s.screen, '#111') + ';' + font(s), lid);
      const cam = 'position:absolute;left:50%;transform:translateX(-50%);background:#000;';
      if (s.camera === 'island') div(cam + 'top:' + (b + 8) + 'px;width:30%;height:22px;border-radius:11px;z-index:2', lid);
      if (s.camera === 'punch') div(cam + 'top:' + (b + 8) + 'px;width:12px;height:12px;border-radius:50%;z-index:2', lid);
      if (s.camera === 'dot') div(cam + 'top:' + (b / 2 - 2) + 'px;width:5px;height:5px;border-radius:50%;filter:brightness(2)', lid);
      if (el.screen !== 'call') return { content: shot(screen, el) };
      const timer = call(screen, el);
      const clock = (n) => String(Math.floor(n / 60)).padStart(2, '0') + ':' + String(Math.floor(n % 60)).padStart(2, '0');
      return { content: shot(screen, el), update(st, t) { timer.textContent = clock(Math.max(0, Math.floor((el.timer || 0) + t))); } };
    },
  });
})();
