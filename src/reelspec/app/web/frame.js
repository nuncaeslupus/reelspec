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

  const orders = {
    async load({ id, board, assets, texts, scripts, t, clear }) {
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
        const keep = new Set(assets);
        for (const name of held.keys()) if (!keep.has(name)) held.delete(name);
        say({ kind: 'loaded', id });
      } catch (err) {
        say({ kind: 'failed', id, why: String((err && err.message) || err) });
      }
    },
    seek({ t }) { window.reelspec.seek(t); },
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
