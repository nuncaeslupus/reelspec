// The `math` element: fractions, exponents, roots, sums and brackets in the text's own font.
// maths.py reads the notation into nodes (props._math); this sets them out as inline boxes.
// Bars, roots and brackets are drawn, so they are as heavy as the letters in any font;
// they are [data-part], which the text effects (actions/letters.js) move like letters.
'use strict';
(() => {
  const R = window.reelspec;
  const SMALL = 0.62; // a script's size, of its base's
  // [viewBox w, h, path]: stretched to its box, its line's width kept
  const LINES = {
    '(': [10, 100, 'M9 2 C1 25 1 75 9 98'],
    ')': [10, 100, 'M1 2 C9 25 9 75 1 98'],
    '[': [10, 100, 'M9 3 H3 V97 H9'],
    ']': [10, 100, 'M1 3 H7 V97 H1'],
    root: [24, 100, 'M1 62 L6 55 L13 95 L23 3'],
  };

  function span(css, ...kids) {
    const e = document.createElement('span');
    e.style.cssText = css;
    e.append(...kids.filter(Boolean));
    return e;
  }
  function line(name, width, bold) {
    const [w, h, d] = LINES[name], e = span('position:relative;align-self:stretch;width:' + width + 'em;flex:none');
    e.dataset.part = '';
    e.innerHTML = '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" style="position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible">'
      + '<path d="' + d + '" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" style="stroke-width:' + bold + '"/></svg>';
    return e;
  }
  const bar = (css, bold) => { const e = span('display:block;box-sizing:border-box;height:' + bold + ';border-top:' + bold + ' solid;' + css); e.dataset.part = ''; return e; };
  // A sign the element's own font lacks comes from a fallback font, thin beside heavy
  // letters: found by its width, which then follows the generic family, and thickened.
  const pen = document.createElement('canvas').getContext('2d');
  function borrowed(ch, font) {
    const wide = ['serif', 'monospace', 'sans-serif'].map((g) => { pen.font = font + ', ' + g; return pen.measureText(ch).width; });
    return new Set(wide).size > 1;
  }
  // Whether a node is taller than a line of text.
  const tall = (n) => n && (['frac', 'big', 'root'].includes(n.k) || [n.a, n.up, n.down, ...(n.c || [])].some((x) => x && tall(x)));

  function draw(n, bold) {
    const go = (x) => draw(x, bold);
    switch (n.k) {
      case 'row': return span('white-space:nowrap', ...n.c.map(go));
      case 'text': return span(n.name ? 'margin-right:.16em' : '', n.s);
      case 'op': return span('margin:0 .24em', n.s);
      case 'frac': // equal rows, so the bar is at the middle whatever is above and below it
        return span('display:inline-grid;grid-template-rows:1fr auto 1fr;justify-items:center;vertical-align:middle;margin:0 .1em;line-height:1.12',
          span('align-self:end;padding:0 .18em', go(n.a)), bar('width:100%;margin:.05em 0', bold), span('align-self:start;padding:0 .18em', go(n.b)));
      case 'script': {
        const high = tall(n.a), up = n.up && go(n.up), down = n.down && go(n.down);
        const css = 'font-size:' + SMALL + 'em;line-height:1.1;';
        const both = up && down;
        const scripts = both || high
          ? span('display:inline-flex;flex-direction:column;justify-content:space-between;align-self:stretch;margin-left:.06em', span(css, up || '\u200b'), span(css, down || '\u200b'))
          : span(css + 'position:relative;margin-left:.06em;top:' + (up ? '-.62em' : '.32em'), up || down);
        return both || high ? span('display:inline-flex;align-items:center;vertical-align:middle', go(n.a), scripts) : span('', go(n.a), scripts);
      }
      case 'big': {
        const word = /^[a-z]/.test(n.s), css = 'font-size:.5em;line-height:1.1;';
        const sign = span('font-size:' + (word ? 1 : 1.45) + 'em;line-height:1;', n.s);
        if (!n.up && !n.down) return span('vertical-align:middle;margin:0 .12em', sign);
        if (n.s === '∫') return span('display:inline-flex;align-items:center;vertical-align:middle;margin:0 .1em', sign, span('display:inline-flex;flex-direction:column;justify-content:space-between;align-self:stretch', span(css, n.up && go(n.up)), span(css, n.down && go(n.down))));
        return span('display:inline-grid;grid-template-rows:1fr auto 1fr;justify-items:center;vertical-align:middle;margin:0 .12em',
          span(css + 'align-self:end;margin-bottom:.15em', n.up && go(n.up)), sign, span(css + 'align-self:start;margin-top:.15em', n.down && go(n.down)));
      }
      case 'root':
        return span('display:inline-flex;align-items:stretch;vertical-align:middle;margin:0 .06em',
          n.n && span('font-size:.45em;align-self:flex-start;margin-right:-.5em', go(n.n)), line('root', 0.5, bold),
          span('display:flex;flex-direction:column', bar('width:100%', bold), span('padding:.02em .1em 0 .08em', go(n.a))));
      case 'fence':
        if (!tall(n.a)) return span('', n.l, go(n.a), n.r);
        return span('display:inline-flex;align-items:center;vertical-align:middle;margin:0 .05em', line(n.l, 0.26, bold), span('padding:0 .08em', go(n.a)), line(n.r, 0.26, bold));
      default: throw new Error('unknown maths node ' + JSON.stringify(n.k));
    }
  }

  R.element('math', {
    build(node, el) {
      const x = document.createElement('div'), px = el.size || 48, weight = el.weight || 400;
      x.style.cssText = 'font-family:var(--font-' + (el.font || 'body') + ');font-size:' + px + 'px;font-weight:' + weight
        + ';line-height:1.25;white-space:nowrap;text-align:' + (el.align || 'left');
      x.style.color = R.paint(el.color, 'var(--ink)');
      x.dataset.read = '';
      x.dataset.whole = ''; // one text to the checks (canvas.js textScales)
      node.appendChild(x);
      const bold = Math.max(1.5, px * (el.stroke != null ? el.stroke : weight >= 600 ? 0.095 : 0.075)).toFixed(2) + 'px';
      let shown = null;
      return {
        update(st) {
          const next = JSON.stringify(st.props._math);
          if (next === shown) return;
          shown = next;
          x.replaceChildren(draw(st.props._math, bold));
          const cs = getComputedStyle(x), font = cs.fontWeight + ' 100px ' + cs.fontFamily.split(',')[0];
          for (const e of x.querySelectorAll('span')) {
            const only = e.childNodes.length === 1 && e.firstChild.nodeType === 3 && e.textContent;
            if (only && /[^\x00-\x7f\u200b]/.test(only) && [...only].some((c) => borrowed(c, font))) e.style.webkitTextStroke = (0.35 * parseFloat(bold) * parseFloat(getComputedStyle(e).fontSize) / px).toFixed(2) + 'px';
          }
        },
      };
    },
  });
})();
