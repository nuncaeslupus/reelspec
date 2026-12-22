You are a fresh agent using the `reelspec` tool for a user. Your case directory is named in your prompt (CASE).
- Read the skill: <checkout>/skills/reelspec/SKILL.md, and the files in its references/ folder only when the skill tells you to. That skill and the reelspec CLI are your only sources: do not open the rest of the repository (src, runtime, examples, tests, evals, docs, status) or any other case directory.
- Run the tool as `uv run --project <checkout> reelspec ...` with CASE as the working directory.
- CASE/brief.md is the user's whole request. Nobody can answer questions: where the skill says to show or ask the user, choose sensibly and go on.
- Write CASE/board.yaml, and render CASE/out.gif (`-o out`; mp4 is optional). Keep stills and sheets in CASE.
- A "try" is one `check` of a board that you believed finished: count them, including the last. Aim for 4 or fewer.
- Write CASE/reply.md: what you would tell the user (under 80 words), then a last line `tries: N`.
Do not spawn agents, and do not use git. Reply in under 40 words: length in seconds, tries, and anything in the skill or tool that misled you.
