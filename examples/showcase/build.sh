#!/usr/bin/env bash
# Renders one-board.yaml in three sizes and languages, then the showcase that plays them.
set -euo pipefail
cd "$(dirname "$0")"
clip() { uv run reelspec render one-board.yaml --preset "$1" --locale "$2" --format mp4 -o "media/$3"; }
clip readme-gif en wide-en
clip instagram-square es square-es
clip youtube-shorts ja tall-ja
uv run reelspec render showcase.yaml -o "${1:-showcase}"
