# Video styles plan — Specification (annotated edition)

> Generated 2026-12-24. This is the document with a **note slot** after every section that has text of its own. Read it in any Markdown app. To annotate, replace the `_(your notes…)_` placeholder under any section. When done, send the file back — notes are acted on.

---

# Plan Video Styles

## Preamble & scope

**Date**: 2026-12-24
**Specification**: `status/spec-video-styles.md` (r3)
**Revision**: 1

One pull request per task, in this order. Each needs green CI and a clear cold review.

| Task | Builds | Done when |
|---|---|---|
| T1 Setup | `reelspec setup [--json]` checks and fixes ffmpeg and Chromium, with plain messages. `imageio-ffmpeg` as the fallback when no ffmpeg is on PATH. Clip sizes without ffprobe (`media.py`, `encode.probe_size`). Errors name `reelspec setup`. | A CI job on Linux, macOS and Windows installs the built wheel in an empty environment, runs `setup`, and renders a short board to MP4 and GIF |
| T2 Boil and WebM | The `boil` action on every element, with its own state key so it combines with `pixelate`. `--format webm`, VP9 with transparency. | Same frames on two renders and in any seek order. Old boards unchanged. The owner approves a preview clip |
| T3 Blocks | `kit:` in a board. `kit.yaml` read from the project, then home. Blanks with types and defaults. A block as a scene and as an element, `play` and `leave`. `extends`. The style's files count for `build`. | `sample/video.yaml` renders the same frames as its hand-expanded board. Every finding points at the author's own line. No path leaves the style's folder, and no Python runs from a style |
| T4 Style commands | `reelspec kit list, show, new, add, update, save`, also as MCP tools. A starter style of about 8 blocks. | Each command has a test. `kit save` turns a scene into a block that renders the same frames. The owner approves the starter style's picture |
| T5 Help | A skill reference on styles: show first, four questions, versions to pick from, the save offer, looking for saved styles at the start. The feedback offer. README: start with Claude Desktop. The Claude plugin. | The skill passes the skill-workshop rubric and its line limit. The plugin installs from the repo |
| T6 Trial | 5 fresh agents on a clean machine, each with one plain request, for a demo or YouTube graphics. Then the release. | 4 of 5 end in a good video with no command typed by the user. 4 of 5 make a new style with 3 blocks. The owner approves the release |

<!-- -->

> **✎ Notes** · `SPEC · intro`
> _(your notes here — replace this line)_

## Risks

| Risk | What we do |
|---|---|
| `imageio-ffmpeg` adds 19 to 67 MB to the install | Accepted: the user no longer installs ffmpeg by hand |
| Windows and macOS were never tried | T1 comes first and its CI job covers both |
| `kit:` changes how a board is read | Blocks are expanded before anything else, and the old-frame comparison in CI must stay equal |
| A style from someone else | Data only: safe YAML, no Python, files only from its own folder |

<!-- -->

> **✎ Notes** · `SPEC › Risks`
> _(your notes here — replace this line)_

## Material

The sample style, its throwaway expander and the working `boil` plugin are in the project files, `reelspec/video-styles/`.

<!-- -->

> **✎ Notes** · `SPEC › Material`
> _(your notes here — replace this line)_

