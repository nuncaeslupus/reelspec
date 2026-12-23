// drawspec diagrams (v0.7 R50; see elements_diagram.py): el._svg is drawspec's SVG, checked
// for embedding safety in Python; it is parsed as XML (never innerHTML) and script, foreign
// objects, event handlers and outside links are dropped again before it joins the page.
// Strokes are currentColor (--ink); text takes the board's fonts (mono -> --font-code, serif
// -> --font-heading, else --font-body). el._steps lists the data-id groups shown together;
// step k starts at start + k * dur / steps and fades in over FADE s (or the step, if shorter);
// an edge's solid paths also draw on. Every [data-id] match of an id is revealed (an edge's
// label is a second group).
// weight: bold (its strokes and sizes come in the SVG) sets the text semibold, outlined in
// the ground's colour (unseen on the ground, legible over footage in a .mov); each set of a
// venn (el._sets) takes a colour of SETS, its circle filled with a tint of it. parts() gives canvas.js the groups behind `<id>#<part>` targets.
// Size: the box given by `at` [x, y, w, h], else el._size (the SVG's aspect, at most 960 x 560).
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const FADE = 0.4; // s
  const EDGE = /->/;
  const SETS = ['var(--ac)', 'var(--ac2)', 'var(--n)', 'var(--s)'];

  function clean(svg) {
    for (const n of svg.querySelectorAll('script, foreignObject')) n.remove();
    for (const n of [svg, ...svg.querySelectorAll('*')]) {
      for (const a of [...n.attributes]) {
        const v = a.value.trim();
        if (/^on/i.test(a.name) || (/href$/i.test(a.name) && !v.startsWith('#'))) n.removeAttribute(a.name);
      }
    }
  }

  function font(text) {
    const f = text.getAttribute('font-family') || '';
    return /mono/i.test(f) ? 'var(--font-code)' : /serif/i.test(f) && !/sans/i.test(f) ? 'var(--font-heading)' : 'var(--font-body)';
  }

  R.element('diagram', {
    span: (el) => (+el.start || 0) + (+el.dur || 0),
    build(node, el) {
      const root = node.appendChild(document.createElement('div'));
      const boxed = el.at && el.at.length === 4, [w, h] = el._size || [960, 560];
      root.style.cssText = 'color:var(--ink);' + (boxed ? 'width:100%;height:100%' : 'width:' + w + 'px;height:' + h + 'px');
      if (!el._svg) return {};
      const doc = new DOMParser().parseFromString(el._svg, 'image/svg+xml');
      if (doc.documentElement.namespaceURI !== 'http://www.w3.org/2000/svg') return {};
      const svg = document.importNode(doc.documentElement, true);
      clean(svg); // before it joins the page
      root.appendChild(svg);
      svg.style.cssText = 'display:block;width:100%;height:100%;overflow:visible';
      for (const t of svg.querySelectorAll('text')) t.style.fontFamily = font(t);
      const groups = new Map();
      for (const g of svg.querySelectorAll('[data-id]')) {
        if (!groups.has(g.dataset.id)) groups.set(g.dataset.id, []);
        groups.get(g.dataset.id).push(g);
      }
      if (el.weight === 'bold') svg.style.filter = 'drop-shadow(0 0 3px var(--bg))'; // the lines' own outline
      if (el.weight === 'bold') for (const t of svg.querySelectorAll('text')) t.style.cssText += ';font-weight:600;paint-order:stroke;stroke:var(--bg);stroke-width:.22em;stroke-linejoin:round';
      (el._sets || []).forEach((id, k) => {
        for (const c of (groups.get(id) || []).flatMap((g) => [...g.querySelectorAll('ellipse, circle')])) {
          c.style.stroke = SETS[k];
          c.style.fill = 'color-mix(in srgb, ' + SETS[k] + ' 20%, transparent)';
        }
      });
      const steps = (el._steps || []).map((ids) => ids.flatMap((id) => (groups.get(id) || []).map((g) => ({ g, edge: EDGE.test(id) }))));
      const solid = (p) => !p.getAttribute('stroke-dasharray') && p.getAttribute('stroke') !== 'none';
      let lengths = null; // an edge path's length, measured on first use (needs the page)
      return {
        parts: () => groups,
        update(st, t) {
          const start = +el.start || 0, each = steps.length ? (+el.dur || 0) / steps.length : 0;
          const fade = Math.min(FADE, each);
          if (!lengths) lengths = new Map(steps.flat().filter((x) => x.edge).flatMap((x) => [...x.g.querySelectorAll('path')].filter(solid).map((p) => [p, p.getTotalLength()])));
          steps.forEach((step, k) => {
            const a = start + k * each, p = fade > 0 ? clamp((t - a) / fade) : +(t >= a);
            for (const { g, edge } of step) {
              g.style.opacity = String(p);
              if (!edge) continue;
              for (const path of g.querySelectorAll('path')) {
                const len = lengths.get(path);
                if (len == null) continue;
                path.style.strokeDasharray = p < 1 ? len + ' ' + len : '';
                path.style.strokeDashoffset = p < 1 ? String(len * (1 - p)) : '';
              }
            }
          });
        },
      };
    },
  });
})();
