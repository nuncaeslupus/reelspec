# Video styles: trial with fresh agents

2026-12-24. Five fresh agents (Claude Sonnet), each in an empty folder with its own home, a wheel of
main at c8480da plus the two `kit save` fixes, and one plain request. They saw no repository and no
notes. The bar (`plan-video-styles.md`, T6) is 4 of 5 for a good video with no command typed by
the user, and 4 of 5 for a new style with 3 blocks.

| # | Request | Video | Style |
|---|---|---|---|
| 1 | README demo of a command line tool | yes, 20 s GIF and MP4 | `tool-demo`, 3 blocks |
| 2 | Graphics over footage, maths channel | yes, 3 transparent MOV, after a workaround | `maths-channel`, 3 blocks |
| 3 | A year of rain, chart and total | yes, 25 s | `monthly-numbers`, 3 blocks |
| 4 | Cooking channel in Spanish, "I don't know what's possible" | yes, 24.5 s, and 2 MOV | `pan-y-aceite`, 5 blocks |
| 5 | Vertical app demo for Shorts | yes, 14.6 s | `waterlog`, 3 blocks |

**Result: 5 of 5 and 5 of 5.** The videos were judged from 12 frames each, by the session that ran the trial.

Limits: ffmpeg and Chromium were already on the machine (the CI install job covers a computer
without them), the skill was read by path, and the graphics were not opened in a video editor. An
agent of another company was not tried.

## Fixed after it

- Formulas flickered between a thin and a thick weight (2): `math` measured its signs before the font had loaded, on some of the pages that render in parallel.
- The styles guide now gives the format of `leave`, how text wraps in a block, other shapes than 16:9, and advice for graphics over footage.

## Fixed next, at the owner's request

- A finding was printed twice (1, 5), and named the wrong cause for a list that is too wide (5): now once, with the side that is too small.
- Nothing told the total length, which transitions shorten (1, 3): `check` does.
- `check` missed text on a drawn border, on a chart line or under a phone's camera (3, 4, 5): now `W-OVERLAP`.
- `list`, `checklist` and `callout` text was small at 1920x1080 (3, 4): they take `size`.
- No way to point at one point of a chart (3), or to keep a typed terminal in a style (1): `<chart id>#highlight` with `highlight: min`, and `cps` on `frame-terminal`.
- `W-STATIC-HOLD` gave wrong advice for a graphic over footage (2): it names `pace: hold`.
- `kit new` takes `--preset` and `--blocks` (1, 5).
