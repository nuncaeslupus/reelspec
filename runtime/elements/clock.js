// clock (elements_clock.py): a face of 200 units with an hour, a minute and maybe a second hand,
// each at the minute that `time`, `to` and the scene's time give.
'use strict';
(() => {
  const R = window.reelspec, { clamp } = R.util, { paint } = R;
  const svg = (into, tag, attrs) => {
    const e = into.appendChild(document.createElementNS('http://www.w3.org/2000/svg', tag));
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  };
  const minutes = (time) => { const [h, m] = time.split(':').map(Number); return h * 60 + m; };

  R.element('clock', {
    span: (el) => (el.to ? (el.start || 0) + (el.dur ?? 2) : 0),
    build(node, el) {
      const g = svg(node, 'svg', { viewBox: '0 0 200 200' }), ink = paint(el.color, 'var(--ink)'), mark = paint(el.accent, 'var(--ac)');
      g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const rim = svg(g, 'circle', { cx: 100, cy: 100, fill: paint(el.face, 'var(--panel)'), stroke: ink });
      for (let k = 0; k < 60; k++) {
        const hour = k % 5 === 0;
        svg(g, 'path', { d: hour ? 'M100 12V20' : 'M100 12V15', stroke: ink, 'stroke-width': hour ? 3 : 1.2, 'stroke-linecap': 'round', transform: `rotate(${k * 6} 100 100)`, opacity: hour ? 1 : 0.55 });
      }
      const each = { hours: 1, quarters: 3 }[el.numerals || 'hours'];
      for (let h = each; each && h <= 12; h += each) {
        const a = (h * Math.PI) / 6, n = svg(g, 'text', { x: 100 + 66 * Math.sin(a), y: 100 - 66 * Math.cos(a), fill: ink, 'text-anchor': 'middle', 'dominant-baseline': 'central', 'font-size': 19, 'font-weight': 700 });
        n.style.fontFamily = 'var(--font-heading)';
        n.textContent = h;
      }
      const hand = (long, wide, colour, back = 0) => svg(g, 'path', { d: `M100 ${100 + back}V${100 - long}`, stroke: colour, 'stroke-width': wide, 'stroke-linecap': 'round' });
      const hour = hand(44, 8, ink), minute = hand(70, 5, ink), second = el.seconds ? hand(76, 2, mark, 16) : null;
      svg(g, 'circle', { cx: 100, cy: 100, r: 6, fill: mark });
      const from = minutes(el.time), way = el.to ? ((minutes(el.to) - from + 1440) % 1440) + 1440 * (el.turns || 0) : 0;
      return {
        update(st, t) {
          const u = way ? R.tween.ease(el.ease || 'in-out')(clamp((t - (el.start || 0)) / Math.max(el.dur ?? 2, 1e-6))) : 0, now = from + way * u;
          const px = R.tween.width(st, el.width ?? 8), box = Math.min(node.offsetWidth, node.offsetHeight) || 200, line = (px * 200) / box;
          rim.setAttribute('stroke-width', line); rim.setAttribute('r', Math.max(0, 98 - line / 2));
          const turn = (n, a) => n.setAttribute('transform', `rotate(${a % 360} 100 100)`);
          turn(hour, now / 2); turn(minute, now * 6);
          if (second) turn(second, way ? now * 360 : Math.floor(t + 1e-6) * 6);
        },
      };
    },
  });
})();
