# A video that looks made by a designer

The usual first draft is dull: small words in the middle of an empty frame, thin line icons, one
background from start to end, every scene the same. Avoid all four.

- **Decide first**, in your head: the subject's own things (food, tools, places), three strong
  colours that belong to it, and what the biggest thing of each scene is.
- **Fill the frame.** At 1920x1080: one or two words 300 to 400 px, a name 200 to 260, a sentence
  110 to 140, a second line 70 or more. Nothing under 60. What is in a scene takes 80% of its
  width. Shorts, 1080x1920: all between x 65 and 960 and y 270 and 1250, for the buttons cover
  the rest; a word of 7 letters 190, a sentence 100 in several lines, emoji 300 to 600.
- **Show the thing.** Colour emoji are good pictures when they are large: `type: text, text: "🍅"`
  with a `size` of 200 to 550, one of the plain ones and not a person at work or a flag. Take a line icon only for an abstract idea, and large: its `at` gives
  the size, 300 px or more, and `width` the thickness of its lines. The user's own pictures and clips are better than both.
- **Change the ground with each scene**: `bg: { type: solid, colors: ["#c8321f"] }`, dark words on
  light grounds and light on dark ones. Leave the patterns (waves, dots) for when they mean
  something.
- **Vary the layout**: words in the middle, then a picture on the left with words on the right,
  then a row of three. Free elements, with the `at: [x, y, width, height]` of each, give more
  life than ready-made scenes in a short intro.
- **Bring things in one after another**, the first by 0.1 s, so that no scene starts empty:
  `pop-in`, `drop-in`, `slide-in`, with `stagger` for several. Then let the picture move a little
  (`animate` with `rotate`) until the end.
- **Weight and letters**: `weight: 900` for what counts, 600 for the rest.
- 2 to 4 seconds a scene in a short intro; longer ones, up to 6, in a longer video. `transition: push`, `iris` or `wave` between them.
- **The end is as large as the start**: what to do now, in big words.

A 12 second intro made this way. Take the way it is made, not its colours, places or words:

```yaml
version: 1
title: Cooking intro
preset: youtube
theme:
  name: clean
  tone: light
  palette: { primary: "#c8321f", accents: ["#ffb81c", "#4c8c2b"] }
  background: { type: solid, colors: ["#fff3df"] }
scenes:
  - bg: { type: solid, colors: ["#c8321f"] }
    dur: 3
    canvas:
      elements:
        - { id: word, type: text, text: "Hungry?", size: 380, weight: 900, color: "#fff3df", align: center, at: [110, 300, 1700, 480] }
        - { id: a, type: text, text: "🍅", size: 220, at: [120, 60, 280, 280] }
        - { id: b, type: text, text: "🧄", size: 200, at: [1500, 60, 280, 280] }
        - { id: c, type: text, text: "🌶️", size: 210, at: [250, 760, 280, 280] }
        - { id: d, type: text, text: "🧀", size: 230, at: [1400, 750, 290, 290] }
      timeline:
        - { at: 0, target: word, action: pop-in }
        - { at: 0.3, target: [a, b, c, d], action: drop-in, stagger: 0.12 }
        - { at: 1.4, target: [a, b, c, d], action: animate, to: { rotate: 14 }, dur: 1.4 }
  - transition: push
    dur: 4
    canvas:
      elements:
        - { id: pan, type: text, text: "🍳", size: 560, at: [110, 200, 700, 700] }
        - { id: name, type: text, text: "Your\nKitchen", size: 230, weight: 900, color: "#c8321f", at: [860, 170, 1000, 580] }
        - { id: sub, type: text, text: Home cooking made easy, size: 72, weight: 600, color: "#3a1a10", at: [870, 770, 1000, 110] }
      timeline:
        - { at: 0.1, target: pan, action: slide-in, from: left }
        - { at: 0.4, target: name, action: slide-in, from: right }
        - { at: 1.1, target: sub, action: fade-in }
        - { at: 1.4, target: pan, action: animate, to: { rotate: -12 }, dur: 2.4 }
  - bg: { type: solid, colors: ["#ffb81c"] }
    transition: push
    dur: 3.5
    canvas:
      elements:
        - { id: words, type: text, text: New recipes every week, size: 140, weight: 900, color: "#3a1a10", align: center, at: [40, 110, 1840, 200] }
        - { id: a, type: text, text: "🍝", size: 420, at: [120, 430, 520, 520] }
        - { id: b, type: text, text: "🥗", size: 420, at: [700, 430, 520, 520] }
        - { id: c, type: text, text: "🍰", size: 420, at: [1280, 430, 520, 520] }
      timeline:
        - { at: 0.1, target: words, action: slide-in, from: top }
        - { at: 0.4, target: [a, b, c], action: drop-in, stagger: 0.4 }
  - bg: { type: solid, colors: ["#4c8c2b"] }
    transition: iris
    dur: 3
    canvas:
      elements:
        - { id: words, type: text, text: "Let's cook!", size: 300, weight: 900, color: "#fff3df", align: center, at: [60, 180, 1800, 400] }
        - { id: pot, type: text, text: "🍲", size: 360, align: center, at: [710, 590, 500, 450] }
      timeline:
        - { at: 0, target: words, action: pop-in }
        - { at: 0.3, target: pot, action: slide-in, from: bottom }
        - { at: 1.2, target: pot, action: wiggle }
```

Then look at the whole video once with `render_still` without `t`, and fix in one edit all that
is small, empty, cut, on top of something else or hard to read.
