// map (see elements_map.py): el._svg is the map, a [data-id] group for each country, route and
// point; it joins the page as a diagram's drawing does (diagram.js), so its pieces are cut out
// and moved in the same way. Here it takes its colours (el._paint: piece -> colour of its own),
// and shows el._steps one by one from `start` over `dur`: a country takes its colour, a point
// grows from its place, a route, for twice as long, is drawn from one end to the other.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const FADE = 0.4; // s
  const NIGHT = '#0a1030', DARK = 0.74; // how much less goes through once it is night, over all the steps of dusk

  R.element('map', {
    span: (el) => Math.max((+el.start || 0) + (+el.dur || 0), el._night ? el._night.at + el._night.dur : 0),
    build(node, el) {
      const root = node.appendChild(document.createElement('div'));
      const boxed = el.at && el.at.length === 4, [w, h] = el._size || [960, 540];
      root.style.cssText = 'color:var(--ink);' + (boxed ? 'width:100%;height:100%' : 'width:' + w + 'px;height:' + h + 'px');
      if (!el._svg) return {};
      const land = el.fill ? R.paint(el.fill) : 'color-mix(in srgb, var(--ink) 20%, var(--bg))';
      const border = el.stroke ? R.paint(el.stroke) : 'var(--bg)';
      const borders = [], width = el.width ?? 1;
      const made = R.pieces.drawing(root, el, (svg, groups) => {
        borders.push(...svg.querySelectorAll('path[stroke=border]'));
        svg.style.overflow = 'hidden'; // each layer too: the land goes on past the box
        for (const n of svg.querySelectorAll('[data-water]')) n.style.fill = R.paint(el.water);
        for (const n of svg.querySelectorAll('[data-night]')) { n.style.fill = R.paint((el.night || {}).color, NIGHT); n.style.fillOpacity = 1 - (1 - DARK) ** (1 / el._night.dusk.length); }
        for (const n of svg.querySelectorAll('path[fill=land]')) n.style.cssText = 'fill:' + land + ';stroke:' + border;
        for (const [id, own] of Object.entries(el._paint)) {
          for (const n of groups.get(id)[0].children) {
            if (n.matches('text')) n.style.cssText += ';fill:var(--ink);stroke:var(--bg);stroke-width:.22em;stroke-linejoin:round;paint-order:stroke';
            else if (own.fill) n.style.fill = R.paint(own.fill);
            if (n.matches('circle')) n.style.stroke = 'var(--bg)';
            if (own.stroke) n.style.stroke = R.paint(own.stroke);
          }
        }
      });
      if (!made) return {};
      const { groups, cuts } = made;
      for (const layers of cuts.values()) for (const own of layers) own.style.overflow = 'visible'; // it may leave the map
      if (el.edge !== 'cut') {
        const fade = (to) => 'linear-gradient(to ' + to + ', transparent, #000 5%, #000 95%, transparent)';
        // Two masks over a whole map are slow to draw, and do nothing to one that ends before the edge.
        const [, , w, h] = root.querySelector('svg').getAttribute('viewBox').split(' ').map(Number);
        const inside = (layer) => [...layer.querySelectorAll('path, circle, text')].every((n) => {
          const b = n.getBBox(), m = Math.max(12, width / 2); // its line and halo too
          return b.x - m > w * 0.05 && b.y - m > h * 0.05 && b.x + b.width + m < w * 0.95 && b.y + b.height + m < h * 0.95;
        });
        for (const layer of root.querySelectorAll('svg')) if (layer.style.overflow === 'hidden' && !inside(layer)) Object.assign(layer.style, { maskImage: fade('right') + ', ' + fade('bottom'), maskComposite: 'intersect' });
      }
      node.cuts = new Map([...cuts].map(([id, layers]) => [id, [layers]]));
      const steps = (el._steps || []).filter((s) => s.length).map(([id]) => {
        const g = groups.get(id)[0], dot = g.querySelector('circle');
        return { g, sky: g.querySelector('[data-weather]'), route: !!el._paint[id].stroke, at: dot && [[+dot.getAttribute('cx'), +dot.getAttribute('cy')]] };
      });
      const night = el._night && { ...el._night, drawn: [...root.querySelectorAll('[data-night]')] };
      const whens = Object.entries(el._when || {}).filter(([id]) => groups.has(id)).map(([id, at]) => ({ g: groups.get(id)[0], at }));
      const darken = (t) => {
        const q = clamp((t - night.at) / night.dur), [from, to] = night.suns;
        const high = R.night.heights(night, from.map((v, k) => v + (to[k] - v) * q));
        night.drawn.forEach((n, k) => n.setAttribute('d', R.night.path(night, high, night.dusk[k % night.dusk.length])));
      };
      const skies = [...groups.values()].flatMap(([g]) => [...g.querySelectorAll('[data-weather]')]).map((g) => { const inner = g.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'g')); return R.weather(inner, g.dataset.weather, (c) => R.paint(el._sky[c])); });
      // a point's weather grows from its place as a dot does; its own parts go on moving
      const risen = (g, sky, k) => {
        g.style.visibility = k != null && k <= 0 ? 'hidden' : '';
        for (const n of g.querySelectorAll('text')) n.style.opacity = k == null ? '' : String(clamp(k * 2 - 1));
        sky.firstChild.setAttribute('transform', `scale(${k ?? 1})`);
      };
      const whole = steps.reduce((n, s) => n + 1 + s.route, 0);
      return {
        parts: () => groups,
        update(st, t) {
          if (night) darken(t);
          for (const sky of skies) sky(t);
          for (const { g, at } of whens) g.style.opacity = String(clamp((t - at) / FADE));
          for (const n of borders) n.style.strokeWidth = R.tween.width(st, width);
          const unit = whole ? (+el.dur || 0) / whole : 0, ease = R.tween.ease(el.ease ?? 'in-out');
          let a = +el.start || 0;
          for (const { g, sky, route, at } of steps) {
            const each = unit * (1 + route), long = route ? each : Math.min(FADE, each);
            const q = long > 0 ? clamp((t - a) / long) : +(t >= a), p = q < 1 ? ease(q) : null;
            if (route) R.pieces.traced(g, p);
            else if (sky) risen(g, sky, p);
            else if (at) R.pieces.grown(g, p, at);
            else g.style.opacity = p == null ? '' : String(p);
            a += each;
          }
        },
      };
    },
  });
})();
