// drawspec diagrams (v0.7 R50; see elements_diagram.py): el._svg is drawspec's SVG, checked
// for embedding safety in Python; it is parsed as XML (never innerHTML) and script, foreign
// objects, event handlers and outside links are dropped again before it joins the page.
// Strokes are currentColor (--ink); text takes the board's fonts (mono -> --font-code, serif
// -> --font-heading, else --font-body). el._steps lists the data-id groups shown together;
// step k starts at start + k * dur / steps and fades in over FADE s (or the step, if shorter);
// an edge's solid paths also draw on. Every [data-id] match of an id is revealed (an edge's
// label is a second group).
// weight: bold (its strokes and sizes come in the SVG): bold text and edges with a soft shadow,
// closed shapes on a translucent fill, both in the ground's colour (unseen on the ground,
// legible over footage in a .mov); each set of a venn (el._sets) takes a colour of SETS, its
// circle filled with a tint of it. parts() gives canvas.js the groups behind `<id>#<part>` targets.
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
      const bold = el.weight === 'bold';
      if (bold) {
        for (const t of svg.querySelectorAll('text')) t.style.cssText += ';font-weight:700;filter:drop-shadow(0 0 .14em var(--bg))';
        for (const [id, gs] of groups) if (EDGE.test(id)) for (const g of gs) g.style.filter = 'drop-shadow(0 0 2px var(--bg))';
        // closed shapes get a translucent ground of their own, so the words in them read on any footage
        for (const c of svg.querySelectorAll('[data-id] :is(rect, ellipse, circle, polygon)[fill=none]')) c.style.fill = 'color-mix(in srgb, var(--bg) 60%, transparent)';
      }
      // a set's tint stays where its circle was; the lines go above every tint, none dimmed by another
      const OUTLINE = 'ellipse, circle, path, polygon'; // three sets; four, or a sketch's strokes
      const sets = (el._sets || []).map((id) => (groups.get(id) || []).find((g) => g.querySelector(OUTLINE)));
      let last = sets.filter(Boolean).pop();
      sets.forEach((g, k) => {
        if (!g) return;
        const line = g.cloneNode(false), shapes = [...g.querySelectorAll(OUTLINE)];
        for (const c of shapes) line.appendChild(c.cloneNode(false)).style.cssText = 'fill:none;stroke:' + SETS[k];
        for (const c of shapes) c.style.cssText = 'stroke:none;fill:none';
        shapes[0].style.cssText = 'stroke:none;fill:color-mix(in srgb, color-mix(in srgb, ' + SETS[k] + ' 55%, var(--bg)) 50%, transparent)';
        last.after(line); last = line;
        groups.get(g.dataset.id).push(line);
      });
      const steps = (el._steps || []).map((ids) => ids.flatMap((id) => (groups.get(id) || []).map((g) => ({ g, edge: EDGE.test(id) }))));
      const solid = (p) => !p.getAttribute('stroke-dasharray') && p.getAttribute('stroke') !== 'none';
      let lengths = null; // an edge path's length, measured on first use (needs the page)
      return {
        parts: () => groups,
        update(st, t) {
          const start = +el.start || 0, each = steps.length ? (+el.dur || 0) / steps.length : 0;
          const fade = Math.min(FADE, each), ease = el.ease != null ? R.tween.ease(el.ease) : null;
          if (!lengths) lengths = new Map(steps.flat().filter((x) => x.edge).flatMap((x) => [...x.g.querySelectorAll('path')].filter(solid).map((p) => [p, p.getTotalLength()])));
          steps.forEach((step, k) => {
            const a = start + k * each, q = fade > 0 ? clamp((t - a) / fade) : +(t >= a), p = ease ? ease(q) : q;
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
