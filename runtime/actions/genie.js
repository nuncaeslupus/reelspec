// Genie: genie-out minimises an element into `to` (an element, pointer, point or region);
// genie-in runs it backwards. The action only sets st.warp = {name, k, to}: k = 0 at rest,
// 1 inside the target box; the warp below draws the element as 24 horizontal strips, each a
// clipped copy with its own transform. The strips nearest the target narrow and move first.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const N = 24, LAG = 0.5; // strips; how far the farthest strip trails the nearest
  const lerp = (a, b, q) => a + (b - a) * q;

  // genie owns its element's opacity: shown while it flies, hidden once inside the target
  function look(st, k, e, ctx) {
    st.opacity = k >= 1 ? 0 : 1;
    st.warp = k > 0 && k < 1 ? { name: 'genie', k, to: ctx.point(e, 'to').box } : null;
  }
  R.action('genie-in', { dur: 0.6, enter: true, ease: 'in-out', targets: ['to'], warp: true, apply: (st, p, e, ctx) => look(st, 1 - p, e, ctx) });
  R.action('genie-out', { dur: 0.6, ease: 'in-out', targets: ['to'], warp: true, apply: (st, p, e, ctx) => look(st, p, e, ctx) });

  // node: the element at this frame; S: its box this frame (design px, slides etc. applied).
  R.warp('genie', (node, S, st) => {
    const { k, to: T } = st.warp;
    const layer = document.createElement('div');
    layer.dataset.warp = 'genie';
    layer.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;will-change:transform;z-index:9999';
    const lw = node.offsetWidth, lh = node.offsetHeight, bh = lh / N;
    const down = T.y + T.h / 2 >= S.y + S.h / 2; // the target is below: the bottom leads
    const q = (d) => clamp(k * (1 + LAG) - LAG * (down ? 1 - d : d)); // d: 0 top .. 1 bottom
    // band edges move as one curve, so the strips stay joined; widths lead the move
    const edge = (j) => lerp(S.y + S.h * j / N, T.y + T.h * j / N, q(j / N) ** 2);
    const cx0 = S.x + S.w / 2, cx1 = T.x + T.w / 2;
    for (let i = 0; i < N; i++) {
      const narrow = clamp(1.5 * q((i + 0.5) / N)), top = edge(i), h = edge(i + 1) - top;
      const strip = document.createElement('div');
      strip.style.cssText = 'position:absolute;overflow:hidden;transform-origin:50% 0;left:' + S.x + 'px;top:'
        + (S.y + i * bh) + 'px;width:' + lw + 'px;height:' + bh + 'px;transform:translate('
        + (lerp(cx0, cx1, narrow) - cx0) + 'px,' + (top - S.y - S.h * i / N) + 'px) scale('
        + lerp(1, T.w / S.w, narrow) + ',' + h / (S.h / N) + ')';
      const copy = node.cloneNode(true);
      for (const n of [copy, ...copy.querySelectorAll('[data-el],[data-pointer],[data-tip]')]) {
        for (const a of ['data-el', 'data-pointer', 'data-tip']) n.removeAttribute(a);
      }
      Object.assign(copy.style, { left: '0px', top: -i * bh + 'px', transform: '', clipPath: R.cutout.clip(node), mask: R.cutout.of(node) });
      strip.appendChild(copy);
      layer.appendChild(strip);
    }
    return layer;
  });
})();
