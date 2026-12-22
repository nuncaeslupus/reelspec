# Showcase

The video at the top of the main README, made with reelspec. It has two boards, because the video
inside the player is itself a reelspec video:

1. `thirsty-looks.yaml`: Thirsty, a made-up plant app, in many themes, fonts and backgrounds.
2. `showcase.yaml`: the video, which plays the first one's MP4.

```bash
reelspec render thirsty-looks.yaml -o media/thirsty-looks
reelspec render showcase.yaml
ffmpeg -y -i showcase.mp4 -vf "fps=12,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff:max_colors=128[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" showcase.gif
```

`sources.sha256` holds one line per board; `tests/test_docs.py` prints the new ones after a change.
