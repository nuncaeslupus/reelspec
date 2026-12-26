// Reading pace (defaults.pace: reveal): [data-read] text blocks shown as they are read.
//
//   reelspec.reveal.pace(board, scene) -> 'reveal' | 'hold'
//   reelspec.reveal.plan(sc, board) -> plan | null   after layout; null under pace: hold
//   reelspec.reveal.clear()                          before drawing a frame
//   reelspec.reveal.apply(plan, t)                   hides the plan's units not yet shown at t
//   reelspec.reveal.hidden() -> (node, offset) -> whether that letter is hidden this frame
//   reelspec.reads() -> [{end, words, lines}]        per loaded scene, for reelspec.timeline
//
// A block starts when it first shows (probed on the scene's own update every STEP s), or
// when the block before it has been read, whichever is later; it reads for words / wpm, its
// units (words, lines or characters for `type`; a `.pill` command is one unit) spread evenly over that time. The mode is
// `defaults.reveal`, else the theme's motion profile's (`reelspec.profile.reveal`), else words. `end` is when
// the scene's last unit shows. A block whose text an animation changes (typed) is left out:
// it is read as it animates; so is one whose text node an update replaces. One that comes in letter by letter
// (actions/letters.js), and maths ([data-whole]), shows whole and is read from then on. Hidden text is
// painted transparent through the CSS Highlight API, so the DOM and layout never change.
// Frame = f(t): no state between frames.
'use strict';
(() => {
  const WPM = 220, STEP = 0.05, SHOWN = 0.01;
  const hide = new Highlight();
  CSS.highlights.set('reelspec-hide', hide);

  const MODES = { word: 'words', line: 'lines', type: 'type' }; // profile reveal -> mode
  const modeOf = (defaults) => defaults.reveal || MODES[(reelspec.profile || {}).reveal] || 'words';
  const paceOf = (board, scene) => scene.pace || (board.defaults || {}).pace || 'reveal';

  // How much of e shows: its and its ancestors' opacity, 0 when any is undisplayed or hidden.
  function shown(e, root) {
    let op = 1;
    for (let n = e; n && n !== root; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
      op *= parseFloat(cs.opacity);
    }
    return op;
  }

  // Each word of e as a Range, in document order.
  // A word that a text's `words` split (a coloured "Free" and its comma) is still one.
  function words(e) {
    const split = e.querySelector('[data-word]') != null;
    let open = false; // the text so far ends inside a word
    const out = [], walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      for (const m of n.data.matchAll(/\S+/g)) {
        if (split && open && m.index === 0) { out[out.length - 1].setEnd(n, m[0].length); continue; }
        const r = new Range(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); out.push(r);
      }
      if (n.data) open = /\S$/.test(n.data);
    }
    return out;
  }
  // Each character of a word's range, as [text node, offset].
  function letters(r) {
    if (r.startContainer === r.endContainer) return Array.from({ length: r.endOffset - r.startOffset }, (_, c) => [r.startContainer, r.startOffset + c]);
    const out = [], walk = document.createTreeWalker(r.commonAncestorContainer, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!r.intersectsNode(n)) continue;
      const a = n === r.startContainer ? r.startOffset : 0, b = n === r.endContainer ? r.endOffset : n.length;
      for (let c = a; c < b; c++) out.push([n, c]);
    }
    return out;
  }

  // Line index of each word: a new line when a word starts below the previous one's middle.
  function lineOf(ws) {
    let line = 0, prev = null;
    return ws.map((r) => {
      const b = r.getBoundingClientRect();
      if (prev && b.top > prev.top + prev.height / 2) line++;
      prev = b;
      return line;
    });
  }

  // Units of a block at word offsets `at` (0 .. words): its words, lines or characters.
  function units(ws, mode) {
    if (mode === 'whole') { // one unit: a command shown cut reads as wrong
      const u = new Range(); u.setStart(ws[0].startContainer, ws[0].startOffset);
      u.setEnd(ws[ws.length - 1].endContainer, ws[ws.length - 1].endOffset);
      return [{ range: u, at: 0 }];
    }
    if (mode === 'lines') {
      const li = lineOf(ws), out = [];
      ws.forEach((r, k) => {
        if (k && li[k] === li[k - 1]) { out[out.length - 1].range.setEnd(r.endContainer, r.endOffset); return; }
        const u = new Range(); u.setStart(r.startContainer, r.startOffset); u.setEnd(r.endContainer, r.endOffset);
        out.push({ range: u, at: k });
      });
      return out;
    }
    if (mode === 'type') {
      const chars = ws.flatMap((r) => letters(r).map(([n, c]) => {
        const u = new Range(); u.setStart(n, c); u.setEnd(n, c + 1);
        return u;
      }));
      return chars.map((range, c) => ({ range, at: c / chars.length * ws.length }));
    }
    return ws.map((range, k) => ({ range, at: k }));
  }

  // Static ranges: seek() re-attaches the scenes, which would collapse live ones.
  const fixed = (r) => new StaticRange({ startContainer: r.startContainer, startOffset: r.startOffset, endContainer: r.endContainer, endOffset: r.endOffset });

  // Where a place in e stands in its text, and the range from one such count to another: a
  // `set` that gives a text other `words` swaps its text nodes, not its text.
  function count(e, node, offset) {
    const r = document.createRange(); r.setStart(e, 0); r.setEnd(node, offset);
    return r.toString().length;
  }
  // None while e reads otherwise than `text`, the text counted: a `set` may change that too.
  function between({ e, from, to, text }) {
    if (e.textContent !== text) return null;
    const at = {}, walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    let n = walk.nextNode(), seen = 0;
    for (; n; seen += n.length, n = walk.nextNode()) {
      if (!at.startContainer && from < seen + n.length) Object.assign(at, { startContainer: n, startOffset: from - seen });
      if (to <= seen + n.length) return new StaticRange({ ...at, endContainer: n, endOffset: to - seen });
    }
    return null;
  }

  function plan(sc, board) {
    if (paceOf(board, sc.scene) !== 'reveal') return null;
    now = null;
    const defaults = board.defaults || {}, per = 60 / (defaults.pace_wpm || WPM), mode = modeOf(defaults);
    const els = [...sc.el.querySelectorAll('[data-read]')].filter((e) => !e.parentElement.closest('[data-read]'));
    const until = Math.max(sc.dur, sc.anim), vis = sc.el.style.visibility;
    sc.el.style.visibility = 'visible'; // .scene hides it, and visibility is inherited
    sc.upd(until);
    const blocks = els.map((e, i) => ({ e, i, text: e.textContent, ws: words(e), at: null, typed: false, whole: e.dataset.whole != null }))
      .filter((b) => b.ws.length);
    for (const b of blocks) b.nodes = b.ws.map((r) => r.startContainer); // live ranges would follow a swap
    for (const b of blocks) b.lines = b.whole ? 1 : new Set(lineOf(b.ws)).size; // a fraction is no two lines
    const unitsOf = (b) => units(b.ws, b.e.matches('.pill') ? 'whole' : mode);
    // a text whose nodes `words` swap: its units are found again by count, taken before they change
    for (const b of blocks) {
      if (b.e.closest('[data-worded]')) b.units = unitsOf(b).map(({ range: r, at }) => ({ e: b.e, text: b.text, from: count(b.e, r.startContainer, r.startOffset), to: count(b.e, r.endContainer, r.endOffset), at }));
    }
    let open = blocks;
    for (let k = 0; open.length && k * STEP <= until + 1e-9; k++) {
      const t = k * STEP;
      sc.upd(t);
      for (const b of open) {
        const fx = b.e.closest('[data-fx]'); // it hides what it holds, so look from it up
        if (b.e.textContent !== b.text) b.typed = true;
        else if (fx && fx.dataset.fx === 'pair') b.whole = true;
        else if (b.at == null && shown(fx || b.e, sc.el) > SHOWN) b.at = t;
      }
      open = open.filter((b) => !b.typed && b.at == null);
    }
    // an update that replaces a block's text node (same text) would leave its hide on a
    // detached node: probe a few times and leave such a block out
    for (const t of [0, until / 3, 2 * until / 3, until]) {
      sc.upd(t);
      for (const b of blocks) if (!b.nodes.every((n) => n.isConnected)) b.lost = true;
    }
    sc.el.style.visibility = vis;
    for (const b of blocks) if (b.e.textContent !== b.text) b.typed = true;
    const read = blocks.filter((b) => !b.typed && (!b.lost || b.units) && b.at != null)
      .sort((a, b) => a.at - b.at || a.i - b.i);
    let free = 0, end = 0, nwords = 0, lines = 0;
    const out = read.map((b) => {
      const start = Math.max(b.at, free), us = b.units || unitsOf(b).map((u) => ({ range: fixed(u.range), at: u.at }));
      free = start + b.ws.length * per;
      end = Math.max(end, start + us[us.length - 1].at * per);
      nwords += b.ws.length; lines = Math.max(lines, b.lines);
      return { start, per, units: b.whole ? [] : us };
    });
    return { blocks: out, end, words: nwords, lines };
  }

  let now = null; // unit -> range of those found by count, in the scene being drawn
  // The hidden units, each with a name of its own (scene drawn, block, unit): no attribute in the
  // page tells them. Whatever adds to `hide` or takes from it does the same here.
  const left = new Map();
  let drawn = 0;
  const clear = () => { hide.clear(); now = null; left.clear(); drawn = 0; };

  function apply(p, t) {
    now = null;
    drawn++;
    if (!p) return;
    now = new Map();
    for (const [i, b] of p.blocks.entries()) {
      for (const [k, u] of b.units.entries()) {
        const range = t < b.start + u.at * b.per && (u.range || between(u));
        u.name = `${drawn}.${i}.${k}`;
        if (range) { hide.add(range); left.set(u, u.name); }
        if (u.e && range !== false) now.set(u, range); // null: found once its text is back
      }
    }
  }
  // The text nodes in x were replaced while its scene is drawn: hide the new ones.
  function refill(x) {
    if (!now) return;
    for (const [u, old] of now) {
      if (!u.e.contains(x)) continue;
      if (old) hide.delete(old);
      const range = between(u);
      if (range) { hide.add(range); left.set(u, u.name); } else left.delete(u);
      now.set(u, range);
    }
  }

  function hidden() {
    const spans = [...hide].map((u) => {
      const r = document.createRange(); r.setStart(u.startContainer, u.startOffset); r.setEnd(u.endContainer, u.endOffset);
      return r;
    });
    return (node, offset) => spans.some((r) => r.isPointInRange(node, offset) && r.comparePoint(node, offset + 1) <= 0);
  }

  reelspec.reveal = { pace: paceOf, plan, clear, apply, refill, hidden, left: () => [...left.values()].sort() };
  reelspec.reads = () => reelspec.scenes().map((sc) => {
    const p = sc.plan;
    return p ? { end: p.end, words: p.words, lines: p.lines } : { end: 0, words: 0, lines: 0 };
  });
})();
