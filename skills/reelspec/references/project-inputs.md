# Project inputs: vars, capture, screenshots, brand kits, batch, i18n, build

Load when a board shows figures from a file (`data:`) or live numbers (`vars:`, `{{name}}`), screenshots of a real UI
(`capture`, `box:` targets, `frame`), a brand kit, or renders many outputs (`batch`, i18n,
`build`), or sets `fit: shrink`, RTL or CJK text.

## Figures from a data file

`data: prices.csv` (a line of headings; or JSON) makes each column a list. Every figure on
screen then comes from the file: a change of data is a change of that file and nothing else.

```yaml
data: prices.csv            # hour,price; several files: {now: a.csv, before: b.csv}, now.price
defaults: { numbers: es }   # writes 0,25; default 0.25
# in a scene's canvas
- { type: chart, data: "{{price}}", labels: "{{hour}}", highlight: min }
- { type: text, text: "Cheapest: {{= min(price) | fixed:3}} €, at {{= hour[argmin(price)]}}" }
- { type: text, text: "{{= 1 - price[14] / price[18] | percent:0}} less" }
```

`{{= sum | format}}` takes `+ - * / %`, brackets, `price[0]` (from 0), numeric vars without a `format`, `min`,
`max`, `sum`, `mean`, `count`, `argmin`, `argmax` (the place of it), `round`, `floor`, `ceil`
and `abs`, in any field and in `vars:` (from the vars above it): alone in a size, a place or a time it is a number. A heading's spaces
and signs become `_`. The words around a figure do not change by themselves: name days and
hours by a column too.

## Vars and resolvers

`vars:` header: plain values or `{value, from, type, format, fallback}`. `{{name}}` works in
every string; `{{t.key}}` (i18n) and `{{row.col}}` (batch) are reserved.

| Part | Values |
|------|--------|
| `type` | `text` (default), `number`, `image` (a path, checked), `colour` (token or hex), `list` (fills a field whose whole value is `"{{name}}"`) |
| `format` (number) | `compact` 1.2k, `grouped` 1,234, `percent` (of 1), `percent:N`, `fixed:N`; signs as `defaults.numbers` |
| precedence | `--var` > batch row > `--vars FILE` (YAML: quote versions, `"2.10"`) > env `REELSPEC_VAR_<NAME>` > `value` > `from` > `fallback` |
| `count:` | `count:assets/*.png`: files matching a glob |
| `json:` | `json:reports/tests.json#/summary/passed`: a JSON Pointer into a file |
| `table:` | `table:prices.csv#price`: a column, with `type: list` |
| `env:` | `env:REELSPEC_NAME`: only `REELSPEC_*` variables, so secrets never reach a frame |
| network | `gh:stars`, `gh:release`, `gh:contributors`, `gh:views` (`owner/repo`; `gh:views` needs `GITHUB_TOKEN`), `npm:version`, `npm:downloads` (last week), `pypi:version` (package) |

File paths are relative to the board and may not leave its directory. Network resolvers
reach only their own host over HTTPS; the token comes from `GITHUB_TOKEN` only and is never
cached or shown. Results are cached in `.reelspec/cache.json` beside the board for
`defaults.var_ttl` s (default 3600). Give live vars a `fallback` so `--offline` and CI work.

## Capture

`steps.yaml`: `url` (the user's `http`/`https`/`file` URL), `size: [w, h]` (default 1280x800), `scale: 2` for a sharper PNG (1 to 3),
`steps:` each one of `{goto: /path}` (relative or same origin), `{click: SEL}`, `{type: SEL,
text: …}` (`{{env:REELSPEC_…}}` only), `{wait: ms|SEL}`, `{shot: name, boxes: {name: SEL}}`.
Box files hold `{"size": [w, h], "boxes": {"name": [x, y, w, h]}}` in page pixels, at any `scale`. Exit
2 on a bad or failed step or a missing tool (with an install hint). Credentials are never
stored; `render` never captures. Example: `examples/capture/`.

## Screenshots in a board: `box:` targets and `frame`

- `box:<image-path>#<name>` targets (overlay `target`, cursor and camera `to`) a box of
  `<image-path>.boxes.json`, e.g. `"box:shots/home.png#save"`, scaled to wherever the image
  is drawn (`image`, a frame's `src`, a `window` item's `result`, a `device` screen). An
  unknown name, a missing box file or an image not in the scene is `E-TARGET`.
- `reelspec frame in.png -o out.png` trims a screenshot's native title bar and borders;
  `--skin macos-dark` (any window or terminal skin) draws that chrome instead. Frame
  elements take `src: shot.png` and `trim: auto` to do the same (box targets shift too).

## Brand kits

`examples/brand/`: `reelspec brand import acme.css -o themes/acme.yaml`, then a locked
`brand.logo`, drawn by a `brand-logo` element. A kit is a theme with `palette` and `brand:
{logo, lock: [palette, fonts, logo], allow: [bg, transition, pace, layout, motion]}`: a board
may not override what it locks (`E-BRAND-LOCK`), and `style: auto` varies only what it allows.

## Batch, i18n, build

| Feature | How |
|---------|-----|
| batch | rows from CSV, JSON, JSONL or YAML; each column is a var for its row; `-o` must use a `{{row.col}}`; one browser session; `--json`: a line per row; exit 1 if any row failed |
| i18n | `locales: [en, es, ja, ar]` (first = default), strings in `i18n/<locale>.yaml` beside the board, `{{t.key}}` in fields; `--locale X` or `all` (outputs get `.<locale>` unless `-o` has `{{locale}}`); findings carry `locale` |
| fit | `fit: shrink` (in `defaults` or on a scene) shrinks text to fit, never below the preset minimum (`I-SHRUNK`); RTL locales get `dir="rtl"`; CJK, Arabic, Hebrew and emoji get a pinned Noto font (`W-GLYPH-MISSING` if none draws them); CJK reads by characters |
| build | `reelspec build docs/demo.yaml --format gif` keeps a committed GIF (e.g. the README's) current: commit it with the manifest. Input hash = board, i18n files, assets, resolved vars, preset, locale, version (and `--seed` under `style: auto`); the manifest maps board → hash → outputs; the GitHub Action runs it (`docs/action.md`) |

