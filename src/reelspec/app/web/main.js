// The window: which storyboard is open, the video, and the buttons under it.
import { get, listen, post } from './api.js';
import { Player } from './player.js';

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const player = new Player($('stage'));
let scenes = [];

const clock = (t) => `${Math.floor(t / 60)}:${(Math.floor((t % 60) * 10) / 10).toFixed(1).padStart(4, '0')}`;
const view = (name) => { document.body.dataset.view = name; };
const titleOf = (path) => path.split('/').pop().replace(/\.(ya?ml|json)$/, '');

// --- one line for what went wrong; the last good video stays ----------------------------------
const troubles = { link: '', open: '', board: '', video: '', note: '' }; // the first one counts
function trouble(kind, words = '') {
  troubles[kind] = words;
  const now = Object.values(troubles).find(Boolean) || '';
  $('notice').textContent = now;
  $('notice').hidden = !now;
  $('notice').classList.toggle('quiet', now === troubles.note);
}

// --- storyboards ------------------------------------------------------------------------------
const when = (seconds) => {
  const days = Math.floor((Date.now() / 1000 - seconds) / 86400);
  if (days < 1) return new Date(seconds * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return new Date(seconds * 1000).toLocaleDateString([], { day: 'numeric', month: 'short', year: days > 300 ? 'numeric' : undefined });
};
async function open(path) {
  closeMenu();
  try { await post('open', { path }); trouble('open'); } catch (err) { trouble('open', err.message); }
}
const items = ({ boards, open: now }) => boards.map((b) => {
  const item = el('button', { className: 'item', title: b.path, onclick: () => open(b.path) }, el('b', {}, titleOf(b.path)), el('small', {}, when(b.changed)));
  if (b.path === now) item.setAttribute('aria-current', 'true');
  return item;
});

async function choose() {
  const list = await get('boards');
  if (list.open) return;
  if (list.boards.length === 1) { open(list.boards[0].path); return; }
  $('start').replaceChildren(el('div', {}, ...(list.boards.length
    ? [el('h1', {}, 'Which video?'), ...items(list)]
    : [el('h1', {}, 'No videos here yet'), el('p', {}, `The folder "${list.folder}" has no storyboards. Add one and it opens here by itself.`)])));
  view('pick');
  if (!list.boards.length) setTimeout(() => { if (document.body.dataset.view === 'pick') choose(); }, 2000);
}

function closeMenu() { $('menu').hidden = true; $('boards').setAttribute('aria-expanded', 'false'); }
$('boards').onclick = async () => {
  if (!$('menu').hidden) { closeMenu(); return; }
  $('menu').replaceChildren(...items(await get('boards')), el('div', { className: 'last' }, el('button', { className: 'item', onclick: quit }, 'Quit reelspec')));
  $('menu').hidden = false;
  $('boards').setAttribute('aria-expanded', 'true');
  $('menu').querySelector('button').focus();
};
addEventListener('pointerdown', (e) => { if (!e.target.closest('#menu, #boards')) closeMenu(); });

let over = false;
async function quit() {
  over = true;
  closeMenu();
  player.pause();
  await post('quit').catch(() => {});
  trouble('link', 'reelspec has ended. You can close this window.');
}

// --- time ---------------------------------------------------------------------------------------
const RULES = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];
function drawStrip() {
  const total = player.total || 1, width = $('strip').clientWidth;
  const at = (t) => (100 * t) / total + '%';
  $('scenes').replaceChildren(...scenes.map((s, i) => {
    const end = i + 1 < scenes.length ? scenes[i + 1].start : total;
    const block = el('div', { title: s.name }, el('b', {}, String(i + 1)));
    if (((end - s.start) / total) * width > 56) block.append(s.name); // a cut word says less than none
    block.style.left = at(s.start);
    block.style.width = at(end - s.start);
    return block;
  }));
  const every = RULES.find((r) => (r / total) * width >= 64) || 1200;
  const marks = [];
  for (let t = 0; t < total; t += every) {
    const mark = el('i', {}, every < 1 ? clock(t) : clock(t).slice(0, -2));
    mark.style.left = at(t);
    marks.push(mark);
  }
  $('ruler').replaceChildren(...marks);
  $('strip').setAttribute('aria-valuemax', String(total));
}
const sceneAt = (t) => scenes.findLastIndex((s) => s.start <= t + 1e-6);

function drawTime() {
  const { t, total } = player;
  $('time').textContent = clock(t);
  $('head').style.left = (100 * t) / (total || 1) + '%';
  $('strip').setAttribute('aria-valuenow', t.toFixed(2));
  $('strip').setAttribute('aria-valuetext', clock(t));
  const now = sceneAt(t);
  [...$('scenes').children].forEach((block, i) => block.classList.toggle('on', i === now));
}
player.addEventListener('time', drawTime);
player.addEventListener('state', () => {
  document.body.classList.toggle('playing', player.playing);
  const word = player.playing ? 'Pause' : 'Play';
  $('play').title = word + ' (Space)';
  $('play').setAttribute('aria-label', word);
});
player.addEventListener('video', () => {
  scenes = player.now.scenes;
  $('total').textContent = clock(player.total);
  trouble('video');
  view('video');
  drawStrip();
  drawTime();
});
player.addEventListener('trouble', (e) => trouble('video', e.detail));
new ResizeObserver(() => { if (player.front) drawStrip(), drawTime(); }).observe($('strip'));

const strip = $('strip');
const scrub = (e) => { const r = strip.getBoundingClientRect(); player.seek(((e.clientX - r.left) / r.width) * player.total); };
strip.addEventListener('pointerdown', (e) => { if (e.button) return; strip.setPointerCapture(e.pointerId); player.pause(); scrub(e); });
strip.addEventListener('pointermove', (e) => { if (strip.hasPointerCapture(e.pointerId)) scrub(e); });

const jump = (by) => {
  const now = sceneAt(player.t);
  // back goes to the start of this scene first, as every player does
  const to = by < 0 && player.t - (scenes[now]?.start ?? 0) > 0.7 ? now : now + by;
  player.seek(to >= scenes.length ? player.total : scenes[Math.max(0, to)]?.start ?? 0);
};
const loop = () => { player.loop = !player.loop; $('loop').setAttribute('aria-pressed', String(player.loop)); };
const full = () => { if (document.fullscreenElement) document.exitFullscreen(); else $('stage').requestFullscreen(); };
const step = (e, by) => { player.pause(); player.seek(player.t + (e.shiftKey ? by : by / (player.now?.fps || 30))); };
$('play').onclick = () => player.toggle();
$('back').onclick = () => jump(-1);
$('ahead').onclick = () => jump(1);
$('loop').onclick = loop;
$('full').onclick = full;
$('stage').onclick = () => player.toggle();
$('stage').ondblclick = full;

const KEYS = {
  ' ': () => player.toggle(), ArrowLeft: (e) => step(e, -1), ArrowRight: (e) => step(e, 1),
  ArrowUp: () => jump(-1), ArrowDown: () => jump(1), Home: () => player.seek(0), End: () => player.seek(player.total), l: loop, f: full,
};
addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { closeMenu(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey || !player.front || !$('menu').hidden) return;
  if (e.target.closest('input, textarea, select, [contenteditable]')) return;
  if (e.key === ' ' && e.target.closest('button')) e.target.blur(); // the space bar always plays
  const act = KEYS[e.key.length === 1 ? e.key.toLowerCase() : e.key];
  if (act) { e.preventDefault(); act(e); }
});

// --- what the app says --------------------------------------------------------------------------
const plain = (findings) => {
  const [first] = findings, more = findings.length - 1;
  return `This can't be drawn yet: ${first.message}${more > 0 ? ` (and ${more} more)` : ''}${player.front ? ' You see the last version that worked.' : ''}`;
};
const waiting = (words) => { $('start').replaceChildren(el('p', {}, words)); view('wait'); };
const NOTES = {
  'E-FONT': 'A font could not be fetched, so some text looks different here.',
  'W-TRUST': 'This project has plugins, which are code. They stay off until you run: reelspec trust',
};
const note = (found) => found.map((f) => NOTES[f.code]).find(Boolean) || '';
let shown = '';
const hear = {
  opened({ path }) {
    if (path !== shown) { player.reset(); waiting(`Opening ${titleOf(path)}…`); }
    shown = path;
    trouble('board');
    trouble('video');
    $('name').textContent = titleOf(path);
    document.title = `${titleOf(path)} · reelspec`;
  },
  board(event) { trouble('board'); trouble('note', note(event.notes)); player.show(event); },
  problem({ findings }) { trouble('board', plain(findings)); if (!player.front) waiting(''); },
};
listen((event) => hear[event.kind]?.(event), (up) => {
  if (over) return;
  trouble('link', up ? '' : 'reelspec is not running. Start it again with: reelspec app');
  if (up) choose().catch(() => {});
});
