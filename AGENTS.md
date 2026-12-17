# AGENTS.md

Guide for agents and contributors working on reelspec itself. To *use* reelspec, read
`skills/reelspec/SKILL.md`.

## Layout

| Path | Holds |
|------|-------|
| `src/reelspec/cli.py` | the CLI verbs (`scenes`, `describe`, `schema`, `example`, `check`, `still`, `sheet`, `render`) |
| `src/reelspec/templates.py` | template registry: schema fragment, docs line, example per template; builds the JSON Schema |
| `src/reelspec/schema/storyboard.schema.json` | generated schema (never edit by hand) |
| `src/reelspec/model.py`, `resolve.py`, `timeline.py`, `estimate.py` | load + validate, vars/assets, durations, size estimate |
| `src/reelspec/checks/` | `static.py` (Python-only checks), `browser.py` (fit checks measured in the page) |
| `src/reelspec/render.py`, `runtime.py`, `encode.py`, `sheet.py` | Playwright session, frame capture, ffmpeg, contact sheet |
| `src/reelspec/presets.yaml` | output presets; each has `source` and `verified` |
| `runtime/` | the page: `index.html`, `reelspec.js`, `templates/<name>.js`, `base.css` |
| `examples/clean/`, `examples/defects/`, `examples/invalid/` | boards that must pass, must raise one finding, must fail to load |
| `skills/reelspec/SKILL.md`, `llms.txt` | agent-facing docs; must name every CLI verb |
| `status/specification.md`, `status/plan.md` | spec (contracts in section 5) and plan |

## Commands

```bash
uv sync                                   # install with dev tools
uv run pytest -q                          # all tests (render tests skip without ffmpeg)
uv run ruff check . && uv run mypy src    # lint + strict types
uv run python -m reelspec.templates       # regenerate the schema after a template change
```

Browser tests need Chromium for Playwright; ffmpeg on PATH for `render`.

## Rules

- **Generated schema**: never edit `storyboard.schema.json`; change `templates.py`, then run
  `python -m reelspec.templates`. A test compares the file with `build_schema()`.
- **Reference example has copies to keep identical**: `examples/readme-demo.yaml`,
  `src/reelspec/examples/readme-demo.yaml` (served by `reelspec example`) and
  `examples/clean/readme-demo.yaml`. Tests fail if they differ.
- **Determinism**: a frame is a pure function of `t`. In `runtime/` no `Date`, no
  `requestAnimationFrame`, no `Math.random` (use the seeded `rnd(i)`); fonts and images are
  inlined as data URLs, so the page makes no network requests. Same board, same frames.
- **Fit checks measure in the page** (`reelspec.measure()`), never in Python.
- **Finding codes are stable**: add new ones, never rename (spec section 5).
- **New template**: register it in `templates.py` (schema fragment, docs line, example),
  add `runtime/templates/<name>.js`, regenerate the schema, add it to SKILL.md.
- **New defect check**: add a board to `examples/defects/` that raises exactly that code.
- Tests first; keep code lean and typed. No personal names in files (write "the owner").
