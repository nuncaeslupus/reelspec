# Findings

Load, or `grep` one code here, when a check message is not enough: what each code of `reelspec check` means and how to fix it.

## Findings

| Code | Fix |
|------|-----|
| `E-SCHEMA` | Unknown or missing field, or wrong type: match `reelspec describe`. A parse error or a field named like prose: quote text holding `,` `:` `#`. |
| `E-VERSION` | Set `version: 1`. |
| `E-ASSET` | File not found beside the board (pictures also in `<project>/media/`), or outside those folders: fix the path or create the file. |
| `E-VAR`, `E-VAR-TYPE`, `E-VAR-RESOLVE` | `{{name}}` unresolved: pass `--var name=value` or remove it. A value that does not fit its `type`/`format`, or a list var inside longer text. A `{{= sum}}` says what it lacks. A `from` source or the `data` file failed with no `fallback`: add one. |
| `E-TARGET` | Reference to nothing (column, scene id, zoom `focus` outside 0..1, a `box:` name not in the box file or an image not drawn in the scene): use a real one. |
| `E-OVERFLOW` | Text does not fit: shorten it, split the scene, or widen the box (`w`, `codeW`). "card or list box cuts off": make the box 48 px per row (and its `modal`/window taller to hold it). On a canvas `at`: the element runs past the design space; move or shrink it. Laid out (containers, relations): past the safe area; `check --boxes` prints `scene/id x y w h`. "its content reaches ... past its box": the element's content is bigger than its box (a `growth` under 360 px wide, a `kpi` suffix): give it more room. Kin: `W-EDGE` (a laid-out element draws within the edge margin of the frame: give its container `pad`), `W-OVERLAP` (laid-out siblings overlap: move one, or use an `overlay`; or a border, a chart line or a phone's camera runs through a text: move it), `W-CROWDED` (a container's children need more than its box, or a text sits against its card's side: grow it or show less). |
| `E-FONT-MIN` | Text too small at output width: raise `fontSize`/`size` or shorten lines; on a canvas, drop a `size` larger than the default. |
| `E-SAFE-AREA` | Text under platform UI: move or shorten it (vertical presets keep big margins). |
| `E-LENGTH` | Board longer than the preset allows: drop scenes or shorten `dur`. |
| `E-SIZE-BUDGET` | Estimated file too big: fewer/shorter scenes, smaller images, another preset. |
| `E-I18N-KEY` | A `{{t.key}}` missing from `i18n/<locale>.yaml` (or the file is missing): add it; the finding names the `locale`. |
| `E-BATCH-NAME`, `E-BATCH-DUP` | `batch -o` must use a row column (`{{row.col}}`) that every row has, with no `/` or `..` in its value, and give each row its own name. |
| `E-RUNTIME` | The page threw: check field values; the message holds the stack. |
| `E-MEDIA`, `W-MEDIA-SIZE`, `E-DIAGRAM` | A video `src` that cannot be used: missing, outside the board's folder and `<project>/media/`, a URL (local files only; web via `capture`), unreadable by ffmpeg, or `trim` past the end or backwards: fix the path or trim. One clip at half the GIF budget or more: trim it, shrink its box, or render MP4. `E-DIAGRAM`: drawspec missing (install `reelspec[drawspec]`), its own error at the pointer under `spec`, or a drawing that took over 30 s (shorten its longest label or split it). |
| `W-READING-TIME` | `dur` shorter than reading + animation time: omit `dur` or raise it. |
| `W-STATIC-HOLD` | over 2.5 s with nothing moving or revealed (`defaults.pace: reveal`): omit `dur`, shorten it, or `pace: hold` for a graphic over footage. |
| `E-ELEMENT` | Unknown element `type`: pick one from `reelspec scenes --kind element`. |
| `E-MASK` | A `mask` hides all of its element: move it (`at` is measured inside the element) over what the element draws. |
| `E-DUP-ID` | Two elements of a scene share an `id`: rename one. |
| `E-ACTION` | Unknown action, or one the target's element does not accept: see `reelspec describe <element>`. |
| `E-LAYOUT` | `flow` nodes overlap, or an edge crosses a node, after layout: change or drop the node's `at`, or give the flow more room. |
| `E-TIMELINE` | An entry ends after the scene's `dur`, or two entries drive one property at once: move one. |
| `E-SKIN` | Unknown skin: pick one from `reelspec scenes --kind skin`. |
| `E-QR-OVERFLOW` | A `qr` element's `text` is too long for any QR code: shorten it or lower `error`. |
| `E-THEME` | Unknown theme name or `extends`, or a theme file that does not load. |
| `E-BRAND-LOCK`, `E-KIT`, `E-BLOCK` | The board overrides what its brand kit locks: a palette colour, a font, the logo, or a `bg` colour outside the palette. `E-KIT`: the style that `kit:` names is missing or its `kit.yaml` is wrong (the message names the file). `E-BLOCK`: a block's param is missing, unknown or of the wrong type (the message lists what it takes), or `play`/`leave` targets no block. |
| `E-PALETTE` | A palette source colour that does not parse, or a role that cannot reach its contrast on `bg` (for a brand-coloured ground set the palette's `bg`, not `roles.bg`). |
| `E-PART`, `E-PRESET` | A project preset's `size` over 4096 px a side (`E-PRESET`). An unknown palette, a knob a look part does not take (the message lists those it takes), `surface`/`motion` in a scene's `theme:`, or a project folder problem: a bad `reelspec.toml`, a part file that is not safe YAML, or a name given twice. |
| `E-PLUGIN` | A code plugin (installed, or listed in `reelspec.toml`) did not load: an error in it, a `reelspec_api` other than 1, a missing JS file, or a name a built-in or another plugin already has; the message gives its path. |
| `W-TRUST` | The project's `reelspec.toml` lists plugins, which are code, and the user has not trusted the folder: they did not run, so what they add is missing. Ask the user; if they agree, `reelspec trust` there, once. |
| `E-STYLE` | A `styles:` rule, `style:` mapping or `variant:` is wrong: an unknown selector, variant or style part, a bad value, or a key the element does not take (the message lists those it takes). |
| `I-SHADOW` | Info: a part in the project folder (`reelspec.toml`'s `[parts] dir`) has the name of a built-in and replaces it. |
| `I-LOOK` | Info for a look (`theme: {name, palette, tone, ...}`): the theme, its dials and each part with its source. |
| `I-BRAND-MAP` | Info from `brand import`: which token filled each palette role and font, and which were left unset (the `default` theme's value applies). |
| `E-FONT`, `W-FONT-UNEMBEDDED` | A `google:`/`system:` font not found (or not cached with `--offline`): fix the name or go online once. (`info`) A bare family: use `google:`, `system:` or a file. |
| `W-SCALE` | A person, a vehicle or an animal is out of proportion with who stands beside it: `at: { above: road, size: real }` for both, or the [w, h] it says. |
| `W-PACE` | A `walk` far faster than its `gait` and size: leave `dur` out, start nearer, or `gait: run`. |
| `W-MOTION-FAST`, `W-MOTION-CUTS` | Cursor or camera too fast, or a cursor move under 0.25 s: raise `dur`. More than one cut a second: merge scenes or use `fade`. |
| `W-CONTRAST` | Text below 4.5:1 (3:1 at 24 px and up) on its background: change colours. |
| `I-SMALL` | (`info`) all that a scene draws is lost in its frame: make the main thing 40 to 60% of the height, or zoom in (`reelspec guide composition`). |
| `I-SHRUNK` | (`info`) `fit: shrink` (in `defaults` or on a scene) made text smaller to fit; it never goes below the preset's minimum, past that it is `E-OVERFLOW`. |
| `I-SCALE-CLAMPED` | (`info`) a `scale`/`width`/`height` knob asked for more than the preset's safe area; the box is drawn at the largest zoom that fits. |
| `I-STYLE` | (`info`) what `style: auto` picked for this seed; set a part yourself to keep it. |
| `W-GLYPH-MISSING` | No font draws some characters in this locale (RTL locales get `dir="rtl"`; CJK, Arabic, Hebrew and emoji text gets a pinned Noto font): add a font that has them or drop them. |
| `E-PICTURE-STORE`, `E-PICTURE-COUNT`, `W-PICTURE-COUNT`, `W-PICTURE-UNUSED`, `E-PICTURE-SHAPE`, `W-PICTURE-SHAPE`, `W-BLURRY`, `W-TEXT-SMALL`, `I-PICTURE-JPEG` | From `pictures`: see the store-pictures reference. |
