# Promo guide: from a repo or product to a video people understand

Load before writing a promo, a README demo or a launch video. reelspec draws what the board
says; knowing the product and choosing what to show is your job. These are defaults: what the
user asks for wins.

## Contents

- [Recipe](#recipe)
- [Making it clear](#making-it-clear)
- [Making it look good](#making-it-look-good)
- [Example outline](#example-outline)
- [Before you hand it over](#before-you-hand-it-over)

## Recipe

1. **Read the product.** For a repo: the README, the docs it links, the examples and the
   latest release notes. Run it if you can. Write one sentence: who it is for and what it
   does for them. If you cannot, ask the user before going on.
2. **Choose 3 to 5 features.** Take what a newcomer would want first, not the newest or the
   hardest to build. Drop anything that needs a paragraph to explain.
3. **Get real material.** Run the tool and keep its output, or `reelspec capture` the real
   UI. Look for the logo and brand colours. An invented name or data set is fine as an
   example; an invented result, number or feature of the product is not.
4. **Propose an outline in plain words**, before any YAML: where the video will be seen, its
   length, and one line per scene saying what the viewer sees and what they understand from
   it. Get the user's OK. Changing a line here is cheaper than changing a scene.
5. **Build it** with the loop in the skill: board, `check`, `sheet`, then `render`.

Length: 15-40 s for a README GIF, up to about 60 s for a video with a player.

## Making it clear

- **Start with why.** The first scene says what the product is for, in words a stranger
  understands. A name and a logo alone do not. Bring in the logo and name first, then move
  them up to make room for one short sentence; leave out the subtitle.
- **Tell one real story.** Pick one believable use and follow it from the request to the
  result. A list of features with nothing happening is hard to remember.
- **Show life without it only if it helps.** A "Without X" scene followed by "With X" is one
  style, not a rule: use it when the problem is not obvious. If you do, mark the wrong way
  from the first frame (a red X, red labels on what goes wrong) and open the right way with a
  green check. Otherwise people take the bad example for the product.
- **Say what people gain, not what is refused.** "You don't need to write coordinates" tells
  more than "coordinates are refused".
- **Title first, then motion.** When a title changes, nothing else moves: dim the drawing,
  show the new title large in the middle, move it up, and only then go on. People cannot read
  a title and follow a drawing at once.
- **Show the real interface.** Photograph the product or copy its toolbar exactly; its users
  notice a button that is not there.
- **Make the steps visible.** Give each step a big title or its own scene, and show how far
  along the story is (a row of boxes, the current one lit).
- **One idea per scene, little text.** If a scene needs two sentences, it is two scenes.
- **Match the pace to the difficulty.** Leave time to read the opening and anything new; go
  quickly through what is understood at a glance, such as a third variation of one thing.
- **Put labels where people look.** Name what is changing in large text beside it, not in a
  corner or a footnote.
- **Move for a reason.** Motion should show cause and effect: a box that grows into the next
  screen explains more than a fade between the two.
- **Finish with the next step**: the install command or the link, long enough to read. For a
  tool that people use through an agent, add "or" and a sentence to type to it, such as
  "Let's use NAME to ...". If the product is free, say so.
- **Choose your own style.** Colours, type, mood and motion should suit the product and its
  audience. Start from its brand, not from the look of another video.

## Making it look good

`check` finds what is broken, not what is dull. A first draft usually fails the same way: small
text in the middle of an empty dark frame. Before you render, compare the `sheet` with this:

- **Fill the frame.** Shares of the frame's height for the letters (`size`): the opening name
  0.2 or more, scene titles 0.07, sentences 0.05, code and terminal text 0.035 or more. At
  1280x720 that is 144, 50, 36 and 26 px. The content of a scene takes 80-90% of its width.
- **Show less, larger.** Break a long terminal line in two, indented, and cut a file to the
  lines that matter before you make its text smaller. `terminal` with `fontSize: fill` takes all
  the room it has.
- **Choose a ground on purpose.** A plain near-black ground is the default of every tool, so it
  says nothing. Use the product's colour (`palette: {primary: ...}` with `bg: primary`), a light
  ground, or a pattern that fits the subject (`{type: waves, level: 0.3, strength: 1}` for
  something about water: keep the text above the waves, `check` does not see them). Dark windows stand out on a coloured ground.
- **Two weights of attention.** One element per scene is clearly the largest or the brightest.
  Give the accent to what the viewer must remember, and each kind of problem its own colour.
- **Write marks on the thing itself**: a filled band behind the line of code and a solid label
  at its end read better than a thin outline.
- **The last scene is as large as the first**: the install command in a big solid box, at least
  0.055 of the height, and the address under it.
- **Change scenes cleanly.** Between two scenes full of text use `transition: fade-through`; a
  plain `fade` shows both texts at once. Keep `wave`, `iris` or `push` for one or two moments.

## Example outline

reelspec's own 60 s showcase, as the outline its user would approve. The story is one request
for a video of Thirsty, an invented plant app.
Its board is
[examples/showcase/showcase.yaml](https://github.com/nuncaeslupus/reelspec/blob/main/examples/showcase/showcase.yaml);
open it when you want the YAML behind a scene.

| Scene | The viewer sees | They understand |
|-------|-----------------|-----------------|
| Why | The logo, then "Demo videos, just by asking" | What it is for |
| Ask | A step title; a one-line request typed to an agent | You only ask |
| Pick | Parts float by and a hand takes some | There are ready-made parts |
| Write | Lines of YAML on the left, the app appearing on the right | Text becomes the picture |
| Check and render | Two stations on a production line | Mistakes are caught before the video is made |
| Watch | The finished video in a player, its look changing under a big label | One story, many styles |
| More | Names of other parts falling into a pile | There is much more |
| Try it | The logo and the install command | What to do next |

The five steps share one row of boxes, which moves forward at each step title. The opening
stays on screen for 7 s; each step title for about 2 s.

## Before you hand it over

Look at the `sheet` as someone who has never heard of the product:

- After the first scene, can they say what it is for?
- Can they retell the story in one sentence?
- Is there a scene they would not miss? Remove it.
- Is every scene as large and as bright as [Making it look good](#making-it-look-good) asks?
- Is every result and number on screen real?
