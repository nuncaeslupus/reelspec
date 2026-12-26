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
    this.box = document.createElement('div');
    this.box.className = 'picture';
    stage.append(this.box);
    this.frames = [0, 1].map(() => new Frame((data) => this.dispatchEvent(new CustomEvent('said', { detail: data }))));
    for (const f of this.frames) { this.box.append(f.el); f.start(); }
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
    this.next = null;
    this.pause();
    this.t = 0;
    this.front = null;
    this.now = null;
    for (const f of this.frames) f.el.classList.remove('shown');
  }

  /** Show `event` (see live.py) as soon as it is drawn; the last one asked for wins. */
  async show(event) {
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
    const id = ++this.serial;
    const fresh = !this.front;
    if (fresh || this.poster !== null) this.poster = event.poster;
    const drawn = back.wait(id);
    back.say({
      do: 'load', id, board: event.board, assets: event.assets, scripts: event.scripts, clear: this.clear,
      texts: event.assets.filter((a) => !back.held.has(a)).map((a) => [a, this.texts.get(a)]),
      t: this.poster ?? Math.min(this.t, event.total),
    });
    back.held = new Set(event.assets);
    let said;
    try { said = await drawn; } catch (err) { back.start(); throw err; }
    if (said.kind !== 'loaded') throw new Error(String(said.why));
    if (age !== this.age) return; // another storyboard was opened meanwhile
    for (const name of this.texts.keys()) if (!this.frames.some((f) => f.held.has(name))) this.texts.delete(name);
    this.front = back;
    this.now = event;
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
  }

  paint() {
    if (this.front) this.front.say({ do: 'seek', t: this.poster ?? this.t });
    this.tell('time');
  }

  seek(t) {
    this.poster = null;
    this.t = Math.max(0, Math.min(this.total, t));
    this.origin = performance.now() - this.t * 1000;
    this.paint();
  }

  play() {
    if (this.playing || !this.front) return;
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
