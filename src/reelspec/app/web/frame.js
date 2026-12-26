// Runs in the closed frame, after the renderer: draws what the window tells it to. The board
// may hold parts of any author, so this page has no origin, no network and no way to the
// window but the messages below, which the window reads as plain data.
(() => {
  const MARK = '\0reelspec-asset:';
  const nonce = document.currentScript.nonce;
  const held = new Map(); // long strings of the board, by id (see live.py)
  let ran = 0; // plugin scripts added
  const say = (data) => parent.postMessage(data, '*');

  const whole = (v) => {
    if (typeof v === 'string') return v.startsWith(MARK) ? held.get(v.slice(MARK.length)) : v;
    if (Array.isArray(v)) return v.map(whole);
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, whole(x)]));
    return v;
  };

  // --- what is at a point, and where a chosen thing is ---------------------------------------
  // Places are JSON pointers of the whole board; this page may hold only one of its scenes.
  let first = 0; // the number of the first scene here
  let chosen = '';
  let nodes = new Map(); // an element's node -> its place here
  let drawn = new Map(); // an element's node -> the part of it that shows
  const abroad = (p) => p.replace(/^\/scenes\/(\d+)/, (_, i) => '/scenes/' + (Number(i) + first));
  const here = (p) => p.replace(/^\/scenes\/(\d+)/, (_, i) => '/scenes/' + (Number(i) - first));

  function learn() {
    nodes = new Map();
    drawn = new Map();
    window.reelspec.scenes().forEach((sc, i) => {
      nodes.set(sc.el, '/scenes/' + i);
      for (const it of (sc.upd && sc.upd.items) || []) {
        if (!it.ptr) continue;
        nodes.set(it.node, '/scenes/' + i + it.ptr);
        if (it.content) drawn.set(it.node, it.content);
      }
    });
  }

  function seen(node) {
    let alpha = 1;
    for (let e = node; e && e.nodeType === 1; e = e.parentElement) alpha *= Number(getComputedStyle(e).opacity);
    return alpha > 0.05 && getComputedStyle(node).visibility === 'visible';
  }

  function placeOf(node) {
    for (let e = node; e; e = e.parentElement) {
      if (e.dataset && e.dataset.pointer) return { place: e.dataset.pointer, node: e };
      if (nodes.has(e)) return { place: nodes.get(e), node: e };
    }
    return null;
  }

  function at(x, y) {
    const all = document.createElement('style');
    all.textContent = '*{pointer-events:auto!important}';
    document.head.append(all);
    const under = document.elementsFromPoint(x, y);
    all.remove();
    let scene = null;
    for (const node of under) {
      const found = placeOf(node);
      if (!found || !seen(node)) continue;
      if (/^\/scenes\/\d+$/.test(found.place)) scene = scene || found; else return found;
    }
    return scene;
  }

  function boxOf(node) {
    const r = node.getBoundingClientRect();
    return seen(node) ? [r.left, r.top, r.width, r.height] : null;
  }

  function nodeAt(place) {
    for (let p = here(place); p.split('/').length > 3; p = p.slice(0, p.lastIndexOf('/'))) {
      for (const [node, q] of nodes) if (q === p) return drawn.get(node) || node;
      const node = document.querySelector(`[data-pointer="${CSS.escape(p)}"]`);
      if (node) return node;
    }
    return null;
  }
  const follow = () => { if (chosen) { const node = nodeAt(chosen); say({ kind: 'box', box: node && boxOf(node) }); } };

  const orders = {
    choose({ place }) { chosen = place; follow(); },
    pick({ x, y, hover }) {
      const found = at(x, y);
      if (hover) { say({ kind: 'under', box: found && !/^\/scenes\/\d+$/.test(found.place) ? boxOf(drawn.get(found.node) || found.node) : null }); return; }
      const look = found ? getComputedStyle(found.node) : null;
      // the element's own size, without the page's zoom and the camera's
      say({ kind: 'picked', place: found ? abroad(found.place) : '', color: look && look.color, size: look && parseFloat(look.fontSize) });
    },
    async load({ id, board, assets, texts, scripts, t, clear, scene, place }) {
      try {
        for (const [name, text] of texts) held.set(name, text);
        for (const text of scripts.slice(ran)) {
          const el = document.createElement('script');
          el.nonce = nonce;
          el.textContent = text;
          document.body.appendChild(el);
        }
        ran = Math.max(ran, scripts.length);
        document.documentElement.classList.toggle('no-bg', clear);
        await window.reelspec.load(whole(board));
        await document.fonts.ready;
        window.reelspec.seek(t);
        first = scene;
        learn();
        chosen = place;
        follow();
        const keep = new Set(assets);
        for (const name of held.keys()) if (!keep.has(name)) held.delete(name);
        say({ kind: 'loaded', id });
      } catch (err) {
        say({ kind: 'failed', id, why: String((err && err.message) || err) });
      }
    },
    seek({ t }) { window.reelspec.seek(t); follow(); },
    clear({ on }) { document.documentElement.classList.toggle('no-bg', on); },
  };

  // only the last of the seeks that wait is worth drawing
  let next = null;
  addEventListener('message', (e) => {
    if (e.source !== parent || !Object.hasOwn(orders, e.data.do)) return;
    if (e.data.do !== 'seek') { orders[e.data.do](e.data); return; }
    if (next === null) setTimeout(() => { const last = next; next = null; try { orders.seek(last); } catch { /* not loaded yet */ } });
    next = e.data;
  });
  say({ kind: 'up' });
})();
