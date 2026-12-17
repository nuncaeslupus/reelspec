# Ideas backlog

Source: exploration and design drafts in the project thread (2026-12-16).

## Groups

### A. Storyboard format
- Declarative storyboard: header + scenes; YAML or JSON, one schema, comparable to drawspec (`$schema`, `version`, errors by JSON pointer)  (I-1)
- Scene templates (cheap) plus a free `canvas` scene with elements and a timeline  (I-2)
- Overlays on any scene: arrows, callouts, comic balloons, highlights, badges, cursor  (I-3)
- Duration from reading time unless `dur` is given; transitions between scenes  (I-4)

### B. Visual building blocks
- Skins: macOS, Windows, GNOME, KDE windows; Chrome, Firefox, Safari, Edge browsers; iOS and Android devices; terminals  (I-5)
- AI elements: prompt box, streaming agent message, thinking, tool-call card, diff, file tree  (I-6)
- Actions: fade, slide, pop, genie, zoom-to, pan, cursor move/click, tap/swipe, type, count-up  (I-7)
- Brand themes, light/dark, shared with drawspec  (I-8)

### C. Formats
- Presets: README GIF/MP4, GitHub social card, YouTube, Shorts/Reels/TikTok, X, LinkedIn, Instagram, Product Hunt, Chrome Web Store, Firefox AMO, App Store, Google Play; stills mode  (I-9)

### D. Data
- Variables (text, number, image, colour, list) and resolvers: gh stars/release, npm/pypi version, json path, glob count  (I-10)
- Batch: one video per row of CSV/JSON/JSONL/YAML  (I-11)
- Localization with per-locale text measurement in the real browser  (I-12)

### E. Real images
- Web capture with Playwright, with element boxes for targeting  (I-13)
- Android (adb), iOS simulator, desktop capture helpers; `frame` re-skins a raw screenshot  (I-14)

### F. Correctness and agent use
- `check` with short coded findings: overflow, reading time, safe areas, contrast, assets, size budget  (I-15)
- Contact sheet: one small image with a key frame per scene  (I-16)
- Skill first, then MCP server with drawspec-like tools  (I-17)
- `init` drafts a storyboard from a repo's README and CLI help  (I-18)

### G. Ecosystem
- GitHub Action rebuilding demos with live variables  (I-19)
- Plugin API for scenes, elements, actions, skins, presets, resolvers, checks  (I-20)
- drawspec diagram scene and drawspec-made assets  (I-21)
- Audio: music, voiceover, captions  (I-22)
- Generative clips as assets  (I-23)

## Sub-projects

| ID  | Name                         | Groups        | Status    | Spec section |
|-----|------------------------------|---------------|-----------|--------------|
| S-1 | Format, engine, checks, skill | A, B, C, F    | specified | specification.md |
| S-2 | Data, i18n, CI                | D, G (I-19)   | specified | specification.md (later milestones) |
| S-3 | Captures                      | E             | specified | specification.md (later milestones) |
| S-4 | MCP, plugins, drawspec        | F (I-17), G   | specified | specification.md (later milestones) |
| S-5 | Audio, generative             | G (I-22, I-23)| parked    |              |

## Decision log

| ID   | Decision | Status | Date | Sub-project |
|------|----------|--------|------|-------------|
| D-1  | Scope B: short promo videos/GIFs for repo demos and app promotion; extensible, not a general video tool | agreed | 2026-12-16 | all |
| D-2  | Goal: easy for AIs, used by the owner, adoptable by others; keep tokens low | agreed | 2026-12-16 | all |
| D-3  | Audio deferred | agreed | 2026-12-16 | S-5 |
| D-4  | Skill first, then MCP, with functions analogous to drawspec | agreed | 2026-12-16 | S-1, S-4 |
| D-5  | YAML in examples; JSON accepted; schema comparable to drawspec's JSON specs | agreed | 2026-12-16 | S-1 |
| D-6  | Scene names as in the design draft; no compatibility with promo.cjs scene names | agreed | 2026-12-16 | S-1 |
| D-7  | claude-arsenal keeps its promo.cjs; it will later recommend reelspec | agreed | 2026-12-16 | S-4 |
| D-8  | Python core + JS runtime page, like drawspec | agreed | 2026-12-17 | S-1 |
| D-9  | Repo follows claude-arsenal from the start | agreed | 2026-12-16 | all |
