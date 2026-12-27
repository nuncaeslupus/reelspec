# Saved styles

Load for a user who makes videos of one kind again and again, or who likes a video enough to keep
its look. A style is a look (colours, fonts, background, timing) plus blocks: named groups of elements
with blanks, such as a title card or a boxed note. The user makes it once and every video uses
it. Say "style" to the user; in a board the line is `kit: NAME`.

## Contents

- [Ready blocks](#ready-blocks)
- [At the start of a video](#at-the-start-of-a-video)
- [Making one with the user](#making-one-with-the-user)
- [After a video they like](#after-a-video-they-like)
- [The file](#the-file)
- [Changing it](#changing-it)
- [When reelspec lacks something](#when-reelspec-lacks-something)

## Ready blocks

These work in every video, with no style and no setup, in the video's own colours and fonts:
`hook`, `title-card`, `big-word`, `boxed-note`, `name-tag`, `subscribe`, `big-number`,
`key-points`, `line-chart`, `sign-off`. `reelspec describe block:hook` lists what each takes and
how much text fits. A style's own block of the same name goes before.

```yaml
preset: youtube            # the places below are px of its 1920x1080
scenes:
  - hook: { text: "I deleted 4,000 files", punch: "in one second" }
  - bg: { type: video, src: talk.mp4 }
    dur: 11
    canvas:
      elements:
        - { id: who, type: name-tag, name: Name Surname, role: What they do, card: "#101020e6", at: [120, 800, 1100, 190] }
      timeline: [{ at: 1, target: who, action: play }, { at: 6, target: who, action: leave }]
```

## At the start of a video

Run `reelspec kit list`. If a style fits, propose it by name, show its picture (`reelspec kit
show NAME` writes `preview.png` in its folder) and write the scenes with its blocks. If none
fits, or the user wants another look, make the video as usual.

```yaml
version: 1
title: Why doubling surprises us
kit: my-channel
scenes:
  - title-card: { title: "Why doubling surprises us" }
  - boxed-note: { text: "Small steps, huge numbers", width: 14 }
```

A block can also be one element among others, started and ended by the timeline:

```yaml
  - canvas:
      elements: [{ id: note, type: boxed-note, text: "2¹⁰ = 1024", at: [60, 700, 900, 200] }]
      timeline:
        - { at: 4, target: note, action: play }
        - { at: 9, target: note, action: leave }
```

To lay the blocks over the user's own footage, render with `--format mov` (or `webm`), one
board for each graphic. Put a dark or light card behind the words, keep it off the speaker's face, and
make the seconds between lines a blank. Set
`defaults: { pace: hold }`: such a graphic is meant to stand still. `kit show` draws on the theme's background: to judge it,
lay a frame over a picture.

## Making one with the user

People rarely know what is possible, so show before asking.

1. `reelspec kit new NAME` (with `--home` when the table below says so), then `reelspec kit show NAME`: send them the picture of the 10
   starter blocks. For vertical videos add `--preset youtube-shorts`, and `--blocks A,B`
   to start with only some of them; change them and add others in `kit.yaml`.
2. Ask at most four questions, in one message: what the videos are about; a channel or video
   they like; their colours or logo; serious or playful.
3. Make two or three versions of the same blocks that differ clearly (theme, fonts, line
   width, background), as `kit new NAME-b --extends NAME` with only what changes. Show the
   pictures together, let them pick, and adjust that one.
4. Move the pick into `NAME` and delete the other versions made here.

Where it lives, unless they say otherwise:

| Situation | Place |
|---|---|
| A project or repo, or a cloud session (its home folder is lost) | the project: `reelspec/kits/NAME/` |
| Videos of their own on their computer | home: add `--home`, `~/.reelspec/kits/NAME/` |

A project's style wins over a home one of the same name.

## After a video they like

Offer once: "Do you want to save this style for later?" Offer it too when a second video
repeats the same combination. Save only after a yes, and ask for the name and the place.

`reelspec kit save BOARD NAME --scene N --as BLOCK` turns a `canvas` scene into a block (N as
on the sheet, from 0); a style that does not exist takes the board's look. Pictures the scene
uses are copied in. The command prints the scene that draws the same. Then open `kit.yaml`,
put `{{text}}` where a text changes from video to video, and describe it under `params`. A
template scene (`title`, `terminal`, ...) cannot be saved: draw it on a `canvas` first (a
`frame-terminal` with `cps` types its commands).

## The file

`kit.yaml` sits in the style's folder with its own `media/` and `fonts/`; paths in it are read
from that folder and cannot leave it. No code runs from a style.

```yaml
name: my-channel
version: 1
description: Thick lines and chunky titles, for maths videos.
preset: youtube
theme: { name: clean, tone: dark, palette: { primary: "#4CC9F0" } }
defaults: { transition: cut, pace: hold, hold: 1.6 }
blocks:
  boxed-note:
    use: One idea to remember. Up to about 24 letters.
    params:
      text: { type: text, required: true, example: "Less is more" }
      width: { type: number, default: 9, use: px of the line }
    size: [1600, 340]
    elements:
      - { id: mid, type: stack, at: [0, 0, 1600, 340], align: center, justify: center,
          items: [{ id: t, type: text, text: "{{text}}", size: 116 }] }
      - { id: box, type: highlight, target: t, hand: true, kind: box, pad: 60, width: "{{width}}" }
    timeline:
      - { at: 0, target: t, action: typewriter, cps: 14 }
      - { at: "+0.2", target: box, action: draw, dur: 1.1 }
```

`variants:` holds your own kinds of what comes in kinds, by name: `figure`, `gait`, `texture`,
`relief`, `light`. Each is settings over a `kind` (built in, or another of yours), and its name
goes wherever a built-in one does. `use` is what `reelspec find` looks in. In a board it is the
same key, for that video alone; there, a name the style has changes only what it says.

```yaml
variants:
  figure:
    luis: { use: Our baker, kind: man, hair: curly, beard: goatee, hat: chef, gait: proud }
  gait: { proud: { energy: 0.8, stiff: 0.2 } }
  relief: { bay: { kind: sea, height: 12, drift: 10 } }
```

The user's own drawings are blocks too: put the file in the style's folder and give it a `use`,
and `reelspec find` offers it before a built-in one: `rocket: { use: Our red rocket, size: [200,
400], elements: [{ id: art, type: svg, src: media/rocket.svg, at: [0, 0, 200, 400] }] }`.

| Key of a block | What it is |
|---|---|
| `use` | when to use it and how much text fits; read it before filling the block |
| `params` | its blanks: `type` (text, number, image, colour, list, formula, bool), `required`, `default`, `options`, `use`, `example` (for the picture) |
| `size`, `at` | the px space of its elements, and its corner in a scene of its own (else centred); `at: fill`: the whole canvas, with its own `layout` and `bg` |
| `lead` | seconds before it starts in a scene of its own (default 0.3) |
| `leave` | how it goes on `action: leave`, as a timeline from 0: `[{ at: 0, target: t, action: slide-out, dur: 0.4 }]`, an entry for each element. Without it the whole block fades, which is usually enough |

An element whose `text`, `src`, `value` or `photo` blank gets no value is left out, with its
timeline entries; any other blank then keeps the element and takes its default. Put a text that a
`highlight` surrounds inside a `stack`, so that the box fits the words and not the space. Text
in a `stack` stays on one line; give a `text` its own `at: [x, y, w, h]` when it should wrap.

## Changing it

| They want | Do |
|---|---|
| A change everywhere | edit `kit.yaml` |
| A change in one video | fill the blank (`color:`, `width:`, `draw:` seconds, `ease:`), or set `theme:` in that board |
| A variation | `reelspec kit new NAME-shorts --extends NAME`, listing only what differs |
| A home style inside a project | `reelspec kit add NAME`: that project's videos stay as they are until `reelspec kit update NAME` |

After each change run `reelspec kit show NAME` and send the picture: they approve what they
see, not the file. Try each block with its longest likely text through `reelspec check`,
and look at that frame.

## When reelspec lacks something

First try a small part or plugin in the user's project (`reelspec new KIND NAME`). If it helps,
or if nothing works, offer once: "Do you want to suggest this to reelspec?"

After a yes, write a GitHub issue: what they wanted to do, what is missing, the smallest board
that shows it. Leave out names, paths, addresses, their texts, pictures and brand, and anything
else that tells who they are or what they work on. Show them the exact title and text, and send
it only when they approve that text: `gh issue create --repo nuncaeslupus/reelspec`. Without
`gh` or an account, give them the text and the link
<https://github.com/nuncaeslupus/reelspec/issues/new>.
