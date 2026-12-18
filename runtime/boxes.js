// `box:<image>#<name>` targets (spec §5, v0.4): Python's resolve gives a scene
// _boxes[target] = {size: [w, h], box: [x, y, w, h], at: pointer of the asset drawing the
// image}. reelspec.boxRect(target, scene, sceneEl) -> the box in page px, scaled to where that
// image is drawn: its <img> content box, with object-fit and object-position applied.
'use strict';
(() => {
  const R = window.reelspec;
  const FIT = { contain: Math.min, cover: Math.max, none: () => 1, 'scale-down': (a, b) => Math.min(1, a, b) };

  function boxRect(target, scene, sceneEl) {
    const b = (scene._boxes || {})[target];
    if (!b) throw new Error('box target names nothing: ' + JSON.stringify(target));
    const src = b.at.split('/').slice(1).reduce((o, k) => o[k], scene).src;
    const img = [...sceneEl.querySelectorAll('img')].find((i) => i.getAttribute('src') === src);
    if (!img) throw new Error('box target image is not drawn: ' + JSON.stringify(target));
    const r = img.getBoundingClientRect(), cs = getComputedStyle(img);
    const z = r.width / img.offsetWidth; // on-screen scale of the img's own px
    const px = (side) => (parseFloat(cs['padding' + side]) + parseFloat(cs['border' + side + 'Width'])) * z;
    const cw = r.width - px('Left') - px('Right'), ch = r.height - px('Top') - px('Bottom');
    const nw = img.naturalWidth || b.size[0], nh = img.naturalHeight || b.size[1];
    const fit = FIT[cs.objectFit];
    const sx = fit ? fit(cw / nw, ch / nh) : cw / nw, sy = fit ? sx : ch / nh;
    const dw = nw * sx, dh = nh * sy;
    // object-position (computed as two lengths or percentages) places the picture's free space
    const [ox, oy = '50%'] = cs.objectPosition.split(' ');
    const off = (v, free) => (v.endsWith('%') ? free * parseFloat(v) / 100 : parseFloat(v) * z);
    const left = r.left + px('Left') + off(ox, cw - dw), top = r.top + px('Top') + off(oy, ch - dh);
    const kx = dw / b.size[0], ky = dh / b.size[1], [x, y, w, h] = b.box;
    return { left: left + x * kx, top: top + y * ky, width: w * kx, height: h * ky };
  }

  R.boxRect = boxRect;
})();
