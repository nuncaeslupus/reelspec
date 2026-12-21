I gave your board a retro look: `theme: { name: retro, tone: light, surface: hard, texture: 0.6, roundness: 0 }`. That means mustard, clay and olive colours, a slab heading, hard-edged square panels, a bit of texture, and flip transitions. `reelspec check` passes. I only checked it. I haven't rendered or looked at a still or the sheet.

Your board has no window scene. The terminal and chat scenes are templates, and a template can't take a custom window frame. So this is a retro *look*, not a literal old-OS window with a beveled title bar.

Other options:
- **Make it a real retro desktop window.** Rebuild the scenes as one `canvas` scene with a `frame-window` element. I'd add a custom skin that extends `windows-light` with a bevel border, bevel title bar and square controls. Create it with `reelspec new skin retro-os`.
- **Tune the theme dials.** `tone` (light or dark), `contrast`, `energy`, `density`, `depth` and `texture`.
- **Swap the palette.** For example `terracotta`, `sand` or `graphite`, or build your own with `reelspec palette from`.
- **Swap the type.** `mono-tech` or `slab`.
- **Change the background.** For example `stripes`, `grid` or `halftone`, with your own colours.
- **Try a different theme.** `retro-terminal` for green phosphor CRT with scanlines, or `blueprint`.
- **Compare looks side by side.** `reelspec looks` or `reelspec styles` render sheets of them.
