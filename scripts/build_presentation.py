"""Genera `docs/Nova.pptx`, la presentación que documenta a Nova.

Es la que Nova abre cuando le digo "preséntate". Necesita `python-pptx` y `Pillow`, que no están
en `requirements.txt` porque solo se usan aquí. El guion que Nova sigue al presentar está en
`services/agents/presentation_outline.py`, con una entrada por diapositiva:

    pip install python-pptx pillow
    python scripts/build_presentation.py
"""

import sys
from functools import partial
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches
from presentation_deck.phases import PHASES
from presentation_deck.slides_architecture import (
    build_architecture,
    build_components,
    build_context,
    build_data,
    build_deployment,
    build_protocol,
    build_sequence,
)
from presentation_deck.slides_closing import (
    build_closing,
    build_decisions,
    build_failures,
    build_quality,
)
from presentation_deck.slides_opening import (
    build_cover,
    build_phase,
    build_requirements,
    build_standards,
    build_timeline,
)
from presentation_deck.style import OUTPUT, ROOT, SLIDE_HEIGHT, SLIDE_WIDTH

# El guion de Nova vive con el código del servidor.
sys.path.insert(0, str(ROOT))

from services.agents.presentation_outline import SLIDES  # noqa: E402


def build() -> Path:
    """Arma la presentación completa y la guarda.

    Returns:
        Ruta del archivo generado.
    """
    deck = Presentation()
    deck.slide_width = Inches(SLIDE_WIDTH)
    deck.slide_height = Inches(SLIDE_HEIGHT)
    builders = (
        build_cover, build_standards, build_requirements, build_timeline,
        *(partial(build_phase, phase=phase) for phase in PHASES),
        build_context, build_architecture, build_components, build_sequence, build_protocol,
        build_data, build_deployment, build_quality, build_decisions, build_failures, build_closing,
    )
    # Sin notas del presentador: Keynote rechaza el archivo si python-pptx las agrega.
    if len(builders) != len(SLIDES):
        raise ValueError("El guion de Nova debe tener una entrada por diapositiva.")
    for builder in builders:
        builder(deck)
    deck.core_properties.title = "Nova · Documentación del proyecto"
    deck.core_properties.author = "Carlos Isael Ramírez González"
    OUTPUT.parent.mkdir(exist_ok=True)
    deck.save(str(OUTPUT))
    return OUTPUT


if __name__ == "__main__":
    print(build())
