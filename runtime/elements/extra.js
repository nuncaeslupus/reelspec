// Elements from v0.2's deferred list: qr, extension-popup, sparkle, model-badge, sticker.
// Drawn from st.props alone, so a frame depends on t only. Free-text colours are set on
// nodes (style properties), never spliced into markup. qr draws el._qr (rows of 0/1 from
// Python's segno) as one rect per run of dark modules, each tagged data-m="x,y,w".
// sparkle's stars sit on a ring around its box; props._burst (actions/extra.js) flings them.
'use strict';
(() => {
  const R = window.reelspec;
  const { esc } = R.util;
  const { div, tag, kit, VIEW } = R.uikit;
  const SVG = 'http://www.w3.org/2000/svg';
  const svgEl = (name, attrs) => {
    const n = document.createElementNS(SVG, name);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, String(v));
    return n;
  };
  const QUIET = 4; // modules of quiet zone on each side

  R.element('qr', {
    size: [200, 200],
    build(node, el) {
      const rows = el._qr || [], n = rows.length, side = n + 2 * QUIET;
      const g = svgEl('svg', { viewBox: '0 0 ' + side + ' ' + side, 'shape-rendering': 'crispEdges' });
      g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block';
      g.dataset.modules = String(n);
      const bg = g.appendChild(svgEl('rect', { width: side, height: side }));
      bg.style.fill = R.paint(el.bg, '#ffffff');
      const ink = g.appendChild(svgEl('g'));
      ink.style.fill = R.paint(el.color, '#111111');
      rows.forEach((row, y) => {
        for (let x = 0; x < n;) {
          if (row[x] !== '1') { x++; continue; }
          let w = 1;
          while (row[x + w] === '1') w++;
          const r = ink.appendChild(svgEl('rect', { x: x + QUIET, y: y + QUIET, width: w, height: 1 }));
          r.dataset.m = x + ',' + y + ',' + w;
          x += w;
        }
      });
      node.appendChild(g);
    },
  });

  // A light or dark surface's tokens (as frames.js gives a frame's content box).
  const surface = (c) => 'background:' + c.content + ';color:' + c.ink + ';--bg:' + c.content + ';--panel:' + c.content + ';--ink:' + c.ink
    + ';--dim:color-mix(in srgb, ' + c.ink + ' 70%, ' + c.content + ');--line:' + c.line;
  const PUZZLE = '<svg viewBox="0 0 24 24" style="width:18px;height:18px;flex:none" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">'
    + '<path d="M4 8h4a2 2 0 1 1 4 0h4v4a2 2 0 1 1 0 4v4H4v-4a2 2 0 1 0 0-4z"/></svg>';
  const NOTCH = 10;
  R.element('extension-popup', {
    size: [320, 360],
    build(node, el) {
      const skin = el._skin.window, c = skin.colors, right = el.notch != null ? el.notch : 28;
      const side = NOTCH * Math.SQRT2; // rotated, its centre on the popup's top edge and its tip at 0
      const tip = div('position:absolute;box-sizing:border-box;top:' + (NOTCH - side / 2) + 'px;width:' + side + 'px;height:' + side + 'px;transform:rotate(45deg);'
        + 'background:' + c.chrome + ';border-left:1px solid ' + c.line + ';border-top:1px solid ' + c.line + ';right:' + (right - side / 2) + 'px', node);
      const win = div('position:absolute;left:0;right:0;bottom:0;top:' + NOTCH + 'px;display:flex;flex-direction:column;overflow:hidden;box-sizing:border-box;'
        + 'font-family:var(--font-' + (skin.font || 'ui') + ');border-radius:' + Math.min(skin.radius || 0, 12) + 'px;border:1px solid ' + c.line + ';'
        + surface(c) + ';box-shadow:0 14px 36px rgba(0,0,0,.3)', node);
      node.insertBefore(win, tip); // the notch over the border it opens
      win.innerHTML = tag('flex:none;display:flex;align-items:center;gap:10px;height:44px;padding:0 14px;font-size:14px;font-weight:650;'
        + 'background:' + c.chrome + ';border-bottom:1px solid ' + c.line, PUZZLE + '<span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + esc(el.title || 'Extension') + '</span>');
      return { content: div('position:relative;flex:1;overflow:hidden', win) };
    },
  });

  // A 4-point star in a unit box (the points touch its edges).
  const STAR = 'M12 0C13 8 16 11 24 12C16 13 13 16 12 24C11 16 8 13 0 12C8 11 11 8 12 0Z';
  const PAD = 14; // px of ring outside the box
  R.element('sparkle', {
    size: [160, 160],
    targets: ['target'],
    build(node, el) {
      const n = el.count || 6, size = el.size || 22, color = R.paint(el.color, 'var(--ac)');
      const stars = Array.from({ length: n }, (_, i) => {
        const a = -Math.PI / 2 + (2 * Math.PI * i) / n, s = size * (i % 2 ? 0.65 : 1);
        const g = svgEl('svg', { viewBox: '0 0 24 24' });
        g.style.cssText = 'position:absolute;overflow:visible;width:' + s + 'px;height:' + s + 'px;margin:' + -s / 2 + 'px 0 0 ' + -s / 2 + 'px';
        g.appendChild(svgEl('path', { d: STAR })).style.fill = color;
        node.appendChild(g);
        return { g, cos: Math.cos(a), sin: Math.sin(a), turn: i % 2 ? -1 : 1 };
      });
      return {
        update(st) {
          const b = st.props._burst;
          // at rest: on the ring; bursting: out from the centre past the ring, grown then gone
          const f = b == null ? 1 : 0.25 + (1 - Math.pow(1 - b, 3));
          const k = b == null ? 1 : 1.3 * Math.sin(Math.PI * b), o = b == null || b < 0.6 ? 1 : (1 - b) / 0.4;
          for (const s of stars) {
            const at = (c) => 'calc(50% + ' + c * f + ' * (50% + ' + PAD + 'px))';
            s.g.style.left = at(s.cos); s.g.style.top = at(s.sin);
            s.g.style.transform = 'scale(' + k + ') rotate(' + (b == null ? 0 : 180 * b * s.turn) + 'deg)';
            s.g.style.opacity = String(o);
          }
        },
      };
    },
  });

  const CHIP = '<svg viewBox="0 0 24 24" style="width:20px;height:20px;flex:none" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">'
    + '<path d="M12 2l8.66 5v10L12 22l-8.66-5V7z"/><circle cx="12" cy="12" r="3.2"/></svg>';
  kit('model-badge', [220, 48], (node) => {
    const pill = div(VIEW + ';display:flex;align-items:center;gap:10px;padding:0 18px 0 14px;border-radius:999px;'
      + 'background:var(--panel);border:2px solid var(--ac);font-size:17px;font-weight:650;white-space:nowrap;overflow:hidden', node);
    return {
      draw(p) {
        pill.innerHTML = CHIP + '<span>' + esc(p.name || '') + '</span>';
        const color = R.paint(p.color, 'var(--ac)');
        pill.style.borderColor = color;
        pill.firstChild.style.color = color;
      },
    };
  });

  kit('sticker', [200, 72], (node) => {
    const label = div(VIEW + ';display:flex;align-items:center;justify-content:center;padding:0 22px;border-radius:14px;'
      + 'border:4px solid #fff;box-shadow:0 10px 22px rgba(0,0,0,.35);font-family:var(--font-heading);font-size:28px;font-weight:800;white-space:nowrap;overflow:hidden', node);
    return {
      draw(p) {
        const fill = R.paint(p.color, 'var(--ac)');
        label.textContent = p.text || '';
        label.style.background = fill;
        label.style.color = R.onPaint(fill);
        label.style.transform = 'rotate(' + (p.tilt != null ? p.tilt : -6) + 'deg)';
      },
    };
  });
})();
