# Every primitive for any video: trial with fresh agents

2026-12-26. Five fresh agents (Claude Sonnet), each in an empty folder with a wheel of parts 1 to 18
and one plain request. They saw no repository and no notes, could ask nothing, and shared four
CPUs. The bar (`status/plan-primitives.md`, T19) is `trials_passed >= 4`.

| # | Request | Result | Time | Tokens |
|---|---|---|---|---|
| 1 | A cartoon for small children: a fox, an owl and the moon | yes, 32 s, own drawings | 6 min | 101k |
| 2 | Why the sky is blue, with a diagram and a graph | yes, 40 s | 8 min | 117k |
| 3 | The first trip around the world | yes, 38 s, on a map | 8 min | 115k |
| 4 | A lively square promo of an invented app | yes, 20 s | 5 min | 115k |
| 5 | Three transparent graphics for a football channel | yes, 3 MOV with alpha | 8 min | 105k |

**Result: trials_passed == 5.** Judged from 12 frames of each video (4 of each graphic, laid over
green) by the session that ran the trial; the owner had not yet seen them when this was written.

Limits: ffmpeg and Chromium were already on the machine, the skill was read by path, and the
graphics were not opened in a video editor. An agent of another company was not tried.

## Fixed after it

- The cartoon swapped pictures for poses: its guide never said that a character with named parts
  walks and talks by itself (1). It does now, and so does SKILL.md.
- A route over the Pacific was drawn across Africa, and a point near the date line was "outside
  this map" (3): it leaves at one side and comes in at the other, and the world makes room.
- `describe preset:youtube`, `describe background:gradient` and `example name-tag` were unknown
  names, though `find` prints them so (2, 5).
- `describe block:...` did not say that `play` and `leave` are actions (5).

## Left

- `check` does not see a balloon over a face or another drawing (1).
- `chart` has no axis titles, and no way to mark an x on a line drawn from a formula (2).
- Particles in the theme's colours can be hard to see on a coloured background (4).
- `theme: bold` on a transparent graphic needs `tone: dark` for dark panels (5).
