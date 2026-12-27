# Characters

Load when a person, a robot, an animal or a mascot stands, moves or talks in a video.

Example: `examples/explainers/characters.yaml` (with `robot.svg` and `monster.svg`).

- `{ id: ana, type: person, at: [200, 260, 250, 300], idle: true }` is a drawn person, 200 wide
  to 240 high. `palette: [skin, hair, shirt]`; `flip: true` faces left; `idle: true` breathes and
  blinks: give it to every character that waits.
- `src: robot.svg` puts another character in its place. All that follows works the same on it, so
  a story keeps its moves when its drawings change.
- `pose` (field, and an action that turns into it): `stand`, `phone-call`, `laptop`, `point`,
  `wave`, `cheer`, `shrug`, `think`, `hips`, `sit`, `crouch`, `bow`, `lie`. A list in the action goes
  through them over its `dur`. `mood`: `neutral`, `happy`, `sad`, `angry`, `surprised`, `sleepy`.

## Moves

All take `at`, `dur`, a list of targets, `stagger`; two at once add up (talk and walk).

- `{ target: ana, action: walk, from: left, dur: 2.5 }` comes in to its `at`; `to: right` leaves;
  `to: robot` stops beside it; `to: [x, y]` and `by: [300, 0]` too. The
  steps fit the way, so give a time that suits it: about 1.5 s for a character's own height.
- Its `gait` is a way of walking: `walk`, `run`, `sneak`, `old`, `tired`, `limping`, `robot`,
  `soldier`, `monster`, `zombie`, `heavy`, `hurried`. For any other, settings from 0 to 1, over a
  `kind` (all of these but `run` and `sneak`) or alone: `gait: { kind: old, energy: 0.4 }`. `energy` long quick steps, `weight` heavy
  ones that sway, `stiff` jerks like a machine, `bent` over, `limp` one leg drags, `arms` held out.
- `{ action: jump, height: 80, times: 2, by: [200, 0] }`.
- `{ action: look, to: robot }`: an element (followed as it moves), a point, or `left`, `right`,
  `up`, `down`, `front`. It keeps looking there.
- `{ action: talk, dur: 2 }`: mouth, head and hands for as long as the line lasts; `still: true`
  for the mouth alone. Put the words in a `balloon` with `target: ana, side: top`: it goes where
  its character goes.
- `{ action: gesture, kind: nod }`: `nod`, `no`, `wave`, `clap`, `shrug`, `point`, `think`,
  `cheer`, `laugh`, `dance`, `shiver`, then back to its pose.

Every other action works on the whole figure (`fade-in`, `animate`, `along`).

## A character of any drawing

An SVG whose parts have names, by `id` or `data-part`. Draw it standing, seen from the front, its
arms hanging and its legs straight; its left is `-l`.

- `head`, `body`, `arm-l`, `arm-r`, `leg-l`, `leg-r`; `eyes` and `mouth` (inside `head`, or in
  `body` when it has no head). Any may be missing.
- To bend: `fore-l`, `fore-r` inside the arms and `shin-l`, `shin-r` inside the legs, each with the
  hand or foot in it. Limbs of one piece only swing.
- `mouth-open` shows while it talks, `mouth-happy`, `mouth-sad` (any mood) with that mood. With
  `mouth` alone, that one stretches.
- A part turns about its top (a head, about its foot). Where that is not the joint, say where in
  the SVG's units: `<g id="arm-l" data-joint="52 98">`.
- Order is depth: legs, body, head, arms. Round the ends of limbs, so that no gap opens.
