# Story layouts: mixed scenes without coordinates

Load when a presentation scene holds several numbers, a number beside a chart, a process, an
app window or big animated type, or when `check` reports `W-EDGE` or a story element's
`E-OVERFLOW`. Every pattern here checks clean on `readme-gif` (800x450), the default preset;
nothing in it needs `at`. On a preset 1080 px wide or more, give the canvas `size: [800, 450]`
(square: `[540, 540]`) and the same sizes hold.

## Contents

- [A figure beside a chart](#a-figure-beside-a-chart)
- [A process](#a-process)
- [An app window](#an-app-window)
- [Big type](#big-type)
- [Two or three numbers side by side](#two-or-three-numbers-side-by-side)
- [A figure that must show as a number](#a-figure-that-must-show-as-a-number)
- [Edges](#edges)

## A figure beside a chart

A `split` gives the first child `ratio` of the width; the chart fills the rest (`growth`
needs 360 px).

```yaml
- dur: 6
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 40
        justify: center
        items:
          - { type: text, text: Orders grew by a quarter, size: 36, weight: 700, align: center }
          - type: split
            ratio: 0.4
            gap: normal
            items:
              - { type: kpi, value: 950, label: Orders in May, trend: up, delta: "+25%", dur: 1.5 }
              - { type: growth, kind: bar, series: [[April, 760], [May, 950]], start: 0.5, dur: 1.5 }
```

## A process

A `flow` in a padded `stack` takes the room its nodes need, shrinking to the width left.

```yaml
- dur: 6
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 40
        gap: loose
        justify: center
        items:
          - { type: text, text: From order to doorstep, size: 36, weight: 700, align: center }
          - { type: flow, id: pipe, nodes: [{ id: order, text: Ordered }, { id: pack, text: Packed }, { id: ship, text: Shipped }], edges: auto, reveal: grow, start: 0.5, step: 0.9 }
```

## An app window

A frame takes `size: [w, h]` in a container (its default, 640x400, leaves no room for a heading
on 800x450). A second `stack` with `in: <frame id>` lays out what the window shows; the
timeline targets the ids inside it.

```yaml
- dur: 6
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 32
        align: center
        justify: center
        items:
          - { type: text, text: Every build in one list, size: 34, weight: 700 }
          - { type: frame-window, id: win, skin: macos-light, title: Builds, size: [600, 300] }
      - type: stack
        in: win
        size: fill
        pad: 24
        items:
          - { type: list, id: builds, items: [{ text: main, meta: Passed }, { text: release, meta: Running }] }
          - { type: toast, id: done, kind: success, text: "release: all checks passed" }
    timeline:
      - { at: 1.5, target: done, action: slide-in, from: bottom }
      - { at: 4, target: done, action: fade-out }
```

## Big type

Kinetic type is `text` in a centred `stack`: actions move and scale each line from the place
the stack gave it.

```yaml
- dur: 4
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 40
        gap: tight
        align: center
        justify: center
        items:
          - { type: text, id: kicker, text: THIS SATURDAY, size: 28, weight: 700, color: accent }
          - { type: text, id: big, text: OPEN WORKSHOP, size: 76, weight: 700, font: heading }
    timeline:
      - { at: 0.1, target: big, action: pop-in }
      - { at: 0.7, target: kicker, action: slide-in }
      - { at: 2.2, target: big, action: pulse }
```

A decoration needs no `at` either: a `sparkle` shares an `overlay` with its line
(`{ type: overlay, align: center, justify: center, items: [<text>, <sparkle>] }`), and a
`sticker` of up to about 10 characters is a child of the stack.

## Two or three numbers side by side

A `row` with `justify: center` gives each `kpi` its natural width; use a `grid` with `cols`
when the labels should line up.

```yaml
          - type: row
            gap: loose
            justify: center
            items:
              - { type: kpi, value: 40, suffix: "%", label: Shorter waits, trend: down, dur: 1.5 }
              - { type: kpi, value: 12, suffix: " cities", label: Served today, dur: 1.5 }
```

## A figure that must show as a number

Any number the brief names (a total, a before value, a count) is written out, never left to
an axis: a `kpi` (`value`, `prefix`/`suffix`, `label`, `from` for the before value), or a
`growth` bar, which writes each bar's value above it (`prefix`, `suffix`, `format`;
`values: false` turns them off) and a line's on its last point. A "from X to Y" is one
`kpi` with `from: X`, or a two-bar `growth`.

## Edges

Keep what an element draws off the frame edge: a padded container (`stack` with `size: fill`,
`pad: 40` on 800x450, `72` on 1280 wide and up) holds the scene. `check` reports `W-EDGE` for a
laid-out element touching the edge and `E-OVERFLOW` for content wider or taller than its box
(a `team` of more cards than fit shrinks them, then wraps). Run `check --boxes` and look at
one `still` per scene before the render: a box at x 0 or at the frame width is flush.
