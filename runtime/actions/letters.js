// Text effects: an element drawn letter by letter while an action runs. An action pushes
// {name, k, n, e, s} on st.letters (k: 1 at rest .. 0 gone; n: linear progress; s: seconds
// since it started); canvas.js calls R.letters.draw(node, st) once the element is drawn.
// Its letters (and the bars and roots of a `math` element, [data-part]) are measured where
// layout put them, copied into one layer inside the node and moved there, and the node's
// own content is hidden (base.css [data-fx]). Nothing stays after the frame:
// R.letters.clear(node) before the next. Every number comes from n, s and rnd(letter), so a
// frame depends on t only.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp, rnd } = R.util;
  const TAU = 2 * Math.PI;
  const JOINED = new RegExp('[' + ['Arabic', 'Syriac', 'Nko', 'Mongolian', 'Devanagari', 'Bengali', 'Gurmukhi', 'Gujarati', 'Oriya', 'Tamil',
    'Telugu', 'Kannada', 'Malayalam', 'Sinhala', 'Thai', 'Lao', 'Tibetan', 'Myanmar', 'Khmer'].map((s) => '\\p{Script=' + s + '}').join('') + ']', 'u');
  const split = new Intl.Segmenter(undefined, { granularity: 'grapheme' });

  // Pieces of a text node, [start, end]: its letters, or whole words where letters join.
  function pieces(text) {
    if (JOINED.test(text)) return [...text.matchAll(/\S+/g)].map((m) => [m.index, m.index + m[0].length]);
    return [...split.segment(text)].filter((g) => g.segment.trim()).map((g) => [g.index, g.index + g.segment.length]);
  }

  // Runs fn with no transform on node or above it, so rects read as layout px (times the
  // zoom of anything scaled otherwise, given to fn).
  function flat(node, fn) {
    const saved = [];
    for (let a = node; a && a !== document.body; a = a.parentElement) {
      saved.push([a, a.style.transform]);
      a.style.transform = 'none';
    }
    const box = node.getBoundingClientRect(), zoom = node.offsetWidth ? box.width / node.offsetWidth : 1;
    try { return fn(box, zoom || 1); } finally { for (const [a, v] of saved) a.style.transform = v; }
  }

  // [{x, y, w, h, em, text, joined, css, font, line | part}] in node px, in reading order.
  function measure(node) {
    return flat(node, (o, z) => {
      const out = [], unread = R.reveal.hidden(), walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      const add = (r, more) => { if (r.width > 0 && r.height > 0) out.push({ x: (r.left - o.left) / z, y: (r.top - o.top) / z, w: r.width / z, h: r.height / z, ...more }); };
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        if (n.nodeType === 1) {
          if (n.dataset.part != null) add(n.getBoundingClientRect(), { part: n, em: parseFloat(getComputedStyle(n).fontSize), color: getComputedStyle(n).color });
          continue;
        }
        if (n.parentElement.closest('svg')) continue;
        const cs = getComputedStyle(n.parentElement), range = document.createRange();
        const gap = parseFloat(cs.letterSpacing) || 0, under = cs.paintOrder.startsWith('stroke'); // an outline, below the letters
        const css = 'font:' + cs.font + ';letter-spacing:0;text-transform:' + cs.textTransform + ';color:' + cs.color + ';' + (parseFloat(cs.webkitTextStrokeWidth) ? '-webkit-text-stroke:' + cs.webkitTextStrokeWidth + (under ? ' ' + cs.webkitTextStrokeColor + ';paint-order:stroke fill' : '') + ';' : '');
        for (const [a, b] of pieces(n.data)) {
          if (unread(n, a)) continue; // not read yet (reveal.js): it stays hidden
          range.setStart(n, a); range.setEnd(n, b);
          const r = range.getBoundingClientRect();
          add(gap ? new DOMRect(r.left, r.top, Math.max(1, r.width - gap * z), r.height) : r, { text: n.data.slice(a, b), joined: JOINED.test(n.data), css, font: cs.font, line: parseFloat(cs.webkitTextStrokeWidth) || 0, edge: under ? cs.webkitTextStrokeColor : null, color: cs.color, em: parseFloat(cs.fontSize) });
        }
      }
      return out;
    });
  }

  // How far letter i of n is gone (0 rest .. 1 gone) at gone share q, the last letters first:
  // `lag` is the share of the time the first one waits.
  const turn = (q, i, n, lag) => clamp((q - lag * (n > 1 ? 1 - i / (n - 1) : 0)) / (1 - lag));
  // 0 at both ends, 1 between 15% and 85%
  const bell = (p) => clamp(Math.min(p, 1 - p) / 0.15);
  function bounce(x) { // lands at 1 with two small bounces
    if (x < 0.55) return (x / 0.55) ** 2;
    if (x < 0.82) return 1 - 0.16 * (1 - ((x - 0.685) / 0.135) ** 2);
    return 1 - 0.04 * (1 - ((x - 0.91) / 0.09) ** 2);
  }
  // A letter like `ch` for its place: a digit for a digit, else a letter of its case.
  function other(ch, r) {
    const set = /\d/.test(ch) ? '0123456789' : /\p{Lu}/u.test(ch) ? 'ABCDEFGHKLMNPRSTUVXYZ' : /\p{L}/u.test(ch) ? 'abcdeghknopqrsuvxyz' : '#%&*+=?/';
    return set[Math.floor(r * set.length)];
  }

  // look(l, i, all, f): moves letter state l {x, y, rotate, scale, opacity, text} for effect f;
  // f.q: how gone the whole text is.
  const LOOKS = {
    scatter(l, i, all, f) {
      const u = turn(f.q, i, all.length, 0.55), d = (f.e.by != null ? f.e.by : 2.5 * l.em) * (0.5 + rnd(i * 7 + 1));
      const a = -0.6 * Math.PI + 1.2 * Math.PI * rnd(i * 7 + 2), m = u * u;
      l.x += Math.cos(a) * d * m; l.y += Math.sin(a) * d * m;
      l.rotate += (rnd(i * 7 + 3) - 0.5) * 540 * m; l.scale *= 1 - 0.7 * m; l.opacity *= 1 - m;
    },
    explode(l, i, all, f) {
      const b = f.box, cx = b.x + b.w / 2, cy = b.y + b.h / 2, by = f.e.by != null ? f.e.by : 4 * l.em;
      const out = 1 - (1 - f.q) ** 3; // fast at first, then slowing as it falls
      const nx = (l.x0 - cx) / (b.w / 2 || 1), ny = (l.y0 - cy) / (b.h / 2 || 1), a = TAU * rnd(i * 5 + 1);
      l.x += (nx * 1.1 + 0.5 * Math.cos(a)) * by * out;
      l.y += (ny * 0.5 + 0.9 * Math.sin(a)) * by * out + 0.9 * by * f.q * f.q;
      l.rotate += (rnd(i * 5 + 2) - 0.5) * 900 * out; l.scale *= 1 + (rnd(i * 5 + 3) - 0.35) * out;
      l.opacity *= 1 - clamp((f.q - 0.55) / 0.45);
    },
    scramble(l, i, all, f) {
      const n = all.length, at = Math.max(0, 0.65 * (n > 1 ? 1 - i / (n - 1) : 1) - 0.15 * rnd(i * 3 + 1));
      const u = clamp((f.q - at) / 0.35); // the first letters settle first and leave last
      if (u <= 0) return;
      if (u >= 1) { l.opacity = 0; return; }
      if (l.joined) { l.opacity *= 1 - u; return; } // no one letter stands for a word
      if (l.text) l.text = other(l.text, rnd(i * 31 + Math.floor(f.s * 16) * 17));
    },
    drop(l, i, all, f) {
      const by = f.e.by != null ? f.e.by : 2.5 * l.em;
      if (f.out) {
        const u = turn(f.q, all.length - 1 - i, all.length, 0.5);
        l.y += by * 1.4 * u * u; l.rotate += (rnd(i) - 0.5) * 160 * u * u; l.opacity *= 1 - clamp((u - 0.4) / 0.6);
      } else {
        const u = 1 - turn(f.q, i, all.length, 0.5);
        l.y -= by * (1 - bounce(u)); l.opacity *= clamp(6 * u);
      }
    },
    wave(l, i, all, f) {
      const by = f.e.by != null ? f.e.by : 0.3 * l.em;
      l.y -= by * bell(f.n) * Math.sin(TAU * (f.s * 1.4 - (l.x0 - f.box.x) / (7 * l.em)));
    },
    glitch() {}, // drawn below, as three offset copies cut in bands
    dust() {}, // drawn below, on a canvas
  };

  // One letter's copy at its state.
  function put(layer, l, color) {
    const n = l.part ? l.part.cloneNode(true) : document.createElement('span');
    if (!l.part) n.textContent = l.text;
    n.style.cssText += ';' + (l.css || '') + 'position:absolute;margin:0;left:' + l.left + 'px;top:' + l.top + 'px;height:' + l.h + 'px;'
      + (l.part ? 'width:' + l.w + 'px;font-size:' + l.em + 'px;color:' + l.color + ';' : 'width:' + l.w + 'px;line-height:' + l.h + 'px;white-space:pre;display:flex;justify-content:center;')
      + 'opacity:' + l.opacity + ';transform:translate(' + l.x + 'px,' + l.y + 'px) rotate(' + l.rotate + 'deg) scale(' + l.scale + ')';
    if (color) n.style.color = color;
    delete n.dataset.part;
    layer.appendChild(n);
  }

  // Three copies of the letters (two tinted, one true) in bands that jump sideways, 12 times a second.
  function glitch(layer, letters, f) {
    const b = f.box, amp = bell(f.n) * (f.e.by != null ? f.e.by : 0.12 * letters[0].em), step = Math.floor(f.s * 12), BANDS = 7;
    const calm = rnd(step * 3 + 5) < 0.3 ? 0.25 : 1; // some steps hold almost still
    for (const [side, color] of [[-1, '#ff2b5e'], [1, '#19d3ff'], [0, null]]) {
      for (let i = 0; i < BANDS; i++) {
        const band = document.createElement('div'), jump = rnd(step * 13 + i * 5) < 0.45 ? (rnd(step * 7 + i * 3) - 0.5) * 5 : 0;
        band.style.cssText = 'position:absolute;left:0;top:0;transform:translateX(' + amp * calm * (side + jump) + 'px)';
        // the band's own strip, in px from the node's corner
        const top = b.y + (i ? b.h * i / BANDS : -b.h), low = b.y + (i < BANDS - 1 ? b.h * (i + 1) / BANDS : 2 * b.h);
        band.style.clipPath = 'polygon(-9999px ' + top + 'px,9999px ' + top + 'px,9999px ' + low + 'px,-9999px ' + low + 'px)';
        for (const l of letters) put(band, l, color);
        layer.appendChild(band);
      }
    }
  }

  // The letters as grains that blow away from the left, up and to the right.
  const SHARPEST = 2, LARGEST = 16e6, FARTHEST = 1500; // canvas px a design px; canvas px in all; px a grain flies
  function dust(layer, letters, f) {
    const b = f.box, em = letters[0].em, by = Math.min(f.e.by != null ? f.e.by : 3 * em, FARTHEST);
    const left = Math.ceil(0.15 * by + em / 2), top = Math.ceil(0.8 * by + em / 2); // room for the grains' flight
    const w = Math.ceil(left + b.w + 1.65 * by + em / 2), h = Math.ceil(top + b.h + 0.2 * by + em / 2), x0 = b.x - left, y0 = b.y - top;
    const SHARP = Math.min(SHARPEST, Math.sqrt(LARGEST / (w * h)));
    const sheet = () => { const c = document.createElement('canvas'); c.width = Math.ceil(w * SHARP); c.height = Math.ceil(h * SHARP); return c; };
    const src = sheet(), g = src.getContext('2d', { willReadFrequently: true });
    for (const l of letters) {
      g.setTransform(SHARP, 0, 0, SHARP, 0, 0);
      g.globalAlpha = l.opacity;
      g.fillStyle = g.strokeStyle = l.color;
      const x = l.left + l.x - x0, y = l.top + l.y - y0;
      if (l.part) {
        const path = l.part.querySelector('path');
        if (!path) { g.fillRect(x, y, l.w, l.h); continue; }
        const [, , vw, vh] = l.part.querySelector('svg').getAttribute('viewBox').split(' ').map(Number);
        const p = new Path2D();
        p.addPath(new Path2D(path.getAttribute('d')), new DOMMatrix([l.w / vw, 0, 0, l.h / vh, x, y]));
        g.lineWidth = parseFloat(getComputedStyle(path).strokeWidth); g.lineCap = g.lineJoin = 'round';
        g.stroke(p);
        continue;
      }
      g.font = l.font; g.textBaseline = 'alphabetic'; g.textAlign = 'center';
      const t = g.measureText(l.text), rise = t.fontBoundingBoxAscent, fall = t.fontBoundingBoxDescent;
      const base = [l.text, x + l.w / 2, y + (l.h - rise - fall) / 2 + rise];
      if (l.line && l.edge) { g.strokeStyle = l.edge; g.lineWidth = l.line; g.lineJoin = 'round'; g.strokeText(...base); }
      g.fillText(...base);
      if (l.line && !l.edge) { g.lineWidth = l.line; g.strokeText(...base); }
    }
    const cell = Math.max(3, Math.round(em * SHARP / 26)), data = g.getImageData(0, 0, src.width, src.height).data;
    const out = sheet(), d = out.getContext('2d');
    d.drawImage(src, 0, 0);
    const loose = [];
    for (let cy = 0; cy < src.height; cy += cell) {
      for (let cx = 0; cx < src.width; cx += cell) {
        const mid = 4 * (Math.min(src.height - 1, cy + (cell >> 1)) * src.width + Math.min(src.width - 1, cx + (cell >> 1)));
        const r = rnd(cx * 0.731 + cy * 1.137), share = (cx / SHARP - left) / b.w;
        const u = clamp((f.q - 0.5 * clamp(share) - 0.12 * r) / 0.38);
        if (u <= 0) continue;
        d.clearRect(cx, cy, cell, cell);
        if (u < 1 && data[mid + 3] > 30) loose.push([cx, cy, u, r]);
      }
    }
    for (const [cx, cy, u, r] of loose) {
      const r2 = rnd(cx * 1.9 + cy * 0.37), far = by * SHARP * u * u, size = cell * (1 - 0.6 * u);
      d.globalAlpha = 1 - u * u;
      d.drawImage(src, cx, cy, cell, cell, cx + far * (0.5 + r) + 0.12 * far * Math.sin(TAU * (u + r2)), cy - far * (0.9 * r2 - 0.15), size, size);
    }
    out.style.cssText = 'position:absolute;left:' + x0 + 'px;top:' + y0 + 'px;width:' + out.width / SHARP + 'px;height:' + out.height / SHARP + 'px';
    layer.appendChild(out);
  }

  function clear(node) {
    if (node.dataset.fx == null) return;
    delete node.dataset.fx;
    node.querySelector(':scope > .fx').remove();
  }
  function draw(node, st) {
    const fx = (st.letters || []).filter((f) => f.k > 0);
    if (!fx.length || st.opacity <= 0) return;
    const letters = measure(node);
    if (!letters.length) return;
    const x = Math.min(...letters.map((l) => l.x)), y = Math.min(...letters.map((l) => l.y));
    const box = { x, y, w: Math.max(...letters.map((l) => l.x + l.w)) - x, h: Math.max(...letters.map((l) => l.y + l.h)) - y };
    const all = letters.map((l) => ({ ...l, left: l.x, top: l.y, x0: l.x + l.w / 2, y0: l.y + l.h / 2, x: 0, y: 0, rotate: 0, scale: 1, opacity: 1 }));
    for (const f of fx) {
      Object.assign(f, { q: 1 - f.k, box });
      all.forEach((l, i) => LOOKS[f.name](l, i, all, f));
    }
    const layer = document.createElement('div'), whole = fx.find((f) => f.name === 'dust') || fx.find((f) => f.name === 'glitch');
    layer.className = 'fx';
    layer.setAttribute('aria-hidden', 'true');
    layer.style.filter = node.firstElementChild ? node.firstElementChild.style.filter : ''; // a text's `shadow`
    if (whole) (whole.name === 'dust' ? dust : glitch)(layer, all, whole);
    else for (const l of all) if (l.opacity > 0) put(layer, l);
    node.dataset.fx = fx.some((f) => f.out != null) ? 'pair' : 'emphasis'; // reveal.js reads it
    node.appendChild(layer);
  }
  R.letters = { draw, clear };

  const push = (st, f) => { (st.letters = st.letters || []).push(f); };
  function pair(name, dur) {
    R.action(name + '-in', {
      dur, enter: true, ease: 'linear',
      apply(st, p, e, ctx, s) { if (p <= 0) st.opacity = 0; else if (p < 1) push(st, { name, k: p, n: p, e, s, out: false }); },
    });
    R.action(name + '-out', {
      dur, exit: true, ease: 'linear',
      apply(st, p, e, ctx, s) { if (p >= 1) st.opacity = 0; else if (p > 0) push(st, { name, k: 1 - p, n: p, e, s, out: true }); },
    });
  }
  pair('scatter', 1);
  pair('explode', 1);
  pair('scramble', 1);
  pair('drop', 1);
  pair('dust', 1.4);
  for (const [name, dur] of [['wave', 1.6], ['glitch', 0.8]]) {
    R.action(name, { dur, ease: 'linear', apply(st, p, e, ctx, s) { if (p > 0 && p < 1) push(st, { name, k: 1, n: p, e, s }); } });
  }
})();
