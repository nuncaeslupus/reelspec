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
//   reelspec.scale.knob(s, e) -> e, zoomed by the `scale` knob when set
//   reelspec.scale.room(ctx)  -> {w, h}: the room a template's box may fill, the scene's
//                               content box within the safe area (layout px)
'use strict';
(() => {
  const PAD_X = 112, PAD_Y = 96; // .scene padding (base.css)
  const of = (W, H) => Math.max(1, W >= H ? Math.min(W / 1280, H / 720) : Math.min(W / 720, H / 1280));
  const len = (v, whole) => (v == null ? null : typeof v === 'string' ? whole * parseFloat(v) / 100 : v);
  const safe = (ctx) => { const [sT, sR, sB, sL] = ctx.safe || [0, 0, 0, 0]; return { aw: ctx.W - sL - sR, ah: ctx.H - sT - sB }; };
  const room = (ctx) => { const { aw, ah } = safe(ctx); return { w: Math.min(ctx.W - PAD_X, aw), h: Math.min(ctx.H - PAD_Y, ah) }; };
  function box(s, ctx, dw, dh, w, h) {
    const { aw, ah } = safe(ctx), { w: fw, h: fh } = room(ctx);
    w = len(s.width, aw) ?? w; h = len(s.height, ah) ?? h;
    const k = Math.min(1, w == null ? fw / dw : 1, h == null && dh != null ? fh / dh : 1);
    return { w: w ?? dw * k, h: h ?? (dh == null ? null : dh * k) };
  }
  const knob = (s, e) => { if (s.scale != null) e.style.zoom = s.scale; return e; };
  reelspec.scale = { of, box, knob, room };
})();
