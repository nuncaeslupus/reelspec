# Reusable video styles

**Revision**: 4

**Status**: approved by the project owner (2026-12-24): "Yes, build it"

**Revision log**:
- r1: styles with blocks, stored at home or in a project
- r2: any user, any agent; one style file for cloud chats
- r3: Claude Desktop in a local folder is the recommended way. Dropped: the style as one file, the small transparent format, the npm browser. Added: the `boil` effect, WebM, the feedback offer
- r4: for any agent, not only Claude (the owner, 2026-12-24: "ChatGPT, Gemini and Grok should also be able to use it in any way")

## 1. Problem Statement

Someone who makes the same kind of video often, such as a YouTube channel, wants to define its style once and use it in every video. The style must hold their own building blocks ("text that is slowly written, then a handwritten rectangle appears around it"), and a person or an agent must be able to change it later. Someone who does not know what is possible must get help.

**What reelspec 0.11.0 already has**

| Need | Today |
|---|---|
| Colours, fonts, background, motion | Yes: themes, palettes and type sets, saved as text files in a project folder |
| "This line width, this corner" for one element type | Partly: `styles:` rules and `variant:` cover boxes; chart and pen line widths are set on each element |
| Lock brand colours, fonts and logo | Yes: brand kits |
| Handwritten box, slow writing, bold charts, formulas | Yes, as single elements and actions |
| Several elements and their timing under one name, with blanks to fill in | **No.** Only with a Python plugin |
| One style shared by several projects | **No.** Files are found only inside the current project |
| An offer to save a style, or help to make one | **No** |

**Success criteria (measurable)**

- The sample video needs at most 15 lines of text from its author, with no positions or timings of single elements.
- `boxed-note` fits its box to a text of 5 to 28 letters, and `check` reports a longer one.
- The same style works in two projects without editing it.
- Changing a colour in the style changes every video that uses it, except videos in projects that keep their own copy.
- The same request works with Claude Code and at least one agent of another company, and no command, message or file of reelspec needs a certain agent.
- On a clean machine, one request to an agent ends in a finished video, with no command typed by the user, in 4 of 5 trials: judged in a clean container, and `reelspec setup` passes in CI on Linux, macOS and Windows.
- `boil` gives the same frames on every render, and a board without it renders exactly as before.
- An agent that has only the skill makes a new style with 3 blocks, and a video from it, in 4 of 5 trials.
- Every existing board renders exactly as before.

## 2. Affected Systems

| Part | Change |
|---|---|
| Finding project files (`parts.py`) | Also looks for styles, in the project and in the home folder |
| Reading a board (`resolve.py`, schema) | New `kit:` line; blocks are expanded into normal elements before anything else sees them |
| `check` | Reports a wrong blank, a missing blank or an unknown block at the author's own line |
| `build` | The style's files count as inputs, so a changed style triggers a new render |
| Command line and MCP | New `reelspec kit` commands |
| Installing | `reelspec setup`; ffmpeg from PyPI; the skill installed for any agent. ffprobe is not in that package, so clip sizes are read with ffmpeg |
| Skill | How to ask, show, save and change a style |
| Renderer | Blocks need nothing: it receives normal elements. New: the `boil` action and WebM output |

## 3. Options

| Option | What you get | Effort | Drawback |
|---|---|---|---|
| A. Shared looks only | Themes and fonts shared by all projects, no blocks | Small | Does not cover your example |
| **B. Styles with blocks, as text files** | Everything in this document | Medium | Blocks can only combine what reelspec already draws |
| C. Styles as Python plugins | Blocks can draw anything | Large | You could not edit them easily, and a shared style would run code |

## 4. Recommendation

Option B. If a block ever needs something new to be drawn, a plugin adds that element and the block uses it.

### What it is called

You choose the name, usually the channel's: `my-channel`. In a video file the line is `kit: my-channel`, not `style: my-channel`, because `style: auto` and `styles:` already mean other things in reelspec, and one letter of difference would cause mistakes. When talking to you, the agent says "style".

### Where it is stored

| Place | For |
|---|---|
| `~/.reelspec/kits/my-channel/` | All your videos on your computer |
| `reelspec/kits/my-channel/` inside a project | Travels with the project or repo. It wins over the home one |

- The agent asks "Do you want to keep this style for next time?" and picks the place: the project if it is a repo, otherwise home. In a cloud session it always picks the project, because the home folder is lost there.
- `reelspec kit add my-channel` copies a home style into a project. That project's videos then stay as they are until you run `reelspec kit update my-channel`.
- The finished video and its `.yaml` stay in the user's folder, so the video can be changed later.

### Starting without trouble

The recommended way for everyone is **an agent that works in a folder on the user's computer**: Claude Desktop (Code tab, run locally), the ChatGPT desktop app or Codex, Gemini CLI, Grok Build, or any other that can run commands. Nothing in reelspec depends on which one. Chats that run in the cloud stay possible, when they allow installs, but are not the target.

An agent can use reelspec in any of these ways, and each one gives access to everything, styles included:

| Way | For |
|---|---|
| Commands (`reelspec ...`, with `--json`) | Any agent that can run a program |
| The skill, in the open `SKILL.md` format | Agents that load skills. `reelspec setup --skill` copies it to `~/.agents/skills/`, which Codex, Gemini CLI and Grok Build read, and to the folder of agents that use another one, such as `~/.claude/skills/` |
| MCP (`reelspec mcp`) | Apps that connect local MCP servers |
| `reelspec guide skill` and `llms.txt` | Any other agent: it reads the same text from the package or the web |

Users and agents stay free to go further: every default can be changed, every built-in part can be replaced by one of their own, and what is missing can be added as a plugin. A web-only chat that cannot run programs would need a hosted reelspec server, which is not part of this work.

| Step | Today | New |
|---|---|---|
| Install | From PyPI, works | Same |
| Instructions for the agent | `reelspec --help` points to `reelspec guide skill` | Same, plus the skill installed by `reelspec setup --skill`. The Claude plugin is one extra door |
| ffmpeg | Installed apart | Comes with reelspec from PyPI (`imageio-ffmpeg`); one already on the computer is used first |
| Browser that draws the frames | Downloaded apart | `reelspec setup` finds one or downloads it |
| Something missing | An error with a command | The error names `reelspec setup`, which the agent runs by itself. It says in plain words what it could not fix |

### Shaking hand-drawn effect

`boil` makes any element flip between a few slightly redrawn copies of itself, so lines and text look alive.

- `rate`: changes a second (default 8). `versions`: how many copies (default 3). `by`: how far lines move, in px (default 5).
- It can run together with any other action, such as `draw`.

### Formats and feedback

- `render --format webm` writes a transparent WebM for websites, beside MP4, GIF, PNG and transparent MOV.
- When reelspec lacks something, the agent first tries a small plugin in the user's project. Then it offers: "Do you want to suggest this to reelspec?" It writes a GitHub issue without private details, shows it, and sends it only after a yes. A user without a GitHub account gets a link and the text.

### What it includes

```
my-channel/
  kit.yaml       look, sizes, blocks and when to use each one
  media/         logo, pictures, end card
  fonts/         only if you use your own font files
  preview.png    one picture of every block, made by reelspec
```

`kit.yaml` holds:

- **Look:** colours, fonts, background, motion, line widths, and optional brand locks.
- **Defaults:** video size, transition, usual effects.
- **Blocks:** each one has a note on when to use it, its blanks with default values, its elements and its timing. Titles, name captions and end cards are blocks too.

### How a block looks

```yaml
boxed-note:
  use: One idea or result to remember. Up to about 28 letters.
  params:
    text: { type: text, required: true }
    color: { type: colour, default: accent2 }
    pad: { type: number, default: 60 }
  size: [1600, 340]
  elements:
    - { id: mid, type: stack, at: [0, 0, 1600, 340], align: center, justify: center,
        items: [{ id: t, type: text, text: "{{text}}", size: 140 }] }
    - { id: box, type: highlight, target: t, hand: true, kind: box, pad: "{{pad}}", width: 9, color: "{{color}}" }
  timeline:
    - { at: 0, target: t, action: typewriter, cps: 14 }
    - { at: "+0.2", target: box, action: draw, dur: 1.1 }
```

Using it as a whole scene takes one line:

```yaml
- { boxed-note: { text: "Small steps, huge numbers" } }
```

It can also be one element among others, placed anywhere and started at any moment. This is what overlays on your own footage would use:

```yaml
elements: [{ id: note, type: boxed-note, text: "2¹⁰ = 1024", at: [60, 700, 900, 200] }]
timeline:
  - { at: 4, target: note, action: play }
  - { at: 9, target: note, action: leave }   # fades out unless the block says how
```

### How it is changed

| You want | How |
|---|---|
| Change it everywhere | Edit `kit.yaml`, or tell the agent "make the boxes thicker" |
| Change it in one video | Fill in the blank (`color:`, `pad:`), or set the look in that video |
| A variation | A new style that `extends: my-channel` and lists only the differences, such as `my-channel-shorts` |
| Add a block from a video you like | `reelspec kit save video.yaml my-channel --scene 3 --as boxed-note`; the agent then marks the blanks |

After each change, `reelspec kit show my-channel` draws the preview again, so you approve a picture, not a file.

### Help for someone who does not know what is possible

1. **Show first.** `reelspec kit new` comes with a starter style of about 8 blocks. The agent shows its picture instead of listing options.
2. **Ask at most four questions:** what the videos are about, a channel or video you like, your colours or logo, and whether it should feel serious or playful.
3. **Show two or three versions** of the same blocks, and adjust the one you pick.
4. **Offer to save.** After you approve a video, the agent asks once: "Do you want to save this style for later?" It also offers when you repeat the same combination in a second video. It saves only if you say yes, and asks for the name and the place.
5. **Use it next time.** At the start of a new video, the agent looks for saved styles and proposes the one that fits.

### Not in this version

- Watching your video and proposing overlays. That is separate work, and it would use these blocks.
- Blocks made of other blocks.
- Python code inside a style, so a style from someone else is safe to open.
- A public gallery of styles.

### The sample

The sample style `my-channel` has four blocks: `big-word`, `name-tag`, `formula-chart` and `boxed-note` (used twice with different text and colour).

- **Real today:** every element, effect, font and colour in the clip. It was rendered with reelspec 0.11.0 and passes `check`.
- **Not real yet:** `kit:`, the blocks and their blanks. A 32-line throwaway script expanded `video.yaml` into the long form that reelspec reads. Placing a block inside a scene, `play` and `leave`, saving and the `kit` commands were not tried.

### Next step

The tasks are in `status/plan-video-styles.md`.
