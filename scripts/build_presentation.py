"""Genera `docs/Nova.pptx`, la presentación que documenta a Nova.

Necesita `python-pptx`, que está en `requirements-dev.txt` porque solo se usa aquí:

    .venv/bin/python -m pip install -r requirements-dev.txt
    python scripts/build_presentation.py
"""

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
from presentation_deck.style import OUTPUT, SLIDE_HEIGHT, SLIDE_WIDTH


def build() -> Path:
    """Arma la presentación completa y la guarda.

    Returns:
        Ruta del archivo generado. Ejemplo: `Path(".../Nova/docs/Nova.pptx")`.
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
    for builder in builders:
        builder(deck)
    deck.core_properties.title = "Nova · Documentación del proyecto"
    deck.core_properties.author = "Carlos Isael Ramírez González"
    OUTPUT.parent.mkdir(exist_ok=True)
    deck.save(str(OUTPUT))
    return OUTPUT


if __name__ == "__main__":
    print(build())
