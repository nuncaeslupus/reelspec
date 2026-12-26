// Text effects: an element drawn letter by letter while an action runs. An action pushes
// {name, k, n, e, s} on st.letters (k: 1 at rest .. 0 gone; n: linear progress; s: seconds
// since it started); canvas.js calls R.letters.draw(node, st) once the element is drawn.
// Its letters (and the bars and roots of a `math` element, [data-part]) are measured where
// layout put them, copied into one layer inside the node and moved there, and the node's
// own content is hidden (base.css [data-fx]).
// With `unit` on the entry (word, line, letter) an entrance or exit runs on each unit in turn:
// R.letters.byUnit pushes the action itself, applied here to a state of the unit's own.
// Nothing stays after the frame: R.letters.clear(node) before the next. Every number comes from
// n, s and rnd(letter), so a frame depends on t only.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp, rnd } = R.util;
  const TAU = 2 * Math.PI;
  const JOINED = new RegExp('[' + ['Arabic', 'Syriac', 'Nko', 'Mongolian', 'Devanagari', 'Bengali', 'Gurmukhi', 'Gujarati', 'Oriya', 'Tamil',
    'Telugu', 'Kannada', 'Malayalam', 'Sinhala', 'Thai', 'Lao', 'Tibetan', 'Myanmar', 'Khmer'].map((s) => '\\p{Script=' + s + '}').join('') + ']', 'u');
  const split = new Intl.Segmenter(undefined, { granularity: 'grapheme' });

  // Pieces of a text node, [start, end]: its letters, or whole words where letters join (cut at
  // `heads` too, the word starts, when given).
  function pieces(text, heads) {
    if (JOINED.test(text)) {
      return [...text.matchAll(/\S+/g)].flatMap((m) => {
        const end = m.index + m[0].length, cuts = [m.index, ...[...(heads || [])].filter((h) => h > m.index && h < end).sort((a, b) => a - b), end];
        return cuts.slice(1).map((to, i) => [cuts[i], to]);
      });
    }
    return [...split.segment(text)].filter((g) => g.segment.trim()).map((g) => [g.index, g.index + g.segment.length]);
  }

  // Where a word starts in text: after a space, and where a script written without spaces
  // (Chinese, Japanese, Thai) starts one.
  const UNSPACED = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}\p{Script=Lao}\p{Script=Khmer}\p{Script=Myanmar}]/u;
  const words = new Intl.Segmenter(undefined, { granularity: 'word' });
  function starts(text) {
    const at = new Set([...text.matchAll(/\s\S/g)].map((m) => m.index + 1));
    let before = false; // the word before is of such a script
    if (UNSPACED.test(text)) for (const w of words.segment(text)) {
      if (!w.isWordLike) continue;
      const now = UNSPACED.test(w.segment);
      if (now || before) at.add(w.index);
      before = now;
    }
    return at;
  }

  // Runs fn with no transform on node or above it, so rects read as layout px (times the
  // zoom of anything scaled otherwise, given to fn).
  // exact: a width that is only rounded is no zoom.
  function flat(node, fn, exact) {
    const saved = [];
    for (let a = node; a && a !== document.body; a = a.parentElement) {
      saved.push([a, a.style.transform]);
      a.style.transform = 'none';
    }
    const box = node.getBoundingClientRect(), zoom = !node.offsetWidth || (exact && Math.abs(box.width - node.offsetWidth) < 1) ? 1 : box.width / node.offsetWidth;
    try { return fn(box, zoom || 1); } finally { for (const [a, v] of saved) a.style.transform = v; }
  }

  // The colour of a gradient text at the middle of a letter's rect r: a copy of it has one.
  function shade(e, node, r, z) {
    if (e.dataset.word != null && e.style.color) return null; // a word of its own colour
    for (; e && e !== node; e = e.parentElement) {
      if (!e._gradient) continue;
      const o = e.getBoundingClientRect();
      return R.gradient.css(R.gradient.at(e._gradient, (r.left + r.width / 2 - o.left) / z, (r.top + r.height / 2 - o.top) / z));
    }
    return null;
  }

  // [{x, y, w, h, em, text, joined, css, font, line | part}] in node px, in reading order.
  // byWord: a word of joined letters is cut where words start, in a script without spaces.
  function measure(node, byWord, exact) {
    return flat(node, (o, z) => {
      let word = 0, open = false; // open: the text before ends inside a word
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
        const heads = starts(n.data);
        if (!open || /^\s/.test(n.data)) word += 1;
        if (n.data) open = /\S$/.test(n.data);
        for (const [a, b] of pieces(n.data, byWord ? heads : null)) {
          if (a > 0 && heads.has(a)) word += 1;
          if (unread(n, a)) continue; // not read yet (reveal.js): it stays hidden
          range.setStart(n, a); range.setEnd(n, b);
          const r = range.getBoundingClientRect(), color = shade(n.parentElement, node, r, z) || cs.color;
          add(gap ? new DOMRect(r.left, r.top, Math.max(1, r.width - gap * z), r.height) : r, { text: n.data.slice(a, b), word, at: [n, a, b], gap, joined: JOINED.test(n.data), css: color === cs.color ? css : css.replace('color:' + cs.color, 'color:' + color), font: cs.font, line: parseFloat(cs.webkitTextStrokeWidth) || 0, edge: under ? cs.webkitTextStrokeColor : null, color, em: parseFloat(cs.fontSize) });
        }
      }
      return out;
    }, exact);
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
      if (l.text) l.text = other(l.text, rnd((l.i ?? i) * 31 + Math.floor(f.s * 16) * 17));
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
    n.style.cssText += ';' + (l.run || l.css || '') + 'position:absolute;margin:0;left:' + l.left + 'px;top:' + l.top + 'px;height:' + l.h + 'px;'
      + (l.part ? 'width:' + l.w + 'px;font-size:' + l.em + 'px;color:' + l.color + ';' : 'width:' + l.w + 'px;line-height:' + (l.lead || l.h + 'px') + ';white-space:pre;display:flex;justify-content:' + (l.run ? 'flex-start' : 'center') + ';')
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

  // The letters in their units, in reading order: {l: letters, left, top, w, h, em, x0, y0} and
  // a state at rest, as a letter has.
  function grouped(all, unit) {
    const out = [];
    let last = null, line = 0, foot = 0;
    for (const l of all) {
      if (last && l.top + l.h / 2 > foot) line += 1;
      if (!last || l.top + l.h / 2 > foot) foot = l.top + l.h;
      const key = unit === 'letter' ? out.length : unit === 'line' ? line : l.word + '/' + line;
      if (!last || last.key !== key) out.push(last = { key, l: [] });
      last.l.push(l);
    }
    return out.map(({ l }) => {
      const left = Math.min(...l.map((q) => q.left)), top = Math.min(...l.map((q) => q.top));
      const w = Math.max(...l.map((q) => q.left + q.w)) - left, h = Math.max(...l.map((q) => q.top + q.h)) - top;
      return { l, left, top, w, h, em: l[0].em, x0: left + w / 2, y0: top + h / 2, x: 0, y: 0, rotate: 0, scale: 1, opacity: 1 };
    });
  }
  // Letters that stand still beside each other, as the runs of text they came from: drawn as one,
  // each falls on the same px as in the text at rest.
  const still = (l) => l.at && l.opacity === 1 && !l.x && !l.y && !l.rotate && l.scale === 1 && l.text === l.at[0].data.slice(l.at[1], l.at[2]);
  function runs(ls) {
    const out = [], spaced = (l) => l.css.replace('letter-spacing:0', 'letter-spacing:' + l.gap + 'px');
    for (const l of ls) {
      const q = out.at(-1);
      if (q && still(q) && still(l) && q.at[0] === l.at[0] && q.top === l.top && q.color === l.color && !q.at[0].data.slice(q.at[2], l.at[1]).trim()) {
        q.at = [q.at[0], q.at[1], l.at[2]];
        q.text = q.at[0].data.slice(q.at[1], q.at[2]);
        q.w = l.left + l.w - q.left;
        if (q.gap) q.run = spaced(q);
      } else out.push({ ...l, ...(l.gap && l.joined ? { run: spaced(l) } : {}) });
    }
    return out;
  }
  // Where a script runs right to left, the place of a letter, and the side a bracket or a comma
  // turns to, come from the whole text. So the letters ls that stand still are shown in a copy
  // of it, the rest of the copy hidden.
  const RTL = /[\p{Script=Hebrew}\p{Script=Arabic}\p{Script=Syriac}\p{Script=Thaana}\p{Script=Nko}\p{Script=Adlam}]/u;
  function within(node, ls) {
    const own = node.firstElementChild, copy = own.cloneNode(true), page = document.createElement('div');
    const nodes = (root) => { const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), all = []; while (w.nextNode()) all.push(w.currentNode); return all; };
    const copies = nodes(copy);
    nodes(own).forEach((n, i) => {
      const parts = [], hide = (from, to) => { if (to > from) { const h = document.createElement('span'); h.style.visibility = 'hidden'; h.textContent = n.data.slice(from, to); parts.push(h); } };
      let end = 0;
      for (const l of ls) if (l.at[0] === n) { hide(end, l.at[1]); parts.push(n.data.slice(l.at[1], l.at[2])); end = l.at[2]; }
      hide(end, n.data.length);
      copies[i].replaceWith(...parts);
    });
    copy.style.filter = ''; // its `shadow` is on the layer
    page.style.cssText = 'position:absolute;width:' + node.offsetWidth + 'px;height:' + node.offsetHeight + 'px';
    page.appendChild(copy);
    return page;
  }
  // How far unit i of n is in its own time, at n0 of the whole: each starts a little after the
  // one before, and the more there are the less they overlap.
  const own = (n0, i, n) => { const lag = n > 1 ? 1 - 2.5 / (n + 1.5) : 0; return clamp((n0 - lag * (n > 1 ? i / (n - 1) : 0)) / (1 - lag)); };
  // Draws the units of `all` as the entries fx leave them.
  function byGroup(node, layer, all, fx, box) {
    const rtl = RTL.test(node.textContent);
    const groups = grouped(all, fx[0].e.unit);
    groups.forEach((g, i) => {
      const st = { tx: 0, ty: 0, scale: 1, sx: 1, sy: 1, rotate: 0, opacity: 1, blur: 0, clip: '', mask: null, home: [g.w / 2, g.h / 2], props: {} };
      const at = { box: () => ({ x: 0, y: 0, w: g.w, h: g.h }), W: g.w, H: g.h };
      for (const f of fx) {
        if (f.name === 'scramble') g.l.forEach((l) => LOOKS.scramble(l, i, groups, f));
        else if (f.name !== 'unit') LOOKS[f.name](g, i, groups, Object.assign(f, { box }));
        else f.a.apply(st, f.go(own(f.n, i, groups.length)), f.e, at, f.s);
      }
      const opacity = g.opacity * st.opacity;
      if (opacity <= 0) return;
      const d = layer.appendChild(document.createElement('div'));
      d.style.cssText = 'position:absolute;left:' + g.left + 'px;top:' + g.top + 'px;width:' + g.w + 'px;height:' + g.h + 'px;opacity:' + opacity
        + ';transform:translate(' + (g.x + st.tx) + 'px,' + (g.y + st.ty) + 'px) ' + R.scaled(st, g.scale) + ' rotate(' + (g.rotate + st.rotate) + 'deg)'
        + (st.flip && st.flip.deg ? ' perspective(1400px) rotate' + (st.flip.axis === 'x' ? 'X' : 'Y') + '(' + st.flip.deg + 'deg)' : '')
        + ';filter:' + ((st.blur ? 'blur(' + st.blur + 'px)' : '') + (st.pixels ? ' ' + R.pixels(st.pixels) : '') || 'none') + ';clip-path:' + (st.clip || 'none');
      const rest = rtl ? g.l.filter(still) : [];
      if (rest.length) {
        const page = d.appendChild(within(node, rest));
        page.style.left = -g.left + 'px'; page.style.top = -g.top + 'px';
      }
      for (const l of runs(rtl ? g.l.filter((q) => !still(q)) : g.l)) if (l.opacity > 0) put(d, { ...l, left: l.left - g.left, top: l.top - g.top, lead: Math.round(l.h) + 'px' });
      R.mask(d, st.mask);
    });
  }

  function clear(node) {
    if (node.dataset.fx == null) return;
    delete node.dataset.fx;
    node.querySelector(':scope > .fx').remove();
  }
  function draw(node, st) {
    const fx = (st.letters || []).filter((f) => f.k > 0);
    if (!fx.length || st.opacity <= 0) return;
    const letters = measure(node, fx.some((f) => f.e.unit === 'word'), fx.some((f) => f.e.unit));
    if (!letters.length) return;
    const x = Math.min(...letters.map((l) => l.x)), y = Math.min(...letters.map((l) => l.y));
    const box = { x, y, w: Math.max(...letters.map((l) => l.x + l.w)) - x, h: Math.max(...letters.map((l) => l.y + l.h)) - y };
    const all = letters.map((l, i) => ({ ...l, i, left: l.x, top: l.y, x0: l.x + l.w / 2, y0: l.y + l.h / 2, x: 0, y: 0, rotate: 0, scale: 1, opacity: 1 }));
    const units = fx.filter((f) => f.name === 'unit' || (f.e.unit && f.e.unit !== 'letter'));
    for (const f of fx) {
      Object.assign(f, { q: 1 - f.k, box });
      if (!units.includes(f)) all.forEach((l, i) => LOOKS[f.name](l, i, all, f));
    }
    const layer = document.createElement('div'), whole = fx.find((f) => f.name === 'dust') || fx.find((f) => f.name === 'glitch');
    layer.className = 'fx';
    layer.setAttribute('aria-hidden', 'true');
    layer.style.filter = node.firstElementChild ? node.firstElementChild.style.filter : ''; // a text's `shadow`
    node.appendChild(layer); // before it is drawn: a mask reads the size of its unit
    if (whole) (whole.name === 'dust' ? dust : glitch)(layer, all, whole);
    else if (units.length) byGroup(node, layer, all, units, box);
    else for (const l of all) if (l.opacity > 0) put(layer, l);
    node.dataset.fx = fx.some((f) => f.out != null) ? 'pair' : 'emphasis'; // reveal.js reads it
  }
  // Entry e of action a, on each unit of a text in turn, at n (0..1) of its time; ease: its own.
  function byUnit(st, a, e, n, s, ease) {
    if (a.letters) { a.apply(st, ease(n), e, null, s); return; } // it draws letter by letter, or by unit, itself
    if (a.enter ? n <= 0 : n >= 1) st.opacity = 0; // gone as a whole, whatever each unit ends as
    else if (n > 0 && n < 1) (st.letters = st.letters || []).push({ name: 'unit', k: 1, n, e, s, a, go: ease, out: !a.enter });
  }
  R.letters = { draw, clear, byUnit };

  const push = (st, f) => { (st.letters = st.letters || []).push(f); };
  function pair(name, dur) {
    R.action(name + '-in', {
      dur, enter: true, ease: 'linear', letters: true,
      apply(st, p, e, ctx, s) { if (p <= 0) st.opacity = 0; else if (p < 1) push(st, { name, k: p, n: p, e, s, out: false }); },
    });
    R.action(name + '-out', {
      dur, exit: true, ease: 'linear', letters: true,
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
