// The window: which storyboard is open, the video, and the buttons under it.
import { get, listen, post } from './api.js';
import { Chat } from './chat.js';
import { Footage } from './footage.js';
import { Panel } from './panel.js';
import { Player } from './player.js';
import { said } from './words.js';

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const player = new Player($('stage'));
const panel = new Panel($('side'), player);
const footage = new Footage(player);
const chat = new Chat($('chat'));
let scenes = [];

const clock = (t) => `${Math.floor(t / 60)}:${(Math.floor((t % 60) * 10) / 10).toFixed(1).padStart(4, '0')}`;
const view = (name) => { document.body.dataset.view = name; };
const titleOf = (path) => path.split('/').pop().replace(/\.(ya?ml|json)$/, '');

// --- one line for what went wrong; the last good video stays ----------------------------------
const troubles = { link: '', edit: '', open: '', board: '', video: '', footage: '', note: '' }; // the first one counts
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

async function example() {
  try { await post('example', {}); } catch (err) { trouble('open', err.message); }
}
async function choose() {
  const list = await get('boards');
  if (list.open) return;
  if (list.boards.length === 1) { open(list.boards[0].path); return; }
  $('start').replaceChildren(el('div', {}, ...(list.boards.length
    ? [el('h1', {}, 'Which video?'), ...items(list)]
    : [el('h1', {}, 'No videos here yet'), el('p', {}, `The folder "${list.folder}" has no videos. Say in the chat what your video is about, and it appears here.`), el('button', { className: 'big', onclick: example }, 'Or start from an example')])));
  if (!list.boards.length) chat.focus();
  view('pick');
  if (!list.boards.length) setTimeout(() => { if (document.body.dataset.view === 'pick') choose(); }, 2000);
}

const MENUS = [['menu', 'boards'], ['steps', 'past'], ['files', 'export']];
function closeMenu() { for (const [menu, button] of MENUS) { $(menu).hidden = true; $(button).setAttribute('aria-expanded', 'false'); } }
function openMenu(menu, button, ...kids) {
  const asked = document.activeElement === $(button) || $(menu).contains(document.activeElement);
  closeMenu();
  $(menu).replaceChildren(...kids);
  $(menu).hidden = false;
  $(button).setAttribute('aria-expanded', 'true');
  if (asked) $(menu).querySelector('button')?.focus(); // never away from what someone is typing
}
$('boards').onclick = async () => {
  if (!$('menu').hidden) { closeMenu(); return; }
  openMenu('menu', 'boards', ...items(await get('boards')), el('div', { className: 'last' }, el('button', { className: 'item', onclick: quit }, 'Quit reelspec')));
};

// --- undo ------------------------------------------------------------------------------------
let steps = [];
async function move(name, body) {
  closeMenu();
  await panel.flush();
  try {
    const { version } = await post(name, body);
    player.settle(version);
    trouble('edit');
  } catch (err) { trouble('edit', `Nothing was changed: ${err.message}.`); }
}
const BY = { start: 'As it was opened', outside: 'Changed in another program' };
$('undo').onclick = () => move('undo');
$('redo').onclick = () => move('redo');
$('past').onclick = () => {
  if (!$('steps').hidden) { closeMenu(); return; }
  openMenu('steps', 'past', ...steps.map((s) => {
    const item = el('button', { className: 'item', onclick: () => move('restore', { step: s.index }) }, el('b', {}, s.what || BY[s.by] || 'Change'), el('small', {}, when(s.when)));
    if (s.now) item.setAttribute('aria-current', 'true');
    return item;
  }));
};
addEventListener('pointerdown', (e) => { if (!e.target.closest('.menu, [aria-haspopup]')) closeMenu(); });

// --- the video file ------------------------------------------------------------------------------
const KINDS = [
  ['mov', 'For a video editor', 'MOV without background, to lay over your footage'],
  ['mp4', 'To publish', 'MP4, plays everywhere'],
  ['gif', 'For a web page', 'GIF, plays by itself and without sound'],
  ['draft', 'A quick look', 'Small MP4, ready much sooner'],
];
let making = null; // the last news of the export
let seen = false; // its end was shown: the next click starts another
async function start(kind, force = false) {
  await panel.flush();
  try { await post('export', { format: kind, force }); } catch (err) { making = { state: 'failed', error: err.message }; showExport(); }
}
const about = (...kids) => el('div', { className: 'about' }, ...kids);
const act = (words, onclick) => el('button', { className: 'do', onclick }, words);
const kinds = () => KINDS.map(([kind, name, more]) => el('button', { className: 'item kind', onclick: () => start(kind) }, el('b', {}, name), el('small', {}, more)));
function found(list, most = 4) {
  const all = said(list);
  const go = ({ place }) => { player.seek(scenes[place.split('/')[2]]?.start ?? 0); select(place); };
  return [...all.slice(0, most).map((one) => (one.place
    ? el('button', { className: 'item found', title: one.more, onclick: () => go(one) }, one.words)
    : el('p', { className: 'small', title: one.more }, one.words))),
  ...(all.length > most ? [el('p', { className: 'small' }, `And ${all.length - most} more.`)] : [])];
}
const SAYS = {
  working: () => [el('p', {}, making.part >= 0.9 ? 'Putting the video together…' : 'Drawing the video…'), el('progress', { value: making.part }), act('Cancel', () => post('export/cancel').catch(() => {}))],
  done: () => [el('p', {}, el('b', {}, making.file), ' is ready, in the folder "exports".'), ...(making.findings.length ? [el('p', {}, 'Worth a look:'), ...found(making.findings)] : []),
    act('Show in folder', () => post('export/show').catch((err) => trouble('edit', `${making.file}: ${err.message}.`)))],
  stopped: () => [el('p', {}, el('b', {}, 'Something looks wrong, so it was not made:')), ...found(making.findings.filter((f) => f.severity === 'error')), act('Export anyway', () => start(making.format, true)), act('Close', closeMenu)],
  failed: () => [el('p', {}, el('b', {}, 'It could not be made: '), making.error)],
};
function showExport() {
  const says = SAYS[making?.state];
  seen = Boolean(making) && making.state !== 'working';
  openMenu('files', 'export', ...(says ? [about(...says())] : kinds()));
}
$('export').onclick = () => {
  if (!$('files').hidden) { closeMenu(); return; }
  if (seen) making = null;
  showExport();
};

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
    if (s.name !== 'scene' && ((end - s.start) / total) * width > 56) block.append(s.name); // a cut word says less than none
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
  $('export').disabled = false;
  drawStrip();
  drawTime();
  if (!player.trials.size) panel.refresh(player.now);
});
player.addEventListener('trouble', (e) => trouble('video', e.detail));
new ResizeObserver(() => { if (player.front) drawStrip(), drawTime(); }).observe($('strip'));

const strip = $('strip');
let from = 0;
const scrub = (e) => { const r = strip.getBoundingClientRect(); player.seek(((e.clientX - r.left) / r.width) * player.total); };
strip.addEventListener('pointerdown', (e) => { if (e.button) return; strip.setPointerCapture(e.pointerId); from = e.clientX; player.pause(); scrub(e); });
strip.addEventListener('click', (e) => { // a click, not a drag, also chooses the scene
  if (Math.abs(e.clientX - from) < 4) select('/scenes/' + Math.max(0, sceneAt(player.t)));
});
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

// --- choosing a thing in the video ----------------------------------------------------------------
function select(place, look) {
  player.choose(place);
  panel.open(place, look).then(() => chat.about(panel.place && panel.found?.name));
}
let typing = false; // the second click of two goes to the words
let last = { t: -1e9, x: 0, y: 0 };
$('stage').addEventListener('pointerdown', (e) => {
  if (e.button || !player.front) return;
  typing = e.timeStamp - last.t < 450 && Math.hypot(e.clientX - last.x, e.clientY - last.y) < 6;
  last = { t: e.timeStamp, x: e.clientX, y: e.clientY };
  player.pause();
  player.pick(e.clientX, e.clientY);
});
let hovered = null;
$('stage').addEventListener('pointermove', (e) => {
  if (player.playing) return;
  if (!hovered) requestAnimationFrame(() => { player.pick(hovered.clientX, hovered.clientY, true); hovered = null; });
  hovered = e;
});
$('stage').addEventListener('pointerleave', () => player.outline(0, null));
const boxes = (box) => (Array.isArray(box) && box.length === 4 && box.every(Number.isFinite) ? box : null);
player.addEventListener('said', async ({ detail: d }) => {
  if (d.kind === 'under') player.outline(0, player.playing ? null : boxes(d.box));
  if (d.kind === 'box') player.outline(1, player.chosen ? boxes(d.box) : null);
  if (d.kind !== 'picked' || typeof d.place !== 'string') return;
  const words = typing;
  player.choose(d.place);
  await panel.open(d.place, { color: String(d.color || ''), size: Number(d.size) });
  chat.about(panel.place && panel.found?.name);
  if (words) $('side').querySelector('textarea')?.select();
});
panel.addEventListener('close', () => select(''));
panel.addEventListener('trouble', (e) => trouble('edit', e.detail));

// --- the creator's footage behind ------------------------------------------------------------------
$('footage').onclick = () => { if (footage.el) footage.close(); else $('footage-file').click(); };
$('footage-file').onchange = (e) => {
  const [file] = e.target.files;
  e.target.value = ''; // the same file can be chosen again
  if (file) { trouble('footage'); footage.open(file); }
};
$('shift-at').onchange = (e) => {
  const parts = e.target.value.trim().split(':').map(Number);
  const at = parts.length < 4 ? parts.reduce((sum, p) => sum * 60 + p, 0) : NaN;
  if (at >= 0) footage.from = at;
  const s = footage.from % 60;
  e.target.value = `${Math.floor(footage.from / 60)}:${s < 10 ? '0' : ''}${Number(s.toFixed(2))}`;
  footage.follow();
};
footage.addEventListener('change', () => {
  $('footage').setAttribute('aria-pressed', String(Boolean(footage.el)));
  $('shift').hidden = !(footage.el instanceof HTMLVideoElement);
});
footage.addEventListener('trouble', (e) => trouble('footage', e.detail));

// --- the chat ------------------------------------------------------------------------------------
chat.addEventListener('send', async ({ detail: { text, model } }) => {
  await panel.flush();
  try {
    await post('chat', { text, model, place: panel.place, t: player.poster ?? player.t });
  } catch (err) { chat.refused(text, err.message); }
});
chat.addEventListener('stop', () => post('chat/stop').catch(() => {}));
chat.addEventListener('new', () => post('chat/new').then(() => get('chat')).then((all) => chat.begin(all)).catch(() => {}));
chat.addEventListener('unselect', () => select(''));
chat.addEventListener('back', ({ detail }) => (detail.now ? move('undo') : move('restore', { step: detail.index - 1 })));
chat.addEventListener('busy', ({ detail }) => { // two hands on one file would undo each other's work
  $('side').inert = detail;
  document.body.classList.toggle('answering', detail);
});

const KEYS = {
  ' ': () => player.toggle(), ArrowLeft: (e) => step(e, -1), ArrowRight: (e) => step(e, 1),
  ArrowUp: () => jump(-1), ArrowDown: () => jump(1), Home: () => player.seek(0), End: () => player.seek(player.total), l: loop, f: full,
  Delete: () => panel.remove(), Backspace: () => panel.remove(),
};
addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { if (MENUS.every(([m]) => $(m).hidden)) select(''); closeMenu(); document.activeElement.blur(); return; }
  const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  if ((e.ctrlKey || e.metaKey) && (key === 'z' || key === 'y') && !e.target.closest('textarea')) {
    e.preventDefault();
    move(key === 'y' || e.shiftKey ? 'redo' : 'undo');
    return;
  }
  if (e.ctrlKey || e.metaKey || e.altKey || !player.front || MENUS.some(([m]) => !$(m).hidden)) return;
  if (e.target.closest('input, textarea, select, summary')) return;
  if (e.key === ' ' && e.target.closest('button')) e.target.blur(); // the space bar always plays
  const act = KEYS[key];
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
    if (path !== shown) { player.reset(); panel.place = ''; waiting(`Opening ${titleOf(path)}…`); }
    shown = path;
    trouble('board');
    trouble('video');
    chat.about('');
    $('name').textContent = titleOf(path);
    document.title = `${titleOf(path)} · reelspec`;
  },
  board(event) { trouble('board'); trouble('note', note(event.notes)); player.show(event); panel.caught(event); },
  history(event) {
    steps = event.steps;
    $('undo').disabled = !event.undo;
    $('redo').disabled = !event.redo;
    $('past').disabled = steps.length < 2;
    chat.steps(steps);
  },
  export(event) {
    const was = making?.state;
    making = event.state === 'cancelled' ? null : event;
    $('export').textContent = making?.state === 'working' ? `Export ${Math.round(100 * making.part)}%` : 'Export';
    if (event.state === 'cancelled') { if (!$('files').hidden) closeMenu(); return; }
    const bar = $('files').querySelector('progress');
    if (bar && event.state === 'working' && event.part < 0.9) bar.value = event.part;
    else if (!$('files').hidden || (was === 'working' && event.state !== 'working')) showExport(); // the end of it is told wherever the user is
  },
  chat(event) { chat.hear(event); },
  problem({ findings }) { trouble('board', plain(findings)); player.stuck(); panel.caught(null); if (!player.front) waiting(''); },
};
listen((event) => hear[event.kind]?.(event), (up) => {
  if (over) return;
  trouble('link', up ? '' : 'reelspec is not running. Start it again with: reelspec app');
  if (up) { choose().catch(() => {}); get('chat').then((all) => chat.begin(all)).catch(() => {}); }
});
