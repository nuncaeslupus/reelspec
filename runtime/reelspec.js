// reelspec runtime page: draws a resolved storyboard as a pure function of time.
//
//   reelspec.anims(board) -> [seconds] each scene's animation time, without building anything
//   reelspec.load(board)  -> Promise<{scenes: [{id, start, dur, anim}], total}>
//   reelspec.seek(t)      -> void, synchronous: the frame at t seconds depends on t alone
//   reelspec.measure()    -> [{pointer, locale, box, shown?, needed, text, lines, fontPx, bold, color, bg, clipped?, scale?, shrunk?, missing?, clamped?}] per marked text node,
//                            then per canvas or overlay element {pointer, element: id|null, type, laid: flow|rel|false, frozen: [x, y, w, h],
//                            parent: pointer|null, safe, size: the design space [w, h], scrolls: a `scroll` moves its content, inner?: a container's
//                            content box, spill?: [x, y] px its content reaches past its box, ink?: [x, y, w, h] what it paints, at rest}
//                            (design px, frozen at load; spill and ink only on elements that are not containers)
//                            (scale: canvas and overlay text's smallest on-screen scale)
//   reelspec.scenes(), reelspec.now() -> the loaded scenes and the current t (for canvas.js)
//   reelspec.reads()      -> [{end, words, lines}] each scene's reading-paced reveal (reveal.js)
//
// Templates register with reelspec.define(name, {anim(s), build(s, el, ctx)}); build returns
// update(t) for the scene's local time. No wall clock, no requestAnimationFrame, no
// Math.random: a seeded rnd(i) stands in for randomness.
'use strict';
(() => {
  const TRANSITION = 0.5; // seconds a non-cut transition overlaps two scenes
  const HOLD = 1.5; // fallback hold for a scene without dur; reelspec.timeline passes every dur
  // defaults.loop: over the last scene's end a copy of the first scene, at its t = 0, fades in
  // and holds LOOP_HOLD s (over one frame at 15 fps), so the last frame is the first;
  // a board ending on one of FINAL_CARDS holds on it instead.
  const LOOP_HOLD = 0.1, FINAL_CARDS = ['title', 'outro'];
  const THEME_VARS = {
    bg: '--bg', panel: '--panel', ink: '--ink', dim: '--dim', accent: '--ac', accent2: '--ac2',
    userBubble: '--me', line: '--line', shadow: '--shadow', k: '--k', s: '--s', n: '--n',
  };

  const clamp = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => 1 - Math.pow(1 - clamp(x), 3);
  let motion = null; // the theme's motion profile (styles.js); null keeps the v0.1 curve
  const pr = (t, a, b) => (motion ? motion.pr(t, a, b) : ease((t - a) / (b - a)));
  const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
  const rnd = (i) => { const x = Math.sin(i * 9301 + 49297) * 233280; return x - Math.floor(x); };

  function hi(src, lang) {
    const h = esc(src);
    if (lang === 'sh') {
      return h.split('\n').map((l) => (l.startsWith('$ ') ? '<span class="p">$</span> ' + l.slice(2) : '<span class="c">' + l + '</span>')).join('\n');
    }
    if (lang === 'md') {
      return h.split('\n').map((l) => {
        if (/^\s*(&lt;!--|-->)/.test(l) || /^\s*```/.test(l)) return '<span class="c">' + l + '</span>';
        if (/^#{1,6} /.test(l)) return '<span class="p"><b>' + l + '</b></span>';
        l = l.replace(/\*\*([^*]+)\*\*/g, '<span class="n"><b>$1</b></span>').replace(/\|/g, '<span class="c">|</span>');
        return l.replace(/^(\s*[a-z_0-9]+:)/, '<span class="k">$1</span>');
      }).join('\n');
    }
    return h.replace(/("(?:[^"\\]|\\.)*")(\s*:)?|\b(-?\d+(?:\.\d+)?|true|false|null)\b|(#[^\n]*|\/\/[^\n]*)/g,
      (m, str, colon, num, com) => (str ? (colon ? '<span class="k">' + str + '</span>' + colon : '<span class="s">' + str + '</span>')
        : num ? '<span class="n">' + num + '</span>' : '<span class="c">' + com + '</span>'));
  }

  // A copy of an element as it is now, for an effect that draws it more than once: what its
  // canvases show too, which a clone leaves out, and none of the names it is found by.
  function twin(node) {
    const copy = node.cloneNode(true), shown = node.querySelectorAll('canvas');
    copy.querySelectorAll('canvas').forEach((c, i) => { if (shown[i].width && shown[i].height) c.getContext('2d').drawImage(shown[i], 0, 0); });
    for (const n of [copy, ...copy.querySelectorAll('[data-el],[data-pointer],[data-tip]')]) {
      for (const a of ['data-el', 'data-pointer', 'data-tip']) n.removeAttribute(a);
    }
    return copy;
  }
  // Keep an inline <svg> to itself: in one page, two drawings may each have a gradient `g` or a
  // class `a`, and the page would give both the first one's (or none, when that one is hidden).
  // What a drawing refers to gets a name of its own, from what it says and how many say the same.
  const INNER = 'linearGradient, radialGradient, pattern, clipPath, mask, filter, marker, symbol, defs *';
  const drawings = new Map();
  function apart(g) {
    const named = new Set([...g.querySelectorAll(INNER)].map((n) => n.id).filter(Boolean)), styles = g.querySelectorAll('style');
    if (!named.size && !styles.length) return;
    let hash = 7;
    for (const c of g.outerHTML) hash = (hash * 31 + c.charCodeAt(0)) % 2147483647;
    const nth = (drawings.get(hash) || 0) + 1, own = '_r' + hash.toString(36) + '-' + nth + '-';
    drawings.set(hash, nth);
    const urls = (v) => v.replace(/url\((\s*["']?)#([^"')]+)(["']?\s*)\)/g, (all, a, id, b) => (named.has(id.trim()) ? 'url(' + a + '#' + own + id.trim() + b + ')' : all));
    for (const n of [g, ...g.querySelectorAll('*')]) {
      for (const a of [...n.attributes]) {
        if (a.value.includes('url(')) a.value = urls(a.value);
        else if ((a.name === 'href' || a.name === 'xlink:href') && a.value[0] === '#' && named.has(a.value.slice(1))) a.value = '#' + own + a.value.slice(1);
      }
      if (named.has(n.id) && n.matches(INNER)) { n.dataset.named = n.id; n.id = own + n.id; } // `along` finds it by its name
    }
    if (!styles.length) return;
    // Each rule asks for the mark of this drawing too, on the element that it styles: so it holds
    // in a copy that a <use> shows, and weighs what it did.
    const mark = ':where([data-own="' + own + '"])';
    for (const n of [g, ...g.querySelectorAll('*')]) n.dataset.own = own;
    g.dataset.top = own;
    const mine = (sel) => sel.replace(/\\.|#((?:\\[0-9a-f]{1,6}\s?|\\.|[\w-]|[^\0-\x7f])+)|\[\s*id\s*([~|^$*]?=[^\]]*)\]|:root\b/gi, (all, id, is) => {
      if (id) return named.has(plain(id)) ? '#' + CSS.escape(own + plain(id)) : all;
      return is ? ':is(' + all + ',[data-named' + is + '])' : all[0] === ':' ? '[data-top="' + own + '"]' : all;
    });
    const ask = (css) => rules(css).map(([head, body]) => {
      if (body == null) return head;
      if (/^\s*@(media|supports|layer|container|scope|starting-style)\b/i.test(head)) return mine(head) + '{' + ask(body) + '}';
      if (/^\s*@/.test(head)) return head + '{' + body + '}';
      const all = split(mine(head), ','), inner = body.replace(/(?<=^|[{};])[^{};]+(?=\{)/g, mine); // the rules within it
      if (!all.every((c) => /\||^\s*[>+~]/.test(c) || CSS.supports('selector(' + c + ')'))) return ''; // the browser drops it whole
      return all.map((c) => (/::|^\s*[>+~]/.test(c) ? c : ':is(' + c + ')' + mark)).join(',') + '{' + inner + '}';
    }).join('\n');
    for (const n of styles) n.textContent = urls(ask(n.textContent));
  }
  // What an escaped name in a selector says.
  const plain = (id) => id.replace(/\\(?:([0-9a-f]{1,6})\s?|(.))/gi, (all, hex, c) => (hex ? String.fromCodePoint(Math.min(parseInt(hex, 16), 0x10ffff)) : c));
  // The bits of a style sheet: a comment, a text, an address, an escaped letter, else a letter.
  function* bits(css) {
    const past = (end, from) => { const i = css.indexOf(end, from); return i < 0 ? css.length : i + end.length; };
    for (let i = 0, to; i < css.length; i = to) {
      const c = css[i];
      to = i + 1;
      if (c === '\\') to = i + 2;
      else if (c === '/' && css[i + 1] === '*') to = past('*/', i + 2);
      else if (c === '<' && css.startsWith('<!--', i)) to = i + 4;
      else if (c === '-' && css.startsWith('-->', i)) to = i + 3;
      else if (c === '"' || c === "'") {
        let k = i + 1;
        while (k < css.length && css[k] !== c) k += css[k] === '\\' ? 2 : 1;
        if (k < css.length) to = k + 1;
      } else if ((c === 'u' || c === 'U') && /^url\(\s*[^"')\s]/i.test(css.slice(i, i + 40))) to = past(')', i);
      yield css.slice(i, to);
    }
  }
  // A style sheet as [what stands before the braces, what is in them], or [an `@import`;].
  function rules(css) {
    const out = [];
    let head = '', body = null, deep = 0;
    for (const bit of bits(css)) {
      if (body == null && (bit === '<!--' || bit === '-->')) continue;
      if (bit.startsWith('/*')) { if (body != null) body += ' '; continue; }
      if (bit === '{' && deep++ === 0) { body = ''; continue; }
      if (bit === '}' && (deep = Math.max(0, deep - 1)) === 0) { if (body != null) out.push([head, body]); head = ''; body = null; continue; }
      if (body != null) body += bit; else head += bit;
      if (bit === ';' && body == null) { out.push([head]); head = ''; }
    }
    if (body != null) out.push([head, body]); // never closed: as the browser closes it
    return out;
  }
  // `text` cut at each `at` that is in no brackets and no quotes.
  function split(text, at) {
    const out = [''];
    let deep = 0;
    for (const bit of bits(text)) {
      if (bit === '(' || bit === '[') deep++;
      if (bit === ')' || bit === ']') deep--;
      if (bit === at && !deep) out.push(''); else out[out.length - 1] += bit;
    }
    return out;
  }
  // Let an inline <svg> scale to its box: keep its drawing area as a viewBox, drop its fixed size.
  function svgFit(g, css) {
    if (!g) return;
    apart(g);
    const w = parseFloat(g.getAttribute('width')), h = parseFloat(g.getAttribute('height'));
    if (!g.getAttribute('viewBox') && w > 0 && h > 0) g.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    g.removeAttribute('width'); g.removeAttribute('height'); g.style.cssText = css;
  }

  // A resolved asset: {html} | {svg} | {text} | {src: data URL}.
  function res(r, w, h) {
    const d = document.createElement('div'); d.className = 'result'; d.style.width = w + 'px'; d.style.height = h + 'px';
    if (!r) return d;
    if (r.svg) {
      d.innerHTML = r.svg; svgFit(d.querySelector('svg'), 'width:100%;height:100%;padding:16px;color:#111');
    } else if (r.text) {
      const x = document.createElement('pre'); x.textContent = r.text.replace(/\s+$/, '');
      x.style.cssText = 'color:#111;font-size:13px;line-height:1.15;padding:10px'; d.appendChild(x);
    } else if (r.src) {
      const i = new Image(); i.src = r.src; i.style.padding = '14px'; d.appendChild(i);
    } else {
      const x = document.createElement('div'); x.className = 'htm'; x.innerHTML = r.html || ''; d.appendChild(x);
    }
    return d;
  }

  function codePanel(txt, lang, title, w, h) {
    const p = document.createElement('div'); p.className = 'panel'; p.style.width = w + 'px'; if (h) p.style.height = h + 'px';
    p.innerHTML = '<div class="bar"><i class="dot"></i><i class="dot"></i><i class="dot"></i><span style="margin-left:8px">' + esc(title || '') + '</span></div>';
    const pre = document.createElement('pre'); if (lang === 'md') pre.style.whiteSpace = 'pre-wrap';
    p.appendChild(pre); p._pre = pre; p._lines = hi(txt || '', lang).split('\n');
    return p;
  }

  // An element holding storyboard text; `pointer` names the field so measure() can report it.
  // Board text is always set as text: HTML reaches the page only through an {html} asset.
  function node(tag, cls, text, pointer) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (pointer) e.dataset.pointer = pointer;
    return e;
  }
  // A block of text a viewer reads: revealed as it is read under pace: reveal (reveal.js).
  const read = (e) => { e.dataset.read = ''; return e; };
  const heading = (s, el, ctx) => (s.title ? el.appendChild(read(node('h2', '', s.title, ctx.ptr + '/title'))) : null);
  const caption = (s, el, ctx) => (s.caption ? el.appendChild(read(node('div', 'cap', s.caption, ctx.ptr + '/caption'))) : null);

  const templates = {};
  let state = { board: null, scenes: [], total: 0, t: 0 };

  // Templates' secondary text (.sub, .url) is drawn in `dim`; where a kit's dim fails WCAG AA
  // (4.5:1) on its solid bg, the kit's highest-contrast ink of ink, dim and accent instead
  // (--dim-text). null when dim passes or bg is no plain colour, so most themes draw as before.
  function quietInk(theme) {
    if (!theme.bg || !theme.dim || /gradient|url\(/.test(theme.bg)) return null;
    const lum = (c) => {
      const l = c.slice(0, 3).map((v) => (v /= 255, v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)));
      return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
    };
    const bg = rgba(theme.bg);
    if (!bg || bg[3] < 1) return null;
    const ratio = (css) => {
      const c = rgba(css);
      if (!c || c[3] < 1) return 0;
      const [a, b] = [lum(c), lum(bg)].sort((x, y) => y - x);
      return (a + 0.05) / (b + 0.05);
    };
    if (ratio(theme.dim) >= 4.5) return null;
    return ['ink', 'dim', 'accent'].filter((k) => theme[k]).reduce((best, k) => (ratio(theme[k]) > ratio(best) ? theme[k] : best), theme.dim);
  }

  // Display serifs whose currency signs do not read at a glance: big numbers take the body font.
  const FIGURELESS = /playfair[- ]display/i; // as named, or as embedded (reelspec-heading-...)
  // A theme's colours, radius and fonts as CSS variables on `style` (the page's, or a scene's).
  function themeVars(style, theme) {
    for (const [k, v] of Object.entries(THEME_VARS)) if (theme[k]) style.setProperty(v, theme[k]);
    // On a palette's brand-coloured ground (look.py) an accent may be any lightness, the text
    // colour included, so what sits on it is black or white by contrast; else each rule's own.
    // a switch: empty on a brand ground, else unset, which voids a value that starts with it
    style.setProperty('--brand-ground', theme.brandGround ? ' ' : 'initial');
    for (const [name, fill] of [['--on-ac', theme.accent], ['--on-ac2', theme.accent2]]) {
      style.setProperty(name, theme.brandGround && fill ? 'oklch(from ' + fill + ' clamp(0, (0.57 - l) * 1000, 1) 0 0)' : 'initial');
    }
    if (theme.radius != null) style.setProperty('--radius', theme.radius + 'px');
    style.removeProperty('--dim-text');
    const quiet = quietInk(theme);
    if (quiet) style.setProperty('--dim-text', quiet);
    const fonts = theme.fonts || {};
    for (const k of ['heading', 'body', 'ui', 'code']) {
      if (fonts[k]) style.setProperty('--font-' + k, '"' + fonts[k] + '", "Colour emoji", ' + (k === 'code' ? 'monospace' : 'sans-serif'));
    }
    if (fonts.heading) style.setProperty('--font-figures', FIGURELESS.test(fonts.heading) ? 'var(--font-body)' : 'var(--font-heading)');
    if (theme.type_scale != null) style.setProperty('--type-scale', theme.type_scale); // type part (typesets.py)
    for (const [k, w] of Object.entries(theme.type_weights || {})) style.setProperty('--weight-' + k, w);
  }

  function applyTheme(board) {
    const theme = board.theme || {};
    motion = window.reelspec.styles ? window.reelspec.styles.apply(theme) : null;
    themeVars(document.documentElement.style, theme);
    const desc = (f) => (f.weight ? ';font-weight:' + f.weight : '') + (f.style ? ';font-style:' + f.style : '') + (f.range ? ';unicode-range:' + f.range : '');
    const faces = (board._fonts || []).map((f) => '@font-face{font-family:"' + f.family + '";src:url(' + f.src + ')' + desc(f) + '}').join('\n');
    let style = document.getElementById('reelspec-fonts');
    if (!style) { style = document.createElement('style'); style.id = 'reelspec-fonts'; document.head.appendChild(style); }
    style.textContent = faces;
  }

  // The faces that a board's maths is drawn with. `math` measures its signs as it is built,
  // and `fonts.ready` does not wait for a face that nothing on the page uses yet.
  async function mathFonts(board) {
    let signs = '';
    const look = (x) => {
      if (!x || typeof x !== 'object') return;
      for (const [k, v] of Object.entries(x)) { if (k === '_math') signs += JSON.stringify(v); else look(v); }
    };
    look(board.scenes);
    if (!signs) return;
    const fonts = new Set((board._fonts || []).map((f) => (f.style || 'normal') + ' ' + String(f.weight || 400).split(' ')[0] + ' 16px "' + f.family + '"'));
    await Promise.all([...fonts].map((f) => document.fonts.load(f, signs).catch(() => {})));
  }

  async function settle(root) {
    await document.fonts.ready;
    await Promise.all([...root.querySelectorAll('img')].map((i) => i.decode().catch(() => {})));
    await document.fonts.ready;
  }

  // Trim each drawing's canvas to what is drawn, and fit text results to their frame.
  function fitResults(root) {
    root.querySelectorAll('.result > svg').forEach((g) => {
      try {
        const b = g.getBBox();
        if (b.width > 0 && b.height > 0) {
          const m = Math.max(b.width, b.height) * 0.04;
          g.setAttribute('viewBox', [b.x - m, b.y - m, b.width + 2 * m, b.height + 2 * m].join(' '));
        }
      } catch (e) { /* not rendered: keep the drawing's own viewBox */ }
    });
    root.querySelectorAll('.result > pre').forEach((x) => {
      const d = x.parentElement, f = parseFloat(x.style.fontSize);
      const k = Math.min((d.clientWidth - 8) / x.scrollWidth, (d.clientHeight - 8) / x.scrollHeight);
      if (isFinite(k) && k > 0) x.style.fontSize = (f * k) + 'px';
    });
  }

  function templateOf(scene, i) {
    const name = Object.keys(templates).find((k) => k in scene);
    if (!name) throw new Error('scene ' + i + ': no known template in ' + JSON.stringify(Object.keys(scene)));
    return name;
  }

  // A scene's animation seconds: its template's, or its overlay timeline's when later.
  const animOf = (scene, name) => Math.max(templates[name].anim(scene[name]), window.reelspec.overlayAnim(scene));
  const anims = (board) => board.scenes.map((scene, i) => animOf(scene, templateOf(scene, i)));

  async function load(board) {
    drawings.clear();
    const root = document.getElementById('root');
    root.innerHTML = '';
    applyTheme(board);
    window.reelspec.clips = board._media || {}; // video frames by cache key (media.py)
    window.reelspec.icons = board._icons || {}; // name -> [[tag, attrs], ...] (icons.py)
    const W = window.innerWidth, H = window.innerHeight, Z = window.reelspec.scale.of(W, H);
    const defaults = board.defaults || {};
    const scenes = [];
    let end = 0;
    board.scenes.forEach((scene, i) => {
      const name = templateOf(scene, i);
      const tpl = templates[name], s = scene[name];
      const anim = animOf(scene, name);
      const dur = scene.dur != null ? scene.dur : anim + HOLD;
      const kind = i === 0 ? 'cut' : (scene.transition || defaults.transition || 'fade');
      const tr = kind === 'cut' ? 0 : Math.min(TRANSITION, dur / 2, i ? scenes[i - 1].dur / 2 : 0);
      const start = Math.max(0, end - tr);
      const el = document.createElement('div'); el.className = 'scene'; root.appendChild(el);
      if (scene.theme) themeVars(el.style, { ...board.theme, ...scene.theme }); // its look (look.py)
      // a template scene is laid out in 1280x720-sized px and zoomed to the page (scale.js)
      const zoom = name === 'canvas' ? 1 : Z;
      if (zoom !== 1) el.style.zoom = zoom;
      scenes.push({ id: scene.id || 'scene' + (i + 1), name, scene, s, el, start, dur, anim, kind, tr, zoom, ptr: '/scenes/' + i + '/' + name });
      end = start + dur;
    });
    const last = scenes[scenes.length - 1];
    let loop = null;
    if (defaults.loop && !FINAL_CARDS.includes(last.name)) {
      const el = document.createElement('div'); el.className = 'scene'; root.appendChild(el);
      if (scenes[0].scene.theme) themeVars(el.style, { ...board.theme, ...scenes[0].scene.theme });
      if (scenes[0].zoom !== 1) el.style.zoom = scenes[0].zoom;
      const tr = Math.max(0, Math.min(TRANSITION, (last.dur - LOOP_HOLD) / 2, scenes[0].dur / 2));
      loop = { ...scenes[0], el, tr, start: Math.max(last.start, end - LOOP_HOLD - tr) };
    }
    await mathFonts(board);
    await settle(root); // fonts first, so builders that read layout see final metrics
    const builds = [...scenes.map((sc, i) => [sc, i]), ...(loop ? [[loop, 0]] : [])];
    for (const [sc, i] of builds) {
      const z = sc.zoom, safe = board._safe && z !== 1 ? board._safe.map((v) => v / z) : board._safe;
      const ctx = { W: W / z, H: H / z, zoom: z, dur: sc.dur, pace: window.reelspec.reveal.pace(board, sc.scene), wpm: (board.defaults || {}).pace_wpm || 220, title: board.title, ptr: sc.ptr, scene: sc.scene, scenePtr: '/scenes/' + i, settle: Math.max(sc.dur, sc.anim), safe, design: board._design, fontMin: board._fontMin || 0 };
      if (sc.name !== 'canvas') window.reelspec.scale.pad(sc.el, ctx); // centre in the safe area
      const upd = templates[sc.name].build(sc.s, sc.el, ctx);
      sc.upd = sc.scene.overlays && sc.name !== 'canvas' ? window.reelspec.overlay(upd, sc.el, ctx) : upd;
    }
    window.reelspec.i18n.text(root, board); // lang, RTL dir, script fallbacks
    await settle(root);
    fitResults(root);
    for (const [sc] of builds) if (sc.upd.layout) sc.upd.layout(); // geometry read once, before any seek
    for (const [sc] of builds) {
      if ((sc.scene.fit || defaults.fit) !== 'shrink') continue;
      atRest(sc, (scales) => window.reelspec.i18n.shrink(sc.el, board, scales, pageScale(sc, scales)));
      if (sc.upd.layout) sc.upd.layout();
    }
    for (const [sc] of builds) sc.plan = window.reelspec.reveal.plan(sc, board); // reading pace
    await window.reelspec.bg.mount(board, builds.map(([sc]) => sc), end);
    await window.reelspec.finish.ready();
    state = { board, scenes, loop, total: end, t: 0 };
    seek(0);
    return { scenes: scenes.map((sc) => ({ id: sc.id, start: sc.start, dur: sc.dur, anim: sc.anim })), total: end };
  }

  // How a scene looks while a transition of `kind` is at eased progress e (0..1).
  function transitionStyle(kind, e, incoming, W, H, zoom = 1) {
    const p = incoming ? e : 1 - e; // visibility share of this scene
    switch (kind) {
      case 'fade': return { opacity: p, transform: '', clip: '' };
      case 'slide': return { opacity: 1, transform: 'translateX(' + (incoming ? (1 - e) * W : -e * W) + 'px)', clip: '' };
      case 'zoom': return { opacity: p, transform: 'scale(' + (incoming ? 0.92 + 0.08 * e : 1 + 0.08 * e) + ')', clip: '' };
      case 'wipe': return { opacity: 1, transform: '', clip: incoming ? 'inset(0 ' + (1 - e) * 100 + '% 0 0)' : 'inset(0 0 0 ' + e * 100 + '%)' };
      default: {
        const more = window.reelspec.styles && window.reelspec.styles.transitions[kind];
        return more ? more(e, incoming, W, H, zoom) : { opacity: 1, transform: '', clip: '' };
      }
    }
  }

  // A clock for a key: without the float noise a scene's start leaves in it, so a scene that only
  // moves in time keeps its frames. The noise's sign stays, as it says on which side of a step
  // at that very time the frame falls.
  const clock = (x) => { const r = Math.round(x * 1e7) / 1e7 + 0; return [r, Math.sign(x - r)]; };
  // On screen at its own time lt. The last scene stays to the end: total - start can come out a
  // rounding step above its dur, which left the video's last frame empty. At a cut the scene goes
  // as the next one starts: its own time can come out a step off its dur, and both showed, or none.
  const shown = (t, sc, next) => t >= sc.start && (!next || (next.tr > 0 ? t - sc.start < sc.dur : t < next.start));

  function seek(t) {
    const { scenes, loop, total } = state;
    t = Math.max(0, Math.min(total, t));
    state.t = t;
    const W = window.innerWidth, H = window.innerHeight;
    window.reelspec.reveal.clear();
    scenes.forEach((sc, i) => {
      const lt = t - sc.start, last = i === scenes.length - 1;
      const on = shown(t, sc, scenes[i + 1]);
      sc.el.style.visibility = on ? 'visible' : 'hidden';
      if (!on) { sc.el.style.opacity = 0; return; }
      let style = { opacity: 1, transform: '', clip: '' };
      const w = W / sc.zoom, h = H / sc.zoom; // the scene's own px
      if (sc.tr > 0 && lt < sc.tr) style = transitionStyle(sc.kind, ease(lt / sc.tr), true, w, h, sc.zoom);
      const next = scenes[i + 1];
      if (next && next.tr > 0 && t >= next.start) style = transitionStyle(next.kind, ease((t - next.start) / next.tr), false, w, h, sc.zoom);
      if (last && loop && t >= loop.start) {
        const e = loop.tr > 0 ? ease((t - loop.start) / loop.tr) : 1;
        if (e >= 1) { sc.el.style.visibility = 'hidden'; sc.el.style.opacity = 0; return; }
        style = transitionStyle('fade', e, false, w);
      }
      sc.el.style.opacity = style.opacity;
      sc.el.style.transform = style.transform;
      sc.el.style.clipPath = style.clip;
      sc.el.style.filter = style.filter || '';
      sc.el.style.zIndex = i;
      window.reelspec.reveal.apply(sc.plan, Math.min(lt, sc.dur)); // first: letters.js reads what is hidden
      sc.upd(Math.min(lt, sc.dur));
    });
    // Re-attach the scenes so Chromium rebuilds their layout and paint layers: its compositing
    // heuristics remember earlier transforms, which would make a frame depend on the frames before.
    if (loop) {
      const on = t >= loop.start, e = loop.tr > 0 ? ease((t - loop.start) / loop.tr) : 1;
      Object.assign(loop.el.style, { visibility: on ? 'visible' : 'hidden', opacity: on ? e : 0, zIndex: scenes.length });
      if (on) { window.reelspec.reveal.apply(loop.plan, 0); loop.upd(0); }
    }
    const root = document.getElementById('root');
    for (const sc of scenes) root.appendChild(sc.el);
    if (loop) root.appendChild(loop.el);
    window.reelspec.bg.seek(t);
  }

  // What the frame at each of `times` depends on, for reuse.py: the scenes on screen, as seek()
  // decides it, each with its own clock and its transitions, and the video's clock (with its
  // length) when a background on screen moves by it or a plugin may read it.
  function views(times) {
    const { board, scenes, loop, total } = state;
    const moves = (bg) => !!bg && typeof bg === 'object' && bg.motion !== 'none' && bg.type !== 'solid';
    const shared = moves((board.defaults || {}).bg), plugged = window.reelspec.plugged;
    const own = (sc) => moves(sc.scene.bg) || (sc.name === 'canvas' && moves(sc.s.bg));
    return times.map((at) => {
      const t = Math.max(0, Math.min(total, at)), on = [];
      scenes.forEach((sc, i) => {
        const lt = t - sc.start, next = scenes[i + 1];
        if (!shown(t, sc, next)) return;
        on.push({
          scene: i, at: clock(lt), enter: sc.tr > 0 && lt < sc.tr ? [sc.kind, sc.tr] : null,
          leave: next && next.tr > 0 && t >= next.start ? [next.kind, next.tr, clock(t - next.start)] : null,
        });
      });
      if (loop && t >= loop.start) on.push({ scene: 0, loop: loop.tr, at: clock(t - loop.start) });
      const moving = shared || plugged || on.some((v) => own(scenes[v.scene]));
      return { on, clock: moving ? [t, total, on.map((v) => scenes[v.scene].start)] : null };
    });
  }

  // A name for the picture seek() left on the page: two frames with the same one look the same.
  // '' when there is none: nothing in the page's HTML tells what a <canvas> shows (of a still
  // background, always the same), a plugin may keep anything, and a clip's frames are too long
  // to read each time.
  async function picture(plugged) {
    window.reelspec.plugged = plugged;
    if (!(window.crypto && crypto.subtle) || views([state.t])[0].clock) return '';
    const root = document.getElementById('root'), seen = [document.documentElement.cloneNode(false), document.body.cloneNode(false)];
    for (const e of root.parentElement.children) { // the body, or shot.js's page
      if (e === root) seen.push(...[...root.children].filter((sc) => sc.style.visibility !== 'hidden'));
      else if (e.tagName !== 'SCRIPT') seen.push(e);
    }
    if (seen.some((e) => e.matches('canvas:not([data-bg])') || e.querySelector('canvas:not([data-bg])'))) return '';
    let long = 0;
    for (const e of seen) for (const img of e.getElementsByTagName('img')) if ((long += img.src.length) > 2e6) return '';
    const raw = new TextEncoder().encode([JSON.stringify(window.reelspec.reveal.left()), ...seen.map((e) => e.outerHTML)].join('\n'));
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', raw)), (b) => b.toString(16).padStart(2, '0')).join('');
  }

  function lineCount(e) {
    const range = document.createRange(); range.selectNodeContents(e);
    const tops = new Set();
    for (const r of range.getClientRects()) if (r.width > 0 && r.height > 0) tops.add(Math.round(r.top));
    return tops.size;
  }

  // The visible area left by every clipping ancestor (overflow other than visible), or only
  // those matching `only`, or only those inside `top`: the intersection of their padding boxes.
  function clipRect(e, only, top) {
    let c = { l: -Infinity, t: -Infinity, r: Infinity, b: Infinity };
    for (let a = e.parentElement; a && a !== top; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      if (only && !a.matches(only)) continue;
      // client sizes are layout px: scale them to page px like the rect (a letterboxed canvas)
      const r = a.getBoundingClientRect(), sx = a.offsetWidth ? r.width / a.offsetWidth : 1, sy = a.offsetHeight ? r.height / a.offsetHeight : 1;
      const l = r.left + a.clientLeft * sx, t = r.top + a.clientTop * sy;
      c = { l: Math.max(c.l, l), t: Math.max(c.t, t), r: Math.min(c.r, l + a.clientWidth * sx), b: Math.min(c.b, t + a.clientHeight * sy) };
    }
    return c;
  }
  const rect = (l, t, r, b) => ({ x: l, y: t, w: Math.max(0, r - l), h: Math.max(0, b - t) });
  const within = (x, c) => rect(Math.max(x.x, c.l), Math.max(x.y, c.t), Math.min(x.x + x.w, c.r), Math.min(x.y + x.h, c.b));

  // Where the glyphs actually sit: the union of the text's line boxes, not the element's box.
  function textRect(e) {
    const range = document.createRange(); range.selectNodeContents(e);
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    for (const q of range.getClientRects()) {
      if (q.width <= 0 || q.height <= 0) continue;
      l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom);
    }
    if (e.querySelector('[data-value] [aria-hidden="true"]')) { // a counter: the digits its box hides are not text
      const box = e.getBoundingClientRect(); t = Math.max(t, box.top); b = Math.min(b, box.bottom);
    }
    return l === Infinity ? rect(0, 0, 0, 0) : rect(l, t, r, b);
  }

  // The same for each line of the text: a short last line does not fill the block's width.
  function lineRects(e) {
    if (e.querySelector('[data-value] [aria-hidden="true"]')) return [textRect(e)];
    const range = document.createRange(); range.selectNodeContents(e);
    const lines = [];
    for (const q of [...range.getClientRects()].filter((x) => x.width > 0 && x.height > 0).sort((x, y) => x.top - y.top)) {
      const o = lines.find((x) => Math.min(x.b, q.bottom) - Math.max(x.t, q.top) > Math.min(x.b - x.t, q.height) / 2);
      if (o) { o.l = Math.min(o.l, q.left); o.r = Math.max(o.r, q.right); o.t = Math.min(o.t, q.top); o.b = Math.max(o.b, q.bottom); } else lines.push({ l: q.left, t: q.top, r: q.right, b: q.bottom });
    }
    return lines.map((x) => rect(x.l, x.t, x.r, x.b));
  }

  // What an element draws, at rest: `spill`, how far its content reaches past its box ([right,
  // down, left, up] px; a node that clips its content spills nothing), and `ink`, the union of what it paints (text,
  // a fill, a border, a picture, an SVG shape) that its clipping ancestors leave visible, in
  // design px (from its box: the node's rect is scaled by its zoom and transforms).
  const INK_SKIP = 'clipPath,mask,defs,pattern,marker,symbol';
  const faded = (e, top) => { for (let a = e; a && a !== top; a = a.parentElement) if (getComputedStyle(a).opacity === '0') return true; return false; };
  function drawnOf(it, sc) {
    const node = it.node, cs = getComputedStyle(node), b = sc.upd.onCanvas(it), z = it.sp ? it.sp.zk : 1; // z: a block's px in the canvas's
    const spill = [cs.overflowX === 'visible' ? Math.max(0, node.scrollWidth - node.clientWidth) * z : 0,
      cs.overflowY === 'visible' ? Math.max(0, node.scrollHeight - node.clientHeight) * z : 0, 0, 0];
    const nr = node.getBoundingClientRect(), kx = node.offsetWidth ? nr.width / node.offsetWidth / z : 1, ky = node.offsetHeight ? nr.height / node.offsetHeight / z : 1;
    let l = Infinity, t = Infinity, r = -Infinity, bt = -Infinity;
    // the scroll size counts nothing past the left or top edge, so those are read from what is
    // painted; text counts sideways only (its line box is taller than its glyphs)
    const past = (q, e, line) => {
      const v = within(rect(q.left, q.top, q.right, q.bottom), clipRect(e, null, node));
      if (v.w <= 0 || v.h <= 0) return;
      if (cs.overflowX === 'visible') spill[2] = Math.max(spill[2], (nr.left - v.x) / kx);
      if (cs.overflowY === 'visible' && !line) spill[3] = Math.max(spill[3], (nr.top - v.y) / ky);
    };
    const add = (q, clip, e, line, more = 0) => {
      past(q, e, line);
      const v = within(rect(q.left - more, q.top - more, q.right + more, q.bottom + more), clip);
      if (v.w <= 0 || v.h <= 0) return;
      l = Math.min(l, v.x); t = Math.min(t, v.y); r = Math.max(r, v.x + v.w); bt = Math.max(bt, v.y + v.h);
    };
    for (const e of [node, ...node.querySelectorAll('*')]) {
      if (!e.checkVisibility({ visibilityProperty: true }) || e.closest(INK_SKIP) || faded(e, sc.el)) continue; // the scene's own opacity aside
      const es = getComputedStyle(e), clip = clipRect(e);
      if (e instanceof SVGElement) {
        const shape = e instanceof SVGGraphicsElement && !(e instanceof SVGSVGElement) && e.tagName !== 'g';
        if (shape && (es.fill !== 'none' || es.stroke !== 'none')) add(e.getBoundingClientRect(), clip, e, e.tagName === 'text');
        continue;
      }
      const border = ['Top', 'Right', 'Bottom', 'Left'].some((k) => parseFloat(es['border' + k + 'Width']) > 0 && es['border' + k + 'Style'] !== 'none');
      if (rgba(es.backgroundColor)[3] > 0 || es.backgroundImage !== 'none' || border || /^(IMG|CANVAS|VIDEO)$/.test(e.tagName)) add(e.getBoundingClientRect(), clip, e);
      for (const n of e.childNodes) {
        if (n.nodeType !== 3 || !n.textContent.trim()) continue;
        const range = document.createRange(); range.selectNodeContents(n);
        const edge = (parseFloat(es.webkitTextStrokeWidth) || 0) / 2 * kx * z; // an outline's reach
        for (const q of range.getClientRects()) add(q, clip, n, true, es.paintOrder.startsWith('stroke') ? edge : 0);
      }
    }
    const ink = l === Infinity ? undefined : [b.x + (l - nr.left) / kx, b.y + (t - nr.top) / ky, (r - l) / kx, (bt - t) / ky];
    return { spill, ink };
  }

  // Text boxes once each scene has settled (all text shown: the later of its dur and its anim),
  // untransformed; restores the current frame afterwards. A block reports its client box and
  // scroll size; an inline element reports the part of its rect its clipping ancestors leave
  // visible as the box, and its whole rect as what it needs. `text` is the glyphs' extent.
  // `locale` is the one Python filled the board for (`_locale`), else the first.
  // A computed colour as [r, g, b, a]: rgb()/rgba() read directly; any other form Chromium
  // computes (color(srgb ...) from color-mix, oklch(...) from relative colours) painted on a
  // 1 px canvas and read back as sRGB.
  let probe = null;
  function rgba(css) {
    const m = /^rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)$/.exec(css);
    if (m) return [+m[1], +m[2], +m[3], m[4] == null ? 1 : +m[4]];
    probe = probe || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    probe.clearRect(0, 0, 1, 1);
    probe.fillStyle = 'transparent';
    probe.fillStyle = css;
    probe.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = probe.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  }

  // The opaque colour behind e's text: the background colours and filled SVG shapes painted
  // under the centre of its glyphs, from e down (topmost first, within its scene), composited
  // down to the first opaque one (white below all); e's own ancestors when nothing is hit
  // there. A layer's alpha counts the opacity of its ancestors that are not e's (those fade
  // text and backdrop alike). null when a picture, canvas, gradient or unparsed colour is in
  // the way: not measurable.
  const PICTURES = 'img, video, canvas, iframe, image, foreignObject';
  function backdrop(e, scene) {
    const g = textRect(e);
    const hit = g.w > 0 ? document.elementsFromPoint(g.x + g.w / 2, g.y + g.h / 2) : [];
    const from = hit.findIndex((n) => e.contains(n));
    const stack = from < 0 ? [] : hit.slice(from).filter((n) => scene.contains(n) || n.contains(scene));
    if (!stack.length) for (let n = e; n && n.nodeType === 1; n = n.parentElement) stack.push(n);
    const fade = (n) => { let k = 1; for (let a = n; a && !a.contains(e); a = a.parentElement) k *= parseFloat(getComputedStyle(a).opacity); return k; };
    const layers = [];
    for (const n of stack) {
      const cs = getComputedStyle(n);
      if (n.matches(PICTURES) || cs.backgroundImage !== 'none') return null;
      const shape = n instanceof SVGGeometryElement;
      if (shape && /^url\(/.test(cs.fill)) return null;
      const c = shape ? (cs.fill === 'none' ? [0, 0, 0, 0] : rgba(cs.fill)) : rgba(cs.backgroundColor);
      if (!c) return null;
      const a = c[3] * (shape ? parseFloat(cs.fillOpacity) : 1) * fade(n);
      if (a > 0) layers.push([c[0], c[1], c[2], a]);
      if (a >= 1) break;
    }
    return layers.reduceRight((under, c) => under.map((u, i) => c[i] * c[3] + u * (1 - c[3])), [255, 255, 255]);
  }

  // e's text and what is under it, as they look at rest: {color, bg, outline}. Where a filter, a
  // blend or a gradient plays a part (paints.js), each is mixed as the page mixes it, at five
  // points of the text, and the hardest to read counts.
  const CHANGES = /(?:brightness|contrast|saturate|grayscale|sepia|invert|hue-rotate)\([^)]*\)|url\("#rs-tint-\d+"\)/g;
  const changes = (n) => getComputedStyle(n).filter.match(CHANGES) || [];
  function inks(e, scene, cs) {
    const color = rgba(e instanceof SVGElement ? cs.fill : cs.color), outline = outlineOf(cs), g = textRect(e);
    const own = e.closest('[data-word]') && cs.webkitTextFillColor !== 'rgba(0, 0, 0, 0)' ? null : (() => { for (let a = e; a && a !== scene; a = a.parentElement) if (a._gradient) return a; return null; })();
    const upTo = (n) => { const out = []; for (let a = n; a && a !== scene && !a.contains(scene); a = a.parentElement) out.unshift(a); return out; };
    const mixes = (n) => upTo(n).some((a) => getComputedStyle(a).mixBlendMode !== 'normal' || changes(a).length);
    const under = (x, y) => { const hit = document.elementsFromPoint(x, y), i = hit.findIndex((n) => e.contains(n)); return i < 0 ? [] : hit.slice(i).filter((n) => scene.contains(n) || n.contains(scene)); };
    const middle = g.w > 0 ? under(g.x + g.w / 2, g.y + g.h / 2) : [], shaded = own || middle.some((n) => n._gradient);
    if (!middle.length || !(shaded || mixes(e) || middle.some(mixes))) return { color, bg: backdrop(e, scene), outline };
    // {color, over: the groups it is drawn in, the outermost first, up to the scene}
    const groups = (n) => upTo(n).filter((a) => !('layer' in a.dataset) || getComputedStyle(a).mixBlendMode !== 'normal').flatMap((a) => {
      const s = getComputedStyle(a), k = a.contains(e) ? 1 : parseFloat(s.opacity), blend = s.mixBlendMode;
      return k < 1 || blend !== 'normal' || changes(a).length || (s.transform !== 'none' && !a.classList.contains('canvas-stage')) ? [{ a, k, blend, change: changes(a) }] : [];
    });
    const painted = (n, x, y) => {
      const s = getComputedStyle(n), shape = n instanceof SVGGeometryElement;
      if (n.matches(PICTURES)) return null;
      if (shape && n._gradient) { const p = new DOMPoint(x, y).matrixTransform(n.getScreenCTM().inverse()); return window.reelspec.gradient.at(n._gradient, p.x, p.y); }
      if (n._gradient) return [0, 0, 0, 0]; // a gradient text: only its letters
      if (s.backgroundImage !== 'none' || (shape && /^url\(/.test(s.fill))) return null;
      const c = shape ? (s.fill === 'none' ? [0, 0, 0, 0] : rgba(s.fill)) : rgba(s.backgroundColor);
      return shape ? [...c.slice(0, 3), c[3] * parseFloat(s.fillOpacity)] : c;
    };
    let worst = null;
    for (const [fx, fy] of shaded ? [[0.5, 0.5], [0.04, 0.15], [0.96, 0.15], [0.04, 0.85], [0.96, 0.85]] : [[0.5, 0.5]]) {
      const x = g.x + g.w * fx, y = g.y + g.h * fy, all = [];
      for (const n of under(x, y)) { // down to the first that hides what is below it
        const layer = { color: painted(n, x, y), over: groups(n) };
        all.unshift(layer);
        if (layer.color && layer.color[3] >= 0.999 && layer.over.every((o) => o.k >= 1 && o.blend === 'normal')) break;
      }
      if (!all.length) continue;
      if (all.some((l) => !l.color)) return { color, bg: null, outline };
      const box = own && own.getBoundingClientRect(), z = own ? box.width / (own.offsetWidth || 1) : 1;
      const ink = own ? window.reelspec.gradient.at(own._gradient, (x - box.left) / z, (y - box.top) / z) : color;
      const seen = [flatten([...all, { color: ink, over: groups(e) }]), flatten(all)].map((c) => c.slice(0, 3));
      const [hi, lo] = seen.map(light).sort((a, b) => b - a), ratio = (hi + 0.05) / (lo + 0.05);
      if (!worst || ratio < worst.ratio) worst = { ratio, color: [...seen[0], 1], bg: seen[1] };
    }
    return worst ? { color: worst.color, bg: worst.bg, outline: outline && upTo(e).reverse().reduce((c, a) => changed(c, changes(a)), outline) } : { color, bg: null, outline };
  }
  const light = (c) => { const [r, g, b] = c.map((v) => (v <= 10.31475 ? v / 255 / 12.92 : Math.pow((v / 255 + 0.055) / 1.055, 2.4))); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  // Layers [{color, over}], the lowest first, as one colour on `base`.
  function flatten(layers, depth = 0, base = [255, 255, 255, 1]) {
    let out = base;
    for (let i = 0; i < layers.length;) {
      const group = layers[i].over[depth];
      if (!group) { out = mixed(out, layers[i].color, 'normal'); i += 1; continue; }
      let j = i;
      while (j < layers.length && layers[j].over[depth]?.a === group.a) j += 1;
      const c = changed(flatten(layers.slice(i, j), depth + 1, [0, 0, 0, 0]), group.change);
      out = mixed(out, [...c.slice(0, 3), c[3] * group.k], group.blend);
      i = j;
    }
    return out;
  }
  function dot(paint) { // what is on a canvas of one px after paint(context)
    probe = probe || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    probe.clearRect(0, 0, 1, 1);
    paint(probe);
    probe.globalCompositeOperation = 'source-over'; probe.filter = 'none';
    const d = probe.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  }
  const cssOf = (c) => 'rgba(' + c.slice(0, 3).join(',') + ',' + c[3] + ')';
  function mixed(under, c, blend) {
    if (!c[3]) return under;
    if (blend === 'normal') {
      const a = c[3] + under[3] * (1 - c[3]);
      return [...c.slice(0, 3).map((v, i) => (v * c[3] + under[i] * under[3] * (1 - c[3])) / a), a];
    }
    return dot((p) => { for (const [k, op] of [[under, 'source-over'], [c, blend]]) { p.globalCompositeOperation = op; p.fillStyle = cssOf(k); p.fillRect(0, 0, 1, 1); } });
  }
  function changed(c, list) {
    return list.reduce((v, f) => {
      if (!f.startsWith('url')) return [...dot((p) => { p.filter = f; p.fillStyle = cssOf([...v.slice(0, 3), 1]); p.fillRect(0, 0, 1, 1); }).slice(0, 3), v[3]];
      const m = document.getElementById(f.slice(6, -2)).firstChild.getAttribute('values').split(' ').map(Number); // a tint's
      return [...[0, 5, 10].map((i) => Math.min(255, m[i] * v[0] + m[i + 1] * v[1] + m[i + 2] * v[2])), v[3]];
    }, c);
  }

  // The part of e's glyphs a `card` or `list` box ([data-clip]) cuts off, when more than a
  // pixel: {w, h}; undefined when all of it shows. A scrolled box ([data-scrolls]) cuts off
  // nothing vertically (scrolling shows the rest), but still does sideways.
  function clipped(e) {
    const g = textRect(e), vis = within(g, clipRect(e, '[data-clip]'));
    const down = within(g, clipRect(e, '[data-clip]:not([data-scrolls])'));
    const cut = { w: g.w - vis.w, h: g.h - down.h };
    return g.w > 0 && (cut.w > 1 || cut.h > 1) ? cut : undefined;
  }

  // How much of the height of e's glyphs a clipping box other than a `card` or `list` one
  // hides, e's own box and up to its scene (px): a line squeezed by a panel too short for
  // it. Faded text, a counter's rolling digits (most aria-hidden, out of view) and what a
  // scroll or a clipping group moves are not cut.
  function cropped(e, sceneEl) {
    if (e.closest('[data-window],[data-scrolls],[data-clip]') || e.querySelector('[aria-hidden="true"]') || faded(e, sceneEl)) return undefined;
    const g = textRect(e), cut = g.h - within(g, clipRect({ parentElement: e }, null, sceneEl)).h;
    const own = e.offsetHeight * (e.currentCSSZoom || 1), k = own ? e.getBoundingClientRect().height / own : 1;
    return g.w > 0 && cut > 1 ? cut / k : undefined; // in fontPx's px: a canvas scales its elements up by a transform
  }

  // The element that hides e's text at rest, and the share of it: {by, share}, sampled along
  // the middle of its glyphs. Only an opaque box of another element painted over it counts,
  // not one e sits in or that holds e's element, nor a layer meant to cover (OVER).
  const OVER = ['modal', 'popup', 'consent', 'tooltip', 'callout', 'balloon', 'cursor', 'hand', 'group'];
  const SAMPLES = 8;
  function covered(e, sc) {
    const items = (sc.upd && sc.upd.items) || [];
    if (!items.length || faded(e, sc.el)) return undefined;
    const g = within(textRect(e), clipRect(e)), of = new Map(items.map((it) => [it.node, it]));
    if (g.w <= 0 || g.h <= 0) return undefined;
    const owner = (n) => { while (n && !of.has(n)) n = n.parentElement; return n && of.get(n); };
    const mine = owner(e), hidden = new Map();
    if (!mine) return undefined;
    for (let i = 0; i < SAMPLES; i++) {
      for (const n of document.elementsFromPoint(g.x + g.w * (i + 0.5) / SAMPLES, g.y + g.h / 2)) {
        if (n === e || e.contains(n)) break;
        const it = owner(n);
        if (!it || it.implicit || OVER.includes(it.el.type) || it.node.contains(mine.node) || mine.node.contains(it.node)) continue;
        let fade = 1;
        for (let a = n; a && a !== sc.el; a = a.parentElement) fade *= parseFloat(getComputedStyle(a).opacity);
        const c = n.matches('img, video') ? [0, 0, 0, 1] : rgba(getComputedStyle(n).backgroundColor);
        if (c && c[3] * fade >= 0.8) { hidden.set(it, (hidden.get(it) || 0) + 1); break; }
      }
    }
    const [it, n] = [...hidden].sort((a, b) => b[1] - a[1])[0] || [];
    return it ? { by: it.ptr, share: n / SAMPLES } : undefined;
  }

  // What runs through e's text at rest: the drawn border of a `shape` it does not fit in, a
  // chart's line, or a phone's camera over its screen; in words, or undefined. Not a line that
  // an opaque box laid over it hides, nor a shape as thin as a rule (an underline).
  function crossed(e, sc) {
    const items = (sc.upd && sc.upd.items) || [];
    if (!items.length || faded(e, sc.el)) return undefined;
    const cut = clipRect(e);
    for (const line of lineRects(e)) {
      const by = through(e, sc, items, within(line, cut));
      if (by) return by;
    }
    return undefined;
  }

  function through(e, sc, items, g) { // the same, for one line `g` of e's text
    if (g.w <= 0 || g.h <= 0) return undefined;
    const em = g.h, m = em * 0.2, l = g.x + m, r = g.x + g.w - m, t = g.y + m, b = g.y + g.h - m; // the glyphs, not their line box
    const mine = items.find((it) => it.node.contains(e) && !items.some((x) => x !== it && it.node.contains(x.node) && x.node.contains(e)));
    const name = (it) => { const id = (it.el.id || '').split('.').pop(); return id && id[0] !== '_' ? "'" + id + "'" : 'the ' + it.el.type; };
    const opaque = (n) => {
      const cs = getComputedStyle(n), svg = n instanceof SVGGeometryElement;
      if (svg && cs.fill === 'none') return false;
      if (svg && /^url/.test(cs.fill)) return true;
      const c = rgba(svg ? cs.fill : cs.backgroundColor);
      return n.matches('img, video') || cs.backgroundImage !== 'none' || (!!c && c[3] * (svg ? parseFloat(cs.fillOpacity) : 1) >= 0.8);
    };
    const inner = (n) => items.reduce((a, i) => (i.node.contains(n) && (!a || a.node.contains(i.node)) ? i : a), null);
    // nothing opaque over the line there, the text's own label included
    const seen = (it, x, y) => {
      for (const n of document.elementsFromPoint(x, y)) {
        if (it.node.contains(n)) return true;
        const o = inner(n);
        if (o && o.j > it.j && !o.node.contains(it.node) && opaque(n)) return false;
      }
      return true;
    };
    for (const it of items) {
      const own = getComputedStyle(it.node);
      if (it === mine || faded(it.node, sc.el) || own.opacity === '0' || own.clipPath !== 'none' || own.maskImage !== 'none') continue; // gone, wiped, or in a mask that may hide the line
      const c = clipRect(it.node); // a window, card or scrolled panel shows no line outside itself
      if (it.el.type === 'shape') {
        const s = it.node.querySelector('rect'), cs = s && getComputedStyle(s);
        if (!cs || cs.stroke === 'none' || !parseFloat(cs.strokeWidth) || parseFloat(cs.strokeDashoffset)) continue;
        const ink = rgba(cs.stroke);
        if (ink && ink[3] < 0.2) continue;
        const q = s.getBoundingClientRect(), to = s.getScreenCTM();
        if (q.width < em || q.height < em) continue;
        if (!to || Math.abs(to.b) > 1e-3 || Math.abs(to.c) > 1e-3) continue; // turned: its border is not this box
        const x = Math.max(l, q.left, c.l), x1 = Math.min(r, q.right, c.r), y = Math.max(t, q.top, c.t), y1 = Math.min(b, q.bottom, c.b);
        if (x >= x1 || y >= y1) continue; // apart
        const across = [q.top, q.bottom].some((v) => v > t && v < b && v >= c.t && v <= c.b && seen(it, (x + x1) / 2, v));
        if (across || [q.left, q.right].some((u) => u > l && u < r && u >= c.l && u <= c.r && seen(it, u, (y + y1) / 2))) return 'the border of ' + name(it);
      } else if (it.el.type === 'chart' || it.el.type === 'growth') {
        for (const path of it.node.querySelectorAll('path[data-series]')) {
          const to = path.getScreenCTM(), len = path.getTotalLength(), k = to ? Math.hypot(to.a, to.b) : 0;
          if (!k || !len) continue;
          for (let d = 0, step = (b - t) / 3 / k; d <= len; d += step) {
            const p = path.getPointAtLength(d).matrixTransform(to);
            if (p.x > l && p.x < r && p.y > t && p.y < b && p.x >= c.l && p.x <= c.r && p.y >= c.t && p.y <= c.b && seen(it, p.x, p.y)) return 'the line of ' + name(it);
          }
        }
      }
    }
    for (const cam of sc.el.querySelectorAll('[data-camera]')) {
      const it = items.find((i) => i.node === cam.closest('[data-device]')), q = cam.getBoundingClientRect();
      if (it && it.node.contains(e) && Math.min(r, q.right) > Math.max(l, q.left) && Math.min(b, q.bottom) > Math.max(t, q.top)) return 'the camera of ' + name(it);
    }
    return undefined;
  }

  // How far an element `in` another reaches past the box that shows it ([right, down, left,
  // up] design px): what its parent cuts off. A scrolled parent cuts nothing vertically.
  function cutoff(it, sceneEl) {
    if (!it.up || it.up.def.container || faded(it.node, sceneEl) || getComputedStyle(it.node).opacity === '0') return undefined;
    const n = it.node.getBoundingClientRect(), c = clipRect(it.node, null, it.up.node), k = it.node.offsetWidth ? n.width / it.node.offsetWidth : 1;
    const y = 'scrolls' in it.up.node.dataset ? 0 : 1 / k;
    const cut = [(n.right - c.r) / k, (n.bottom - c.b) * y, (c.l - n.left) / k, (c.t - n.top) * y].map((v) => Math.max(0, v));
    return cut.some((v) => v > 1 && Number.isFinite(v)) ? cut : undefined;
  }

  // Run fn(scales) with scene sc shown at rest (all text shown, untransformed, camera scale 1);
  // `scales` are a canvas or overlay engine's on-screen text scales, else null.
  function atRest(sc, fn) {
    const st = sc.el.style, saved = [st.visibility, st.opacity, st.transform, st.clipPath];
    st.visibility = 'visible'; st.transform = ''; st.clipPath = '';
    const cv = sc.upd.textScales ? sc.upd : null; // a canvas or overlay engine
    const scales = cv ? cv.textScales() : null;
    if (cv) cv.still = true; // boxes at camera scale 1
    sc.upd(Math.max(sc.dur, sc.anim));
    fn(scales);
    if (cv) cv.still = false;
    [st.visibility, st.opacity, st.transform, st.clipPath] = saved;
  }

  // A size knob the safe area clamped (scale.js knob) around e: {pointer, asked, zoom}.
  function clamped(e) {
    const k = e.closest('[data-clamped]');
    return k ? { pointer: k.dataset.knob, asked: parseFloat(k.dataset.clamped), zoom: parseFloat(k.style.zoom) } : undefined;
  }

  // e's on-screen scale: its own, else its nearest ancestor's (text redrawn since it was taken)
  function scaleOf(scales, e) {
    let a = e;
    while (a && !scales.has(a)) a = a.parentElement;
    return a ? scales.get(a) : undefined;
  }

  // The part of box a clipping `group` ([data-window]) leaves visible, and a scrolled box
  // ([data-scrolls]) only vertically: scrolling never shows what runs past its sides.
  function shownRect(e, box) {
    const w = clipRect(e, '[data-window]'), s = clipRect(e, '[data-scrolls]');
    return within(box, { l: w.l, r: w.r, t: Math.max(w.t, s.t), b: Math.min(w.b, s.b) });
  }

  // The page px of a design px, for a canvas drawn smaller than its design space and for a
  // store picture (`shot`, `promo`) at any size; 1 for the rest: client sizes are design px.
  const FLUID = ['shot', 'promo'];
  const pageScale = (sc, scales) => {
    const k = (scales && sc.upd.k) || 1;
    return k < 1 || FLUID.includes((sc.scene._from || {}).template) ? k : 1;
  };

  // The colour of a line drawn around a text's letters (`outline`), at least a px wide.
  const outlineOf = (cs) => (cs.paintOrder.startsWith('stroke') && parseFloat(cs.webkitTextStrokeWidth) >= 2 ? rgba(cs.webkitTextStrokeColor) : undefined);

  function measure() {
    const { board, scenes } = state;
    const locale = (board && (board._locale || (board.locales && board.locales[0]))) || 'en';
    const out = [], drawn = new Map(); // item -> {spill, ink}
    for (const sc of scenes) atRest(sc, (scales) => {
      for (const it of (sc.upd && sc.upd.items) || []) if (!it.implicit && !it.def.container) drawn.set(it, { ...drawnOf(it, sc), cutoff: cutoff(it, sc.el) });
      sc.el.querySelectorAll('[data-pointer]').forEach((e) => {
        const r = e.getBoundingClientRect(), cs = getComputedStyle(e), clip = clipRect(e);
        const whole = rect(r.left, r.top, r.right, r.bottom);
        const inline = cs.display === 'inline' || e instanceof SVGElement, z = e.currentCSSZoom || 1; // client sizes: layout px
        const box = inline ? within(whole, clip) : { x: r.left, y: r.top, w: e.clientWidth * z, h: e.clientHeight * z };
        const space = e.closest('[data-space]'), k = inline ? 1 : pageScale(sc, scales) * (space ? parseFloat(space.dataset.space) : 1);
        out.push({
          pointer: e.dataset.pointer, locale, box, page: k !== 1 ? { ...box, w: box.w * k, h: box.h * k } : undefined,
          shown: e.closest('[data-window],[data-scrolls]') ? shownRect(e, box) : undefined,
          needed: inline ? { w: whole.w, h: whole.h } : { w: e.scrollWidth * z, h: e.scrollHeight * z },
          text: within(textRect(e), clip),
          lines: lineCount(e), fontPx: parseFloat(cs.fontSize) * z, bold: parseFloat(cs.fontWeight) >= 700,
          ...inks(e, sc.el, cs), clipped: clipped(e), cropped: cropped(e, sc.el), covered: covered(e, sc), crossed: crossed(e, sc), gone: faded(e, sc.el) || undefined,
          scale: scales ? scaleOf(scales, e) : undefined,
          shrunk: e.dataset.shrunk ? parseFloat(e.dataset.shrunk) : undefined,
          missing: window.reelspec.i18n.missing(e, board) || undefined,
          clamped: clamped(e),
        });
      });
    });
    scenes.forEach((sc, i) => {
      for (const it of (sc.upd && sc.upd.items) || []) {
        if (it.implicit) continue;
        const b = sc.upd.onCanvas(it), pad = getComputedStyle(it.content), p = (k) => (parseFloat(pad[k]) || 0) * (it.sp ? it.sp.zk : 1);
        const scrolls = 'scrolls' in it.node.dataset; // canvas.js marks a scrolled panel
        out.push({
          pointer: '/scenes/' + i + it.ptr, element: it.el.id || null, type: it.el.type, laid: it.laid || false,
          frozen: [b.x, b.y, b.w, b.h], parent: it.up ? '/scenes/' + i + it.up.ptr : null, safe: sc.upd.safe, scrolls,
          inner: it.def.container ? [b.x + p('paddingLeft'), b.y + p('paddingTop'), b.w - p('paddingLeft') - p('paddingRight'), b.h - p('paddingTop') - p('paddingBottom')] : undefined,
          size: sc.upd.size, ...drawn.get(it),
        });
      }
    });
    seek(state.t);
    return out;
  }

  const define = (name, tpl) => { templates[name] = tpl; };
  // Plugin JS (added after the built-in scripts) registers through these, as built-ins do.
  const register = {
    element: (name, def) => window.reelspec.element(name, def),
    action: (name, def) => window.reelspec.action(name, def),
    transition: (name, style) => { window.reelspec.styles.transitions[name] = style; },
  };
  window.reelspec = {
    anims, load, seek, picture, views, measure, define, templates, register,
    scenes: () => state.scenes, now: () => state.t,
    util: { THEME_VARS, svgFit, twin, clamp, ease, pr, esc, rnd, hi, res, codePanel, node, read, heading, caption, textRect },
  };
})();
