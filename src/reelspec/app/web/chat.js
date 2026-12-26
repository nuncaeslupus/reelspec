// The conversation. It knows nothing of the agent behind it, nor of the rest of the window: it
// hears `asked`, `text`, `working`, `changed`, `done` and `failed`, and tells `send`, `stop`,
// `new`, `back`, `unselect` and `busy`.
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const DOING = {
  read_board: 'Reading the video',
  find_parts: 'Looking for the right parts',
  describe_scene: 'Looking for the right parts',
  design_guide: 'Thinking of the design',
  edit_board: 'Changing the video',
  create_board: 'Making the video',
  render_still: 'Looking at the result',
};
const TRY = ['Make this bigger', 'Make it shorter'];

export class Chat extends EventTarget {
  constructor(home) {
    super();
    this.talk = el('div', { className: 'talk', ariaLive: 'polite' });
    this.on = el('div', { className: 'on', hidden: true });
    this.box = el('textarea', { rows: 1, placeholder: 'What do you want?', ariaLabel: 'Message' });
    this.models = el('select', { ariaLabel: 'Model', title: 'Which model answers', hidden: true });
    this.fresh = el('button', { title: 'Forget this conversation and start another. The video stays as it is.', hidden: true, onclick: () => this.tell('new') }, 'New chat');
    this.go = el('button', { className: 'go', title: 'Send (Enter)', disabled: true, onclick: () => (this.busy ? this.tell('stop') : this.send()) }, 'Send');
    this.box.oninput = () => this.fit();
    this.box.onkeydown = (e) => {
      e.stopPropagation(); // the window's keys are not for what is written here
      if (e.key === 'Escape') this.box.blur();
      if (e.key !== 'Enter' || e.shiftKey || e.isComposing) return;
      e.preventDefault();
      if (!this.busy) this.send();
    };
    this.models.onchange = () => { try { localStorage.setItem('model', this.models.value); } catch { /* private window */ } };
    const gap = el('div', { className: 'gap' });
    home.append(this.talk, el('div', { className: 'write' }, this.on, this.box, el('div', { className: 'foot' }, this.models, this.fresh, gap, this.go)));
    this.busy = false;
    this.changes = new Map(); // the button that undoes each answer, by the name of its step
    this.count = 0;
  }

  tell(name, detail) { this.dispatchEvent(new CustomEvent(name, { detail })); }

  /** The agent, and the conversation so far. */
  begin({ models = [], help, link, log = [], count = 0, running = false }) {
    const chosen = (() => { try { return localStorage.getItem('model'); } catch { return null; } })();
    this.models.replaceChildren(...models.map((m) => el('option', { value: m.id, selected: m.id === chosen }, m.name)));
    this.models.hidden = models.length < 2;
    this.talk.replaceChildren();
    this.changes.clear();
    this.count = 0;
    this.now = null;
    for (const event of log) this.hear(event);
    this.count = count;
    if (!log.length) {
      if (help) this.trouble(help, link);
      else this.talk.append(el('p', { className: 'hint' }, `Say what you want in your words, such as “A 15 second intro for my cooking channel”, “${TRY.join('”, “')}”. Click something in the video first to talk about it.`));
    }
    this.work(running);
    this.steps(this.last || []);
  }

  focus() { this.box.focus(); }

  fit() {
    this.box.style.height = 'auto';
    this.box.style.height = this.box.scrollHeight + 'px';
    this.go.disabled = !this.busy && !this.box.value.trim();
  }

  /** What is selected in the video, which the next message is about. */
  about(name) {
    this.on.hidden = !name;
    const cross = el('span', { className: 'icon' });
    cross.style.maskImage = 'url(/web/cross.svg)';
    this.on.replaceChildren(`About: ${name}`, el('button', { ariaLabel: 'About the whole video', title: 'About the whole video', onclick: () => this.tell('unselect') }, cross));
  }

  send() {
    const text = this.box.value.trim();
    if (!text) return;
    this.box.value = '';
    this.work(true);
    this.tell('send', { text, model: this.models.value });
  }

  refused(text, why) {
    this.work(false);
    this.box.value = text;
    this.fit();
    this.trouble(`That was not sent: ${why}.`);
  }

  work(busy) {
    if (busy !== this.busy) this.tell('busy', busy);
    this.busy = busy;
    this.go.textContent = busy ? 'Stop' : 'Send';
    this.go.title = busy ? 'Stop the answer' : 'Send (Enter)';
    this.fresh.hidden = busy || !this.talk.querySelector('.mine');
    this.doing(busy ? 'Thinking' : '');
    this.fit();
  }

  doing(words) {
    this.line?.remove();
    this.line = words ? el('p', { className: 'doing' }, words) : null;
    if (words) this.add(this.line);
  }

  add(...parts) {
    const low = this.talk.scrollHeight - this.talk.scrollTop - this.talk.clientHeight < 40; // someone reading above stays there
    this.talk.append(...parts, ...(this.line && !parts.includes(this.line) ? [this.line] : []));
    if (low) this.talk.scrollTop = this.talk.scrollHeight;
  }

  trouble(words, link) {
    const part = el('p', { className: 'trouble' }, words);
    if (link) part.append(' ', el('a', { href: link, target: '_blank', rel: 'noreferrer' }, 'How to install it'));
    this.add(part);
  }

  hear(event) {
    if (event.count <= this.count) return; // it came with the conversation
    if (event.type === 'asked') {
      this.talk.querySelector('.hint')?.remove();
      this.now = null;
      this.work(true);
      this.add(el('p', { className: 'mine' }, event.text));
      this.talk.scrollTop = this.talk.scrollHeight;
    } else if (event.type === 'text') {
      if (!this.now) { this.now = el('p'); this.add(this.now); }
      const low = this.talk.scrollHeight - this.talk.scrollTop - this.talk.clientHeight < 40;
      this.now.append(event.text);
      if (low) this.talk.scrollTop = this.talk.scrollHeight;
    } else if (event.type === 'working') this.doing(DOING[event.what] || 'Thinking');
    else if (event.type === 'changed') this.step = event.step;
    else {
      this.now = null;
      if (event.type === 'failed') {
        if (event.why === 'stopped') this.add(el('p', { className: 'hint' }, 'Stopped.'));
        else this.trouble(event.text, event.link);
      }
      this.work(false);
      if (this.step) {
        const button = el('button', { className: 'again', hidden: true });
        this.changes.set(this.step, button);
        this.add(button);
        this.step = '';
      }
      this.steps(this.last || []);
    }
  }

  /** The history of the video: which answers can be undone, and how. */
  steps(list) {
    this.last = list;
    for (const [name, button] of this.changes) {
      const step = list.find((s) => s.at === name);
      const gone = !step || step.index < 1 || step.index > (list.find((s) => s.now)?.index ?? -1);
      button.hidden = gone;
      if (gone) continue;
      button.textContent = step.now ? 'Undo this' : 'Go back to before this';
      button.onclick = () => this.tell('back', step);
    }
  }
}
