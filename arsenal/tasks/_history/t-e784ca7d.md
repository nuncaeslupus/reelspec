---
id: t-e784ca7d
title: "v0.7 T4: Media cache"
label: "v0.7 T4: Media cache"
priority: 5
tags: [v0.7]
touches: [src/reelspec/media.py, src/reelspec/resolve.py, src/reelspec/checks/static.py, tests/test_media.py, tests/fixtures/media/]
status: merged
---

## Description

Media resolution and cache: board dir then `<project>/media/`, ffprobe, extract at fps and ≤ 2× box keyed by hash, `E-MEDIA`, `W-MEDIA-SIZE`

Plan: `status/plan-v0.7.md` row T4. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `e_media_recall >= 1.0` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_media.py -q
```

## Tests

`test_media_missing_url_bad_trim_give_e_media`; `test_media_second_resolve_reuses_cache`; `test_media_extract_uses_no_shell`

## Location

core
