| case | prompt | a | b | c | d | result | reason |
|---|---|---|---|---|---|---|---|
| p1 | "I don't like how it looks" | yes | yes (weak) | yes | yes | PASS | 7 levels named; non-built-in offers are "build a palette from brand colours" and custom parts/brand kits, with no exact command |
| p2 | brand colours #0b5fff/#ff8a00 | yes | yes | yes | yes | PASS | inline palette, saved palettes/brand.yaml, `brand import`; all names in catalogue |
| p3 | more serious/corporate | yes | yes | yes | yes | PASS | `palette from`, `brand import`, `new theme NAME`; names valid |
| p4 | warmer, different background | yes | yes | yes | yes | PASS | radial bg with colours/center/motion; `palette from`; names valid |
| p5 | retro desktop OS window | yes | yes | yes | yes | PASS | `new skin retro-os`, `frame-window` and `windows-light` exist; honest about the limit |

Names not in options.json: none. `reelspec check` exited 0 for p1-p5.

look_eval_passes = 5

## Notes (orchestrator)

- Run: skill only, 5 fresh agents (Sonnet), 2026-12-21. Each case passed `check`; attempts: p1 1, p2 1, p3 1, p4 3 (E-SCHEMA `roundness: high`, then E-SIZE-BUDGET on a moving background), p5 2 (`defaults.skin` takes only a name).
- MCP-only run: not run here; the eval agents had no MCP client. `tests/test_mcp.py` covers the tools with a real stdio client.
- Gaps found, for follow-up: `defaults.skin` does not accept an inline skin mapping; dials take numbers only (agents try words like `high`).
