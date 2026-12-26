# Store pictures

Load before making the pictures of a store listing. `reelspec pictures` turns a board into the pictures of a store listing: one scene is one
picture, drawn and checked at every size the chosen stores ask for.

## Steps

1. `reelspec pictures` lists the stores with their sizes and how many pictures each takes.
   Ask which stores the product is in, and for brand colours.
2. Get real screenshots: `capture web` at 2x (`scale: 2`), or the user's own files. Choose 3-5
   that each show one thing a buyer cares about, the strongest first.
3. Write the board (below): one `shot` per screenshot, one `promo` for tiles and banners. Say
   the benefit in the headline, in 3-7 words.
4. `reelspec check board.yaml`: with `stores:` and no `preset:`, it checks every size. Fix what it finds.
5. `reelspec pictures board.yaml --sheet all.png`, then look at the sheet once and show it to
   the user. Files land in `board-pictures/<store>/`; `-o DIR` puts them elsewhere.
   A new run replaces the earlier pictures of the same stores.

```yaml
version: 1
title: Tabkeeper store pictures
stores: [chrome, firefox, snap]
theme: { name: clean, palette: { primary: "#2f5bea" } }
defaults: { bg: { type: gradient, colors: ["#dbe5ff", "#c3d3ff", "#e6e0ff"] } }
scenes:
  - shot: { text: Every tab in its place, image: shots/groups.png, url: tabkeeper.example }
  - shot: { text: Find any tab in seconds, image: shots/search.png, layout: left }
  - promo: { text: Tabkeeper, sub: "Your tabs, tidy", logo: logo.svg }
```

## Layouts

`shot` sizes the frame around the screenshot, so nothing of it is cut off except where noted.

| `layout` | Use it for |
|---|---|
| `top` (default), `bottom` | the whole window under or over the headline |
| `left`, `right` | a wide picture, text beside the window (on a portrait picture: `top`) |
| `bleed` | small interface text: the window is larger and runs off the bottom edge |
| `full` | the screenshot edge to edge, no frame, cropped to fit |

`skin` picks the frame (default: a browser with a `url`, a phone for a portrait screenshot,
else a window; `none` for no frame). `trim: auto` cuts a window bar already in the screenshot.
`promo` with an `image` puts the screenshot beside the name. Any other template or canvas
works as a picture too, drawn once everything in it has appeared.

## Which scene goes where

A `promo` fills every tile and banner; any other scene is a screenshot. `for:` beside the
template changes that: `for: tile`, `for: [banner, screenshot]`, or a preset name such as
`for: chrome-promo-small`, which wins where a store takes only one picture.

For different screenshots per store, write a board per store.

## Social pictures

`stores: [social]` (or `--store social`) draws a `promo` in every social shape at once: Instagram
square, portrait and story, Facebook, X, LinkedIn, the picture a shared link shows
(`link-preview`, for a page's `og:image`) and GitHub's social preview. Name one for only that
one: `stores: [instagram]`. One `promo` with an `image` is enough; `for: banner` sends a `shot`
there too. A link preview and GitHub take one picture: with several promos, give the main one
`for: [banner, link-preview, github-social]`. A story keeps its text clear of what the app draws at the top and bottom.

## Findings

| Code | Fix |
|---|---|
| `E-PICTURE-STORE` | no such store or `for` name: `reelspec pictures` lists the stores |
| `E-PICTURE-COUNT` | more scenes than the store takes (drop some, or give one another `for`), or none at all |
| `W-PICTURE-COUNT`, `W-PICTURE-UNUSED` | fewer than the store wants, or a scene no chosen store takes |
| `E-OVERFLOW` on `text` or `sub`, `W-TEXT-SMALL` | too long for this size: write fewer words |
| `E-OVERFLOW` on `image` | the frame's own `url` or `title` is too long: shorten it |
| `E-ASSET` | a picture is missing, or cut short or damaged: export it again |
| `E-SIZE-BUDGET` | over the store's file limit even as a JPEG: use a plainer background |
| `W-BLURRY` | a picture drawn larger than its own pixels: capture at 2x, a phone at its full resolution; a logo as SVG |
| `E-PICTURE-SHAPE` | a whole page's capture is too narrow to read: capture one screen, or `layout: bleed` |
| `W-PICTURE-SHAPE` | a wide screenshot in a phone's picture is small: capture the app at a phone's size |
| `I-PICTURE-JPEG` | (`check --info`) the PNG was over the store's file limit, so it is a JPEG |

A message ends with the size it was found at, such as `[440x280]`; timing findings of a video
do not apply. Warnings do not stop the files or change the exit code, so read them: a listing
under a store's minimum (`W-PICTURE-COUNT`) is not ready to send.

## Store rules the check cannot see

- Chrome asks promo tiles to avoid text and to work at half size: name and logo, few words.
- App stores want the app's real screens, and not another platform's phone: Google Play
  pictures get an Android shell by default.
- Flathub refuses headlines and frames on screenshots: send it the plain window capture.
