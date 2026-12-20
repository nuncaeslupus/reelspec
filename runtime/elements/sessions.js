// sessions (issue #166): a grid of `slots` parallel sessions (or PRs), each with a status that
// `events` change over time: idle, running, done, merged, failed, sent-back. An event may
// give the slot a new `label`, so a slot is reused by the next session. A slot's state at t
// is its last event at or before t (pure function of t); a status change pops its card, and
// `running` shows an indeterminate bar. span(el) is its last event plus the pop.
'use strict';
(() => {
  const R = window.reelspec;
  const STATUS = {
    idle: { colour: 'var(--dim)', icon: null, text: 'idle' },
    running: { colour: 'var(--ac)', icon: null, text: 'running' },
    done: { colour: '#2f9e44', icon: 'check', text: 'done' },
    merged: { colour: '#6741d9', icon: 'check', text: 'merged' },
    failed: { colour: '#d6336c', icon: 'x', text: 'failed' },
    'sent-back': { colour: '#e8890c', icon: 'arrow-left', text: 'sent back' },
  };
  const POP = 0.3;
  const ease = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));
  const slotsOf = (el) => (Array.isArray(el.slots) ? el.slots.length : el.slots || 6);

  R.element('sessions', {
    size: [640, 280],
    span: (el) => Math.max(0, ...(el.events || []).map((e) => e.at)) + POP,
    build(node, el) {
      const n = slotsOf(el), cols = el.cols || Math.min(n, 3), gap = el.gap != null ? el.gap : 16;
      const grid = document.createElement('div');
      grid.style.cssText = 'position:absolute;inset:0;display:grid;gap:' + gap + 'px;grid-template-columns:repeat(' + cols + ',1fr);grid-auto-rows:1fr;font-family:var(--font-ui)';
      node.appendChild(grid);
      const first = Array.isArray(el.slots) ? el.slots : [];
      const cells = Array.from({ length: n }, (_, i) => {
        const c = document.createElement('div');
        c.style.cssText = 'position:relative;border-radius:12px;border:2px solid;background:var(--panel);padding:10px 14px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden;min-width:0';
        const label = document.createElement('div');
        label.style.cssText = 'font-size:18px;font-weight:600;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis';
        const pill = document.createElement('div');
        pill.style.cssText = 'align-self:flex-start;display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;font-size:14px;font-weight:600';
        const icon = document.createElement('span');
        const word = document.createElement('span');
        pill.append(icon, word);
        const bar = document.createElement('div');
        bar.style.cssText = 'position:absolute;left:0;bottom:0;height:4px;width:35%;border-radius:2px';
        c.append(label, pill, bar);
        grid.appendChild(c);
        return { c, label, pill, icon, word, bar, start: first[i] != null ? String(first[i]) : '' };
      });
      const evs = [...(el.events || [])].sort((a, b) => a.at - b.at);
      const iconSvg = (name) => {
        if (!name) return '';
        const g = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: 14, height: 14, fill: 'none', stroke: 'currentColor', 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' })) g.setAttribute(k, v);
        g.append(...R.iconNodes(name));
        return g;
      };
      const shown = cells.map(() => null);
      return {
        update(st, t) {
          cells.forEach((cell, i) => {
            let status = 'idle', label = cell.start, since = -Infinity;
            for (const e of evs) {
              if (e.slot !== i || e.at > t) continue;
              status = e.status || status; since = e.at;
              if (e.label != null) label = String(e.label);
            }
            const s = STATUS[status], k = ease((t - since) / POP);
            cell.c.dataset.status = status;
            cell.c.style.borderColor = s.colour;
            cell.c.style.borderStyle = status === 'idle' ? 'dashed' : 'solid';
            cell.c.style.transform = 'scale(' + (1 + 0.06 * Math.sin(Math.PI * Math.min(1, Math.max(0, k)))) + ')';
            cell.label.textContent = label;
            cell.label.style.opacity = status === 'idle' && !label ? '0' : String(0.4 + 0.6 * Math.min(1, Math.max(0, k)));
            if (shown[i] !== status) {
              cell.icon.replaceChildren(...[iconSvg(s.icon)].filter(Boolean));
              cell.word.textContent = s.text;
              shown[i] = status;
            }
            cell.pill.style.background = status === 'idle' ? 'transparent' : s.colour;
            cell.pill.style.color = status === 'idle' ? 'var(--dim)' : R.onPaint(s.colour);
            cell.pill.style.border = status === 'idle' ? '1.5px dashed var(--dim)' : '1.5px solid transparent';
            const run = status === 'running';
            cell.bar.style.display = run ? '' : 'none';
            if (run) {
              cell.bar.style.background = s.colour;
              cell.bar.style.left = (((t - since) * 0.8 + i * 0.17) % 1.35 - 0.35) * 100 + '%';
            }
          });
        },
      };
    },
  });
})();
