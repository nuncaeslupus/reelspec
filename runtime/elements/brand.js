// The brand-logo element: the theme kit's logo (brand.logo, inlined by resolve as {src} or
// {svg}), contained in its box. Static, so a frame depends on t only.
'use strict';
(() => {
  const R = window.reelspec;
  R.element('brand-logo', {
    size: [240, 64],
    build(node, el) {
      const a = el.src;
      if (!a) throw new Error('brand-logo needs a theme with brand.logo');
      const d = document.createElement('div');
      d.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:hidden';
      if (a.svg) {
        d.innerHTML = a.svg; R.util.svgFit(d.querySelector('svg'), 'width:100%;height:100%;overflow:visible');
      } else {
        const i = new Image(); i.src = a.src;
        i.style.cssText = 'width:100%;height:100%;display:block;object-fit:contain';
        d.appendChild(i);
      }
      node.appendChild(d);
    },
  });
})();
