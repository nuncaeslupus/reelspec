---
id: t-e7afbe6e
title: "v0.2 T6: Fonts"
label: "v0.2 T6: Fonts"
priority: 5
deps: [t-fad84216]
tags: [v0.2]
status: merged
---

## Description

Fonts: `google:Family[:weights]` downloaded once into the cache and pinned by sha256 in a committed `reelspec.fonts.lock` beside the board, `system:Family` via `fc-match`/OS dirs, local files as v0.1, all embedded; `--offline`; `E-FONT` (missing, or lock hash mismatch); `W-FONT-UNEMBEDDED` at the new `info` severity, shown only with `check --info`

Plan: `status/plan-v0.2.md` row T6. Contracts: `status/specification.md` section 5, "v0.2 contracts".

## Acceptance gate

Plan gate: `render_page_network_requests == 0` (record the measured value in the v0.2 plan's Evidence log).

```bash
uv run pytest tests/test_fonts.py tests/test_v01_compat.py -q
```

## Tests

`test_google_font_cached_and_embedded` in `tests/test_fonts.py` — a fixture font server is hit once across two renders and the page makes 0 requests; `test_font_lock_hash_mismatch_reports_e_font`; `test_offline_missing_font_reports_e_font`; `test_bare_family_is_info_shown_only_with_flag`; `test_v01_check_output_unchanged` in `tests/test_v01_compat.py` — `check --json` on every v0.1 example equals the committed baseline

## Location

core
