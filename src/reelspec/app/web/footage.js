// The creator's own video or picture behind the graphics, only to look at. The browser reads the
// file itself: nothing of it is sent, not even to reelspec's server.
const DRIFT = 0.12; // seconds the footage may be away from the graphics while it plays

export class Footage extends EventTarget {
  constructor(player) {
    super();
    this.player = player;
    this.el = null;
    this.from = 0; // the moment of the footage where the video starts
    player.addEventListener('time', () => this.follow());
    player.addEventListener('state', () => this.follow());
  }

  open(file) {
    this.close();
    const moves = !file.type.startsWith('image/');
    const el = document.createElement(moves ? 'video' : 'img');
    if (moves) { el.preload = 'auto'; el.playsInline = true; }
    el.onerror = () => {
      this.close();
      this.dispatchEvent(new CustomEvent('trouble', { detail: `This browser can't show ${file.name}. An MP4 or a WebM works in all of them.` }));
    };
    if (moves) el.onloadeddata = () => this.follow();
    el.src = encodeURI(URL.createObjectURL(file)); // a `blob:` address, which this leaves as it is
    this.el = el;
    this.player.box.prepend(el);
    this.player.bare(true);
    this.dispatchEvent(new Event('change'));
    this.follow();
  }

  close() {
    if (!this.el) return;
    const el = this.el;
    this.el = null;
    el.onerror = null;
    el.remove();
    URL.revokeObjectURL(el.src);
    el.removeAttribute('src');
    this.player.bare(false);
    this.dispatchEvent(new Event('change'));
  }

  follow() {
    const v = this.el, { player } = this;
    if (!(v instanceof HTMLVideoElement) || !v.readyState) return;
    const length = Number.isFinite(v.duration) ? v.duration : Infinity;
    const want = Math.min(this.from + (player.poster ?? player.t), length);
    const on = player.playing && want < length;
    if (Math.abs(v.currentTime - want) > (on ? DRIFT : 0.001) && !v.seeking) v.currentTime = want;
    if (on && v.paused) v.play().catch(() => {});
    if (!on && !v.paused) v.pause();
  }
}
