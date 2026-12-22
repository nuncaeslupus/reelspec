"""Canvas presets: templates defined as Python expansions to canvas scenes (spec §5,
"Templates and canvas presets").

Each entry is a `Template` whose `expand(fields)` returns a canvas (elements and timeline in
a fixed 1280x720 design space, letterboxed to the preset) and, per element, the template
fields it draws. `canvas.expand_board` swaps each preset scene for its canvas before the
page sees it, and `canvas.to_source` points findings on generated elements back at those
fields.
"""

from reelspec.canvas_presets.device import DEVICE
from reelspec.canvas_presets.diagram import DIAGRAM
from reelspec.canvas_presets.features import FEATURES
from reelspec.canvas_presets.pictures import PROMO, SHOT
from reelspec.canvas_presets.quote import QUOTE
from reelspec.canvas_presets.steps import STEPS
from reelspec.templates import TEMPLATES, Template

PRESET_TEMPLATES: list[Template] = [STEPS, FEATURES, DEVICE, QUOTE, DIAGRAM, SHOT, PROMO]
TEMPLATES.update((t.name, t) for t in PRESET_TEMPLATES)
