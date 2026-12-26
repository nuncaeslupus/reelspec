// The page as a film, without screenshots: its own elements, laid out and painted by the browser,
// go into a canvas with drawElementImage (Chrome 157 on) and from there to the browser's H.264
// encoder. Where the browser can't, frames.py takes screenshots and encode.py runs x264.
//
//   shot.can(size, codec, rate, fps)          -> whether this browser can
//   shot.start(late)                          -> the page goes inside the canvas (after the
//                                                checks, which measure it); late(f) calls f when
//                                                a paint takes too long, and returns what stops it
//   shot.film(times, size, codec, rate, fps, plugged)
//                                             -> the frames at `times` as base64 H.264, the
//                                                first one a key frame
//   shot.stop()                               -> the page as it was
(() => {
  const WAITING = 4; // frames the encoder may be behind
  let on = null;
  const config = (size, codec, rate, fps) => ({
    codec, width: size[0], height: size[1], framerate: fps, bitrate: rate, bitrateMode: 'variable', latencyMode: 'quality', avc: { format: 'annexb' },
  });

  async function can(size, codec, rate, fps) {
    if (!('drawElementImage' in CanvasRenderingContext2D.prototype) || !('requestPaint' in HTMLCanvasElement.prototype) || !window.VideoEncoder) return false;
    try {
      return (await VideoEncoder.isConfigSupported(config(size, codec, rate, fps))).supported;
    } catch {
      return false;
    }
  }

  function start(late) {
    if (on) return;
    const W = window.innerWidth, H = window.innerHeight, body = document.body, look = getComputedStyle(body);
    const box = `position:absolute;left:0;top:0;width:${W}px;height:${H}px;`;
    const nook = document.createElement('div'), canvas = document.createElement('canvas'), page = document.createElement('div');
    // one px of it is on screen, so the browser has no page to put together there
    nook.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px;overflow:hidden;contain:strict';
    canvas.style.cssText = box;
    const size = [W, H].map((n) => Math.round(n * devicePixelRatio));
    [canvas.width, canvas.height] = size.map((n) => n - (n % 2)); // H.264 takes even sizes
    canvas.setAttribute('content', 'drawable');
    page.setAttribute('drawable', '');
    page.style.cssText = `${box}overflow:hidden;isolation:isolate;background:${look.background}`;
    const moved = [...body.children].filter((e) => e.tagName !== 'SCRIPT');
    body.prepend(nook);
    nook.append(canvas);
    canvas.append(page);
    page.append(...moved);
    on = { late, nook, canvas, page, moved, size, x: canvas.getContext('2d', { alpha: false, willReadFrequently: true }) };
  }

  function stop() {
    if (!on) return;
    document.body.prepend(...on.moved);
    on.nook.remove();
    on = null;
  }

  // What has come to the body since the page went into the canvas (an effect's SVG filter) goes
  // there too: a filter outside it is painted as it was at first.
  function gather() {
    const late = [...document.body.children].filter((e) => e !== on.nook && e.tagName !== 'SCRIPT');
    on.page.append(...late);
    on.moved.push(...late);
  }

  // Chrome 159 draws a canvas in the page that starts left of its parent or above it from the
  // parent's corner, so such a one (a text effect's, a plugin's) goes there by a transform while
  // it is painted. Returns what puts them back.
  function place(page) {
    const back = [];
    for (const c of page.querySelectorAll('canvas:not([data-bg])')) {
      const x = c.offsetLeft, y = c.offsetTop, own = c.style.transform, css = c.style.cssText;
      if ((x < 0 || y < 0) && getComputedStyle(c).position === 'absolute') {
        c.style.cssText += `;inset:0 auto auto 0;margin:0;transform:translate(${x}px,${y}px) ${own === 'none' ? '' : own}`;
        back.push(() => { c.style.cssText = css; });
      }
    }
    return () => back.forEach((f) => f());
  }

  // What the page shows now, in the canvas.
  const paint = () => new Promise((done, fail) => {
    const { canvas, page, size, x } = on, back = place(page);
    const painted = on.late(() => { canvas.onpaint = null; back(); fail(new Error('the page was not painted in time')); });
    canvas.onpaint = () => {
      painted();
      canvas.onpaint = null;
      try {
        x.drawElementImage(page, 0, 0, ...size);
        done();
      } catch (e) {
        fail(e);
      }
      back();
    };
    canvas.requestPaint();
  });

  const base64 = (parts) => new Promise((done) => {
    const reader = new FileReader();
    reader.onload = () => done(reader.result.slice(reader.result.indexOf(',') + 1));
    reader.readAsDataURL(new Blob(parts));
  });

  async function film(times, size, codec, rate, fps, plugged) {
    const { canvas } = on, parts = [];
    let broken = null, last = '';
    const encoder = new VideoEncoder({
      output: (chunk) => {
        const bytes = new Uint8Array(chunk.byteLength);
        chunk.copyTo(bytes);
        parts.push(bytes);
      },
      error: (e) => { broken = e; },
    });
    try {
      encoder.configure(config(size, codec, rate, fps));
      for (const [i, t] of times.entries()) {
        window.reelspec.seek(t);
        gather();
        const name = await window.reelspec.picture(plugged);
        if (!name || name !== last) await paint();
        last = name;
        const frame = new VideoFrame(canvas, { timestamp: Math.round((i * 1e6) / fps), duration: Math.round(1e6 / fps) });
        encoder.encode(frame, { keyFrame: i === 0 });
        frame.close();
        while (!broken && encoder.encodeQueueSize > WAITING) await new Promise((r) => { encoder.addEventListener('dequeue', r, { once: true }); });
        if (broken) throw broken;
      }
      await encoder.flush();
    } finally {
      if (encoder.state !== 'closed') encoder.close();
    }
    if (parts.length !== times.length) throw new Error(`the encoder gave ${parts.length} frames of ${times.length}`);
    return base64(parts);
  }

  window.reelspec.shot = { can, start, stop, film };
})();
