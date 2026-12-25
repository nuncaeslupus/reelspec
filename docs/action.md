# GitHub Action: `reelspec build`

The Action at the repo root (`action.yml`, composite) installs uv, ffmpeg and Chromium, then
runs `reelspec build` on your boards. `build` renders only boards whose input hash changed:
the hash covers the board bytes, its i18n files, the assets it names, the resolved vars
(`gh:stars` and friends included), the preset, formats, locale and the reelspec version.
The manifest (`.reelspec/manifest.json`) maps each board to its hash and outputs; commit it,
and a run where nothing changed renders nothing.

Run the same thing locally:

```
reelspec build "promo/**/*.yaml" --format gif,mp4
```

`--json` prints one line per board: `{"board", "hash", "rendered", "ok", "outputs", "findings"}`.
The exit code is 1 if any board failed and 2 on usage errors (no board matches, unknown
preset). `--locale` defaults to `all`.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `boards` | (required) | board files or globs, separated by spaces |
| `vars-file` | — | YAML/JSON vars for every board (`--vars`) |
| `mode` | `artifact` | `commit`: push changed outputs and the manifest with `[skip ci]`; `artifact`: upload a workflow artifact; `release`: render every board and upload all outputs to the triggering release |
| `formats` | the preset's | comma list of `gif`, `mp4`, `mov`, `webm` (these two without background) |
| `manifest` | `.reelspec/manifest.json` | where the manifest lives |
| `trust-plugins` | `false` | `true` runs the Python plugins your `reelspec.toml` lists; leave it off where you build pull requests from strangers |
| `token` | `github.token` | for `gh:` resolvers, pushes and release uploads |

Output `changed`: how many files the run rendered.

## Permissions

`contents: write` is needed only for `commit` and `release`; `artifact` runs with
`contents: read`. `commit` pushes with the credentials `actions/checkout` left behind, so
keep its default `persist-credentials`. Every `uses:` here and in `action.yml` is pinned by
commit SHA; pin the Action itself to the SHA of the reelspec release you use (the zeros
below stand for it).

## Example: refresh the README GIF every day

```yaml
name: promo
on:
  schedule:
    - cron: "17 6 * * *"   # daily: live vars such as gh:stars move
  workflow_dispatch:
permissions:
  contents: write          # mode commit pushes the GIFs and the manifest
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
      - uses: nuncaeslupus/reelspec@0000000000000000000000000000000000000000 # the release's SHA
        with:
          boards: "promo/*.yaml"
          mode: commit
          formats: gif
```

For `release`, trigger on `release: { types: [published] }` with `mode: release`; for
`artifact`, `permissions: { contents: read }` is enough.
