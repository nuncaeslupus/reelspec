// AI and data elements: prompt-box, agent-message, thinking, tool-call, diff, file-tree,
// counter, bar. Drawn from st.props alone with the UI kit's helpers (elements/uikit.js), so
// a frame depends on t only. A counter's digits roll: column i sits at (value / 10^i) mod 10
// for the last digit and turns over with the column to its right (odometer), so `count`
// shows in-between positions; data-value holds the rounded value, data-pos each column's.
'use strict';
(() => {
  const R = window.reelspec;
  const { esc } = R.util;
  const { div, tag, kit, whole, composer, VIEW, PANEL, LINE, OK, BAD, inked } = R.uikit;
  const MONO = 'font-family:var(--font-code)';
  const ROW = 32; // file-tree row height, so rows slide by exact px
  const mark = (letter) => tag('width:32px;height:32px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;'
    + 'font-size:16px;font-weight:700;color:' + R.onPaint('var(--ac)') + ';background:var(--ac)', esc(letter));
  const dots = '<span style="letter-spacing:3px;color:var(--ac)">•••</span>';

  const SEND = '<svg viewBox="0 0 24 24" style="width:20px;height:20px" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>';
  whole('prompt-box', [560, 64], (p) => composer(p, tag('margin-left:auto;width:40px;height:40px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;'
    + 'background:' + (p.text ? 'var(--ac)' : 'rgba(127,127,127,.45)'), SEND)));

  whole('agent-message', [560, 160], (p) => {
    const name = p.name || 'Assistant';
    const caret = p._caret ? '<span style="display:inline-block;width:9px;height:1.1em;margin-left:2px;vertical-align:text-bottom;background:var(--ac)"></span>' : '';
    return tag('height:100%;display:flex;gap:14px;align-items:flex-start',
      mark(p.mark || name.charAt(0).toUpperCase())
        + tag('flex:1;min-width:0', tag('font-size:15px;font-weight:650;color:var(--dim);margin:5px 0 6px', esc(name))
          + tag('font-size:19px;line-height:1.45;white-space:pre-wrap', '<span data-field="text">' + esc(p.text || '') + '</span>' + caret)));
  });

  whole('thinking', [320, 64], (p) => tag('height:100%;display:flex;flex-direction:column;justify-content:center;gap:4px;padding:0 16px;font-size:17px',
    tag('display:flex;align-items:center;gap:10px;font-style:italic', esc(p.text || 'Thinking') + dots)
      + (p.detail ? tag('font-size:14px;color:var(--dim);white-space:pre;overflow:hidden;text-overflow:ellipsis', esc(p.detail)) : '')));

  const STATUS = { running: ['var(--ac)', 'Running'], done: [OK, 'Done'], error: [BAD, 'Failed'] };
  whole('tool-call', [440, 120], (p) => {
    const [color, word] = STATUS[Object.hasOwn(STATUS, p.status) ? p.status : 'running'];
    return tag('height:100%;box-sizing:border-box;display:flex;flex-direction:column;gap:8px;padding:14px 16px;overflow:hidden;' + PANEL + ';border-radius:12px',
      tag('display:flex;align-items:center;gap:10px;font-size:16px',
        '<span style="width:10px;height:10px;border-radius:50%;flex:none;background:' + color + '"></span>'
          + '<b style="' + MONO + ';white-space:pre">' + esc(p.name) + '</b>'
          + '<span style="margin-left:auto;font-size:14px;color:' + inked(color) + '">' + word + '</span>')
        + (p.args ? tag(MONO + ';font-size:14px;color:var(--dim);white-space:pre;overflow:hidden', esc(p.args)) : '')
        + (p.result ? tag('font-size:15px;padding-top:8px;border-top:1px solid ' + LINE + ';white-space:pre;overflow:hidden', esc(p.result)) : ''));
  });

  const DIFF = { '+': ['rgba(34,160,107,.22)', OK], '-': ['rgba(229,72,77,.22)', BAD] };
  whole('diff', [480, 200], (p) => tag('height:100%;overflow:hidden;' + PANEL + ';border-radius:12px;' + MONO + ';font-size:14px',
    (p.file ? tag('padding:8px 14px;border-bottom:1px solid ' + LINE + ';color:var(--dim);font-weight:600', esc(p.file)) : '')
      + (p.lines || []).map((l) => {
        const [bg, ink] = DIFF[l.charAt(0)] || ['transparent', 'var(--dim)'];
        return tag('display:flex;white-space:pre;line-height:24px;background:' + bg,
          '<span style="width:24px;flex:none;text-align:center;color:' + inked(ink) + '">' + esc(l.charAt(0).trim()) + '</span>' + esc(l.slice(1)));
      }).join('')));

  const FOLDER = '<svg viewBox="0 0 24 24" style="width:16px;height:16px;flex:none" fill="none" stroke="var(--ac)" stroke-width="2"><path d="M3 6h6l2 2h10v11H3z"/></svg>';
  const FILE = '<svg viewBox="0 0 24 24" style="width:16px;height:16px;flex:none" fill="none" stroke="var(--dim)" stroke-width="2"><path d="M6 3h8l4 4v14H6zM14 3v4h4"/></svg>';
  whole('file-tree', [280, 220], (p) => tag('height:100%;overflow:hidden;padding:6px 0;box-sizing:border-box;' + PANEL + ';border-radius:12px;font-size:15px',
    (p.items || []).map((x) => {
      const r = typeof x === 'string' ? { text: x } : x, k = r._k != null ? r._k : 1;
      const folder = r.text.endsWith('/'), parts = r.text.replace(/\/$/, '').split('/');
      return '<div data-row style="height:' + ROW * k + 'px;opacity:' + k + ';overflow:hidden">'
        + tag('height:' + ROW + 'px;display:flex;align-items:center;gap:8px;padding-left:' + (14 + 18 * (parts.length - 1)) + 'px;white-space:pre',
          (folder ? FOLDER : FILE) + esc(parts[parts.length - 1] + (folder ? '/' : ''))) + '</div>';
    }).join('')));

  // Odometer columns of n = |value| * 10^decimals, last digit first.
  function columns(n) {
    const out = [n % 10];
    for (let i = 1; Math.pow(10, i) <= n; i++) out.push((Math.floor(n / Math.pow(10, i)) % 10) + Math.max(0, out[i - 1] - 9));
    return out;
  }
  // A column's digits 0-9 and 0; all but the one shown at pos are aria-hidden: not board text.
  const strip = (pos) => Array.from({ length: 11 }, (_, i) => '<div' + (i === Math.round(pos) ? '' : ' aria-hidden="true"')
    + ' style="height:1.15em">' + (i % 10) + '</div>').join('');
  whole('counter', [260, 110], (p) => {
    const d = p.decimals || 0, v = p.value || 0, f = Math.pow(10, d);
    const n = Math.round(Math.abs(v) * f * 1e6) / 1e6; // trims float noise, keeps the roll
    const cols = columns(n);
    while (cols.length <= d) cols.push(0); // 0.05 shows its leading 0
    const digits = cols.map((pos, i) => (i === d && d ? '<span>.</span>' : '')
      + '<span data-pos="' + pos + '" style="display:inline-block;height:1.15em;overflow:hidden;vertical-align:top">'
      + '<span style="display:block;transform:translateY(' + -1.15 * pos + 'em)">' + strip(pos) + '</span></span>').reverse().join('');
    const value = (v < 0 ? '-' : '') + (Math.round(n) / f).toFixed(d);
    return tag('height:100%;display:flex;flex-direction:column;justify-content:center',
      '<div data-value="' + value + '" style="font-family:var(--font-heading);font-size:56px;font-weight:800;line-height:1.15;font-variant-numeric:tabular-nums;white-space:pre">'
        + esc((v < 0 ? '-' : '') + (p.prefix || '')) + digits + esc(p.suffix || '') + '</div>'
        + (p.label ? tag('font-size:17px;color:var(--dim)', esc(p.label)) : ''));
  });

  // The fill's colour is set on the node, never spliced into markup: a board's `color` is free text.
  const barHtml = (p) => {
    const max = p.max || 100, v = p.value || 0, w = Math.max(0, Math.min(1, v / max));
    return tag('height:100%;display:flex;flex-direction:column;justify-content:center;gap:8px',
      tag('display:flex;font-size:16px', esc(p.label || '') + '<span style="margin-left:auto;font-variant-numeric:tabular-nums;color:var(--dim)">' + esc(Math.round(v) + (p.suffix || '')) + '</span>')
        + tag('height:12px;border-radius:6px;overflow:hidden;background:rgba(127,127,127,.25)',
          '<div data-fill style="height:100%;width:' + 100 * w + '%;border-radius:6px"></div>'));
  };
  kit('bar', [420, 56], (node) => {
    const v = div(VIEW, node);
    return {
      draw(p) {
        v.innerHTML = barHtml(p);
        v.querySelector('[data-fill]').style.background = R.paint(p.color, 'var(--ac)');
      },
    };
  });
})();
