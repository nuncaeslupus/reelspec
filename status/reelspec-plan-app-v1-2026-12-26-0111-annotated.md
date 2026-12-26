# Reelspec app plan — Specification (annotated edition)

> Generated 2026-12-26. This is the document with a **note slot** after every section that has text of its own. Read it in any Markdown app. To annotate, replace the `_(your notes…)_` placeholder under any section. When done, send the file back — notes are acted on.

---

# Plan App

## Preamble & scope

**Date**: 2026-12-25
**Specification**: `status/spec-app.md` (r2)
**Author**: project thread
**Revision**: 1
**Status**: approved (2026-12-26, revision 1) — without annotations
**Revision log**:
- r1: first draft
- r1 addendum, with the approval: the section "Easy to use". The look may be redesigned later

<!-- -->

> **✎ Notes** · `SPEC · intro`
> _(your notes here — replace this line)_

## Technical solution

### What was tried before planning

| Question | Result |
|---|---|
| Does the video look the same in a closed frame, with no network, as in the export? | Yes: identical pictures on 5 of 6 boards, compared at one moment each. On the sixth, some pixels differ by up to 6 levels of 255, which can't be seen |
| Is it fast enough after an edit? | 0.05 to 0.3 s on three simple boards and 0.7 s on a fourth. Two big ones, of 1 to 2 minutes with 24 to 49 MB of pictures and clips, take 3 to 5 s. So it needs work (T3) |
| Can one value change without touching the rest of the file? | Yes: 1,995 trial edits over 155 boards, none damaged anything else |
| Does the chat work? | Not tried: Claude Code is not signed in on my machine. Libreto's test did it on the owner's computer: an answer took 2 to 3 s |

<!-- -->

> **✎ Notes** · `SPEC › What was tried before planning`
> _(your notes here — replace this line)_

### Architecture overview

`reelspec app` starts a small server on this computer and opens the window. The server reads the storyboard exactly as `render` does, and sends it to a closed frame that draws it with the same code as the export. Everything new lives in `src/reelspec/app/`, so it stays apart from the drawing work going on in other threads.

<!-- -->

> **✎ Notes** · `SPEC › Architecture overview`
> _(your notes here — replace this line)_

### Data flow

1. A hand edit, the agent or another program changes the storyboard file.
2. The server notices, keeps a copy as a step, reads the file and works out the times.
3. The window gets the new video, or a sentence about the problem while the last good video stays.

<!-- -->

> **✎ Notes** · `SPEC › Data flow`
> _(your notes here — replace this line)_

### State changes

| Place | Change | Description |
|---|---|---|
| Storyboard file | UPDATE | One value at a time, or the agent's replacements |
| `.reelspec/history/` | CREATE | Copies for undo, the last 200 steps |

<!-- -->

> **✎ Notes** · `SPEC › State changes`
> _(your notes here — replace this line)_

### Technology choices

| Choice | Justification |
|---|---|
| Python's own web server, and plain HTML and JavaScript | No new dependency and nothing to compile |
| The agent connection in **Python** | reelspec's users have Python and may not have Node. It only starts a program and reads lines, so it is small |
| The chat panel in plain JavaScript, with its own five events | This is the part Libreto (TypeScript) could reuse as it is. It stays a separate folder and becomes a shared package only when Libreto uses it |
| `claude -p`, not the ACP adapter | Libreto measured the adapter: 21 s to start, and 79,000 tokens on the second message |
| The agent has only reelspec's tools | It can't touch other files, whatever agent it is, and it starts each message with fewer tokens |
| The creator's footage is opened by the browser itself | It never leaves the window, not even to our server |

<!-- -->

> **✎ Notes** · `SPEC › Technology choices`
> _(your notes here — replace this line)_

### Easy to use

The owner's words: very easy to use, the fewest clicks, pictures and times that answer at once, room for everything and every element where people expect it. T4 to T8 and T11 are judged against this:

- Libreto's twelve rules for screens (its `docs/design/core-rethink-d9-r3.md`, B10). Among them: undo instead of "Are you sure?", the user's words, frequent things near and large, everything with the keyboard.
- The most clicks each common action may take, from the open window. A test counts them:

| Action | Clicks |
|---|---|
| Play or pause | 1 (or the space bar) |
| Change a text, a colour or a size | 2: the element, then its control |
| Change when something appears | 2 |
| Undo | 1 (or Ctrl+Z) |
| Ask the chat about an element | 2: the element, then the chat |
| Export for a video editor | 2 |
| Put my footage behind | 2: the button, then the file |

- A control shows its change within 100 ms, before the file is saved.
- Nothing overlaps or is cut at 1280 × 720 and larger, and the video always gets the most room.

<!-- -->

> **✎ Notes** · `SPEC › Easy to use`
> _(your notes here — replace this line)_

### Out of scope

Sound, cutting footage, dragging, a timeline with tracks, phones, ChatGPT inside the window, installers.

<!-- -->

> **✎ Notes** · `SPEC › Out of scope`
> _(your notes here — replace this line)_

## Implementation tasks

One pull request per task, in the order of the table.

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | Change, add or remove one value of a storyboard and leave every other character alone | files | M | — | — | `boards_damaged == 0` | `test_edit_every_value_keeps_the_rest` in `tests/test_app_edit.py`: over all example and test boards, only the edited value differs |
| T2 | The server and `reelspec app`: key, address checks, open and quit | server | M | — | cli.py | `foreign_requests_accepted == 0` | `test_request_without_key_or_from_other_site_is_refused` in `tests/test_app_server.py`: nothing is read or changed |
| T3 | Live video in the closed frame, following the file. Clips and fonts are prepared once and kept | video | L | T2 | runtime | `preview_p95_ms <= 500` | `test_live_frame_equals_still_on_every_example` and `test_frame_cannot_reach_network` in `tests/test_app_live.py`. The time is measured on a 30-second 1080p board with a clip |
| T4 | The window: play, move in time, scenes, problem sentence, list of storyboards, start from an example or a saved style | window | M | T3 | web | `window_actions_without_keyboard == 0` | `test_broken_board_keeps_last_good_video` in `tests/test_app_window.py`: the video stays and the sentence appears |
| T5 | Click an element; its controls; the controls of the whole video | window | L | T1, T4 | web, runtime | `controls_that_spend_tokens == 0` | `test_click_selects_the_authors_element` in `tests/test_app_controls.py`: also inside a style's block. `test_control_changes_file_and_video` |
| T6 | Undo, redo and history. **The owner tries the window here** | window | M | T5 | web | `undo_bytes_changed == 0` | `test_undo_restores_exact_file` in `tests/test_app_history.py`: after edits by hand, by the agent's tools and by another program |
| T7 | Export: MOV, MP4, GIF, draft; progress, cancel, checks in plain words | export | M | T6 | web, render.py | `half_made_files_after_cancel == 0` | `test_cancel_leaves_no_file` and `test_export_equals_render_command` in `tests/test_app_export.py` |
| T8 | "Show my footage behind" | window | S | T7 | web | `footage_bytes_sent_to_server == 0` | `test_footage_follows_time_and_is_not_exported` in `tests/test_app_footage.py` |
| T9 | The agent's tools: `read_board`, `edit_board`, `create_board`, limited to the project folder. Also useful to any other agent through MCP | agent | M | T1 | mcp_server.py | `writes_outside_project == 0` | `test_edit_board_refuses_paths_outside` in `tests/test_app_tools.py`: `..`, links and absolute paths |
| T10 | The connection to Claude Code: start, stop, signed out, plan limit reached, unknown version | agent | M | T9 | — | `fixed_tokens_per_message <= 10000` | `test_recorded_answers_become_events` in `tests/test_app_claude.py`: from real recorded answers. One real run on the owner's computer |
| T11 | The chat panel: selected element, "Undo this", Stop, what to do without an agent. **The owner tries the chat here** | window | M | T8, T10 | web | `chat_parts_naming_an_agent == 0` | `test_one_answer_is_one_step` and `test_window_works_without_agent` in `tests/test_app_chat.py` |
| T12 | Help, README, a short guide for creators, then the release | release | S | T11 | docs, version | `old_boards_with_changed_frames == 0` | The old-frame comparison in CI |
| T13 | The test: find channels, prepare an overlay for each, invite, watch 3 to 5 creators use it | trial | L | T12 | — | `creators_who_finish >= 3` | A record of each session in `evals/app/`. The owner approves the list and every message |

**Status legend**: ☐ not started · ◐ in progress · ☑ merged

**Merge order**: as in the table. T9 and T10 don't touch the window, so they may go in earlier.
**Merging**: after green CI and a clear independent review. The owner tries the window at T6 and T11, and approves the release at T12.

<!-- -->

> **✎ Notes** · `SPEC › Implementation tasks`
> _(your notes here — replace this line)_

### What the owner has to do

1. **Now**: ask Anthropic if an open-source app may drive Claude Code with the user's own plan. The answer may take long and T13 waits for it.
2. **At T6**: try the window for ten minutes.
3. **At T10 and T11**: run one command on the owner's computer, where Claude Code is signed in.
4. **At T13**: approve the channels and the messages.

<!-- -->

> **✎ Notes** · `SPEC › What the owner has to do`
> _(your notes here — replace this line)_

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies",
 "nodes": [
  {"id": "T1", "text": "T1\nChange, add or remove one value of…"},
  {"id": "T2", "text": "T2\nThe server and reelspec app: key, a…"},
  {"id": "T3", "text": "T3\nLive video in the closed frame, fol…"},
  {"id": "T4", "text": "T4\nThe window: play, move in time, sce…"},
  {"id": "T5", "text": "T5\nClick an element; its controls; the…"},
  {"id": "T6", "text": "T6\nUndo, redo and history. The owner t…"},
  {"id": "T7", "text": "T7\nExport: MOV, MP4, GIF, draft; progr…"},
  {"id": "T8", "text": "T8\n\"Show my footage behind\""},
  {"id": "T9", "text": "T9\nThe agent's tools: readboard, editb…"},
  {"id": "T10", "text": "T10\nThe connection to Claude Code: star…"},
  {"id": "T11", "text": "T11\nThe chat panel: selected element, \"…"},
  {"id": "T12", "text": "T12\nHelp, README, a short guide for cre…"},
  {"id": "T13", "text": "T13\nThe test: find channels, prepare an…"}
 ],
 "edges": [
  {"from": "T2", "to": "T3"},
  {"from": "T3", "to": "T4"},
  {"from": "T1", "to": "T5"},
  {"from": "T4", "to": "T5"},
  {"from": "T5", "to": "T6"},
  {"from": "T6", "to": "T7"},
  {"from": "T7", "to": "T8"},
  {"from": "T1", "to": "T9"},
  {"from": "T9", "to": "T10"},
  {"from": "T8", "to": "T11"},
  {"from": "T10", "to": "T11"},
  {"from": "T11", "to": "T12"},
  {"from": "T12", "to": "T13"}
 ]}
```

<!-- -->

> **✎ Notes** · `SPEC › Dependency graph`
> _(your notes here — replace this line)_

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|

<!-- -->

> **✎ Notes** · `SPEC › Evidence log`
> _(your notes here — replace this line)_

## Sign-off

- [x] The owner approves this plan (2026-12-26)
- [ ] The owner has tried the window (T6) and the chat (T11)
- [ ] The owner approves the release (T12)

<!-- -->

> **✎ Notes** · `SPEC › Sign-off`
> _(your notes here — replace this line)_

