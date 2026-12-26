// The video: two closed frames, one shown and one where the next version is made ready, so an
// edit never blinks. The clock is here; the frames only draw the moment they are told.
import { text } from './api.js';

const PATIENCE = 30000; // ms for a frame to draw a board before it is given up

class Frame {
  constructor(hear) {
    this.el = document.createElement('iframe');
    this.el.setAttribute('sandbox', 'allow-scripts');
    this.el.title = 'Video';
    this.el.tabIndex = -1;
    this.hear = hear;
    this.waits = new Map();
    addEventListener('message', (e) => { if (e.source === this.el.contentWindow) this.got(e.data); });
  }

  start() {
    this.scripts = [];
    this.held = new Set();
    this.up = this.wait('up');
    this.up.catch(() => {}); // told by the next draw, which starts it again
    this.el.src = '/frame';
  }

  got(data) {
    if (!data || typeof data !== 'object') return;
    const key = data.kind === 'up' ? 'up' : data.id;
    const done = this.waits.get(key);
    if (done) { this.waits.delete(key); done(data); } else this.hear(data);
  }

  wait(key) {
    return new Promise((ok, no) => {
      const got = (data) => { clearTimeout(late); ok(data); };
      const late = setTimeout(() => {
        if (this.waits.get(key) === got) this.waits.delete(key); // a later wait may have its place
        no(new Error('The video takes too long to draw.'));
      }, PATIENCE);
      this.waits.set(key, got);
    });
  }

  say(data) { this.el.contentWindow.postMessage(data, '*'); }
}

export class Player extends EventTarget {
  constructor(stage) {
    super();
    this.stage = stage;
    this.chosen = ''; // the place, in the board as drawn, of what the user clicked
    this.trials = new Map(); // changes not saved yet, or saved and not drawn yet, by place
    this.unsent = false; // some of them are not saved yet
    this.saved = null; // the version of the last save, until its video comes
    this.kept = true; // since the last video, no save moved the places of things
    this.old = new Set(); // the versions before it: a video of one of them comes too late
    this.latest = null; // the last video of the file told of, shown or not
    this.box = document.createElement('div');
    this.box.className = 'picture';
    this.marks = ['under', 'chosen'].map((name) => { const m = document.createElement('div'); m.className = 'mark ' + name; m.hidden = true; return m; });
    stage.append(this.box);
    this.frames = [0, 1].map(() => {
      // a click just before the frames change places is answered by the one it was made on
      const frame = new Frame((data) => { if (frame === this.front || data.kind === 'picked') this.dispatchEvent(new CustomEvent('said', { detail: data })); });
      return frame;
    });
    for (const f of this.frames) { this.box.append(f.el); f.start(); }
    this.box.append(...this.marks);
    this.front = null;
    this.texts = new Map(); // long strings of the board, by id
    this.t = 0;
    this.total = 0;
    this.playing = false;
    this.loop = false;
    this.clear = false;
    this.poster = null; // the moment shown before the first play: a video often starts empty
    this.serial = 0;
    this.age = 0; // grows with each storyboard opened
    new ResizeObserver(() => this.fit()).observe(stage);
  }

  tell(name) { this.dispatchEvent(new Event(name)); }

  /** Forget the video: another storyboard comes. */
  reset() {
    this.age++;
    this.next = this.latest = null;
    this.pause();
    this.caughtUp();
    this.chosen = '';
    this.t = 0;
    this.front = null;
    this.now = null;
    for (const f of this.frames) f.el.classList.remove('shown');
  }

  /** Show `event` (see live.py) as soon as it is drawn; the last one asked for wins. */
  async show(event) {
    if (!event.solo && !event.again) {
      this.latest = event;
      // while something is being changed, only a video that has every change in it counts
      if (this.unsent || this.old.has(event.version)) return;
      this.caughtUp();
    }
    this.next = event;
    if (this.busy) return;
    this.busy = true;
    while (this.next) {
      const one = this.next, age = this.age;
      this.next = null;
      try {
        await this.draw(one);
      } catch (err) {
        if (!this.next && age === this.age) this.dispatchEvent(new CustomEvent('trouble', { detail: err.message }));
      }
    }
    this.busy = false;
  }

  async draw(event) {
    const age = this.age;
    const back = this.frames.find((f) => f !== this.front);
    const same = back.scripts.every((s, i) => s === event.scripts[i]);
    if (!same) back.start(); // a script that ran can't be taken back
    try { await back.up; } catch (err) { back.start(); throw err; }
    back.scripts = event.scripts;
    await Promise.all(event.assets.filter((id) => !this.texts.has(id)).map(async (id) => {
      this.texts.set(id, await text('asset/' + id));
    }));
    this.size(back, event.size);
    const solo = event.solo || { scene: 0, start: 0 };
    const id = ++this.serial;
    const fresh = !this.front;
    if (fresh || this.poster !== null) this.poster = event.poster;
    const drawn = back.wait(id);
    back.say({
      do: 'load', id, board: event.board, assets: event.assets, scripts: event.scripts, clear: this.clear,
      texts: event.assets.filter((a) => !back.held.has(a)).map((a) => [a, this.texts.get(a)]),
      t: Math.max(0, (this.poster ?? Math.min(this.t, event.total)) - solo.start),
      scene: solo.scene, place: this.chosen,
    });
    back.held = new Set(event.assets);
    let said;
    try { said = await drawn; } catch (err) { back.start(); throw err; }
    if (said.kind !== 'loaded') throw new Error(String(said.why));
    if (age !== this.age) return; // another storyboard was opened meanwhile
    for (const name of this.texts.keys()) if (!this.frames.some((f) => f.held.has(name))) this.texts.delete(name);
    this.front = back;
    back.start_ = solo.start;
    if (!event.solo) this.now = event;
    this.total = event.total;
    this.t = Math.min(this.t, this.total);
    for (const f of this.frames) f.el.classList.toggle('shown', f === back);
    this.fit();
    this.paint();
    this.tell('video');
  }

  size(frame, [w, h]) {
    frame.size = [w, h];
    frame.el.style.width = w + 'px';
    frame.el.style.height = h + 'px';
  }

  /** The whole picture as large as the stage lets it be. */
  fit() {
    if (!this.front) return;
    const [w, h] = this.front.size;
    this.scale = Math.min(this.stage.clientWidth / w, this.stage.clientHeight / h);
    this.box.style.width = Math.floor(w * this.scale) + 'px';
    this.box.style.height = Math.floor(h * this.scale) + 'px';
    for (const f of this.frames) f.el.style.transform = `scale(${this.scale})`;
    this.marks.forEach((m, i) => this.outline(i, m.at));
  }

  paint() {
    if (this.front) this.front.say({ do: 'seek', t: Math.max(0, (this.poster ?? this.t) - this.front.start_) });
    this.tell('time');
  }

  seek(t) {
    this.poster = null;
    this.t = Math.max(0, Math.min(this.total, t));
    this.origin = performance.now() - this.t * 1000;
    this.paint();
  }

  /** See the graphics alone, over whatever is behind, or with their background. */
  bare(on) {
    this.clear = on;
    for (const f of this.frames) f.say({ do: 'clear', on });
  }

  /** What is at a point of the stage: the frame answers with `picked`, or `under`. */
  pick(x, y, hover = false) {
    if (!this.front) return;
    const r = this.box.getBoundingClientRect();
    this.front.say({ do: 'pick', x: (x - r.left) / this.scale, y: (y - r.top) / this.scale, hover });
  }

  /** The outline of what is under the pointer (0) or chosen (1); its box is in the video's px. */
  outline(which, box) {
    const m = this.marks[which];
    m.at = box;
    m.hidden = !box;
    if (!box) return;
    const [x, y, w, h] = box.map((v) => v * this.scale);
    Object.assign(m.style, { left: x - 3 + 'px', top: y - 3 + 'px', width: w + 6 + 'px', height: h + 6 + 'px' });
  }

  choose(place) {
    if (!place) this.outline(1, null);
    this.chosen = place;
    for (const f of this.frames) f.say({ do: 'choose', place });
  }

  /** Show `value` at `place` at once, before the file has it: only that scene is drawn. */
  tryOut(place, value) {
    const scene = Number(place.split('/')[2]);
    if (!this.now || !this.now.scenes[scene]) return;
    this.trials.set(place, value);
    this.unsent = true;
    const board = { ...this.now.board, scenes: [structuredClone(this.now.board.scenes[scene])] };
    board.defaults = { ...board.defaults, loop: false };
    for (const [at, now] of this.trials) {
      const keys = at.split('/').slice(1).map((k) => k.replaceAll('~1', '/').replaceAll('~0', '~'));
      if (Number(keys[1]) !== scene) continue;
      const last = keys.pop();
      const home = keys.slice(2).reduce((o, k) => (o == null ? o : o[k]), board.scenes[0]);
      if (home == null) continue;
      if (now === undefined) delete home[last]; else home[last] = now;
    }
    this.show({ ...this.now, board, solo: { scene, start: this.now.scenes[scene].start } });
  }

  /** Nothing is on its way to the file, nor from it. */
  caughtUp() {
    this.trials.clear();
    this.old.clear();
    this.unsent = false;
    this.saved = null;
    this.kept = true;
  }

  /** The file was saved as `version`: with `all` the changes made so far, or while others still
   *  wait; `kept` when every thing is still at its place. */
  settle(version, { all = true, kept = false } = {}) {
    for (const before of [this.saved, this.latest?.version]) if (before) this.old.add(before);
    this.old.delete(version);
    this.saved = version;
    this.kept &&= kept;
    if (!all) return;
    this.unsent = false;
    // the video of the save, or of what another program saved after it, may be here already; and
    // a change that ends where it began brings none
    const here = this.latest && !this.old.has(this.latest.version);
    if (here && (this.trials.size || this.latest !== this.now)) this.show(this.latest);
    else if (here) this.caughtUp();
  }

  /** The file can't be drawn as it is now: the last good video stays. What is known of the saves
   *  stays too, for the controls go on from the file, not from that video. */
  stuck() {
    if (this.unsent) return; // the user is still changing something
    const tried = this.trials.size;
    this.trials.clear();
    if (tried && this.now) this.show({ ...this.now, again: true });
  }

  /** The changes tried out did not hold: back to the video of the file. */
  forget() {
    this.caughtUp();
    if (this.latest) this.show(this.latest);
  }

  play() {
    if (this.playing || !this.front) return;
    if (this.front.start_) this.show(this.now); // the whole video again
    this.playing = true;
    this.seek(this.t >= this.total - 0.01 ? 0 : this.t);
    const step = (now) => {
      if (!this.playing) return;
      this.t = Math.max(0, (now - this.origin) / 1000);
      if (this.t >= this.total) {
        if (this.loop) this.seek(0);
        else { this.t = this.total; this.paint(); this.pause(); return; }
      }
      this.paint();
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
    this.tell('state');
  }

  pause() {
    if (!this.playing) return;
    this.playing = false;
    this.tell('state');
  }

  toggle() { if (this.playing) this.pause(); else this.play(); }
}
