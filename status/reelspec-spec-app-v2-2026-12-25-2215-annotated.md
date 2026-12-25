# Reelspec app spec — Specification (annotated edition)

> Generated 2026-12-25. This is the document with a **note slot** after every section that has text of its own. Read it in any Markdown app. To annotate, replace the `_(your notes…)_` placeholder under any section. When done, send the file back — notes are acted on.

---

# Spec App

## Preamble & scope

**Date**: 2026-12-25
**Author**: project thread
**Revision**: 2
**Status**: approved (2026-12-25, revision 2) — without annotations
**Revision log**:
- r1: first draft, after the owner chose "Browser window first" (2026-12-25)
- r2: the owner's answers to the three open questions (2026-12-25): changes apply at once, footage behind is in, and the creators must be found
- r2 addendum, with the plan: sections 5 and 6, and the agent gets only reelspec's tools instead of access to all the project's files

<!-- -->

> **✎ Notes** · `SPEC · intro`
> _(your notes here — replace this line)_

## §1 Problem statement

Someone who makes YouTube videos can get good graphics from reelspec today only by talking to an agent and waiting for a rendered file to see each change. They would rather see the video, click on it and change it, with the chat beside it for everything that is easier to say than to click. `reelspec app` opens that window in the browser. Everything runs on their own computer.

This is the first step of three: the window, a test with 3 to 5 creators, and only then an installable desktop app that shows the same window.

![The window: chat on the left, the video on the right, and the controls of the clicked element below it](app-img/window.png)

*A drawing of the idea, not a working screen.*

**Success criteria (measurable)**

- [ ] `preview_after_hand_edit_ms <= 500` (95 of 100 edits) on a 30-second, 1080p storyboard, on a normal laptop.
- [ ] `tokens_used == 0` for every hand edit, undo, check and export.
- [ ] `lines_changed_outside_the_edit == 0`: a hand edit keeps the comments, order and spacing of the YAML file, over every example board of the repo.
- [ ] Undo after any change, by hand or by the agent, gives back the exact earlier file, byte for byte.
- [ ] The preview and the exported video match at 5 moments of each example board, compared as pictures in Chromium with the tolerance the tests already use.
- [ ] A page from another site can't read or change anything through the app: a test sends requests without the app's key, and with another site's address, and all are refused.
- [ ] The agent can't run commands or write outside the project folder: a test asks it to do both, and neither happens.
- [ ] With no agent installed, everything except the chat works.
- [ ] 3 of 5 creators finish an overlay for a real video of theirs without help, once it is installed, and say they would use it again. Judged by the owner.

<!-- -->

> **✎ Notes** · `SPEC §1`
> _(your notes here — replace this line)_

## §2 Systems & Impact

| System | Type | Role | Needs changes? | Impact | Severity |
|---|---|---|---|---|---|
| Local server (`reelspec app`) | Primary | Serves the window, watches the file, runs exports and the agent | Yes, new | A program on the computer that a browser can talk to: needs care with security | High |
| Window (HTML and JavaScript, no framework) | UI | Chat, video, controls, history, export | Yes, new | What the creator judges | High |
| Drawing code (`runtime/`) | Shared | Already draws the video in a page; a trial played and changed it live | Small: say which element was clicked | Existing renders must not change | Med |
| Reading a storyboard (`resolve.py`) | Shared | Gives the page its board, fonts and pictures | No, only used | None | Low |
| Writing a storyboard | Primary | Changes one value without touching the rest of the file | Yes, new | A mistake here damages the user's file | High |
| `check` and `render` | Shared | Warnings and export | Small: report progress, allow cancelling | None for the commands | Low |
| Agent connection | Primary | Starts Claude Code and reads its answers | Yes, new | Depends on another company's program and rules | High |
| MCP server | Dependent | The agent's tools | No | None | Low |

<!-- -->

> **✎ Notes** · `SPEC §2`
> _(your notes here — replace this line)_

## §3 Options

### Option A: video and controls, no chat (Conservative)

- **Description**: the window shows the video, the controls, undo and export. The user talks to an agent in another program, and the window updates when the file changes.
- **Scope**: server, window, file writing.
- **Effort**: Medium
- **Tradeoffs**: no dependence on any agent, but the chat, which is the essential part, stays outside.
- **Compatibility**: nothing existing changes.

<!-- -->

> **✎ Notes** · `SPEC › Option A: video and controls, no chat (Conservative)`
> _(your notes here — replace this line)_

### Option B: the same window with the chat inside (Recommended)

- **Description**: option A plus a chat that uses the Claude Code installed on the computer. Any other agent can still work beside it, as in option A.
- **Scope**: option A plus the agent connection.
- **Effort**: Medium to large
- **Tradeoffs**: this is what creators should test; it needs Claude Code installed.
- **Compatibility**: nothing existing changes.

<!-- -->

> **✎ Notes** · `SPEC › Option B: the same window with the chat inside (Recommended)`
> _(your notes here — replace this line)_

### Option C: chat with Claude and ChatGPT, and a guided setup

- **Description**: option B plus signing in with a ChatGPT plan and an assistant that installs what is missing.
- **Scope**: option B plus a second connection and the setup screens.
- **Effort**: Large
- **Tradeoffs**: friendlier for people who never use a terminal, but we would build it before knowing if anyone wants the window.
- **Compatibility**: nothing existing changes.

| | A | B | C |
|---|---|---|---|
| Effort | Medium | Medium to large | Large |
| Risk | Low | Medium | High |
| Tests the idea with creators | Only half | Yes | Yes, later |
| Agents inside the window | None | Claude | Claude, ChatGPT |

<!-- -->

> **✎ Notes** · `SPEC › Option C: chat with Claude and ChatGPT, and a guided setup`
> _(your notes here — replace this line)_

## §4 Recommendation

Option B, built so that A is finished first and is useful by itself.

<!-- -->

> **✎ Notes** · `SPEC §4`
> _(your notes here — replace this line)_

### Opening it

- `reelspec app` in a folder lists its storyboards; `reelspec app video.yaml` opens one.
- An empty folder offers three ways in: describe the video in the chat, start from an example, or start from a saved style.
- Closing the terminal, or "Quit" in the window, stops everything.

<!-- -->

> **✎ Notes** · `SPEC › Opening it`
> _(your notes here — replace this line)_

### The video

- It plays live from the storyboard, with no rendering. Play, pause, move through time and jump to a scene.
- **Clicking an element selects it.** Its controls appear below, and the next chat message is about it.
- **"Show my footage behind"** puts the creator's own video or picture behind the graphics, to place an overlay well. It is only for looking: it is never exported or sent to the agent.
- If a change breaks the storyboard, the last good video stays on screen with one plain sentence about the problem.

<!-- -->

> **✎ Notes** · `SPEC › The video`
> _(your notes here — replace this line)_

### The controls

- For an element: text, colour, size, place, when it appears, how long it lasts, and its effect. Only those that apply are shown.
- With nothing selected: theme, colours, fonts and background of the whole video.
- Each change is saved at once in the storyboard file. There is no Save button.
- Dragging elements with the mouse and a full timeline with tracks are left for later.

<!-- -->

> **✎ Notes** · `SPEC › The controls`
> _(your notes here — replace this line)_

### The chat

- It runs the user's own, unmodified Claude Code, signed in by the user on Anthropic's screen. The app never sees a password or a key.
- The agent works only through reelspec's own tools, which read and change storyboards inside the project folder. It can't open other files or run commands.
- With each message the app sends the selected element and the current moment, so "make this bigger" works and costs few tokens.
- Each answer ends with what changed and "Undo this". Changes apply at once; nothing waits for approval.
- "Stop" ends the work in progress and offers to undo what it already changed.
- If Claude Code is missing or signed out, the chat area explains what to do. The rest works.

**Other agents.** The window follows the file, so Codex, Gemini CLI, Grok or any other agent can change it from its own program and the video updates. The chat's connection is one small, replaceable part, so another agent can be added inside later.

<!-- -->

> **✎ Notes** · `SPEC › The chat`
> _(your notes here — replace this line)_

### Undo and history

- Every change, by hand, by the chat or by another program, is one step. A chat answer is one step however many things it changed.
- History lists the steps in plain words, and any of them can be restored. It is kept in a hidden folder of the project, also after closing.

<!-- -->

> **✎ Notes** · `SPEC › Undo and history`
> _(your notes here — replace this line)_

### Export

- **For a video editor**: MOV with a transparent background. **To publish**: MP4. **To show quickly**: GIF, or a draft at low size.
- A progress bar, "Cancel", and a button that opens the folder. The checks run first and say in plain words what looks wrong.

<!-- -->

> **✎ Notes** · `SPEC › Export`
> _(your notes here — replace this line)_

### Keeping it safe

- The server answers only to this computer, on a new address and with a new secret key each time.
- The video is drawn in a closed frame that can't reach the network, the files or the rest of the window, with the same lock the renderer uses.
- A project's own plugins stay off until `reelspec trust`, as today.

<!-- -->

> **✎ Notes** · `SPEC › Keeping it safe`
> _(your notes here — replace this line)_

### Order of work

1. The window with the live video, following the file.
2. Clicking, controls, undo and history.
3. Export and footage behind.
4. The chat.
5. The test with creators.

The pending work on parts search and draft renders goes in before step 3: the chat and the draft export use it.

<!-- -->

> **✎ Notes** · `SPEC › Order of work`
> _(your notes here — replace this line)_

### Left out of this version

Sound, cutting footage, dragging, a timeline with tracks, several people at once, phones, ChatGPT inside the window, installers and anything online.

<!-- -->

> **✎ Notes** · `SPEC › Left out of this version`
> _(your notes here — replace this line)_

### Risks to settle

- **Anthropic's rules.** Their [legal page](https://code.claude.com/docs/en/legal-and-compliance) lets a user sign in to the unmodified Claude Code with their own plan, also when another product runs it. But the way an app talks to it, `claude -p`, is [documented as part of the Agent SDK](https://code.claude.com/docs/en/headless), and for that they ask developers to use API keys. So it is not clearly allowed. It is fine to try among ourselves; we ask Anthropic before the creators' test. If the answer is no: an API key, or ChatGPT, which [allows open-source local apps](https://developers.openai.com/siwc/token-sharing-open-source).
- **`claude -p` will change.** Anthropic says a mode that ignores the user's plan will become its default. The app must choose its mode explicitly and test it on each new version.
- **HyperFrames Studio** already offers a similar window for free. If the creators' test shows no preference for ours, we stop there.

<!-- -->

> **✎ Notes** · `SPEC › Risks to settle`
> _(your notes here — replace this line)_

### Finding the creators

The owner knows none yet. We look for small channels that explain things with graphics, and make a finished overlay for a video each one has already published. We offer it with an invitation to try the window. The owner approves the list and every message before anything is sent. This starts when step 3 of the order of work is done, so there is something to show.

<!-- -->

> **✎ Notes** · `SPEC › Finding the creators`
> _(your notes here — replace this line)_

### Decisions

| ID | Decision | Status | Date |
|---|---|---|---|
| A-1 | A window in the browser first, then the creators' test, then a desktop app | agreed | 2026-12-25 |
| A-2 | The chat's changes apply at once, with undo | agreed | 2026-12-25 |
| A-3 | The creator's footage can be shown behind the graphics, only as a preview | agreed | 2026-12-25 |

**Open questions**: none.

**Immediate next action**: after approval, write the plan with `design`, starting with the live window.

<!-- -->

> **✎ Notes** · `SPEC › Decisions`
> _(your notes here — replace this line)_

## §5 Contracts

### The local server

| Request | Does | Answers |
|---|---|---|
| `GET /?key=K` | First visit: checks the key and keeps it in a cookie only this address can read | The window; 403 with a wrong key |
| `GET /events` | Open line from the server to the window | `board`, `problem`, `step`, `chat`, `export` events, as JSON |
| `POST /edit` `{"at": "/scenes/0/canvas/elements/2/size", "value": 40}` | One hand edit, by JSON pointer. `"value": null` removes the key | `{"step": 12}`; 409 when the file changed meanwhile, with the new content on `/events` |
| `POST /undo`, `/redo`, `/restore` `{"step": 9}` | Moves through history | `{"step": 9}` |
| `POST /chat` `{"text": "...", "selected": "/scenes/0/...", "t": 5.7}` | Starts an answer | 202; 409 while another one is running |
| `POST /chat/stop` | Stops it | 200 |
| `POST /export` `{"format": "mov"}` | Starts `reelspec render` as its own process | 202, then `export` events with percent, checks and path |
| `POST /export/cancel` | Ends that process and removes the half-made file | 200 |

Every request needs the cookie, the exact address in `Host`, and for a `POST` the same address in `Origin`. Anything else gets 403 and changes nothing. The server listens on `127.0.0.1` only.

<!-- -->

> **✎ Notes** · `SPEC › The local server`
> _(your notes here — replace this line)_

### The video frame

The window and the closed frame talk only by messages: `load` (the resolved board), `seek`, `pick` (a point; the frame answers with the element's pointer and box) and `error`. The frame has no address of its own, no network and no scripts but reelspec's.

<!-- -->

> **✎ Notes** · `SPEC › The video frame`
> _(your notes here — replace this line)_

### Files

| Place | Content |
|---|---|
| The storyboard | The only file the app changes. An edit replaces only the characters of that value |
| `.reelspec/history/<board>/` | One whole copy per step and `steps.jsonl` (`n`, `when`, `by`: hand, chat or outside, `what`). The last 200 steps. The folder ignores itself in git |

<!-- -->

> **✎ Notes** · `SPEC › Files`
> _(your notes here — replace this line)_

### The agent

- Started as `claude -p` with the user's own sign-in, reelspec's own short instructions, **none of Claude Code's own tools**, and only these reelspec tools: `find_parts`, `get_schema`, `read_board`, `edit_board`, `create_board`, `render_still`.
- `edit_board` replaces one exact piece of text, refuses any path outside the project folder, and answers with what `check` found. So the limits are ours and do not depend on the agent's program.
- Any agent connection gives the window the same five events: `text`, `working`, `changed`, `done`, `failed`. The chat panel knows nothing about Claude.

**Backwards compatible**: yes. No storyboard, command or existing MCP tool changes. The chat needs the `app` extra (`mcp`).

<!-- -->

> **✎ Notes** · `SPEC › The agent`
> _(your notes here — replace this line)_

## §6 Risks & Validation

| Risk | Likelihood | Impact | Mitigation | Validation |
|---|---|---|---|---|
| Anthropic says no to apps driving Claude Code with the user's plan | Medium | High | Ask now. Until then only the owner tries the chat. The connection is one replaceable file: ChatGPT plan or API key instead. The window works without a chat | Their written answer, before T13 |
| A change to `claude -p` breaks the chat | Medium | Medium | Name every option explicitly. A clear message when the version is not a tested one | Recorded answers in the tests; one real run per release |
| An edit damages a storyboard | Low | High | Replace only that value, read the result back, and refuse if anything else changed. A copy exists before each step | Every example board in CI |
| Another web page reaches the server | Low | High | Key, address checks and closed frame | Attack tests in CI |
| Big boards are slow to update (3 to 5 s in a trial) | High | Medium | Keep the prepared clips and fonts between edits, and send them to the frame once | The timing gate in T3 |
| Firefox or Safari draw slightly differently from the export | Medium | Low | Say so in the window and recommend Chrome or Edge | By hand, once per release |
| Creators do not want it | Medium | Medium | The test comes before any installer | T13 |
| CI time: about 14 min a run, 12 PRs, two runs each: near 6 hours | High | Low | Local gate before each push, one push per review round | CI run times |

<!-- -->

> **✎ Notes** · `SPEC §6`
> _(your notes here — replace this line)_

