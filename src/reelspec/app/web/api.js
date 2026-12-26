// Requests to the app. The key came in the address, after `#`, and goes in a header.
const fromAddress = location.hash.slice(1);
if (fromAddress) {
  sessionStorage.setItem('key', fromAddress);
  history.replaceState(null, '', '/');
}
const headers = { 'X-Reelspec-Key': sessionStorage.getItem('key') || '' };

async function answer(reply) {
  if (reply.ok) return reply;
  const { error } = await reply.json().catch(() => ({ error: '' }));
  throw new Error(error || 'The app did not answer.');
}

export const get = async (name) => (await answer(await fetch('/api/' + name, { headers }))).json();
export const text = async (name) => (await answer(await fetch('/api/' + name, { headers }))).text();
export const post = async (name, body = {}) => (await answer(await fetch('/api/' + name, {
  method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(body),
}))).json();

function tell(hear, line) {
  try { hear(JSON.parse(line)); } catch (err) { console.error(err); } // the line stays open
}

/** Calls `hear(event)` for each event and `link(true | false)` when the app comes and goes. */
export async function listen(hear, link) {
  for (;;) {
    try {
      const reply = await answer(await fetch('/api/events', { headers }));
      link(true);
      const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader();
      let rest = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        const lines = (rest + value).split('\n');
        rest = lines.pop();
        for (const line of lines) if (line) tell(hear, line);
      }
    } catch { /* the app is gone: say it and keep looking */ }
    link(false);
    await new Promise((ok) => setTimeout(ok, 1500));
  }
}
