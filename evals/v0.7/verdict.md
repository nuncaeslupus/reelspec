# v0.7 story eval verdict

Method: `uv run --project <checkout> reelspec check board.yaml` in each case folder; 9-up and 2 fps contact sheets from each out.gif, plus single settled frames (stills in a scratch folder). Only the case folders and judge.md were read; agent-made stills and sheets in them were not used.

| Case | a check | b no at: box/point | c brief | d look | e tries | Result | Reason |
|---|---|---|---|---|---|---|---|
| p1 growth | exit 0 | yes | yes, 21.5 s | 4 | 3 | PASS | All numbers on screen and right; "Over 8x" is correct (8.27x); clean, readable. |
| p2 launch | exit 0 | yes | yes (see note), 21.1 s, 16:9 | 4 | 2 | PASS | Three features and CTA to example.com; sample screens labelled. |
| p3 team | exit 0 | yes | yes, 16.7 s | 3 | 4 | PASS | Four names and roles, quote and attribution exact; very plain. |
| p4 meetup | exit 0 | yes | yes, 15.5 s, 540x540 | 4 | 2 | PASS | Name, free, online, three talks, date, time, URL; bold dark/pink look. |
| p5 investor | exit 0 | yes | yes, 26.5 s | 4 | 3 | PASS | 4.2M from 3.5M, -15%, 26 months, four-step pipeline; calm and consistent. |

Note on p2 (the one judgment call): the words "note-taking app" never appear. The video shows "Your notes: what's new", "Meeting notes" and note lists, which I counted as telling it. A literal reading of criterion (c) would fail p2 and give 4.

## Defects seen (no settled frame has clipping, overlap or unreadable content at full size)

p1
- "Over 8x" floats above the chart, close under the heading and off-centre over its bar.
- Y-axis reads 15000/10000/5000 without thousands separators, while bar labels read 1,500 / 12,400.
- Churn scene is sparse; its caption is small for a LinkedIn feed.
- End card is three lines of plain text, with no call to action or visual.
- "Today" and "Our seed-stage story" are the agent's wording (not false).

p2
- "note-taking app" not stated (above).
- "example.com" is small grey text, the weakest element of the call to action; title subtitle is also small.
- The AI summary ("Launch is Friday. Draft the post next.") summarises a note that is never shown.
- App windows have large empty lower halves; the AI window is empty for a moment at scene start.

p3
- Title subtitle is tiny, and it repeats the names shown again in the next scene.
- Title scene is mostly empty space; near-white background and text-only quote give little design.
- Quote holds motionless for about 7 s.
- Initial-letter avatars, all the same blue.

p4
- "Register now" button and its label are small compared with the headline and URL.
- "3 TALKS" scene has wide gaps, and "At one online meetup" is filler.
- "Free"/"online" is repeated across scenes (sticker, subtitle, "Free and online", "Join us free").
- Date scene shows only "SAVE THE DATE" on a mostly empty frame for about half a second.
- Background blobs show colour banding in the GIF; "energetic" is modest (pop/pulse only).

p5
- Title and end card are small type in a large empty frame; both subtitles are fine print.
- Earlier period labelled "Before"; no currency (the reply says so).
- "+20%" and the revenue arrow use the same colour as the bars; burn arrow is very small.
- Count-ups show passing values (e.g. "5" months, "14%") during the reveal; settled values are right.
- Pipeline nodes nearly touch the side margins and grow in from the left, leaving the frame unbalanced until complete.

story_eval_passes = 5

## Rounds

Five fresh agents a round (Sonnet), the same five briefs, the `skills/reelspec` folder only.

| Round | Passed | What failed, and what changed after it |
|---|---|---|
| 1 | 3 of 5 (cold judge) | A `team` clipped with `check` green; one board placed by `at`. Cards shrink and wrap, `W-EDGE`, values on `growth` bars, `story-layouts.md` added. |
| 2 | at most 2 of 5 (criterion b alone; not judged further) | p2, p4 and p5 placed elements by `at`: a `flow` in a stack covered the canvas, a window had no size without `at`, no pattern showed either. All three added. |
| 3 | at most 3 of 5 (criterion b alone; not judged further) | p2 and p4 placed elements by `at`: the skill's Canvas section taught coordinates first. It now leads with containers. |
| 4 | 5 of 5 (cold judge; 4 on the literal reading of p2) | The boards, replies and verdict here. |

Limits: the briefs stayed the same while the skill changed between rounds, so this measures the
problems they expose, not unseen briefs. After round 1 the skill's examples had come to reuse two
briefs' figures; they were replaced with unrelated ones before round 3. In round 4, p5's agent
worked around a false `E-OVERFLOW` on a four-node `flow`, fixed after its trial; the boards
were checked and rendered again with that fix before judging.

MCP spot check: a stdio client on `reelspec mcp` validated the five boards (`ok: true`, no findings)
and `describe flow` returned the new container text.
