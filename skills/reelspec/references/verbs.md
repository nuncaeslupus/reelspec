# Verbs

Load for a verb, flag or preset the skill does not name: every command and its options. `reelspec VERB --help` says the same from the terminal.

## Verbs

| Verb | Does |
|------|------|
| `reelspec setup [--json] [--skill]` | gets ffmpeg and the browser ready; run it yourself before the first draw and when an error names it, then tell the user in its words what it could not fix; `--skill` copies this skill to where agents look for it |
| `reelspec scenes [--kind template\|block\|element\|action\|skin\|theme\|resolver]` | names of a kind (default `template`), one docs line each |
| `reelspec find "need" ["need"…] [-n 5] [--json]` | the parts that fit each need in plain words, with an example to paste |
| `reelspec describe <name> [<name>…] [--json]`, `reelspec schema` | any registered names (also `bg:<type>`): fields, types, defaults, actions; the storyboard JSON Schema |
| `reelspec guide [promo\|skill\|canvas\|drawings\|elements\|…]`, `reelspec example [template\|walkthrough]` | this skill's guides from the installed package (default: the promo guide; also `inputs`, `layouts`, `styles`, `motion`, `look`, `findings`, `verbs`, `pictures`); a full example board, or one for a template |
| `reelspec check <board> [--json] [--info]` | findings (every locale); exit 0 / 1 / 2; `--info` adds `info` findings |
| `reelspec still <board> --t <s> -o f.png` | PNG of the frame at time t |
| `reelspec sheet <board> [--every S or --t 1,2.5] -o f.png` | contact sheet, one tile per scene, or per moment |
| `reelspec pictures <board> [--store chrome,snap] [-o DIR] [--sheet f.png]` | store pictures: a picture per scene at each store's size; without a board, the stores (store-pictures reference) |
| `reelspec styles <board> -o f.png` | the board in every built-in theme, a tile each |
| `reelspec render <board> [-o base] [--format gif,mp4,mov,webm]` | `<base>.gif` / `.mp4`; without background, `.mov` (ProRes 4444: to lay over footage in an editor) and `.webm` (for a web page; `still --transparent` for a PNG) |
| `reelspec batch <board> --rows data.csv -o "out/{{row.slug}}"` | one render per row (project-inputs reference) |
| `reelspec build <glob…> [--manifest .reelspec/manifest.json]` | renders only boards whose input hash changed (project-inputs reference) |
| `reelspec capture web steps.yaml -o shots/` | runs Playwright steps on the user's URL; each `shot` writes `<name>.png` + `<name>.boxes.json` (project-inputs reference) |
| `reelspec capture android NAME -o shots/`, `reelspec capture ios NAME -o shots/`, `reelspec capture desktop NAME -o shots/ [--window TITLE]` | adb screencap (boxes from `uiautomator dump`, by resource-id); `xcrun simctl` of the booted Simulator (no boxes); the OS tool: `screencapture`, `grim` or `import`, ffmpeg `gdigrab` (Windows; `--window TITLE` picks one app window) |
| `reelspec frame in.png -o out.png [--skin macos-dark]` | trims a screenshot's native title bar and borders; `--skin` draws a window skin around the content. Frame elements take `src: shot.png` with `trim: auto` |
| `reelspec brand import tokens.css -o themes/acme.yaml [--json]` | a brand kit theme from CSS custom properties and `font-family`/`@font-face`, design-token JSON (W3C DTCG, Tokens Studio), a Tailwind theme as JSON, or a `name,value` CSV. Colours map to bg, ink, accent, panel, muted (`dim`) by name, then by contrast; each mapping and each role left unset is an `I-BRAND-MAP` info finding |
| `reelspec brand template [-o themes/NAME.yaml]` | a commented brand kit skeleton: for PDF or DOCX guidelines, read them yourself, fill it in, then `check` a board that uses it |
| `reelspec palette from "#0b5fff,#ff8a00" [--bg primary] [-o palettes/NAME.yaml]` | a palette file from the given colours (primary first, then secondary, then accents; a grey is the neutral); prints the roles derived for light and dark, contrast-checked |
| `reelspec options [PART] [--json]`, `reelspec tune BOARD`, `reelspec new KIND NAME`, `reelspec looks BOARD -o f.png`, `reelspec kit list\|show\|new\|add\|update\|save` | the look catalogue (parts, entries, knobs); a board's choices with 3 alternatives each and dial moves; a commented part or plugin in the project folder; the board across themes and dials. `kit`: saved styles: `new NAME` starts one with 8 blocks, `show NAME` draws them, `save BOARD STYLE --scene N --as BLOCK` keeps a scene (N as on the sheet), `add` / `update` copy one from home (`--home`: to it) |
| `reelspec app [BOARD\|DIR] [--port N] [--no-open]` | opens a window in the user's browser that shows the board live: every save redraws it. There the user changes what they click, undoes, exports, and chats with their own Claude Code (extra `reelspec[app]`). It runs until Ctrl+C, so start it in the background, on the user's own computer |
| `reelspec mcp` | the same verbs as MCP tools over stdio (extra `reelspec[mcp]`): four, and `more_tools` for the rest; `--all` lists all |

`render` also takes `--draft` (writes `<out>.draft.<format>`: half the size, at most 15 frames a
second), `--scale N` (0.25 to 4 times the preset's size; a GIF never grows), `--fps N` (1 to 60; a
GIF stops at 50), `--jobs N` and `--fresh`.

Common flags: `--var k=v` (fills `{{k}}`, repeatable), `--vars FILE`, `--preset <name>`,
`--locale X|all`, `--seed N`, `--json`, `--offline` (Google Fonts and network resolver
results from the cache only), `--update-fonts` (download `google:` fonts again and re-pin
`reelspec.fonts.lock`, e.g. after a sha256 mismatch).

### Vars, screenshots, brand kits, batch, i18n, build

`vars:` fill `{{name}}` in every string (`--var` wins); resolvers `count:`, `json:`, `env:`
(only `REELSPEC_*`), `gh:stars`, `gh:release`, `gh:contributors`, `gh:views`, `npm:version`,
`npm:downloads`, `pypi:version`; give live vars a `fallback`. `box:<image>#<name>` targets a
captured box. Load `references/project-inputs.md` when a board
takes live numbers, screenshots of a real UI (`capture`, `box:`, `frame`), a brand kit,
renders many outputs (`batch`, i18n `locales:`, `build`), or sets `fit: shrink` or RTL or
CJK text.

### Template size and scale

Templates are laid out at 1280x720 and scaled to the preset (landscape `min(W/1280, H/720)`,
vertical `min(W/720, H/1280)`, never below 1). `window`, `terminal`, `chat`, `compare`,
`split` and `device` take `width` and `height` (px or `"N%"` of the safe area) and `scale`
(the box and its text), so `window: {width: 70%}` needs no canvas; the box stays inside the
safe area (`I-SCALE-CLAMPED`).

## Presets

Limits (size, fps, `max_seconds`, `budget_bytes`, `safe_area`, outputs, source) are in `src/reelspec/presets.yaml`. Default `readme-gif` (an 800 px GIF, 30 s, 5 MB).
`readme-gif`, `readme-mp4`, `github-social`, `youtube`, `youtube-shorts`, `instagram-reels`, `tiktok`, `x`, `linkedin`, `instagram-square`, `instagram-portrait`, `product-hunt`, `app-store-preview`, `google-play-video`, `blog-wide`, `blog-1360`, `blog-square`, `blog-walkthrough` (1080x608).
Stills only (`pictures` or `still`, not `render`): `chrome-screenshot`, `chrome-promo-small`, `chrome-promo-marquee`, `firefox-amo`, `google-play-feature`, `google-play-phone`, `google-play-tablet`, `snap-screenshot`, `snap-banner`, `microsoft-store`, `mac-app-store`, `app-store-iphone`, `app-store-ipad`, `link-preview`, `x-post`, `instagram-story`.
