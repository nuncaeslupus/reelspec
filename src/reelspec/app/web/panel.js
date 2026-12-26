// The column on the right: what the user clicked, and its controls. A change shows at once in
// the video and is saved a moment after the last touch; nothing here asks for confirmation.
import { get, post } from './api.js';

const WAIT = 350; // ms after the last touch before a change is saved
const PATIENCE = 20000; // ms for the video of a save to come
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const icon = (path) => { const s = document.createElement('span'); s.className = 'icon'; s.style.maskImage = `url(/web/${path}.svg)`; return s; };

/** #rgb, #rrggbbaa, rgb() -> #rrggbb, which is all the browser's colour box takes. */
function hex(color) {
  const c = document.createElement('canvas').getContext('2d');
  c.fillStyle = '#000';
  c.fillStyle = color || '#000';
  const m = /^rgba?\((\d+), (\d+), (\d+)/.exec(c.fillStyle);
  return m ? '#' + m.slice(1).map((n) => Number(n).toString(16).padStart(2, '0')).join('') : c.fillStyle.slice(0, 7);
}

/** What is marked in a box, or where its caret is: a function that does the same in another one. */
function mark(box) {
  if (box.type === 'number') { // it does not say where its caret is
    const all = getSelection().toString() === box.value; // or it was just emptied, to write another
    return (to) => { if (all) to.select(); };
  }
  const { selectionStart: from, selectionEnd: end, selectionDirection: way } = box;
  return from == null ? null : (to) => to.setSelectionRange(from, end, way);
}

/** The place in `after` of what is at `place` in `before`, or '' when nobody can say. */
function follow(place, before, after) {
  const keys = place.split('/').slice(1);
  for (const [i, key] of keys.entries()) {
    if (Array.isArray(before) && Array.isArray(after)) {
      const one = before[key], words = JSON.stringify(one);
      const same = (o) => (one?.id != null ? o?.id === one.id : JSON.stringify(o) === words);
      // with others just like it nobody can tell which of them it is now
      const only = before.filter(same).length === 1 && after.filter(same).length === 1;
      if (only) keys[i] = String(after.findIndex(same));
      else if (!same(after[key])) {
        // it changed in its place, unless its name is gone (one that reelspec gave, `_stack1`,
        // comes and goes) or what is there now came from another place
        const named = one?.id != null && !String(one.id).startsWith('_');
        const there = JSON.stringify(after[key]);
        const many = (list) => list.filter((o) => JSON.stringify(o) === there).length;
        if (named || before.length !== after.length || many(after) <= many(before)) return '';
      } else if (before.length !== after.length) return '';
    }
    before = before?.[key];
    after = after?.[keys[i]];
    if (after == null) return '';
  }
  return keys.map((k) => '/' + k).join('');
}

export class Panel extends EventTarget {
  constructor(home, player) {
    super();
    this.home = home;
    this.player = player;
    this.place = ''; // in the board as drawn; '' is the whole video
    this.waiting = new Map(); // edits not sent yet, by control
    this.sent = new Map(); // values saved and not drawn yet, by control
    this.moved = null; // the last save moved things: the next one waits for their new places
    // nothing is saved while a slider is held, nor drawn anew: it would slip from the hand
    this.news = []; // what came meanwhile
    const let_go = async () => {
      if (!this.held) return;
      this.held = false;
      for (const news of this.news.splice(0)) await news();
      if (this.waiting.size) this.later(WAIT);
    };
    home.addEventListener('pointerdown', () => { this.held = true; });
    for (const name of ['pointerup', 'pointercancel', 'blur']) addEventListener(name, let_go);
    this.sending = Promise.resolve();
  }

  /** A new video came: the same thing stays chosen, with its values as they are now. */
  async refresh(event) {
    this.swatches = event.swatches;
    // a change on its way to a file that another hand changed is refused, and said
    if (this.busy) return;
    if (this.held) { this.news.push(() => this.player.now && this.refresh(this.player.now)); return; }
    const { old, saved, kept } = this.player;
    const version = kept && old.has(event.version) ? saved : event.version;
    const typing = this.home.contains(document.activeElement);
    if (!this.stale && version === this.version && (typing || version !== event.version)) return;
    let place = this.place;
    if (place && this.board) place = follow(place, this.board, event.board);
    this.board = event.board;
    if (this.place && !place) { this.dispatchEvent(new Event('close')); return; }
    if (place !== this.player.chosen) this.player.choose(place);
    await this.open(place, this.look, true);
  }

  /** News of the file: the video `event`, or null when it can't be drawn. */
  async caught(event) {
    const moved = this.moved;
    if (!moved || (event && this.player.old.has(event.version))) return;
    if (this.held) { this.news.push(() => this.caught(event)); return; }
    if (event && event.version === moved.version && this.waiting.size) {
      const place = this.place && this.board ? follow(this.place, this.board, event.board) : this.place;
      this.board = event.board;
      if (this.place && !place) event = null; // nobody can say where it is now
      else {
        if (place !== this.place) this.player.choose(place);
        await this.open(place, this.look, true); // the changes that wait get their new places
        if ([...this.waiting.values()].some(({ f }) => !this.found.fields.includes(f))) event = null;
      }
    }
    this.moved = null;
    moved.done(Boolean(event));
  }

  async open(place, look = {}, again = false) {
    if (!again) await this.flush();
    const turn = (this.turn = (this.turn || 0) + 1);
    // the thing was clicked in the video shown; the controls are those of the last one drawn
    const { now, latest } = this.player;
    const last = latest && !this.player.old.has(latest.version) ? latest : now;
    if (!again) {
      if (place && last !== now) place = follow(place, now.board, last.board);
      this.board = last?.board;
    }
    this.place = place;
    this.look = look;
    let found;
    try { found = await get('controls?' + encodeURIComponent(place)); } catch { return; } // the next video asks again
    if (turn !== this.turn || (again && this.busy && !this.moved)) return;
    // a video that came during the question makes the answer old, and its places with it
    const newest = this.player.latest;
    if (newest && newest !== last && newest.version !== found.version && !this.player.old.has(newest.version)) {
      const to = place && this.board ? follow(place, this.board, newest.board) : place;
      this.board = newest.board;
      await this.open(to, look, true);
      return;
    }
    // what was just saved may not be drawn yet: these controls are still good for it
    const { old, saved, kept } = this.player;
    const late = old.has(found.version);
    this.version = kept && late ? saved : found.version;
    // the video of the save, or one drawn since the click, brings them anew
    this.stale = late || (!again && found.version !== last?.version);
    if (!late) this.sent.clear();
    for (const f of found.fields) {
      const one = [...this.waiting.values()].find((w) => w.f.key === f.key && w.f.label === f.label);
      if (again && one) { this.waiting.delete(one.f.at + one.f.key); this.waiting.set(f.at + f.key, { f, value: one.value }); }
      const value = again && one ? one.value : this.sent.get(f.at + f.key);
      if (value !== undefined) f.value = f.shown = value;
    }
    this.found = found;
    if (!found.at) this.place = '';
    const hand = this.home.contains(document.activeElement) && document.activeElement;
    const marked = hand && mark(hand);
    this.draw(found);
    const next = again && hand && hand.dataset.key && [...this.home.querySelectorAll('[data-key]')].find((e) => e.dataset.key === hand.dataset.key);
    if (next) { next.focus(); marked?.(next); }
  }

  draw(found) {
    const more = this.more;
    const now = found.fields.filter((f) => !f.more && !f.time), time = found.fields.filter((f) => !f.more && f.time);
    const rest = found.fields.filter((f) => f.more);
    const head = el('header', {}, el('h2', {}, found.name));
    if (found.remove) head.append(el('button', { title: 'Remove (Delete)', ariaLabel: 'Remove', onclick: () => this.remove() }, icon('bin')));
    if (this.place) head.append(el('button', { title: 'Close (Esc)', ariaLabel: 'Close', onclick: () => this.dispatchEvent(new Event('close')) }, icon('cross')));
    const parts = [head];
    if (!this.place) parts.push(el('p', { className: 'hint' }, 'Click anything in the video to change it.'));
    parts.push(...now.map((f) => this.row(f)));
    if (time.length) parts.push(el('h3', {}, 'Time'), ...time.map((f) => this.row(f)));
    if (rest.length) {
      const box = el('details', { open: !!more, ontoggle: () => { this.more = box.open; } }, el('summary', {}, 'More'), ...rest.map((f) => this.row(f)));
      parts.push(box);
    }
    if (this.place && !found.fields.length) parts.push(el('p', { className: 'hint' }, 'This part has nothing to change here.'));
    this.home.replaceChildren(...parts);
  }

  row(f) {
    const make = { text: 'words', color: 'color', number: 'number', choice: 'choice', switch: 'onoff' }[f.kind];
    const control = this[make](f);
    const id = 'c' + f.at.replace(/\W/g, '-') + f.key;
    const main = control.matches('input, textarea, select') ? control : control.querySelector('[type=number]') || control.querySelector('input, textarea, select');
    main.id = id;
    main.dataset.at = f.at;
    main.dataset.key = f.key + ' ' + f.label;
    return el('div', { className: 'row ' + f.kind, title: f.hint || '' }, el('label', { htmlFor: id }, f.label), control);
  }

  words(f) {
    const box = el('textarea', { value: f.value ?? '', rows: 1, spellcheck: false });
    const grow = () => { box.style.height = 'auto'; box.style.height = box.scrollHeight + 2 + 'px'; };
    box.oninput = () => { grow(); this.change(f, box.value === '' && f.value == null ? undefined : box.value); };
    requestAnimationFrame(grow);
    return box;
  }

  color(f) {
    const now = f.shown || f.value || (f.key === 'color' && this.look.color) || '';
    const well = el('input', { type: 'color', value: hex(now), title: 'Any colour' });
    if (!now) well.classList.add('unset');
    const set = (value) => { well.classList.remove('unset'); well.value = hex(value); this.change(f, value); };
    well.oninput = () => set(well.value);
    const chips = (this.place ? this.swatches || [] : []).slice(0, 5).map((c) => {
      const chip = el('button', { className: 'chip', title: c, ariaLabel: 'Colour ' + c, onclick: () => set(c) });
      chip.style.background = c;
      return chip;
    });
    return el('div', { className: 'wells' }, well, ...chips);
  }

  number(f) {
    const guess = f.key === 'size' && this.look.size ? Math.round(this.look.size) : '';
    const start = f.value ?? guess;
    const box = el('input', { type: 'number', step: 'any', value: start === '' ? '' : Math.round(start * 1000) / 1000 });
    if (f.min != null) box.min = f.min;
    const parts = [];
    const set = (value) => this.change(f, f.plus ? '+' + value : value);
    const say = () => {
      const value = box.valueAsNumber;
      if (Number.isFinite(value) && box.checkValidity()) set(value);
    };
    // the arrows move by the control's own step, from any value
    box.onkeydown = (e) => {
      const by = { ArrowUp: 1, ArrowDown: -1 }[e.key];
      if (!by) return;
      e.preventDefault();
      const next = (box.valueAsNumber || 0) + by * f.step * (e.shiftKey ? 10 : 1);
      box.value = Math.round(Math.max(f.min ?? -Infinity, next) * 1000) / 1000;
      box.oninput();
    };
    const high = f.high ?? (f.time || f.unit === 's' ? Math.max(this.player.total, Number(start) || 0) : null);
    if (f.low != null && high != null) {
      const slide = el('input', { type: 'range', min: f.low, max: Math.max(high, Number(start) || 0), step: f.step, value: start === '' ? f.low : start, tabIndex: -1 });
      slide.dataset.key = `${f.key} ${f.label} slider`;
      slide.oninput = () => { box.value = slide.value; set(slide.valueAsNumber); };
      box.oninput = () => { slide.value = box.value; say(); };
      parts.push(slide);
    } else box.oninput = say;
    parts.push(box);
    if (f.unit) parts.push(el('span', { className: 'unit' }, f.unit));
    return el('div', { className: 'amount' }, ...parts);
  }

  choice(f) {
    const box = el('select');
    if (f.value == null) box.append(el('option', { value: '', selected: true }, 'As the style says'));
    f.options.forEach((o, i) => box.append(el('option', { value: String(i), selected: o.value === f.value }, o.label)));
    box.onchange = () => this.change(f, box.value === '' ? undefined : f.options[Number(box.value)].value, true);
    return box;
  }

  onoff(f) {
    const box = el('input', { type: 'checkbox', checked: f.value === true });
    box.onchange = () => this.change(f, box.checked, true);
    return box;
  }

  // --- saving -------------------------------------------------------------------------------

  /** `value` is undefined when the setting goes back to what the style says. */
  change(f, value, now = false) {
    this.busy = true;
    if (f.live) this.player.tryOut(f.live, value);
    this.waiting.set(f.at + f.key, { f, value });
    this.later(now ? 0 : WAIT);
  }

  later(ms) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => { if (!this.held) this.flush(); }, ms);
  }

  /** Save what waits. */
  async flush() {
    clearTimeout(this.timer);
    while (this.waiting.size) {
      await this.sending;
      if (this.moved && !(await this.moved.promise)) {
        this.refused('the video could not follow; try again');
        return;
      }
      this.send();
    }
    await this.sending;
  }

  /** What makes a new place in the file goes alone: the others wait for their places after it. */
  send() {
    const all = [...this.waiting.entries()];
    const [first] = all.filter(([, { f, value }]) => f.add && value !== undefined);
    const now = first ? [first] : all;
    if (!now.length) return;
    for (const [name] of now) this.waiting.delete(name);
    const changes = now.map(([, one]) => one);
    const names = [...new Set(changes.map(({ f }) => f.label))].join(', ');
    this.sending = this.sending.then(() => this.save(changes.flatMap(({ f, value }) => {
      if (f.add && value !== undefined) {
        const edits = structuredClone(f.add);
        for (const e of edits) fill(e.value, value);
        return edits;
      }
      return [value === undefined ? { at: f.at, drop: true } : { at: f.at, value }];
    }), { anew: changes.some(({ f }) => f.add), what: `${names} · ${this.found.name}`, at: changes.map(({ f }) => f.at).join() }).then((good) => {
      if (good) for (const { f, value } of changes) this.sent.set(f.at + f.key, value);
    }));
  }

  refused(why) {
    this.waiting.clear();
    this.sent.clear();
    this.stale = true;
    this.busy = false;
    this.player.forget();
    this.dispatchEvent(new CustomEvent('trouble', { detail: `That was not changed: ${why}.` }));
  }

  /** `anew`: the place of some control is another one now. */
  async save(edits, { anew = false, what = '', at = '' } = {}) {
    try {
      const { version } = await post('edit', { version: this.version, edits, what, at });
      this.version = version;
      if (anew) {
        this.stale = true;
        const moved = this.moved = { version };
        moved.promise = new Promise((done) => { moved.done = done; setTimeout(() => { if (this.moved === moved) this.moved = null; done(false); }, PATIENCE); });
      }
      this.busy = this.waiting.size > 0;
      this.player.settle(version, { all: !this.busy, kept: !anew });
      if (anew && this.player.latest?.version === version) await this.caught(this.player.latest); // it came first
      if (this.stale && this.player.now?.version === version) this.refresh(this.player.now);
      this.dispatchEvent(new CustomEvent('trouble', { detail: '' }));
      return true;
    } catch (err) {
      this.refused(err.message);
      return false;
    }
  }

  async remove() {
    if (!this.found?.remove) return;
    await this.flush();
    const edits = this.found.remove, what = `Removed · ${this.found.name}`;
    this.dispatchEvent(new Event('close'));
    await this.save(edits, { what, anew: true });
  }
}

/** Puts `value` where the edit left null. */
function fill(node, value) {
  if (!node || typeof node !== 'object') return;
  for (const [k, v] of Object.entries(node)) if (v === null) node[k] = value; else fill(v, value);
}
