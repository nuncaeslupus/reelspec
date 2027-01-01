# Everything

The video at the top of the main README, made with reelspec from `board.yaml`: most of what
reelspec can draw and move, in 2 minutes 46 seconds.

| File | What it is |
|---|---|
| `board.yaml` | the storyboard |
| `code.html` | the storyboard's own text, coloured by `code.py`, for the scene that scrolls through it |
| `name.svg` | the wordmark |
| `promo.mp4` | the clip in the laptop, rendered from [`../showcase/thirsty-looks.yaml`](../showcase/thirsty-looks.yaml) |
| `edit.mp4` | pictures of the real `reelspec app` with `edit.yaml` open, its title changed step by step: words, colour, size |
| `plane.svg` | the plane on the map |

It has drawspec diagrams, so it needs `reelspec[drawspec]` (Python 3.12 or later).

```bash
reelspec render ../showcase/thirsty-looks.yaml -o promo --format mp4   # only when that board changed
python code.py
reelspec render board.yaml --format mp4 -o full
ffmpeg -y -i full.mp4 -vf "scale=1280:-2:flags=lanczos" -c:v libx264 -preset slow -crf 25 -pix_fmt yuv420p -movflags +faststart everything.mp4
ffmpeg -y -i full.mp4 -vf "fps=12,scale=800:-1:flags=lanczos" -c:v libwebp_anim -quality 50 -compression_level 2 -loop 0 everything.webp
```

The six diagrams are drawspec documents in the board, and each piece moves on its own.
`sources.sha256` holds the board's hash; `tests/test_docs.py` prints the new one after a change.
