// Locale text in the page, for a board Python filled for one locale (`_locale`).
//
//   reelspec.i18n.text(root, board)          after build: lang, dir="rtl" (RTL locales) and the
//                                            pinned script fallbacks (`_fallbacks`) on text
//   reelspec.i18n.shrink(el, board, scales)  at rest: under fit: shrink, overflowing text
//                                            shrinks to the largest whole px that fits, never
//                                            below `_fontMin` (page px, over its on-screen scale)
//   reelspec.i18n.missing(e, board)          -> the characters of e no font draws ('' if none)
//
// Layouts are not mirrored: only text nodes get `dir`. A shrunk node keeps its size before in
// data-shrunk, which measure() reports. A character is missing when the page's
// document.fonts.check fails for it, or when it draws exactly as a code point no font has
// (U+10FFFD): the same .notdef box.
(() => {
  const RTL = ['ar', 'he', 'fa', 'ur'];
  const SKIP = /[\p{Z}\p{Cc}\p{Cf}\p{M}]/u;
  const NONE = '\u{10FFFD}';
  const lang = (board) => (board._locale || '').split('-')[0].toLowerCase();
  const cache = new Map(); // font + character -> missing, for one load
  const nodes = (root) => root.querySelectorAll('[data-pointer]');

  function text(root, board) {
    cache.clear();
    if (!board._locale) return;
    const rtl = RTL.includes(lang(board));
    const fallbacks = (board._fallbacks || []).map((f) => '"' + f + '"').join(', ');
    nodes(root).forEach((e) => {
      e.lang = board._locale;
      if (rtl) e.dir = 'rtl';
      if (fallbacks) {
        const [first, ...rest] = getComputedStyle(e).fontFamily.split(',');
        e.style.fontFamily = [first, fallbacks, ...rest].join(',');
      }
    });
  }

  // The same rule as E-OVERFLOW (checks/browser.py): needs more than its box by half a line
  // (a store picture's wrapped text: by 1 px across),
  // or its box runs past the frame.
  function overflows(e, px, k = 1) { // k: the page px of a design px (reelspec.js pageScale)
    const slack = 0.5 * px, r = e.getBoundingClientRect(), z = e.currentCSSZoom || 1; // r: page px
    const side = 'wrap' in e.dataset ? 1 : slack; // wrapped text: the line is its room, exactly
    if (e.scrollHeight > e.clientHeight + slack || e.scrollWidth > e.clientWidth + side) return true;
    return r.left < -1 || r.top < -1 || r.left + e.clientWidth * z * k > innerWidth + 1 || r.top + e.clientHeight * z * k > innerHeight + 1;
  }

  function shrink(el, board, scales, k) {
    nodes(el).forEach((e) => {
      if (getComputedStyle(e).display === 'inline') return;
      const from = parseFloat(getComputedStyle(e).fontSize);
      const min = Math.ceil((board._fontMin || 0) / ((scales && scales.get(e)) || 1) / (e.currentCSSZoom || 1));
      if (min >= from || !overflows(e, from, k)) return;
      const at = (px) => { e.style.fontSize = px + 'px'; return !overflows(e, px, k); };
      let lo = min, hi = Math.ceil(from); // lo fits (or is the floor), hi does not; both whole px
      if (at(lo)) {
        while (hi - lo > 1) { const mid = Math.floor((lo + hi) / 2); if (at(mid)) lo = mid; else hi = mid; }
        at(lo);
      }
      e.dataset.shrunk = String(from);
    });
  }

  let pad = null;
  function drawn(font, ch) {
    pad = pad || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    pad.canvas.width = pad.canvas.height = 64;
    pad.font = font; pad.textBaseline = 'top';
    pad.fillText(ch, 8, 8);
    return pad.measureText(ch).width + ':' + pad.getImageData(0, 0, 64, 64).data.join();
  }
  function missing(e, board) {
    if (!board || !board._locale) return '';
    const cs = getComputedStyle(e), font = cs.fontStyle + ' ' + cs.fontWeight + ' 32px ' + cs.fontFamily;
    let out = '';
    for (const ch of new Set(e.textContent)) {
      if (SKIP.test(ch)) continue;
      const key = font + '\n' + ch;
      if (!cache.has(key)) {
        if (!cache.has(font)) cache.set(font, drawn(font, NONE));
        cache.set(key, !document.fonts.check(font, ch) || drawn(font, ch) === cache.get(font));
      }
      if (cache.get(key)) out += ch;
    }
    return out;
  }

  window.reelspec.i18n = { text, shrink, missing };
})();
