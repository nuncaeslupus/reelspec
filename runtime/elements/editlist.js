// edit-list (issue #166): the lines of a file (a CLAUDE.md, a config) edited over time, to
// show an edit as a diff. `edits` [{at, line, op, text}]: `strike` puts a line through it,
// `remove` strikes it then collapses it so the list closes up, `reword` strikes the old text
// and fades the new one in, `add` opens a new row after `line` (-1: at the top). Every row's
// look is a pure function of t; span(el) is the last edit plus its animation.
'use strict';
(() => {
  const R = window.reelspec;
  const OP = { strike: 0.4, remove: 0.9, reword: 0.9, add: 0.5 };
  const ADD = 'rgba(47,158,68,0.22)', DEL = '#d6336c';
  const clamp = (u) => Math.max(0, Math.min(1, u));
  const ease = (u) => { u = clamp(u); return u * u * (3 - 2 * u); };

  R.element('edit-list', {
    size: [560, 300],
    span: (el) => Math.max(0, ...(el.edits || []).map((e) => e.at + (OP[e.op] || 0.5))),
    build(node, el) {
      const size = el.size || 20, rowH = Math.round(size * 1.7);
      const box = document.createElement('div');
      box.style.cssText = 'position:absolute;inset:0;border-radius:12px;background:var(--panel);overflow:hidden;font-family:var(--font-code);display:flex;flex-direction:column';
      node.appendChild(box);
      if (el.title) {
        const head = document.createElement('div');
        head.style.cssText = 'padding:8px 16px;font-family:var(--font-ui);font-size:15px;font-weight:600;color:var(--dim);border-bottom:1px solid color-mix(in srgb, var(--dim) 35%, transparent)';
        head.textContent = el.title; box.appendChild(head);
      }
      const list = document.createElement('div');
      list.style.cssText = 'padding:8px 0';
      box.appendChild(list);
      const mk = (text, edit) => {
        const row = document.createElement('div');
        row.style.cssText = 'position:relative;overflow:hidden;padding:0 16px;display:flex;align-items:center;white-space:pre;font-size:' + size + 'px;color:var(--ink)';
        const old = document.createElement('span'); old.textContent = text;
        old.style.cssText = 'position:relative';
        const neu = document.createElement('span');
        neu.style.cssText = 'position:absolute;left:16px';
        row.append(old, neu); list.appendChild(row);
        return { row, old, neu, edit };
      };
      // rows in display order: each original line, then the rows added after it
      const edits = [...(el.edits || [])].sort((a, b) => a.at - b.at);
      const lines = el.lines || [];
      const rows = [];
      const addsAfter = (i) => edits.filter((e) => e.op === 'add' && e.line === i).map((e) => mk(e.text || '', e));
      rows.push(...addsAfter(-1));
      lines.forEach((text, i) => {
        const r = mk(String(text), null);
        r.edits = edits.filter((e) => e.op !== 'add' && e.line === i);
        rows.push(r, ...addsAfter(i));
      });
      return {
        update(st, t) {
          for (const r of rows) {
            let h = 1, strike = 0, swap = 0, tint = 0, text = null;
            if (r.edit) { // an added row
              const u = (t - r.edit.at) / OP.add;
              h = ease(u); tint = u <= 0 ? 0 : 1 - 0.6 * ease((t - r.edit.at - OP.add) / 1.2);
              r.old.textContent = r.edit.text || '';
              r.old.style.opacity = String(ease(u * 1.5 - 0.5));
            } else {
              for (const e of r.edits) {
                const u = (t - e.at) / 0.4;
                if (u <= 0) continue;
                strike = Math.max(strike, ease(u));
                if (e.op === 'remove') h = 1 - ease((t - e.at - 0.4) / 0.5);
                if (e.op === 'reword') { swap = ease((t - e.at - 0.4) / 0.5); text = e.text || ''; tint = swap * (1 - 0.6 * ease((t - e.at - 0.9) / 1.2)); }
              }
              r.old.style.opacity = String(1 - 0.5 * strike - 0.5 * swap);
              r.old.style.color = strike > 0 ? 'var(--dim)' : '';
              // a line-through fading in (a drawn bar would read as the text's background)
              r.old.style.textDecoration = strike > 0 ? 'line-through 2px' : '';
              r.old.style.textDecorationColor = 'color-mix(in srgb, ' + DEL + ' ' + Math.round(strike * 100) + '%, transparent)';
              r.neu.textContent = text || '';
              r.neu.style.opacity = String(swap);
              if (swap > 0) r.old.style.opacity = String(1 - swap);
            }
            r.row.style.height = rowH * h + 'px';
            r.row.style.opacity = String(Math.min(1, h * 1.5));
            r.row.style.background = tint > 0 ? ADD.replace('0.22', String(0.22 * tint)) : '';
            r.row.dataset.h = String(h);
            r.row.style.visibility = h <= 0.001 ? 'hidden' : ''; // gone: not text for the contrast check
            if (!r.edit) r.neu.style.visibility = swap > 0 ? '' : 'hidden';
          }
        },
      };
    },
  });
})();
