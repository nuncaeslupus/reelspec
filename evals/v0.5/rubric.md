# Closeness rubric (v0.5, fixed)

Used by a cold reviewer: a session with no history of the work, given only this file,
the reference contact sheet and the render's contact sheet (`<name>-side.png`: reference
left, render right; six frames per GIF at the same fractions (i + 0.5) / 6 of each
scene), and the replica board (`evals/v0.5/replicas/<name>.yaml`). G1 and G2 have no
reference GIF: their left side is the v0.5-gap render, and the reviewer judges the render
against the description in the gap study (`report.md`, G1/G2) instead.

Score each criterion 1-5, then the board score = the mean, rounded to the nearest 0.5.

| Criterion | 1 | 3 | 5 |
|-----------|---|---|---|
| Layout | different arrangement | same regions, sizes or spacing off | same arrangement and proportions |
| Elements | key elements missing | all present, some simplified (generic icons, fewer rows) | every element, same kind |
| Motion | static or a different motion | same beats, some faked or jumpy | each motion of the reference, smooth |
| Colour | different palette | same palette, emphasis colours off | same palette and emphasis |
| Timing | beats out of order | same order, pacing off | same order and pacing |

Also count, from the board files (not the renders), and report per board:
- `stepping_dots`: sequences of copies that fade in and out in turn to fake one moving element;
- `crossfaded_copies`: copies crossfaded to stand in for one element that grows, moves or changes colour.

Output: JSON `{"<name>": {"score": n, "criteria": {...}, "reason": "one line",
"stepping_dots": 0, "crossfaded_copies": 0}}` for the 10 boards.
