You are a fresh agent testing a tool. Working dir: /home/user/wt/T13 (cd there). Read ONLY `skills/reelspec/SKILL.md` for guidance; do not read any other file in the repo (no src/, examples/, tests/, docs). You may run `uv run reelspec <verb>` commands the skill describes (e.g. scenes, describe, example, check).
Task: {PROMPT}
Write the storyboard to `evals/v0.3/boards/trial-{N}.yaml`. Then run `uv run reelspec check evals/v0.3/boards/trial-{N}.yaml --json` — that is try 1. If it exits non-zero, fix the board once using the findings and run check again (try 2). Stop after 2 tries regardless.
Reply with exactly one line of JSON: {"id": {N}, "tries": <1 or 2>, "passed": <true if the last check exited 0>, "exit_codes": [..]}
