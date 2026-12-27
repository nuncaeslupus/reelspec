# AGENTS.md

Guide for agents and contributors working on reelspec itself. To *use* reelspec, read
`skills/reelspec/SKILL.md`.

## Layout

| Path | Holds |
|------|-------|
| `src/reelspec/cli.py`, `__main__.py` | the CLI verbs (`scenes`, `describe`, `schema`, `example`, `check`, `still`, `sheet`, `styles`, `render`, `batch`, `build`; `capture`, `frame`, `brand`, `palette`, `options`, `tune`, `new`, `looks` and `mcp` register from their own modules) |
| `src/reelspec/templates.py` | template registry: schema fragment, docs line, example per template; builds the JSON Schema |
| `src/reelspec/layouts.py`, `runtime/layouts.js`, `runtime/layouts.css` | template `layout:` variants (first is the default, v0.1 frame); the page sets `data-layout` and places the parts |
| `src/reelspec/sizes.py`, `runtime/scale.js` | template scale to the preset (1 at 1280x720; landscape `min(W/1280, H/720)`, vertical `min(W/720, H/1280)`, never below 1) and size knobs `width`/`height` (px or `%` of the safe area), `scale` |
| `src/reelspec/schema/storyboard.schema.json` | generated schema (never edit by hand) |
| `src/reelspec/model.py`, `resolve.py`, `vars.py`, `sums.py`, `i18n.py`, `timeline.py`, `estimate.py` | load + validate, typed vars, the `data` header and `{{= sums}}`, locales (`i18n/<locale>.yaml`, `{{t.key}}`, reading units)/assets, durations, size estimate |
| `src/reelspec/pacing.py` | reading pace (`defaults.pace` `reveal`/`hold`, `reveal`, `hold`, scene `pace`), capped holds, `W-STATIC-HOLD` |
| `src/reelspec/resolvers/` | `from:` resolver registry and `.reelspec/cache.json` (`__init__.py`); `count:`, `json:`, `table:`, `env:` in `local.py` (paths kept inside the board's directory); `gh:*`, `npm:*`, `pypi:version` in `net.py` (one HTTPS helper: host allowlist, 10 s timeout, 1 MB cap, `GITHUB_TOKEN` redacted) |
| `src/reelspec/brand.py` | brand kits: the theme `brand` block, `E-BRAND-LOCK`, the `brand-logo` element |
| `src/reelspec/brand_import.py` | `brand import` (CSS via tinycss2, DTCG/Tokens Studio JSON, Tailwind JSON, CSV -> theme YAML; roles by keyword then contrast; `I-BRAND-MAP`) and `brand template` |
| `src/reelspec/palettes.py`, `src/reelspec/palettes/*.yaml` | palettes (R37): OKLCH maths, roles per tone and ramps (`primary.50`–`900`) from a few source colours, contrast fixes (ink 7, dim 4.5, accent 3), colour references (role, ramp step, CSS), `E-PALETTE`, `palette from`; the built-in palettes |
| `src/reelspec/look.py` | looks (R36): `resolve_theme` over a theme's keys, dials (`DIAL_MAP` under each theme's `dial_map`), parts (`palette`, `type`, `shape`, `surface`, `density`) and inline knobs, a scene's `theme:` over the board's, `I-LOOK`, `E-PART` |
| `src/reelspec/parts.py` | project parts (R42): `reelspec.toml` found from the board up to the repo root, `[parts] dir` of data parts by kind (themes, palettes, backgrounds, skins, presets, typesets, styles, media; safe YAML only), `[plugins] paths` listed (never imported here), `I-SHADOW`, `E-PART` |
| `src/reelspec/kits.py` | styles (`kit: NAME`): `kit.yaml` found in the project, then `~/.reelspec/kits/`; look merged under the board's, blocks expanded to normal elements between the vars and the schema (`expand`), findings pointed back at the author's line (`source`, called by `canvas.to_source`), the style's own files as `kit:NAME/...` (`file`, called by `resolve._file`); `E-KIT`, `E-BLOCK`. A block used as an element is a `block` element: a design space of its own in `runtime/canvas.js` (`space`, `conv`) |
| `src/reelspec/kit_verbs.py`, `src/reelspec/starter/kit.yaml` | `reelspec kit list\|show\|new\|add\|update\|save`; the starter style that `new` copies; its blocks also work in any board (`kits.shipped`) |
| `src/reelspec/media.py` | video clips (R48): `src` found in the board's folder, then `<project>/media/`; URLs refused; probed with ffmpeg first, then its frames at the preset fps and at most 2x the drawn box into `$XDG_CACHE_HOME/reelspec/media/<key>` (sha256 of file + trim + speed + fps + size), fixed argument lists, `shell=False`, timeouts; `E-MEDIA`; per-clip GIF bytes for `E-SIZE-BUDGET` and `W-MEDIA-SIZE` (`checks/static.py`) |
| `src/reelspec/plugins.py` | plugin API v1 (R42): `reelspec_plugin(api)` from the `reelspec.plugins` entry points or `[plugins] paths`, `reelspec_api = 1`; `api.element/action/background/transition/resolver/check/preset` (built-in elements and actions register through it too), plugin JS injected by the Session after the built-ins (`reelspec.register.*` on the page), `E-PLUGIN` with the plugin's path |
| `src/reelspec/trust.py` | `reelspec trust [DIR] [--remove\|--list]`: the folders whose listed plugins may run, in `~/.reelspec/trusted.json` (`REELSPEC_TRUST=1`: all); `W-TRUST` from `plugins.load` until then |
| `src/reelspec/find.py`, `groups.py` | `reelspec find "need"`: ranks every template, element, action, transition, background, theme and motion profile on plain words. A new part needs its everyday words in `USES` (an icon's in `ICON_USES`), and a need in `tests/test_find.py` |
| `src/reelspec/catalog.py` | discovery (R44): the look catalogue from the registries (built-in, project, plugin sources); `reelspec options [PART] [--json]`, `tune BOARD` (3 nearest alternatives per part, top dial moves), `new KIND NAME` (commented part or plugin skeleton), `looks BOARD -o f.png` (themes × dials sheet via `styles_sheet.tiles_sheet`) |
| `src/reelspec/mcp_server.py` | MCP server (R45): `reelspec mcp` serves what the CLI verbs do over stdio as tools that call the same functions, never the printed text (`find_parts`, `list_scenes`, `describe_scene`, `get_schema`, `get_example`, `validate_storyboard`, `render_still`, `render_sheet`, `render_video`, `render_pictures`, `list_options`, `tune_board`, `create_part`, `list_styles`, `render_style`, `create_style`, `copy_style`, `save_block`), each returning the same text or JSON as the verb (stills and sheets also the picture; a refused call `{ok, error, message, findings}`); a client is shown the four of `MAIN` and `more_tools`, which tells and runs the others (`reelspec mcp --all` lists all); needs the optional extra `reelspec[mcp]` |
| `src/reelspec/app/` | `reelspec app`: the window in the browser. `command.py` the verb, `server.py` who may ask (this computer, with the key) and the events, `live.py` file to board on every save, `controls.py` what the window lets one change of a clicked thing, `history.py` undo, `export.py` the video file in a process of its own, `tools.py` all the chat's agent can do, `chat.py` the conversation with whichever agent, `claude.py` the one connected, `edit.py` one value of the file changed and the rest kept, `web/` the page (`player.js` the video in two closed frames, `frame.js` inside them) |
| `Dockerfile`, `server.json`, `glama.json`, `scripts/mcp_smoke.py` | how MCP sites build, list and test the server; `docker.yml` builds the image and asks it for a still |
| `scripts/audit_mcp_server.py` | copy of claude-arsenal's `tool-server` audit; CI runs it on the tools' names, hints and descriptions and on `server.json`. Update it from there, do not edit it |
| `src/reelspec/theme.py`, `fonts.py` | themes (`extends`, `motion`, `palette`) and fonts (local, `google:` pinned in `reelspec.fonts.lock`, `system:`) |
| `src/reelspec/typesets.py`, `typesets.yaml`, `reelspec.fonts.lock` | type sets (R39): 10 font pairings by role, pinned by sha256 in the package lock (re-pin: `python -m reelspec.typesets`); the `type` part's `set`, `scale`, `weight` and per-role overrides |
| `src/reelspec/themes/*.yaml`, `skins/*.yaml` | theme and skin data (`default`; the 16 mood themes of `moods.yaml` (R40): doc, tags, palette, type, surface, background, dial defaults and dial maps, `calm` and `playful` keeping their v0.5 keys; the v0.3 looks in `styles.yaml`; OS, browser, device, terminal skins) |
| `src/reelspec/styles.py`, `runtime/styles.js`, `runtime/styles.css` | motion profiles, theme `surface`, the v0.3 transitions, the CSS of surface, shape, density and motion knobs (`speed`, `stagger`); a theme's `transition`/`background` fill the board defaults; `styles:`/`class:`/`variant:` (R43: style keys per element, type < class < id < variant < own `style:`, `E-STYLE`) resolved to `_style`, drawn by `styles.element` |
| `src/reelspec/autostyle.py`, `styles_sheet.py` | `style: auto` (seeded pick of theme, bg, transition, layouts; `I-STYLE`); `reelspec styles` theme sheet |
| `src/reelspec/backgrounds.py` | `bg` types (schema, `describe bg:<type>`, GIF cost per type); drawn by `runtime/backgrounds.js` as f(t, seed) |
| `src/reelspec/layout.py`, `runtime/layout.js` | layout without coordinates (v0.7): containers `stack`, `row`, `grid`, `split`, `overlay`, `center` (knobs `gap`, `pad`, `align`, `justify`, `wrap`, `size`); `items:` flattened to `in:` at resolve (`_flat` points findings back); canvas `layout:` root and `page` slots; gaps from the `density` part; the page flows them with CSS flex/grid once per scene at final content, then freezes the boxes; `E-LAYOUT` for a stray `slot` or a split without two children |
| `src/reelspec/canvas.py` | canvas scenes: `"+s"` times, targets, `E-DUP-ID`/`E-ACTION`/`E-TIMELINE`, canvas-preset expansion, one name space for every registry |
| `src/reelspec/boxes.py`, `runtime/boxes.js` | `box:<image>#<name>` targets: resolve reads `<image>.boxes.json` into the scene's `_boxes`; the page scales the box to where the image is drawn |
| `src/reelspec/elements.py`, `actions.py` | element and action registries (name, doc, schema fragment, default size, accepted actions / default dur) |
| `src/reelspec/elements_basic.py`, `elements_frames.py`, `elements_uikit.py`, `elements_ai.py`, `elements_annotations.py`, `elements_extra.py`, `elements_connect.py`, `elements_flow.py`, `elements_run.py` | element groups: basics, frames, UI kit, AI and data, annotations, extras (`qr` matrices from segno at resolve), `connector` (ports, routes; `E-TARGET` for an unknown id or port), `group` (held items, `clip`), `flow` (expanded at resolve into a group of `card` nodes and `connector` edges routed by `via`; `reveal: grow` entries), `run` (an agent run with stops and outcomes; times itself), `sessions` (a grid of parallel sessions whose statuses `events` set), `edit-list` (a file's lines struck, removed, reworded, added) |
| `src/reelspec/elements_people.py`, `runtime/elements/people.js`, `runtime/elements/person.js`, `src/reelspec/assets/people.yaml` | `person` (a rig: `pose`, `mood`, `walk`, `jump`, `look`, `talk`, `gesture` blend numbers of one pose; drawn, or the named parts of an SVG in `src`), the illustrated `hand` (cursor actions); `python -m reelspec.elements_people` writes the data into people.js's `DATA` line. A new pose or mood is data in people.yaml; a new gesture goes in `GESTURES` of both files |
| `src/reelspec/icons.py`, `scripts/build_icons.py`, `src/reelspec/assets/lucide.json` | every Lucide icon (ISC, `LICENSES/lucide.txt`) with its tags; a board carries only the ones it names (`_icons`) |
| `src/reelspec/actions_basic.py`, `actions_inplace.py`, `actions_ai.py`, `actions_cursor.py`, `actions_camera.py`, `actions_extra.py`, `actions_genie.py`, `actions_motion.py` | action groups: enter/exit and emphasis, in place, AI and data, cursor, camera, extras, genie, `animate` tweens, `along` path motion, `wipe-in`/`wipe-out` and `marquee` |
| `src/reelspec/canvas_presets/` | templates expanded to canvas scenes: `steps` (`steps.py`), `features` (`features.py`), `device` (`device.py`), `quote` (`quote.py`), `diagram` (`diagram.py`: a drawspec diagram, title, camera tour), `shot` and `promo` (`pictures.py`: store pictures, `fluid`: laid out in the preset's own shape); shared helpers in `build.py` |
| `src/reelspec/checks/` | `static.py` (Python-only checks), `motion.py` (`W-MOTION-*` from page boxes), `browser.py` (fit and contrast checks measured in the page) |
| `src/reelspec/render.py`, `frames.py` (pages drawing in parallel), `film.py` (an MP4 drawn and encoded inside the pages, with `runtime/shot.js`), `reuse.py` (frames kept between renders), `runtime.py`, `encode.py`, `sheet.py`, `batch.py` | Playwright session, frame capture, ffmpeg, contact sheet, one render per row |
| `src/reelspec/setup.py`, `skill_install.py` | `setup` verb: draws one frame and writes an MP4 and a GIF; downloads the browser when absent (else the computer's Chrome or Edge); ffmpeg from PATH, else from `imageio-ffmpeg` (`encode.ffmpeg`); plain messages, `--json`; `--skill` (`skill_install.py`) copies the skill to `~/.agents/skills/` and to an agent's own folder, never over a copy changed by hand without `--force` |
| `src/reelspec/build.py`, `action.yml`, `docs/action.md` | `build`: input hash (seed too under `style: auto`) and `.reelspec/manifest.json`; the composite GitHub Action that runs it |
| `src/reelspec/framing.py` | `frame` verb: trim a screenshot's native chrome (edge and title-bar scan), `--skin` re-frames it; `trim: auto` on frame elements |
| `src/reelspec/flow_layout.py` | layered auto-layout for `flow`: ranks, crossing-reduced order, orthogonal edge routes, node size and gaps from the theme; pure, deterministic; overlap and crossing lists for `E-LAYOUT` (`checks/static.py`) |
| `src/reelspec/elements_chart.py`, `runtime/elements/chart.js`, `runtime/elements/pie.js` | `chart` (R26): bar, column, line, area, scatter, and pie and donut (`pie.js`) as SVG drawn from props and t; `reveal: sweep\|rise` with `stagger`, `tip`, `highlight`; resolve adds a `chart-ref` element `<id>.ref` for a `ref` line, which `animate` `to: {y}` moves; `animate` `to: {data}` tweens the values (`prepare` lists every state in `_states`) |
| `src/reelspec/formula.py` | formulas (`2^x - 1`) parsed and walked, never run as code; at resolve a chart series' `fn` becomes `data`, an `along` path of `x`/`y` formulas its `pts` |
| `src/reelspec/maths.py`, `runtime/elements/math.js` | `math`: a small part of LaTeX read at resolve into nodes (`_math`), set out in the page in the text's own font |
| `src/reelspec/actions_letters.py`, `runtime/actions/letters.js` | text effects (`scatter`, `explode`, `scramble`, `drop`, `dust`, `wave`, `glitch`): the letters measured where layout put them and moved in a layer for that frame only |
| `src/reelspec/timing.py` | `repeat`, `stagger` and lists of targets on every entry: its seconds, and the actions that take none, with the reason; `runtime/canvas.js` spreads a list and wraps the clock of a repeat |
| `src/reelspec/actions_boil.py`, `runtime/actions/boil.js` | `boil`: an SVG filter bends the element a different way for each copy; its own state key, so it runs beside every other action |
| `src/reelspec/cutout.py`, `runtime/actions/cutout.js`, `src/reelspec/checks/cutout.py` | `mask` of any element: an SVG `<mask>` for each masked element, under the wipes' own mask; `E-MASK` draws the element alone, with and without it |
| `src/reelspec/depth.py` | `depth` on an element: its share of the camera's travel and zoom (`share` and `planes` in `runtime/canvas.js`); `E-ELEMENT` on what another element holds, and on what points at another depth while the camera moves |
| `runtime/actions/finish.js` | what `filter` puts round a drawing's outline: `border`, `texture`, `volume` (one SVG filter an element) and `shadow` (a flat copy laid on the ground, made in every frame) |
| `src/reelspec/paints.py` | `filter`, `blend` and gradients: their fields, and `E-ELEMENT` / `E-ACTION` where one cannot be drawn; drawn by `runtime/actions/paints.js`, a scene's background again for a `blend` by `runtime/backgrounds.js` `copy`; contrast through them is `inks` in `runtime/reelspec.js` |
| `src/reelspec/daylight.py` | a `map`'s `night`: the sun's place by date and time, sunset at a place, the grid in which `runtime/night.js` finds the edge of the night |
| `src/reelspec/layers.py` | who is in front on a canvas (`_layers`: by who stands nearer, moment by moment) and which boats float in which `relief` (`_afloat`) |
| `src/reelspec/real.py`, `src/reelspec/assets/real.yaml` | true sizes in metres (`size: real`, `W-SCALE`) and the natural pace of a walk (`W-PACE`) |
| `src/reelspec/figures.py`, `src/reelspec/assets/figures.yaml` | `figure`: the pieces of a drawn person (hair, hats, clothes, what it holds); kinds in `assets/bases.yaml` |
| `src/reelspec/variants.py` | `variants` of a board or a style: own kinds of `figure`, `gait`, `texture`, `relief`, `light`, put in their place before the schema is checked |
| `src/reelspec/elements_relief.py`, `runtime/elements/relief.js` | `relief`: layers of one wavy line, a sea or dunes by its settings; presets in `assets/bases.yaml` |
| `src/reelspec/elements_light.py`, `runtime/elements/light.js` | `light`: a sun, a lamp, a beam or a window by its settings, and the dark round it |
| `src/reelspec/textures.py`, `runtime/texture.js` | `texture` of a `shape` or a `relief`: grain, lines and glints; same presets file |
| `src/reelspec/placing.py` | `at` in words (`above: table`) worked out into px before the schema |
| `src/reelspec/elements_animals.py`, `src/reelspec/assets/animals.yaml`, `runtime/elements/animal.js` | `animal`: 32 kinds from numbers and named pieces; feet stay where they stand as it goes |
| `src/reelspec/elements_space.py`, `runtime/elements/space.js` | `solid`: six bodies in 3D that turn, tilt and grow; `room`: floor, walls, window, door in perspective |
| `src/reelspec/elements_weather.py`, `runtime/elements/weather.js` | `weather`: 9 kinds that move by themselves; `R.weather` draws them on a map's points too |
| `src/reelspec/elements_vehicles.py`, `src/reelspec/assets/vehicles.yaml`, `runtime/elements/vehicle.js` | `vehicle`: 29 kinds from parts, a road body from a few numbers; wheels turn as far as it goes |
| `src/reelspec/elements_clock.py`, `runtime/elements/clock.js` | `clock`: a face whose hands go from `time` to `to` |
| `src/reelspec/drawspec_kinds.py` | drawspec's kinds of drawing with their fields, for `find` and `describe diagram:KIND` |
| `src/reelspec/elements_periods.py`, `runtime/elements/periods.js` | `periods`: a strip of named stretches (the hours of a day) with their limits, `highlight` from a time on; `<id>#<index>` is a place to point at |
| `src/reelspec/elements_map.py`, `runtime/elements/map.js`, `scripts/build_world.py` | `map`: projections, outlines and pieces of the world (`src/reelspec/assets/world.json`, made by the script; notice in `LICENSES/world-atlas.txt`); an SVG laid out as a diagram's, so targets, cuts and `along` are the diagram's |
| `src/reelspec/actions_flip.py`, `runtime/actions/flip.js` | `flip` and `pixelate`, on every element |
| `src/reelspec/elements_diagram.py`, `src/reelspec/actions_diagram.py`, `runtime/elements/diagram.js`, `runtime/elements/become.js` (one drawing into another) | drawspec diagrams (v0.7 R50): `diagram` (`spec` or confined `src`) rendered at resolve by the optional extra `reelspec[drawspec]` (>= 0.7.0, imported lazily; 0.8.0 for `hand` and growth from a base) in the board's palette and fonts (`theme.py`'s names reversed), checked with drawspec's embedding-safety check before inlining; `E-DIAGRAM` (missing or old drawspec with the install hint, drawspec's errors under the element's pointer); `reveal: all\|nodes\|edges\|steps` in `order` over its `<g data-id>` groups; `enter`, `hand`, `colors`; `<id>#<piece>` camera, connector and target-field targets (`canvas.js` part boxes) and, as a `diagram-piece` element made at resolve (`_cut`), the target of any action |
| `src/reelspec/elements_diagram.py`, `runtime/elements/diagram.js` | drawspec diagrams (v0.7 R50): `diagram` (`spec` or confined `src`) rendered at resolve by the optional extra `reelspec[drawspec]` (>= 0.7.0, imported lazily; 0.8.0 for `hand` and growth from a base) in the board's palette and fonts (`theme.py`'s names reversed), checked with drawspec's embedding-safety check before inlining; `E-DIAGRAM` (missing or old drawspec with the install hint, drawspec's errors under the element's pointer, a drawing over `TIME_LIMIT` s with drawspec >= 0.8); `reveal: all\|nodes\|edges\|steps` in `order` over its `<g data-id>` groups; `enter`, `hand`, `colors`; `<id>#<piece>` camera, connector and target-field targets (`canvas.js` part boxes) and, as a `diagram-piece` element made at resolve (`_cut`), the target of any action |
| `src/reelspec/elements_effects.py` | effects: `particles` (each piece's way is a formula of t and `seed`), `shine`, `bang`, `countdown` (its scene lasts as long: `self_span`) |
| `src/reelspec/elements_story.py`, `runtime/elements/story.js` | story elements (v0.7 R49): `kpi` (count-up in a locale `format`, trend arrow and delta after), `growth` (a preset over `chart` via `R.chartDef`: values on bars or a line's last point, `prefix`/`suffix`/`format`, `values: false`; last point pulses, above a bar's value; `note`), `timeline` (line draws, milestones pop; `now`); palette roles only, sized by content (growth: its box, min 360x300); II: `quote` (words reveal, author fades), `team` (cards, initials without `photo`; team, logo-wall and feature-grid cards shrink to the box, then wrap), `logo-wall` (the user's logos, grid or `marquee`), `feature-grid` (icon cards), `before-after` (wipe to `split`; pictures or `{id}` masks), `cta` (button pulse); pictures as path or `{src, fit, focal}` inlined by `prepare` (called from `resolve.inline_assets`), `_pad`/`_gap` from the density part; the `story` check: E-SCHEMA for non-finite numbers, `now` past `items`, a `before-after` `{id}` naming no element |
| `src/reelspec/emphasis.py` | palette emphasis (v0.7 R51): `emphasis: accent\|series` and `item` on `list`, `stepper`, `timeline`, `feature-grid`, `connector`; the look's series ramp (accent, accent2, spread hues) fixed to 3:1 on `bg` and `panel`; resolve stamps `_emph` (a colour or null per item) for the page |
| `src/reelspec/elements_people.py`, `runtime/elements/people.js`, `src/reelspec/assets/` | `person` (poses, `talking`, `palette`), the `pose` action, the illustrated `hand` (cursor actions), and `icon` names vendored from Lucide (ISC; `assets/icons/manifest.json` lists each file's sha256, licence in `LICENSES/lucide.txt`); `python -m reelspec.elements_people` writes the assets into people.js's `DATA` line |
| `src/reelspec/capture/` | `capture` verb (`__init__.py`: parser and exit codes); `web.py`: steps.yaml (goto, click, type, wait, shot) in Playwright, the user's origin only, `REELSPEC_*` env only; writes `<shot>.png` + `<shot>.boxes.json`; `devices.py`: `android` (adb, boxes from `uiautomator dump`), `ios` (simctl), `desktop` (screencapture, grim/import, ffmpeg gdigrab with `--window`), fixed argv, missing tool exits 2 |
| `src/reelspec/presets.py`, `presets.yaml` | output presets; each has `source` and `verified` |
| `src/reelspec/pictures.py`, `stores.yaml` | `reelspec pictures`: a board as store pictures; what each store takes (presets, kinds, counts, with `source` and `verified`); scenes picked by `for`, checked at every size |
| `runtime/elements/*.js` | `runtime/elements/basic.js`, `runtime/elements/frames.js`, `runtime/elements/uikit.js`, `runtime/elements/ai.js`, `runtime/elements/annotations.js`, `runtime/elements/extra.js`, `runtime/elements/effects.js`, `runtime/elements/brand.js`, `runtime/elements/connect.js`, `runtime/elements/run.js`, `runtime/elements/sessions.js`, `runtime/elements/editlist.js`: element builders, one file per Python group (`runtime/elements/outlines.js`: the points of free shapes and the way from one outline to another; `connect.js` reads its targets' states each frame) |
| `runtime/elements/media.js` | `video` (frame `floor((t - start) * fps)` of the extracted clip, modulo with `loop`, else held) and the picture knobs `fit`, `focal`, `kenburns`, `tint` (schema `backgrounds.MEDIA_KNOBS`; tint colour pattern-checked) on `image`, `video` and the `image`/`video` backgrounds |
| `runtime/` | the page: `index.html`, `reelspec.js`, `templates/<name>.js`, `base.css`; `reveal.js` (reveal of `[data-read]` text at t, `reads()`); `i18n.js` (locale text: RTL `dir`, Noto fallbacks, `fit: shrink`, missing glyphs); `tween.js` (eases, cubic-bezier, `steps(n)`, OKLab colour tweens); `canvas.js` (canvas engine: timeline at t (`late` entries after the rest, `many` list targets), layout, camera, `boxes(t)`, `registry()`); `backgrounds.js` (animated `bg` layers) |
| `runtime/actions/*.js` | `runtime/actions/basic.js`, `runtime/actions/inplace.js`, `runtime/actions/ai.js`, `runtime/actions/cursor.js`, `runtime/actions/camera.js`, `runtime/actions/extra.js`, `runtime/actions/genie.js`, `runtime/actions/motion.js`: action appliers (genie also draws its strips; motion: `animate`, `along` and its `trail` warp, `wipe-in`/`wipe-out`, `marquee`) |
| `runtime/elements/people.js`, `runtime/actions/motion.js` | `waveform` and `ripple` drawn from t; `frame-device` `screen: call` (in `runtime/elements/frames.js`, timer counts with t); `morph` and its warp (box, radius and fill tween, contents crossfade; `to` hidden until the end via canvas.js `hides`) |
| `examples/clean/`, `examples/defects/`, `examples/invalid/` | boards that must pass, must raise one finding, must fail to load |
| `examples/brand/`, `examples/capture/` | v0.4 examples: `examples/brand/board.yaml` (kit `themes/acme.yaml` from `acme.css`, `brand-logo`) and `examples/capture/board.yaml` (`box:` targets on `shots/`, written by `capture web` from `steps.yaml` and `app.html`); `test_v04_examples_check_clean` keeps them clean |
| `examples/readme/` | the README GIF: `board.yaml`, `board.gif` and `manifest.json`, written by `build` (below), and `sources.sha256`, the hash of the board and the files it names (not reelspec's version, so a release needs no rebuild); a test fails when that hash is stale (its message gives the rebuild and the new hash) or the GIF is over the `readme-gif` budget |
| `examples/walkthrough.yaml`, `examples/reelspec.fonts.lock` | the v0.2 walkthrough (`reelspec example walkthrough`) and its pinned Google Fonts |
| `examples/live-stars.yaml`, `examples/batch/`, `examples/i18n/`, `examples/styles/` | v0.3 examples (live var, batch rows, four locales, distinct looks); `test_v03_examples_check_clean` keeps them clean |
| `examples/explainers/` | v0.5 explainer boards (`flow.yaml`, `chart.yaml`, `charts.yaml`, `diagram-pieces.yaml`, `call.yaml`, `formula.yaml`, `text-effects.yaml`, `timing.yaml`, `line-width.yaml`, `directions.yaml`, `text-settings.yaml`, `shapes.yaml`, `masks.yaml`, `effects.yaml`, `depth.yaml`, `colours.yaml`, `maps.yaml`, `characters.yaml`, `text-units.yaml`, `creator-blocks.yaml`); `test_v05_examples_check_clean` keeps them clean |
| `examples/stories/` | v0.7 presentation boards (`growth-story.yaml`, `product-launch.yaml`, `team-intro.yaml`, `investor-update.yaml` with a drawspec `diagram`; pictures under `media/`), laid out with containers and no `at`; `tests/test_examples.py` keeps them clean |
| `examples/logo/` | the reelspec logo animated (`board.yaml`, `name.svg`): artwork placed with `at`; `tests/test_examples.py` keeps it clean |
| `.claude-plugin/` | the Claude plugin and its marketplace (`/plugin marketplace add nuncaeslupus/reelspec`): the repo root as a plugin whose one part is `skills/reelspec`; no `version`, so each commit is one |
| `skills/reelspec/SKILL.md`, `llms.txt` | agent-facing docs (`skills/reelspec/` ships in the wheel as `reelspec/skill`, printed by `reelspec guide`); must name every CLI verb, registered name, style name, v0.6 part, dial and `new` kind, and (SKILL.md) finding code; SKILL.md holds the look rules (brand colours first, tuning menu, "I don't like it") and the presentations loop (brief → outline → board; containers before `at`, media under `media/`, `check --boxes` after the first `check`), and stays ≤ 400 lines: details live in `options`, `describe` and `skills/reelspec/references/project-inputs.md` (vars, capture, brand kits, batch, i18n, build) |
| `status/specification.md`, `status/plan.md`, `status/plan-v0.2.md` … `status/plan-v0.7.md` | spec (contracts in section 5) and plans |

## Commands

```bash
uv sync                                   # install with dev tools
uv run pytest -q                          # all tests (render tests skip without ffmpeg)
uv run ruff check . && uv run mypy src    # lint + strict types
uv run python -m reelspec.templates       # regenerate the schema after a template change
uv run reelspec build examples/readme/board.yaml --format gif --manifest examples/readme/manifest.json
                                          # rebuild the README GIF after a change that alters it,
                                          # then write the hash the failing test prints to examples/readme/sources.sha256
```

v0.4 verbs, to try by hand (tests use fake device tools):

- `reelspec capture web steps.yaml -o shots/`, `reelspec capture android NAME -o shots/`
- `reelspec capture ios NAME -o shots/`, `reelspec capture desktop NAME -o shots/ --window TITLE`
- `reelspec frame in.png -o out.png --skin macos-dark` (`trim: auto` on frame elements)
- `reelspec brand import acme.css -o themes/acme.yaml`, `reelspec brand template`
- targets `box:<image>#<name>` (`boxes.py`)

v0.6 verbs (`catalog.py`, `mcp_server.py`):

- `reelspec palette from "#0b5fff,#ff8a00" -o reelspec/palettes/acme.yaml`
- `reelspec options [PART] [--json]`, `reelspec tune board.yaml`, `reelspec looks board.yaml -o looks.png --dial energy=0,1`
- `reelspec kit new|add|update|save` (write a style into `reelspec/kits/` or, with `--home`, `~/.reelspec/kits/`)
- `reelspec new KIND NAME` (writes into the project folder and `reelspec.toml`), `reelspec mcp` (extra `reelspec[mcp]`)

v0.7 (layout without coordinates, media, story elements, diagrams):

- `reelspec check board.yaml --boxes` prints `scene/id x y w h` for every element, where the layout put it
- `diagram` needs the extra `reelspec[drawspec]`; boards: `examples/stories/`

Browser tests need Chromium for Playwright (`uv run reelspec setup`).

## Rules

- **Generated schema**: never edit `storyboard.schema.json`; change `templates.py`, then run
  `python -m reelspec.templates`. A test compares the file with `build_schema()`.
- **Walkthrough example has a copy**: `examples/walkthrough.yaml` and
  `src/reelspec/examples/walkthrough.yaml` must match; keep it ≤ 70 lines and clean under
  `check --info`.
- **Reference example has copies to keep identical**: `examples/readme-demo.yaml`,
  `src/reelspec/examples/readme-demo.yaml` (served by `reelspec example`) and
  `examples/clean/readme-demo.yaml`. Tests fail if they differ.
- **Determinism**: a frame is a pure function of `t`. In `runtime/` no `Date`, no
  `requestAnimationFrame`, no `Math.random` (use the seeded `rnd(i)`); fonts and images are
  inlined as data URLs, so the page makes no network requests. Same board, same frames.
- **Fit checks measure in the page** (`reelspec.measure()`), never in Python.
- **Finding codes are stable**: add new ones, never rename (spec section 5).
- **New template**: register it in `templates.py` (schema fragment, docs line, example),
  add `runtime/templates/<name>.js`, regenerate the schema, add it to SKILL.md. Or make it
  a canvas preset in `canvas_presets/` (like `steps`, `features`, `device`, `quote`).
- **New element or action**: register it in Python (an `elements_*.py` / `actions_*.py`
  group) and in JS (`runtime/elements/*.js` / `runtime/actions/*.js`); a test asserts both
  registries list the same names. Add it to SKILL.md and llms.txt, regenerate the schema.
- **New skin or theme**: an entry in `skins/*.yaml` / `themes/*.yaml` with a `doc` line;
  names are unique across templates, elements, actions, skins and themes. A new part, knob
  or dial needs its doc line and range in the schema: `options` and `tune` read them, so an
  agent finds it without new prose.
- **New defect check**: add a board to `examples/defects/` that raises exactly that code.
- Tests first; keep code lean and typed. No personal names in files (write "the owner").
