# README layout — one order, for people and for models

Load this when writing a README or reordering one. `audit` checks the parts
it can see (`readme opening`, `readme order`, `demo placement`); the rest is judgement.

## The order

1. **Title** (`# name`).
2. **One-line pitch** in bold: what it is and for whom, in one sentence. A
   person skimming and a model summarising both quote this line, so it names
   the thing plainly, without "blazing" or "next-gen". Any second sentence
   belongs in the paragraphs of step 6.
3. **Hero image**, if the repo has one: its identity card, usually the same
   picture as the social preview.
4. **Badges** row, all in one place.
5. **Demo GIF**: the tool doing its job, not the install.
6. **Two or three short paragraphs**: the problem, and what this does about it.
   No headings yet.
7. **Quick start**: install and the first command, in copyable blocks.
8. **Example**: one real input and its output.
9. **Use with AI agents** (when it has a CLI, MCP server or skill): how an
   assistant calls it, and a pointer to `AGENTS.md` / `llms.txt`.
10. **How it works**: the moving parts, briefly.
11. **Why this, not X**: the alternatives table (Step 3 of the skill).
12. Reference sections (commands, configuration, limitations, contributing,
    licence) in whatever order the project needs.

Steps 1–3 fit on one screen, because that screen is what gets seen: it is what
a visitor reads before deciding to scroll, and what people screenshot when they
share the repo. Badges above the picture push it off that screen, and they mean
nothing to someone who does not yet know what the project is.

Translate the headings freely; keep the order. `audit` matches the English and
Spanish names of steps 7–11 and flags any two that are out of order.

## What makes it readable for a model

- The pitch and the first paragraph stand alone: no "see below", no pronoun
  whose noun is in a heading.
- Headings are stable anchors: rename one only when its subject changes, since
  `llms.txt`, docs and other repos link to them.
- Every command is in a fenced block with its language, ready to paste.
- One fact lives in one place; other sections link to it.
- `llms.txt` at the root links to the README and the docs a model should read
  first; `AGENTS.md` holds the rules for working in the repo, not the pitch.
