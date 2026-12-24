# Showcase

reelspec's first promo video, the example of the promo guide. The video at the top of the main
README is now [`../everything`](../everything). It has two boards, because the video inside the
player is itself a reelspec video:

1. `thirsty-looks.yaml`: Thirsty, a made-up plant app, in many themes, fonts and backgrounds.
2. `showcase.yaml`: the video, which plays the first one's MP4.

```bash
reelspec render thirsty-looks.yaml -o media/thirsty-looks
reelspec render showcase.yaml
```

`showcase.gif` stays because the package pages of versions up to 0.12.0 on PyPI show it.
