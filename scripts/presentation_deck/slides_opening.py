"""Las primeras diapositivas: portada, normas, requisitos y el cronograma con sus fases."""

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

from presentation_deck.phases import PHASE_ACCENTS, PHASES, Phase
from presentation_deck.shapes import (
    add_card,
    add_line,
    add_table,
    add_text,
    color,
    crop,
    new_slide,
)
from presentation_deck.style import (
    BORDER,
    CONTENT_WIDTH,
    CREAM,
    CROP_FIGURE,
    LABEL_FONT,
    LILAC,
    MARGIN,
    MUTED,
    PANEL,
    PANEL_STRONG,
    SKY,
    TEXT,
    TITLE_FONT,
    Row,
)


def build_cover(deck: Presentation) -> None:
    """Portada.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck)
    slide.shapes.add_picture(crop(CROP_FIGURE), Inches(8.3), Inches(0.55), height=Inches(6.4))
    add_text(slide, 0.9, 1.7, 7, 0.3, "DOCUMENTACIÓN TÉCNICA DEL PROYECTO", 13, LILAC, font=LABEL_FONT)
    add_text(slide, 0.9, 2.1, 7, 1.7, "Nova", 96, TEXT, True, TITLE_FONT)
    add_text(
        slide, 0.9, 3.85, 6.8, 1.0,
        "Cronograma evolutivo y arquitectura de software de una compañera de IA personal.",
        20, SKY,
    )
    add_text(
        slide, 0.9, 5.5, 7, 0.6,
        "ISO/IEC/IEEE 42010 · 12207 · 29148 · ISO/IEC 25010\n"
        "Carlos Isael Ramírez González · noviembre de 2026",
        12, MUTED, font=LABEL_FONT, spacing=1.4,
    )


def build_standards(deck: Presentation) -> None:
    """Normas que guían la documentación.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Marco de documentación", "Las normas que ordenan este documento")
    add_table(
        slide,
        Row("Norma", "Qué pide", "Dónde se aplica en Nova"),
        (
            Row("ISO/IEC/IEEE 42010", "Describir la arquitectura con vistas que responden inquietudes", "Vistas de contexto, contenedores, componentes, dinámica, datos y despliegue"),
            Row("ISO/IEC/IEEE 29148", "Requisitos identificados, medibles y verificables", "Requisitos funcionales y no funcionales con su evidencia"),
            Row("ISO/IEC/IEEE 12207", "Procesos del ciclo de vida del software", "Desarrollo incremental: una versión etiquetada por cada avance"),
            Row("ISO/IEC 25010", "Modelo de calidad del producto", "Atributos de calidad con su táctica y su medición"),
            Row("ISO/IEC/IEEE 26514", "Información para quien usa el software", "README, guía de funcionamiento y changelog"),
            Row("Modelo C4 y ADR", "Diagramas por nivel y registro de decisiones", "Diagramas de esta presentación y tabla de decisiones"),
        ),
        widths=(2.9, 4.6, 4.633), top=1.7, row_height=0.68,
    )
    add_text(
        slide, MARGIN, 6.45, CONTENT_WIDTH, 0.3,
        "Se usan como guía de estructura y vocabulario. El proyecto no está certificado en ninguna de ellas.",
        11.5, MUTED,
    )


def build_requirements(deck: Presentation) -> None:
    """Requisitos con su medida y su verificación.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Requisitos · ISO/IEC/IEEE 29148", "Qué debe cumplir y cómo se comprueba")
    add_table(
        slide,
        Row("Requisito", "Criterio", "Verificación"),
        (
            Row("RF-01 · Conversar por voz", 'Se activa con "Oye Nova" y responde hablando', "10 de 10 llamadas detectadas"),
            Row("RF-02 · Recordar entre sesiones", "Recupera recuerdos por significado", "Recuerda después de reiniciar el servidor"),
            Row("RF-03 · Actuar en el navegador", "Completa tareas de varios pasos en Chrome", "Guía, carrito y notas en 7 pasos"),
            Row("RNF-01 · Latencia", "Primera palabra en menos de 2 segundos", "Medido: de 0.96 a 1.9 s"),
            Row("RNF-02 · Privacidad", "Audio, video y huellas no salen de la Mac", "Vosk, Whisper y MediaPipe corren en local"),
            Row("RNF-03 · Costo", "Centavos por turno", "Unos $0.002 de Claude por turno"),
            Row("RNF-04 · Seguridad", "Lo que cuesta dinero exige confirmación", "Regla en el código de la extensión"),
            Row("RNF-05 · Portabilidad", "Un solo núcleo para Mac, web y Chrome", "NovaServer con ServerFeatures"),
        ),
        widths=(3.9, 4.5, 3.733), top=1.7, row_height=0.58,
    )


def build_timeline(deck: Presentation) -> None:
    """Cronograma evolutivo completo.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Cronograma evolutivo · ISO/IEC/IEEE 12207", "Cinco fases, de la consola al navegador")
    for index, phase in enumerate(PHASES):
        left = MARGIN + index * 1.35
        top = 1.7 + index * 0.9
        add_card(slide, left, top, 6.7, 0.74, PANEL_STRONG, PHASE_ACCENTS[index])
        add_text(
            slide, left + 0.22, top, 3.4, 0.74, f"Fase {phase.number} · {phase.name}", 15,
            PHASE_ACCENTS[index], True, anchor=MSO_ANCHOR.MIDDLE,
        )
        add_text(
            slide, left + 3.5, top, 3.05, 0.74, phase.span.replace(" · ", "\n"), 10.5, TEXT,
            font=LABEL_FONT, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
        )
    add_card(slide, MARGIN, 4.75, 3.6, 1.35, PANEL)
    add_text(
        slide, MARGIN + 0.25, 4.75, 3.1, 1.35,
        "38 commits\n32 versiones etiquetadas\n31 capítulos de bitácora", 14, TEXT,
        anchor=MSO_ANCHOR.MIDDLE, spacing=1.25,
    )
    add_text(
        slide, MARGIN, 6.45, CONTENT_WIDTH, 0.5,
        "Ciclo incremental: cada avance visible cierra con una versión etiquetada en git, su entrada en "
        "el changelog y, si cambia la historia, un capítulo en la bitácora.",
        12, MUTED,
    )


def build_phase(deck: Presentation, phase: Phase) -> None:
    """Una fase del cronograma: sus hitos, el cambio de arquitectura y la lección.

    Args:
        deck: Presentación.
        phase: Fase que se muestra.
    """
    accent = PHASE_ACCENTS[phase.number - 1]
    slide = new_slide(deck, f"Cronograma · Fase {phase.number} de {len(PHASES)}", phase.name)
    add_text(slide, MARGIN, 1.4, 8, 0.3, phase.span, 12, MUTED, font=LABEL_FONT)
    # Avance dentro del cronograma: una marca por fase.
    for index in range(len(PHASES)):
        add_card(
            slide, 10.33 + index * 0.5, 0.55, 0.4, 0.14,
            PHASE_ACCENTS[index] if index < phase.number else PANEL_STRONG, None,
        )

    step = 0.86
    line_x = 0.78
    add_line(slide, line_x, 2.25, line_x, 2.25 + step * (len(phase.milestones) - 1), BORDER, 2)
    for index, milestone in enumerate(phase.milestones):
        y = 2.0 + index * step
        dot = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(line_x - 0.1), Inches(y + 0.15), Inches(0.2), Inches(0.2)
        )
        dot.fill.solid()
        dot.fill.fore_color.rgb = color(accent)
        dot.line.fill.background()
        dot.shadow.inherit = False
        add_text(slide, 1.1, y + 0.08, 1.2, 0.35, milestone.title, 14, accent, True, LABEL_FONT)
        add_text(slide, 2.35, y + 0.06, 4.75, 0.75, milestone.body, 13.5, TEXT)

    left, width = 7.5, 5.233
    add_card(slide, left, 1.95, width, 2.55)
    add_text(slide, left + 0.25, 2.1, width - 0.5, 0.3, "CAMBIO DE ARQUITECTURA", 11, LILAC, font=LABEL_FONT)
    add_text(slide, left + 0.25, 2.5, width - 0.5, 1.95, phase.architecture, 13.5, TEXT)
    add_card(slide, left, 4.7, width, 1.75, PANEL_STRONG)
    add_text(slide, left + 0.25, 4.85, width - 0.5, 0.3, "FALLO DOCUMENTADO", 11, CREAM, font=LABEL_FONT)
    add_text(slide, left + 0.25, 5.25, width - 0.5, 1.15, phase.lesson, 13.5, TEXT)
