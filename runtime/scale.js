// Template scale and size knobs (spec section 5, v0.4 fixes).
//
//   reelspec.scale.of(W, H)  -> the zoom of a template scene on a W x H page: templates are
//                               laid out for 1280x720, so a landscape page scales them by
//                               min(W/1280, H/720) and a vertical one by min(W/720, H/1280),
//                               never below 1 (1280x720 and smaller pages draw as in v0.1)
//   reelspec.scale.box(s, ctx, dw, dh, w, h) -> {w, h}: a template's main box in its layout
//                               px. Knobs `width`/`height` (px, or "N%" of the safe area) win,
//                               then the template's own w/h fields; defaults dw/dh shrink
//                               together until they fit the safe area (vertical pages)
//   reelspec.scale.knob(s, e, ctx, w, h) -> e, zoomed by the `scale` knob when set. On a
//                               page with a safe area, a box (w x h layout px, h optional)
//                               that the knobs make larger than room() is zoomed down to fit
//                               it, and e is marked (data-clamped: the zoom asked for,
//                               data-knob: the pointer of the field that sized it past the
//                               room: width/w or height/h, else scale) for I-SCALE-CLAMPED
//   reelspec.scale.room(ctx)  -> {w, h}: the room a template's box may fill, the scene's
//                               content box within the safe area (layout px)
//   reelspec.scale.pad(e, ctx) -> pads scene e's sides to the safe area's left and right
//                               margins, so its content is centred within the safe area
'use strict';
(() => {
  const PAD_X = 112, PAD_Y = 96; // .scene padding (base.css)
  const of = (W, H) => Math.max(1, W >= H ? Math.min(W / 1280, H / 720) : Math.min(W / 720, H / 1280));
  const len = (v, whole) => (v == null ? null : typeof v === 'string' ? whole * parseFloat(v) / 100 : v);
  const safe = (ctx) => { const [sT, sR, sB, sL] = ctx.safe || [0, 0, 0, 0]; return { aw: ctx.W - sL - sR, ah: ctx.H - sT - sB }; };
  const sides = (ctx) => { const [, sR, , sL] = ctx.safe || [0, 0, 0, 0]; return [Math.max(PAD_X / 2, sL), Math.max(PAD_X / 2, sR)]; };
  const hasSafe = (ctx) => (ctx.safe || []).some((v) => v > 0);
  const room = (ctx) => { const { ah } = safe(ctx), [l, r] = sides(ctx); return { w: ctx.W - l - r, h: Math.min(ctx.H - PAD_Y, ah) }; };
  function pad(e, ctx) {
    if (!hasSafe(ctx)) return;
    const [l, r] = sides(ctx); e.style.paddingLeft = l + 'px'; e.style.paddingRight = r + 'px';
  }
  function box(s, ctx, dw, dh, w, h) {
    const { aw, ah } = safe(ctx), { w: fw, h: fh } = room(ctx);
    w = len(s.width, aw) ?? w; h = len(s.height, ah) ?? h;
    const k = Math.min(1, w == null ? fw / dw : 1, h == null && dh != null ? fh / dh : 1);
    return { w: w ?? dw * k, h: h ?? (dh == null ? null : dh * k) };
  }
  // The board field that sized a box past the room: its own width/w (height/h), else scale.
  const src = (s, d, over) => (over ? [d === 'w' ? 'width' : 'height', d].find((k) => s[k] != null) : null);
  function knob(s, e, ctx, w, h) {
    let z = s.scale != null ? s.scale : 1;
    if (ctx && w && hasSafe(ctx)) {
      const { w: fw, h: fh } = room(ctx), most = Math.min(fw / w, h ? fh / h : Infinity);
      if (z > most + 1e-6) {
        const field = src(s, 'w', w > fw + 1e-6) || src(s, 'h', h > fh + 1e-6) || (s.scale != null ? 'scale' : null);
        if (field) { e.dataset.clamped = z; e.dataset.knob = ctx.ptr + '/' + field; }
        z = most;
      }
    }
    if (z !== 1) e.style.zoom = z;
    return e;
  }
  reelspec.scale = { of, box, knob, room, pad };
})();
