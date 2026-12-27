// `weather` (elements_weather.py): a sky of a kind that moves by itself, in 100 x 100 units about its
// middle. `R.weather(g, kind, colour)` draws it into an SVG group and gives its update(t): a map's
// points take it too (map.js). All of it is a function of t.
'use strict';
(() => {
  const R = window.reelspec, { svgEl } = R.people, TAU = 2 * Math.PI;
  const CLOUD = 'M-26 16A13 13 0 0 1 -24 -9A17 17 0 0 1 8 -15A14 14 0 0 1 28 -6A11.5 11.5 0 0 1 26 16Z';
  const BOLT = 'M4 10L-9 28H0L-5 44L13 22H3L10 10Z';
  const frac = (v) => v - Math.floor(v);

  R.weather = (g, kind, colour) => {
    const put = (to, tag, attrs) => {
      const n = to.appendChild(svgEl(tag, {}));
      for (const [k, v] of Object.entries(attrs)) if (k === 'fill' || k === 'stroke') n.style[k] = v === 'none' ? v : colour(v); else n.setAttribute(k, v);
      return n;
    };
    const line = (to, d, stroke, width) => put(to, 'path', { d, fill: 'none', stroke, 'stroke-width': width, 'stroke-linecap': 'round' });
    const moves = [];
    const sun = (x, y, r) => {
      const rays = put(g, 'g', {});
      for (let i = 0; i < 8; i++) { const a = (i / 8) * TAU, c = Math.cos(a), s = Math.sin(a); line(rays, `M${(c * r * 1.38).toFixed(2)} ${(s * r * 1.38).toFixed(2)}L${(c * r * 1.8).toFixed(2)} ${(s * r * 1.8).toFixed(2)}`, 'sun', r * 0.24); }
      put(g, 'circle', { cx: x, cy: y, r, fill: 'sun' });
      moves.push((t) => rays.setAttribute('transform', `translate(${x} ${y}) rotate(${((t * 14) % 360).toFixed(2)})`));
    };
    const cloud = (x, y, k, fill, every) => {
      const n = put(g, 'path', { d: CLOUD, fill });
      moves.push((t) => n.setAttribute('transform', `translate(${(x + 2.2 * Math.sin((t * TAU) / every)).toFixed(2)} ${y}) scale(${k})`));
    };
    // what falls from the cloud: each drop by itself, `rate` falls a second
    const fall = (count, rate, draw, sway) => {
      const all = Array.from({ length: count }, (_, i) => ({ n: draw(i), x: -20 + (40 * i) / (count - 1), at: frac(i * 0.618) }));
      moves.push((t) => all.forEach(({ n, x, at }) => {
        const p = frac(t * rate + at);
        n.setAttribute('transform', `translate(${(x - (sway ? 0 : 7 * p) + sway * Math.sin((p + at) * TAU)).toFixed(2)} ${(12 + 30 * p).toFixed(2)})`);
        n.setAttribute('opacity', Math.min(1, p * 6, (1 - p) * 4).toFixed(3));
      }));
    };
    const drops = () => fall(6, 1.5, () => line(g, 'M0 0L-2 8', 'rain', 3.4), 0);
    if (kind === 'sun') sun(0, 0, 21);
    if (kind === 'moon') {
      const n = put(g, 'path', { d: 'M10 -28A28 28 0 1 0 27 11A23 23 0 0 1 10 -28Z', fill: 'moon' }), stars = [[22, -22, 3], [34, -6, 2.2], [14, -4, 1.8]].map(([cx, cy, r]) => put(g, 'circle', { cx, cy, r, fill: 'moon' }));
      moves.push((t) => { n.setAttribute('transform', `rotate(${(3 * Math.sin((t * TAU) / 5)).toFixed(2)})`); stars.forEach((s, i) => s.setAttribute('opacity', (0.6 + 0.4 * Math.sin(t * (2 + i) + i * 2)).toFixed(3))); });
    }
    if (kind === 'partly-cloudy') { sun(15, -13, 16); cloud(-5, 12, 1.05, 'cloud', 5); }
    if (kind === 'cloudy') { cloud(13, -11, 0.8, 'dark', 6.5); cloud(-3, 8, 1.15, 'cloud', 5); }
    if (kind === 'rain') { drops(); cloud(0, -8, 1.15, 'dark', 5); }
    if (kind === 'snow') { fall(6, 0.45, () => put(g, 'circle', { r: 3, fill: 'snow' }), 3); cloud(0, -8, 1.15, 'cloud', 5); }
    if (kind === 'storm') {
      drops();
      const bolt = put(g, 'path', { d: BOLT, fill: 'bolt' });
      moves.push((t) => { const p = frac(t / 2.3); bolt.setAttribute('opacity', p < 0.06 || (p > 0.12 && p < 0.42) ? 1 : p < 0.12 ? 0.2 : Math.max(0, 1 - (p - 0.42) * 8).toFixed(3)); });
      cloud(0, -8, 1.15, 'dark', 5);
    }
    if (kind === 'fog') [-20, -7, 6, 19].forEach((y, i) => {
      const n = line(g, `M${i % 2 ? -30 : -22} ${y}H${i % 2 ? 20 : 30}`, i % 2 ? 'dark' : 'cloud', 7);
      moves.push((t) => n.setAttribute('transform', `translate(${(6 * Math.sin((t * TAU) / 4.6 + i * 1.7)).toFixed(2)} 0)`));
    });
    if (kind === 'wind') [['M-34 -12H12A9 9 0 1 0 4 -23', 78], ['M-38 2H26A10 10 0 1 1 17 14', 100], ['M-28 16H4A7.5 7.5 0 1 1 -3 26', 62]].forEach(([d, long], i) => {
      const n = line(g, d, i === 1 ? 'dark' : 'cloud', 5.5);
      n.setAttribute('stroke-dasharray', `${long} ${long}`);
      moves.push((t) => { const p = frac(t / 2.4 + i * 0.21); n.setAttribute('stroke-dashoffset', (long * (p < 0.45 ? 1 - p / 0.45 : p < 0.6 ? 0 : -(p - 0.6) / 0.4)).toFixed(2)); });
    });
    return (t) => { for (const f of moves) f(t); };
  };

  R.element('weather', {
    size: [240, 240],
    build(node, el) {
      const svg = node.appendChild(svgEl('svg', { viewBox: '-50 -50 100 100', preserveAspectRatio: 'xMidYMid meet' }));
      svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const draw = R.weather(svg.appendChild(svgEl('g', {})), el.kind, (c) => R.paint(el._of[c]));
      return { update: (st, t) => draw(t) };
    },
  });
})();
