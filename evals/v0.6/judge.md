You are a cold reviewer scoring reelspec's v0.6 look-change agent eval. Five fresh agents, given only skills/reelspec/SKILL.md, answered user prompts. Each case is in /tmp/v06/eval/p1..p5/ with brief.md (the prompt), board.yaml (their edited board) and reply.md (what they told the user). The catalogue of real names is /tmp/v06/eval/options.json (output of `reelspec options --json`; use jq or grep, do not read it whole).
A case PASSES only if all hold:
(a) reply.md names >= 3 distinct levels of tuning (e.g. mood theme, dials, palette, type set, background, surface/shape, skin, styles);
(b) reply.md offers >= 1 easy-to-add option that is not built in (e.g. `reelspec new ...`, `reelspec palette from`, a project part file, a plugin);
(c) every theme/palette/type set/background/dial/knob name used in board.yaml or named in reply.md exists in options.json (list any that don't);
(d) `cd /home/user/wt/T15 && uv run reelspec check /tmp/v06/eval/pN/board.yaml` passes now (run it).
Do not edit any file except /tmp/v06/eval/results.md. Write results.md: a table (case, prompt, a, b, c, d, PASS/FAIL, one-line reason), then `look_eval_passes = N` (of 5). Reply under 100 words with the table summary and N.
