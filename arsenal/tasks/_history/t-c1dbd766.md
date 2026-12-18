---
id: t-c1dbd766
title: "v0.4 T8: Capture devices"
label: "Capture devices"
priority: 5
deps: [t-a9266d16]
tags: [v0.4]
touches: [cli.py]
status: merged
---

## Description

`capture android`, `capture ios` and `capture desktop` (macOS, Linux, and Windows via ffmpeg `gdigrab` with `--window TITLE`) through external tools with fixed argv; boxes from `uiautomator dump`; missing tool gives exit 2 with a hint

Plan: `status/plan-v0.4.md` row T8. Contracts: `status/specification.md` section 5, "v0.4 contracts".

## Acceptance gate

Plan gate: `capture_tool_fakes_failing == 0` (record the measured value in the v0.4 plan's Evidence log).

```bash
uv run pytest tests/test_capture_devices.py -q
```

## Tests

`test_capture_tools_with_fakes` in `tests/test_capture_devices.py`, which runs each with a fake tool on PATH; `test_missing_tool_exit_2`; `test_windows_gdigrab_window_argv`, which checks the argv for a titled window

## Location

capture
