# Look

Load when a theme and a palette are not enough: dials, backgrounds, fonts, own styles and own parts.

## Look

A look is a mood theme, moved by dials, with parts to swap or tune. `reelspec options [PART]`
lists every part and knob: never guess one (an unknown knob is `E-PART`, listing the real
ones). Last wins: theme, dials, parts, inline knobs, a scene's `theme:`, an element `style:`.

```yaml
theme: { name: optimistic, tone: dark, energy: 0.3, palette: ocean, surface: glass, shape: { radius: 20 },
         type: { set: humanist, scale: 1.1 }, background: { type: radial, center: [0.2, 0.8] } }
```

| Part | Values |
|------|--------|
| `theme:` | a mood: `clean`, `calm`, `bold`, `warm`, `optimistic`, `technical`, `elegant`, `gentle`, `playful`, `editorial`, `night`, `retro`, `minimal`, `natural`, `cinematic`, `futuristic`; a named look with fixed parts (frames as in v0.5): `default`, `neon`, `paper`, `brutalist`, `retro-terminal`, `glass`, `corporate`, `mono`, `sunset`, `blueprint`; a theme file, or an inline object; any may `extends` one |
| dials | `tone` (light, dark), `contrast` (low, normal, high), `density` (compact, normal, airy), `energy`, `roundness`, `depth`, `texture` (0–1, or `low`, `medium`, `high`); a dial means the same in every theme |
| `palette` | a built-in (`options palette`), a file, or `{primary, secondary?, neutral?, accents?, bg?, roles?}`; `bg: primary` puts the video on the brand colour itself; roles and ramps (`primary.50`–`900`) are derived and contrast-checked; colours anywhere take a role, a ramp step, `neutral.N` or CSS |
| `type` | `{set, scale: 0.8–1.4, weight: light\|regular\|bold, heading: google:…}`; 10 sets (`options type`) |
| `surface`, `shape`, `density` | `soft`, `flat`, `hard`, `glass`, `glow`, `outline`, `pop` (knobs `blur`, `opacity`, `border`, `elevation`); `{radius, stroke, corner}`; `compact`, `normal`, `airy` (or `{gap, padding, text_scale}`) |
| `motion` | `profile` `soft`, `snappy`, `bouncy`, `typewriter`, `minimal`; knobs `speed`, `stagger`, `ease`, `enter`, `exit`, `scale_in`, `cursor_speed` (also canvas action defaults) |
| `transition` | `cut`, `fade`, `slide`, `zoom`, `wipe`, `push`, `iris`, `blinds`, `flip`, `zoom-blur`, `pixelate`, `fade-through` (one scene leaves before the next comes: use it between scenes full of text, which show through each other in a `fade`), `wave` (the next scene rises like water) |
| `background`; `bg` (`defaults.bg`, scene, canvas) | a colour or token, or `{type, colors?, speed?: slow\|medium\|fast, seed?, motion?: auto\|none}`; types `solid`, `gradient`, `mesh`, `aurora`, `grid`, `dots`, `noise`, `blobs`, `waves`, `stripes`, `particles`, `bokeh`, `spotlight`, `image` (`src`), `video` (`src`), `radial`, `conic`, `duotone`, `halftone`, `contours`, `rays`, `shapes`, `split`; knobs `cycle`, `intensity`, `grain`, `vignette`, `scale`, and where things are placed `stops`, `angle`, `center`, `radius`, `drift` (a sea: `{type: waves, level: 0.3, strength: 1}`); `describe bg:<type>` |
| `layout` (in a template) | `title`: `center`, `left`, `split`, `big`; `outro`: `center`, `card`, `left`; `split`: `left`, `right`; `chat`: `center`, `wide`; `terminal`: `center`, `full`; `window`, `compare`: `center`, `tilted`; `stack`: `center`, `right`; `gallery`, `layers`, `zoom`, `numbers`, `board`: `center`, `left` |
| `styles:` (board, scene) | `{card: {radius: 24}, ".cta": {fill: accent}, "#hero": {padding: 32}, variants: {pill: {radius: 999}}}`: by type < `class:` < id < `variant:` < the element's own `style:`; `describe <element>` lists its style keys (`E-STYLE`). A whole saved style, with blocks: `kit: my-channel` reads `reelspec/kits/my-channel/kit.yaml` in the project, else `~/.reelspec/kits/`; then a block is a scene (`- { boxed-note: { text: "One idea" }, dur: 4 }`) or an element (`{id: note, type: boxed-note, text: "One idea", at: [60, 700, 900, 200]}`) that the timeline starts and ends with `play` and `leave` |

`style: auto` (board header) picks theme, background, transition and layouts from `--seed N`
(`I-STYLE`); parts the board sets are kept. `check --info` prints the look as `I-LOOK`, each
part with its source. A moving `bg` costs GIF bytes: prefer `motion: none` or `speed: slow`
for GIFs. Fonts (`theme.fonts.heading|body|ui|code`): a file, `google:Inter:400,600` (pinned
in `reelspec.fonts.lock` beside the board: commit it), `system:Helvetica Neue`, or a bare
family (`W-FONT-UNEMBEDDED`).

### Talking about the look: brand colours, tuning menu, "I don't like it"

- **Brand colours first.** Before choosing a palette, ask for brand colours (a logo, a site,
  a style guide). With them: `reelspec palette from "#0b5fff,#ff8a00" -o palettes/acme.yaml`,
  then `palette: acme` (`palettes/` beside the board, or in the project folder). A brand that
  lives on its colour (white on red, blue on yellow): add `--bg primary` or `--bg secondary`.
  Without: a built-in by its tags. A white or grey ground (`bg: neutral.50`, `tone: light`) is fine.
- **Tuning menu.** After the first preview (`sheet` or `still`), always show a short menu from
  `reelspec tune BOARD`: each part's value and alternatives, the top dial moves, and what is
  easy to add though not built in (`reelspec new KIND NAME`). Never present the look as fixed.
- **"I don't like it"** (or "calmer", "more corporate"): run `reelspec tune BOARD`, offer 3
  concrete changes (a dial move, another palette or mood, a background knob) plus 1
  new part to add (`reelspec new …`), compare them with `reelspec looks BOARD -o looks.png
  [--themes a,b] [--dial energy=0,1]`, apply the pick, and repeat.

### Own parts and plugins

`reelspec new KIND NAME` writes a commented skeleton (and `reelspec.toml` if missing). Data
kinds `theme`, `palette`, `background`, `skin`, `typeset` are YAML in the parts folder
(`reelspec/`), schema as the built-ins; a project name shadows a built-in (`I-SHADOW`). Code
kinds `element`, `action` are plugins: a Python package with `reelspec_plugin(api)`
(`api.element`, `.action`, `.background`, `.transition`, `.resolver`, `.check`, `.preset`) and
its JS (`window.reelspec.register.element`), listed in `[plugins] paths` or installed under
the `reelspec.plugins` entry point; nothing else runs. A load error is `E-PLUGIN`.
Listed plugins run only in a folder the user trusts: `W-TRUST` until `reelspec trust` is run
there once, one that `reelspec new` wrote too. It lets that project's
Python run on this computer, so ask the user before you run it.
