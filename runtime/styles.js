// Style variety: motion profiles, panel surfaces and the v0.3 transitions (see styles.py).
//
//   reelspec.styles.apply(theme)  -> the motion profile {pr, reveal} or null; sets data-surface
//                                    and the part knobs' CSS (surface, shape, density; styles.py)
//   reelspec.styles.transitions   -> {kind: (e, incoming, W, H, zoom) -> {opacity, transform, clip, filter}}
//   reelspec.profile              -> the loaded theme's profile (null: the v0.1 easing)
//   reelspec.styles.element(node, style) -> draws an element's resolved `_style` (styles.py)
//                                    on its box: the child marked data-box, else its first child
//
// A profile maps a template's entrance window [a, b] to its own curve and speed: x is the
// share of (b - a) * k / motion.speed elapsed since a (no profile but a speed: the v0.1 curve,
// sped up). Part knobs become one <style> of rules over styles.css, only for knobs given, so
// a theme without them draws as before. Every transition is a function of the eased share e.
'use strict';
(() => {
  const R = window.reelspec;
  const { clamp } = R.util;
  const PROFILES = {
    soft: { k: 1, f: (x) => 0.5 - 0.5 * Math.cos(Math.PI * x), reveal: 'line' },
    snappy: { k: 0.6, f: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)), reveal: 'word' },
    bouncy: { k: 1, f: (x) => { const c = 1.9, y = x - 1; return 1 + (c + 1) * y * y * y + c * y * y; }, reveal: 'word' },
    typewriter: { k: 0.8, f: (x) => Math.floor(x * 5) / 5, reveal: 'type' },
    minimal: { k: 0.5, f: (x) => 1 - (1 - x) * (1 - x), reveal: 'line' },
  };

  const PANELS = 'html[data-knobs] :is(.panel, .result, .compare, .ai, .pill)';
  const TEXT = 'html[data-knobs] :is(h1, h2, .sub, .url, .cap, .bub, .pill)';
  // Knob values go into CSS text: only finite numbers and strict colours get through
  // (look.py already refuses anything else with E-PART; this is the second lock).
  const COLOUR = /^(#[0-9a-f]{3,8}|rgba?\([0-9.,%\s/]+\)|[a-z]+)$/i;
  const colour = (c) => (typeof c !== 'string' ? null : Object.hasOwn(R.util.THEME_VARS, c) ? 'var(' + R.util.THEME_VARS[c] + ')'
    : COLOUR.test(c) ? c : null);
  const set = (v) => typeof v === 'number' && Number.isFinite(v);

  // The CSS of the surface, shape and density knobs given (rules joined, '' for none).
  function knobRules(theme) {
    const s = typeof theme.surface === 'object' ? theme.surface : {};
    const sh = theme.shape || {}, d = theme.density || {}, panel = [], rules = [];
    if (set(s.blur)) panel.push('backdrop-filter:blur(' + s.blur + 'px)');
    if (set(s.opacity)) panel.push('background:color-mix(in srgb,var(--panel) ' + s.opacity * 100 + '%,transparent)');
    const border = typeof s.border === 'string' ? colour(s.border) : null;
    if (set(sh.stroke) || border) {
      panel.push('border:' + (set(sh.stroke) ? sh.stroke : 1) + 'px solid ' + (border || colour('line')));
    }
    if (set(s.elevation)) {
      const e = s.elevation;
      panel.push('box-shadow:' + (e > 0 ? '0 ' + Math.round(2 + 22 * e) + 'px ' + Math.round(6 + 50 * e) + 'px var(--shadow,rgba(0,0,0,.3))' : 'none'));
    }
    if (sh.corner === 'square' || sh.corner === 'cut') panel.push('border-radius:0');
    if (sh.corner === 'cut') {
      const r = 'var(--radius,16px)', f = 'calc(100% - ' + r + ')';
      panel.push('clip-path:polygon(' + [r + ' 0', f + ' 0', '100% ' + r, '100% ' + f, f + ' 100%', r + ' 100%', '0 ' + f, '0 ' + r].join(',') + ')');
    }
    if (panel.length) rules.push(PANELS + '{' + panel.join(';') + '}');
    if (set(d.gap)) {
      rules.push('html[data-knobs] .chat{gap:' + d.gap + 'px}', 'html[data-knobs] :is(.sub, .url, .pill){margin-top:' + d.gap + 'px}',
        'html[data-knobs] h2{margin-bottom:' + d.gap + 'px}');
    }
    if (set(d.padding)) rules.push('html[data-knobs] :is(pre, .bub, .pill){padding:' + d.padding + 'px ' + Math.round(d.padding * 1.4) + 'px}');
    if (set(d.text_scale)) rules.push(TEXT + '{zoom:' + d.text_scale + '}');
    return rules.join('\n');
  }

  function apply(theme) {
    const html = document.documentElement;
    const surface = typeof theme.surface === 'object' ? theme.surface.style : theme.surface;
    if (surface) html.dataset.surface = surface; else delete html.dataset.surface;
    const css = knobRules(theme);
    let style = document.getElementById('reelspec-knobs');
    if (css) {
      html.dataset.knobs = '';
      if (!style) { style = document.createElement('style'); style.id = 'reelspec-knobs'; document.head.appendChild(style); }
      style.textContent = css;
    } else {
      delete html.dataset.knobs;
      if (style) style.remove();
    }
    const m = theme.motion || {}, p = PROFILES[m.profile], speed = m.speed || 1;
    const f = p ? p.f : R.util.ease, k = (p ? p.k : 1) / speed;
    R.profile = p || set(m.speed) ? { reveal: p && p.reveal, pr: (t, a, b) => f(clamp((t - a) / ((b - a) * k))) } : null;
    return R.profile;
  }

  // An element's `styles:` keys (already checked against its style_keys) as CSS on its box,
  // after its own build, so they win over the element's defaults.
  const FONTS = ['heading', 'body', 'ui', 'code'];
  const FAMILY = /^[a-z0-9][a-z0-9 -]{0,63}$/i; // styles.py SAFE_FAMILY
  const str = (v) => typeof v === 'string';
  function element(node, style) {
    const box = node.querySelector('[data-box]') || node.firstElementChild || node, css = box.style;
    if (set(style.radius)) css.borderRadius = style.radius + 'px';
    if (set(style.stroke)) css.border = style.stroke ? style.stroke + 'px solid var(--line, rgba(127,127,127,.28))' : 'none';
    const e = style.shadow;
    if (e === 'none' || e === 0) css.boxShadow = 'none';
    else if (set(e)) css.boxShadow = '0 ' + Math.round(2 + 22 * e) + 'px ' + Math.round(6 + 50 * e) + 'px var(--shadow,rgba(0,0,0,.3))';
    const fill = colour(style.fill), color = colour(style.color), f = style.font;
    if (fill) css.background = fill;
    if (color) css.color = color;
    if (str(f) && FONTS.includes(f)) css.fontFamily = 'var(--font-' + f + ')';
    else if (str(f) && FAMILY.test(f)) css.fontFamily = '"' + f + '"';
    if (set(style.padding)) { css.padding = style.padding + 'px'; css.boxSizing = 'border-box'; }
    if (set(style.opacity) && box !== node) css.opacity = style.opacity; // the node's is the actions'
  }

  // pixelate: one SVG mosaic filter per block size, made on first use (same output every time)
  let defs = null;
  function pixelFilter(n) {
    const id = 'rs-pix-' + n;
    if (document.getElementById(id)) return 'url(#' + id + ')';
    if (!defs) {
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
      defs = svg.appendChild(document.createElementNS(svg.namespaceURI, 'defs'));
      document.body.appendChild(svg);
    }
    const h = Math.floor(n / 2);
    const f = document.createElementNS(defs.namespaceURI, 'filter');
    f.id = id; f.setAttribute('x', 0); f.setAttribute('y', 0); f.setAttribute('width', 1); f.setAttribute('height', 1);
    f.setAttribute('color-interpolation-filters', 'sRGB');
    f.innerHTML = '<feFlood x="' + h + '" y="' + h + '" width="1" height="1"/><feComposite width="' + n + '" height="' + n + '"/>'
      + '<feTile result="a"/><feComposite in="SourceGraphic" in2="a" operator="in"/><feMorphology operator="dilate" radius="' + h + '"/>';
    defs.appendChild(f);
    return 'url(#' + id + ')';
  }

  const BLINDS = 8;
  const S = (opacity, transform = '', clip = '', filter = '') => ({ opacity, transform, clip, filter });
  const f2 = (x) => x.toFixed(2);
  // The outgoing scene keeps exactly what the incoming one does not cover (scenes share one
  // background, so an uncovered outgoing scene would show through).
  const transitions = {
    // One scene leaves before the next comes, so their texts never show through each other.
    'fade-through': (e, inc) => S(clamp(inc ? 2 * e - 1 : 1 - 2 * e)),
    // The next scene rises from the bottom with a wavy top edge that rolls as it climbs.
    wave: (e, inc, W, H) => {
      const a = H * 0.05, y0 = (1 - e) * (H + 2 * a) - a, d = [];
      for (let i = 0; i <= 48; i++) {
        const x = i / 48;
        d.push(f2(x * W) + ' ' + f2(y0 + a * (0.8 * Math.sin(2 * Math.PI * (1.5 * x + e)) + 0.2 * Math.sin(2 * Math.PI * (4 * x - e)))));
      }
      return S(1, '', "path('M" + d.join('L') + 'L' + f2(W) + (inc ? ' ' + f2(H + 2 * a) + 'L0 ' + f2(H + 2 * a) : ' ' + f2(-2 * a) + 'L0 ' + f2(-2 * a)) + "Z')");
    },
    push: (e, inc, W, H) => S(1, 'translateY(' + (inc ? (1 - e) * H : -e * H) + 'px)'),
    iris: (e, inc, W, H) => {
      const r = e * Math.hypot(W, H) / 2, cx = W / 2, cy = H / 2;
      const circle = 'M' + f2(cx - r) + ' ' + f2(cy) + 'a' + f2(r) + ' ' + f2(r) + ' 0 1 0 ' + f2(2 * r) + ' 0a' + f2(r) + ' ' + f2(r) + ' 0 1 0 ' + f2(-2 * r) + ' 0Z';
      return inc ? S(1, '', "path('" + circle + "')") : S(1, '', "path(evenodd, 'M0 0H" + W + 'V' + H + "H0Z" + circle + "')");
    },
    // Stripe edges sit on whole page px: a fractional edge is antialiased, and Chromium
    // re-rasters only the invalidated part of the scenes' shared layer, so the blend at that
    // edge depended on the frames seeked before (reverse seek gave other pixels).
    blinds: (e, inc, W, H, z = 1) => {
      const w = W / BLINDS, px = (x) => Math.round(x * z) / z, d = [];
      const rect = (x0, x1) => 'M' + px(x0) + ' 0H' + px(x1) + 'V' + Math.ceil(H) + 'H' + px(x0) + 'Z';
      for (let i = 0; i < BLINDS; i++) d.push(inc ? rect(i * w, i * w + w * e) : rect(i * w + w * e, (i + 1) * w));
      return S(1, '', "path('" + d.join('') + "')");
    },
    flip: (e, inc) => {
      const shown = inc ? e >= 0.5 : e < 0.5, a = inc ? -(1 - e) * 180 : e * 180;
      return S(shown ? 1 : 0, 'perspective(1600px) rotateY(' + a.toFixed(2) + 'deg) scale(' + (1 - 0.12 * Math.sin(Math.PI * e)).toFixed(4) + ')');
    },
    'zoom-blur': (e, inc) => {
      const p = inc ? 1 - e : e;
      return S(inc ? e : 1 - e, 'scale(' + (inc ? 1.25 - 0.25 * e : 1 + 0.25 * e) + ')', '', p > 0.01 ? 'blur(' + (p * 14).toFixed(2) + 'px)' : '');
    },
    pixelate: (e, inc) => {
      const n = 2 * Math.round(1 + 15 * Math.sin(Math.PI * e)); // block px: 2 .. 32 .. 2
      const k = clamp((e - 0.4) / 0.2);
      return S(inc ? k : 1 - k, '', '', n > 2 ? pixelFilter(n) : '');
    },
  };

  R.profile = null;
  R.styles = { apply, element, transitions, profiles: Object.keys(PROFILES) };
})();
