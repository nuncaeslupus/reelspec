// What `filter` puts on any drawing and on what it holds, following its outline (fields:
// src/reelspec/paints.py): a border round it, a texture on it, light from one side, and the
// shadow it casts on the ground.
//
//   reelspec.finish.filter(node, f) -> CSS filter for `border`, `texture` and `volume`, or ''
//   reelspec.finish.ready() -> once the pictures of the textures are read
//   reelspec.finish.cast(items, states) draws the shadows, when every element is drawn; with no
//                              states it takes them away (measure() must not see them)
'use strict';
(() => {
  const R = window.reelspec, NS = 'http://www.w3.org/2000/svg', RAD = Math.PI / 180;
  const svgEl = (tag, attrs) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
  const colour = (c, node) => 'rgba(' + R.tween.rgba(R.tween.value(R.paint(c), '', node), node).map((v, i) => (i < 3 ? Math.round(v * 255) : v)).join(',') + ')';
  let defs = null, count = 0, waiting = [];
  function shared() {
    if (!defs || !defs.isConnected) {
      const svg = svgEl('svg', { 'aria-hidden': 'true' });
      svg.style.cssText = 'position:absolute;width:0;height:0';
      defs = svg.appendChild(svgEl('defs', {}));
      document.body.appendChild(svg);
    }
    return defs;
  }

  // The texture over the whole box, as a picture: a filter reads no canvas.
  function picture(spec, seed, w, h, node) {
    const k = Math.min(2, 2048 / Math.max(w, h)), sheet = Object.assign(document.createElement('canvas'), { width: Math.ceil(w * k), height: Math.ceil(h * k) });
    const g = sheet.getContext('2d');
    g.scale(k, k);
    R.texture.make(spec, seed, node).paint(g, w, h, 0);
    const read = Object.assign(new Image(), { src: sheet.toDataURL() }); // once read, a filter has it at once
    waiting.push(read.decode().catch(() => {}));
    const image = svgEl('feImage', { href: read.src, x: 0, y: 0, width: w, height: h, preserveAspectRatio: 'none', result: 'marks' });
    return image;
  }

  const made = new WeakMap(); // node -> {id, key, image}
  function filter(node, f) {
    const { border, texture, volume } = f, w = node.offsetWidth, h = node.offsetHeight;
    const wide = border ? border.width ?? 6 : 0, lit = typeof volume === 'number' ? { amount: volume } : volume || {};
    if (!(w > 0 && h > 0) || !(wide > 0 || texture || lit.amount > 0)) return '';
    const own = made.get(node) || { f: shared().appendChild(svgEl('filter', { id: 'rs-finish-' + ++count, filterUnits: 'userSpaceOnUse', primitiveUnits: 'userSpaceOnUse', 'color-interpolation-filters': 'sRGB' })) };
    if (!own.f.isConnected) shared().appendChild(own.f);
    made.set(node, own);
    const ring = wide ? colour(border.color ?? '#ffffff', node) : '', key = JSON.stringify([w, h, wide, ring, lit]);
    if (own.key === key) return 'url(#' + own.f.id + ')';
    own.key = key;
    const room = wide * 2 + Math.max(w, h) * 0.5, parts = [];
    for (const [k, v] of [['x', -room], ['y', -room], ['width', w + 2 * room], ['height', h + 2 * room]]) own.f.setAttribute(k, v);
    let last = 'SourceGraphic';
    const add = (tag, attrs, ...kids) => { const n = svgEl(tag, attrs); n.append(...kids); parts.push(n); return n; };
    if (texture) {
      own.image ??= picture(texture, texture.seed ?? 1, w, h, node);
      own.image.setAttribute('width', w); own.image.setAttribute('height', h);
      parts.push(own.image);
      add('feComposite', { in: 'marks', in2: last, operator: 'atop', result: last = 'made' });
    }
    if (lit.amount > 0) { // the outline, softened, is the height of a rounded body
      const deep = Math.min(w, h) * 0.07, from = lit.from ?? 225, sun = () => svgEl('feDistantLight', { azimuth: from, elevation: 50 });
      add('feGaussianBlur', { in: 'SourceAlpha', stdDeviation: deep, result: 'height' });
      add('feDiffuseLighting', { in: 'height', surfaceScale: deep * 1.6, diffuseConstant: 1.3, 'lighting-color': '#fff', result: 'lit' }, sun());
      // light 1 leaves the colour as it is: amount 0.5 takes half of the way to the dark
      add('feComposite', { in: 'lit', in2: last, operator: 'arithmetic', k1: lit.amount, k3: 1 - lit.amount, result: 'shaded' });
      add('feSpecularLighting', { in: 'height', surfaceScale: deep * 1.6, specularConstant: (lit.shine ?? 0.4) * lit.amount, specularExponent: 18, 'lighting-color': '#fff', result: 'gleam' }, sun());
      add('feComposite', { in: 'shaded', in2: 'gleam', operator: 'arithmetic', k2: 1, k3: 1, result: 'bright' });
      add('feComposite', { in: 'bright', in2: last, operator: 'in', result: last = 'round' });
    }
    if (wide) { // grown, then its corners rounded off
      add('feMorphology', { in: 'SourceAlpha', operator: 'dilate', radius: wide, result: 'grown' });
      add('feGaussianBlur', { in: 'grown', stdDeviation: wide * 0.4 });
      add('feComponentTransfer', { result: 'edge' }, svgEl('feFuncA', { type: 'linear', slope: Math.max(3, wide), intercept: 0.5 - Math.max(3, wide) / 2 }));
      add('feFlood', { 'flood-color': ring });
      add('feComposite', { in2: 'edge', operator: 'in', result: 'ring' });
      add('feMerge', {}, svgEl('feMergeNode', { in: 'ring' }), svgEl('feMergeNode', { in: last }));
    }
    own.f.replaceChildren(...parts);
    return 'url(#' + own.f.id + ')';
  }

  const ready = () => { const all = waiting; waiting = []; return Promise.all(all); };

  // Where its drawing ends below, in px of its box: what stands on the ground.
  function foot(node) {
    const svg = node.querySelector('svg');
    if (!svg || !svg.getBBox || node.querySelector('[data-el]')) return node.offsetHeight;
    const m = svg.getScreenCTM(), b = svg.getBBox();
    if (!m || !(node.offsetHeight > 0)) return node.offsetHeight;
    const y = new DOMPoint(b.x + b.width / 2, b.y + b.height).matrixTransform(m).matrixTransform(plane(node).inverse()).y;
    return Number.isFinite(y) ? Math.min(node.offsetHeight, y) : node.offsetHeight;
  }

  // From the px of an element to those of the page, however it and what it is in are turned.
  function plane(node) {
    const probe = svgEl('svg', { width: 1, height: 1 });
    probe.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px;margin:0;pointer-events:none';
    node.append(probe);
    const m = probe.getScreenCTM();
    probe.remove();
    return m ? DOMMatrix.fromMatrix(m).translate(-node.clientLeft, -node.clientTop) : new DOMMatrix();
  }

  const within = (v, a, b) => Math.max(a, Math.min(b, v));
  // How far a shadow leans to a side and how long it is, by where the light stands: {lean, length, amount}.
  function away(light, parent, x, y) {
    const at = light.node._lit;
    if (!at) return {};
    const l = new DOMPoint(at.x, at.y).matrixTransform(plane(light.node)).matrixTransform(plane(parent).inverse());
    const dx = x - l.x, up = y - l.y;
    if (up <= 0) return { amount: 0 }; // below the ground: it has set
    return { lean: within(dx / up, -4, 4), length: within(0.3 * Math.hypot(dx, up) / up, 0.3, 1.2), fade: within(up / 60, 0, 1) };
  }

  function cast(items, states) {
    for (const it of items) { it.cast?.remove(); it.cast = null; }
    if (!states) return;
    for (const it of items) {
      const st = states[it.j], said = st.props.filter && st.props.filter.shadow;
      if (!said || !(st.opacity > 0.001) || it.node.style.opacity === '0') continue;
      const node = it.node, parent = node.parentNode, left = node.offsetLeft, top = node.offsetTop;
      const ends = foot(node); // in every frame: a frame must not depend on those before it
      const x = left + node.offsetWidth / 2 + st.tx, y = top + node.offsetHeight / 2 + st.ty + (ends - node.offsetHeight / 2) * Math.abs(st.scale * st.sy);
      const who = it.el._held && items.find((o) => o.el.id === it.el._held.by); // in a hand: on the ground of who holds it
      const stand = who ? who.node.offsetTop + foot(who.node) + states[who.j].ty : y;
      const light = said.light && items.find((o) => o.el.id === said.light);
      const by = light ? away(light, parent, x, stand) : {}, lean = by.lean ?? said.lean ?? 0.6, length = by.length ?? said.length ?? 0.35;
      const amount = (said.amount ?? 0.35) * (by.amount ?? 1) * (by.fade ?? 1) * st.opacity;
      if (!(amount > 0)) continue;
      const copy = node.cloneNode(true), from = node.querySelectorAll('canvas');
      copy.querySelectorAll('canvas').forEach((c, i) => { if (from[i].width && from[i].height) c.getContext('2d').drawImage(from[i], 0, 0); });
      for (const n of [copy, ...copy.querySelectorAll('*')]) for (const a of ['id', 'data-el', 'data-pointer']) n.removeAttribute(a);
      Object.assign(copy.style, { position: 'absolute', left: left + 'px', top: top + 'px', width: node.offsetWidth + 'px', height: node.offsetHeight + 'px', margin: 0, opacity: 1, filter: 'none', mixBlendMode: 'normal', boxShadow: 'none', zIndex: '' });
      const layer = it.cast = document.createElement('div');
      layer.dataset.cast = '';
      layer.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;overflow:visible;pointer-events:none;transform-origin:0 0;' + (node.style.zIndex ? 'z-index:' + node.style.zIndex : '');
      // laid down towards us from the line it stands on
      layer.style.transform = `matrix(1,0,${-lean * length},${-length},${lean * length * stand},${stand * (1 + length)})`;
      layer.style.opacity = amount;
      layer.style.filter = flat(it, colour(said.color ?? '#000000', node)) + (said.soft === 0 ? '' : ' blur(' + (said.soft ?? 5) + 'px)');
      layer.append(copy);
      parent.insertBefore(layer, node);
    }
  }
  // One colour, whatever the colours of what is drawn.
  function flat(it, c) {
    if (!it.flat || !it.flat.isConnected) it.flat = shared().appendChild(svgEl('filter', { id: 'rs-cast-' + ++count, x: '-20%', y: '-20%', width: '140%', height: '140%', 'color-interpolation-filters': 'sRGB' }));
    if (it.flat._of !== c) {
      it.flat._of = c;
      it.flat.replaceChildren(svgEl('feFlood', { 'flood-color': c }), svgEl('feComposite', { in2: 'SourceAlpha', operator: 'in' }));
    }
    return 'url(#' + it.flat.id + ')';
  }

  R.finish = { filter, ready, cast, plane };
})();
