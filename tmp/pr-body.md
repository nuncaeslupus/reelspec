<!-- claude-projects-attribution: {"github_login":"nuncaeslupus"} -->

v0.7 T4 (Media cache): resolution, probing, frame extraction and checks for video clips. Drawing video in the page is T5.

- `src/reelspec/media.py` (new): `src` looked up in the board's folder, then `<project>/media/` (folder of `reelspec.toml`), each confined; URLs (`https:`, `data:`, `//host`) refused before any process. ffprobe first; ffmpeg frames at the preset fps, trim and speed applied, at most 2× the drawn box (never upscaled), audio dropped, into `$XDG_CACHE_HOME/reelspec/media/<key>` keyed by sha256(file)+trim+speed+fps+size; written aside then renamed, so a second resolve runs no ffmpeg. Fixed argument lists, `shell=False`, timeouts (30 s probe, 300 s extract).
- `resolve.py`: video `src` becomes `{video: {dir, count, fps, size, duration, box}}`, or `{video: null}` with `E-MEDIA`.
- `checks/static.py`: per-clip GIF bytes join `E-SIZE-BUDGET`; `W-MEDIA-SIZE` when one clip is ≥ 50 % of the budget.
- `backgrounds._cost` returns 0 for `type: video` (the clip's bytes are counted by `media.media_cost`), so T5 registering the bg does not double count or KeyError.
- Fixtures: `tests/fixtures/media/clip.mp4` (1 s, 160×90, 10 fps testsrc, 3 KB), `bad.mp4` (text).

Gate: `e_media_recall=1.00` (10/10), `uv run pytest tests/test_media.py -q` 8 passed; preflight full suite 967 passed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01TMgNZHhXoaMiggAA7V1mgk
