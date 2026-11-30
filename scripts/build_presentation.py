"""Genera `docs/Nova.pptx`, la presentación que documenta a Nova.

Es la que Nova abre cuando le digo "preséntate". Necesita `python-pptx` y `Pillow`, que no están
en `requirements.txt` porque solo se usan aquí. El guion que Nova sigue al presentar está en
`services/agents/presentation_outline.py`, con una entrada por diapositiva:

    pip install python-pptx pillow
    python scripts/build_presentation.py
"""

import sys
from functools import partial
from io import BytesIO
from pathlib import Path
from typing import NamedTuple

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.slide import Slide
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.agents.presentation_outline import SLIDES  # noqa: E402

CHARACTER_SHEET = ROOT / "Cara de nova.jpeg"
OUTPUT = ROOT / "docs" / "Nova.pptx"

SLIDE_WIDTH = 13.333
SLIDE_HEIGHT = 7.5
MARGIN = 0.6
CONTENT_WIDTH = SLIDE_WIDTH - 2 * MARGIN

# Colores tomados de la hoja del personaje.
BACKGROUND = "010B24"
PANEL = "0C1436"
PANEL_STRONG = "151C4A"
BORDER = "33288A"
PURPLE = "5844CA"
BLUE = "6077F7"
SKY = "A7CDFE"
CREAM = "FEE7C5"
LILAC = "CA83F9"
TEXT = "ECEEFF"
MUTED = "9BA3D0"

TITLE_FONT = "Helvetica Neue"
BODY_FONT = "Helvetica Neue"
LABEL_FONT = "Menlo"

# Recortes de la hoja del personaje, en pixeles: izquierda, arriba, derecha, abajo.
CROP_FIGURE = (150, 30, 565, 670)
CROP_VIEWS = (600, 75, 1200, 380)
CROP_HEAD = (60, 735, 345, 975)


class Row(NamedTuple):
    """Fila de una tabla de tres columnas."""

    first: str
    second: str
    third: str


class Item(NamedTuple):
    """Tarjeta con un título y una explicación."""

    title: str
    body: str


def color(value: str) -> RGBColor:
    """Convierte un color hexadecimal al tipo de python-pptx.

    Args:
        value: Color como `RRGGBB`.

    Returns:
        El color listo para asignar.
    """
    return RGBColor.from_string(value)


def crop(box: tuple[int, int, int, int]) -> BytesIO:
    """Recorta una parte de la hoja del personaje.

    Args:
        box: Recorte en pixeles: izquierda, arriba, derecha, abajo.

    Returns:
        El recorte como PNG en memoria.
    """
    buffer = BytesIO()
    with Image.open(CHARACTER_SHEET) as sheet:
        sheet.convert("RGB").crop(box).save(buffer, "PNG")
    buffer.seek(0)
    return buffer


def add_text(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    content: str,
    size: float = 14,
    tone: str = TEXT,
    bold: bool = False,
    font: str = BODY_FONT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    spacing: float = 1.08,
) -> None:
    """Agrega un cuadro de texto; cada salto de línea es un párrafo.

    Args:
        slide: Diapositiva.
        left: Distancia al borde izquierdo, en pulgadas.
        top: Distancia al borde superior, en pulgadas.
        width: Ancho, en pulgadas.
        height: Alto, en pulgadas.
        content: Texto.
        size: Tamaño de letra, en puntos.
        tone: Color del texto.
        bold: Si va en negritas.
        font: Tipografía.
        align: Alineación horizontal.
        anchor: Alineación vertical.
        spacing: Interlineado.
    """
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, line in enumerate(content.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = spacing
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = font
        run.font.color.rgb = color(tone)


def add_card(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill: str = PANEL,
    line: str | None = BORDER,
) -> None:
    """Dibuja un panel de esquinas redondeadas.

    Args:
        slide: Diapositiva.
        left: Distancia al borde izquierdo, en pulgadas.
        top: Distancia al borde superior, en pulgadas.
        width: Ancho, en pulgadas.
        height: Alto, en pulgadas.
        fill: Color de fondo.
        line: Color del borde; `None` lo quita.
    """
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    # El radio se da como fracción del lado corto: así se ve igual en paneles de cualquier tamaño.
    shape.adjustments[0] = min(0.5, 0.09 / min(width, height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(fill)
    shape.shadow.inherit = False
    if line:
        shape.line.color.rgb = color(line)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()


def add_arrow(
    slide: Slide, x1: float, y1: float, x2: float, y2: float, tone: str = BLUE, both: bool = False
) -> None:
    """Dibuja una flecha recta.

    Args:
        slide: Diapositiva.
        x1: Inicio horizontal, en pulgadas.
        y1: Inicio vertical, en pulgadas.
        x2: Fin horizontal, en pulgadas.
        y2: Fin vertical, en pulgadas.
        tone: Color.
        both: Si lleva punta en los dos extremos.
    """
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    connector.line.color.rgb = color(tone)
    connector.line.width = Pt(1.5)
    # python-pptx no expone las puntas de flecha: se escriben en el XML de la línea.
    line = connector.line._get_or_add_ln()
    ends = ("a:headEnd", "a:tailEnd") if both else ("a:tailEnd",)
    for tag in ends:
        end = line.makeelement(qn(tag), {"type": "triangle", "w": "med", "len": "med"})
        line.append(end)


def add_node(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    detail: str = "",
    accent: str = SKY,
    fill: str = PANEL_STRONG,
) -> None:
    """Dibuja una caja de diagrama con título y, si hay, una línea de detalle.

    Args:
        slide: Diapositiva.
        left: Distancia al borde izquierdo, en pulgadas.
        top: Distancia al borde superior, en pulgadas.
        width: Ancho, en pulgadas.
        height: Alto, en pulgadas.
        title: Nombre de la pieza.
        detail: Qué hace.
        accent: Color del título.
        fill: Color de fondo.
    """
    add_card(slide, left, top, width, height, fill)
    if detail:
        add_text(slide, left + 0.12, top + 0.1, width - 0.24, 0.3, title, 13, accent, True)
        add_text(slide, left + 0.12, top + 0.4, width - 0.24, height - 0.45, detail, 10.5, MUTED)
    else:
        add_text(
            slide, left + 0.1, top, width - 0.2, height, title, 13, accent, True,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
        )


def new_slide(deck: Presentation, label: str = "", title: str = "") -> Slide:
    """Crea una diapositiva con el fondo de Nova y, si se dan, su etiqueta y su título.

    Args:
        deck: Presentación.
        label: Sección, en letra de máquina sobre el título.
        title: Título de la diapositiva.

    Returns:
        La diapositiva nueva.
    """
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color(BACKGROUND)
    if not title:
        return slide
    add_text(slide, MARGIN, 0.45, CONTENT_WIDTH, 0.3, label.upper(), 12, LILAC, font=LABEL_FONT)
    add_text(slide, MARGIN, 0.78, CONTENT_WIDTH, 0.7, title, 30, TEXT, True, TITLE_FONT)
    number = len(deck.slides)
    add_text(slide, MARGIN, 7.05, 4, 0.25, "NOVA · DOCUMENTACIÓN", 9, MUTED, font=LABEL_FONT)
    add_text(
        slide, SLIDE_WIDTH - MARGIN - 1, 7.05, 1, 0.25, f"{number:02d}", 9, MUTED,
        font=LABEL_FONT, align=PP_ALIGN.RIGHT,
    )
    return slide


def add_grid(
    slide: Slide,
    items: tuple[Item, ...],
    columns: int,
    top: float,
    height: float,
    gap: float = 0.25,
    title_size: float = 15,
    body_size: float = 12,
    accents: tuple[str, ...] = (SKY,),
) -> None:
    """Acomoda tarjetas en una cuadrícula que ocupa el ancho de la diapositiva.

    Args:
        slide: Diapositiva.
        items: Tarjetas, de izquierda a derecha y de arriba abajo.
        columns: Tarjetas por renglón.
        top: Dónde empieza la cuadrícula, en pulgadas.
        height: Alto de cada tarjeta, en pulgadas.
        gap: Separación entre tarjetas, en pulgadas.
        title_size: Tamaño del título de cada tarjeta.
        body_size: Tamaño de la explicación.
        accents: Colores de los títulos, que se van turnando.
    """
    width = (CONTENT_WIDTH - gap * (columns - 1)) / columns
    for index, item in enumerate(items):
        left = MARGIN + (index % columns) * (width + gap)
        y = top + (index // columns) * (height + gap)
        add_card(slide, left, y, width, height)
        accent = accents[index % len(accents)]
        add_text(slide, left + 0.2, y + 0.16, width - 0.4, 0.32, item.title, title_size, accent, True)
        add_text(slide, left + 0.2, y + 0.56, width - 0.4, height - 0.66, item.body, body_size, TEXT)


def add_table(
    slide: Slide,
    headers: Row,
    rows: tuple[Row, ...],
    widths: tuple[float, float, float],
    top: float,
    row_height: float,
    size: float = 12,
) -> None:
    """Dibuja una tabla de tres columnas con renglones separados por líneas tenues.

    Args:
        slide: Diapositiva.
        headers: Encabezados.
        rows: Renglones.
        widths: Ancho de cada columna, en pulgadas; deben sumar el ancho útil.
        top: Dónde empieza, en pulgadas.
        row_height: Alto de cada renglón, en pulgadas.
        size: Tamaño de letra.
    """
    lefts = (MARGIN, MARGIN + widths[0], MARGIN + widths[0] + widths[1])
    for left, width, header in zip(lefts, widths, headers):
        add_text(slide, left + 0.15, top, width - 0.3, 0.3, header.upper(), 10.5, LILAC, font=LABEL_FONT)
    y = top + 0.38
    for index, row in enumerate(rows):
        if index % 2 == 0:
            add_card(slide, MARGIN, y, CONTENT_WIDTH, row_height, PANEL, None)
        for position, (left, width, cell) in enumerate(zip(lefts, widths, row)):
            add_text(
                slide, left + 0.15, y, width - 0.3, row_height, cell, size,
                SKY if position == 0 else TEXT, position == 0, anchor=MSO_ANCHOR.MIDDLE,
            )
        y += row_height


class Phase(NamedTuple):
    """Una fase del cronograma evolutivo."""

    number: int
    name: str
    span: str
    milestones: tuple[Item, ...]
    architecture: str
    lesson: str


PHASES: tuple[Phase, ...] = (
    Phase(
        1, "Fundamentos", "v0.1.0 – v0.3.0 · 10 jul – 4 nov 2026",
        (
            Item("v0.1.0", "Backend en Python que conversa por consola, con streaming y voz"),
            Item("v0.2.0", "Personaje en pixel art con emociones mezcladas; cámara y gestos"),
            Item("v0.2.0", "Memoria en SQLite, búsqueda por significado con Qdrant y bóveda de Obsidian"),
            Item("v0.3.0", "Cerebro en 3D: cada recuerdo es una neurona"),
        ),
        "De un script de consola a cliente-servidor: un servidor en Python y una interfaz React unidos "
        "por WebSocket. SQLite queda como fuente de la verdad; Qdrant y Obsidian son derivados que se "
        "reconstruyen.",
        "Siempre estaba neutra: el prompt se lo permitía. Las emociones existían, pero no se usaban.",
    ),
    Phase(
        2, "Voz y velocidad", "v0.4.0 – v0.6.0 · 5 nov 2026",
        (
            Item("v0.4.0", "Conversación continua y modelo sin razonamiento: de 10 s a cerca de 1 s"),
            Item("v0.5.0", "Claude Haiku 5.5 y ElevenLabs reemplazan a Grok y a la voz de xAI"),
            Item("v0.5.0", "Buscar, mirar y olvidar pasan a ser herramientas del modelo; vista de gastos"),
            Item("v0.6.0", "Memoria replicada en Turso cada 30 segundos"),
        ),
        "Respuesta en streaming con una tubería de voz: filtro de emociones, corte por oraciones y "
        "hasta cuatro frases en paralelo. Las capacidades se vuelven herramientas con esquema, y cada "
        "llamada registra su costo.",
        "Con etiquetas de texto decidía buscar 9 de 16 veces e inventaba precios. Como herramienta: "
        "16 de 16.",
    ),
    Phase(
        3, "Escritorio", "v0.7.0 – v0.17.0 · 5 – 6 nov 2026",
        (
            Item("v0.7.0", '"Oye Nova" con Vosk y Whisper; ventana flotante con Electron'),
            Item("v0.8.0", "Plática de corrido: 20 segundos sin repetir su nombre"),
            Item("v0.11.0", "Escribe en otras apps, sin enviar nunca"),
            Item("v0.12.0", "Mascota de escritorio: vuela, pasea y se oculta"),
            Item("v0.15.0", "Personaje fiel a su hoja: frente, lado y espalda"),
        ),
        "Tercer contenedor: Electron carga la interfaz y la conecta con macOS por IPC. El oído corre "
        "local, en un hilo aparte. Para teclear hay un redactor aislado, sin memoria ni herramientas, "
        "y el Enter se elimina en código.",
        "Solo con la frase exacta, 14 de 18 activaciones eran falsas. Con palabras parecidas: 1 a 2 "
        "de 18.",
    ),
    Phase(
        4, "Percepción e identidad", "v0.18.0 – v0.21.6 · 6 – 8 nov 2026",
        (
            Item("v0.18.0", "Mira solo cuando se le pide; cámara apagada por defecto"),
            Item("v0.19.0", "Memoria visual: observaciones con campos fijos, nunca fotos"),
            Item("v0.20.0", "Reconoce la cara de Carlos con InsightFace, dentro de la Mac"),
            Item("v0.21.0", "Saludos variados, despedida y respuestas más directas"),
            Item("v0.21.6", "Voz nueva, juvenil y de caricatura"),
        ),
        "Servicios de identidad y de contexto: las huellas de cara y de voz se guardan fuera de la "
        "base que se sincroniza. El esquema limita qué se puede guardar: lo que no tiene campo no "
        "existe.",
        "Decía mi nombre 16 veces en 20 respuestas. Con reglas de estilo y un filtro en código bajó "
        "a 0.",
    ),
    Phase(
        5, "Web y navegador", "v0.22.0 – hoy · 20 – 24 nov 2026",
        (
            Item("v0.22.0", "Nova en la web: FastAPI en Vercel, detrás de una contraseña"),
            Item("21 nov", "Servidor web separado en rutas, ajustes, sesión y adaptador"),
            Item("23 nov", "Extensión de Chrome y agente del navegador con Sonnet 5.5"),
            Item("23 nov", "Puente con la Mac; prepara el camino ante una necesidad"),
            Item("24 nov", "Se presenta sola ante un grupo"),
        ),
        "El mismo NovaServer corre en dos anfitriones y ServerFeatures decide qué se enciende. "
        "Aparece un segundo agente con su propio modelo; la extensión ejecuta sus acciones y aplica "
        "las reglas de seguridad.",
        "El agente fallaba al quinto paso con error 400: recortar el historial rompía la firma del "
        "razonamiento. Ahora el historial solo crece.",
    ),
)
PHASE_ACCENTS = (SKY, LILAC, CREAM, BLUE, SKY)


def add_line(slide: Slide, x1: float, y1: float, x2: float, y2: float, tone: str = BORDER, width: float = 1.25) -> None:
    """Dibuja una línea recta sin puntas.

    Args:
        slide: Diapositiva.
        x1: Inicio horizontal, en pulgadas.
        y1: Inicio vertical, en pulgadas.
        x2: Fin horizontal, en pulgadas.
        y2: Fin vertical, en pulgadas.
        tone: Color.
        width: Grosor, en puntos.
    """
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color(tone)
    line.line.width = Pt(width)


def add_viewpoint(slide: Slide, text: str) -> None:
    """Escribe bajo el título qué inquietud responde la vista, como pide ISO/IEC/IEEE 42010.

    Args:
        slide: Diapositiva.
        text: Vista e inquietud.
    """
    add_text(slide, MARGIN, 1.4, CONTENT_WIDTH, 0.3, text, 12, MUTED, font=LABEL_FONT)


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


def build_context(deck: Presentation) -> None:
    """Vista de contexto: Nova y los sistemas con los que habla.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de contexto", "Nova y los sistemas que la rodean")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 1 · Inquietud: ¿con quién habla y qué datos cruzan el límite?")
    add_node(slide, 0.6, 3.25, 2.5, 1.1, "Carlos", "habla, escribe y se deja ver", SKY)
    add_card(slide, 4.6, 2.9, 3.3, 1.8, PANEL_STRONG, BLUE)
    add_text(slide, 4.6, 3.15, 3.3, 0.5, "Nova", 26, CREAM, True, align=PP_ALIGN.CENTER)
    add_text(
        slide, 4.8, 3.8, 2.9, 0.8, "servidor, interfaz, ventana de escritorio y extensión", 11.5, MUTED,
        align=PP_ALIGN.CENTER,
    )
    add_arrow(slide, 3.1, 3.8, 4.6, 3.8, both=True)
    add_text(slide, 3.1, 3.45, 1.5, 0.25, "voz · texto", 9.5, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    externals = (
        Item("Claude · Anthropic", "texto del turno, contexto y fotos pedidas"),
        Item("ElevenLabs", "solo el texto que va a decir"),
        Item("Turso", "réplica de la base de memoria"),
        Item("Gmail · SMTP", "reportes, solo a Carlos"),
    )
    for index, external in enumerate(externals):
        top = 1.95 + index * 1.08
        add_node(slide, 9.6, top, 3.13, 0.93, external.title, external.body, CREAM)
        add_arrow(slide, 7.9, 3.8, 9.6, top + 0.46)
    add_node(slide, 4.6, 1.85, 3.3, 0.8, "Chrome y páginas web", "lo que lee es información, no órdenes", LILAC)
    add_arrow(slide, 6.25, 2.9, 6.25, 2.65, LILAC, both=True)
    add_node(slide, 4.6, 4.95, 3.3, 0.8, "macOS", "micrófono, cámara, captura y tecleo", LILAC)
    add_arrow(slide, 6.25, 4.7, 6.25, 4.95, LILAC, both=True)
    add_card(slide, 0.6, 5.0, 3.6, 1.45, PANEL)
    add_text(
        slide, 0.8, 5.0, 3.2, 1.45,
        "Límite de confianza: solo el servidor conoce las claves, y no salen ni el audio, ni el video, "
        "ni las huellas.",
        12, TEXT, anchor=MSO_ANCHOR.MIDDLE,
    )


def build_components(deck: Presentation) -> None:
    """Vista de componentes: capas del servidor.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de componentes", "El servidor por capas")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 3 · Inquietud: ¿qué responsabilidad tiene cada módulo y de quién depende?")
    layers = (
        Item("Transporte", "server.py (aiohttp) · web/app.py (FastAPI) · socket_adapter · session"),
        Item("Orquestación", "AgentManager · BrowserAgent · ReportService · DesktopWriter · WebSearchService · PresentationService"),
        Item("Tubería de respuesta", "EmotionTagFilter · NameFilter · ChunkingService · SpeechPipeline"),
        Item("Contexto y memoria", "MemoryService · MemoryStore · VectorIndex · EmotionalState · VisualMemory · FaceIdentity · VoiceIdentity"),
        Item("Periferia", "LLMService · TTSService · ListeningService · SoundEventService · mac_desktop"),
    )
    width = 10.2
    for index, layer in enumerate(layers):
        top = 1.9 + index * 0.9
        add_card(slide, MARGIN, top, width, 0.78, PANEL_STRONG if index % 2 == 0 else PANEL)
        add_text(slide, MARGIN + 0.2, top, 2.4, 0.78, layer.title.upper(), 11, LILAC, font=LABEL_FONT, anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, MARGIN + 2.7, top, width - 2.9, 0.78, layer.body, 12.5, TEXT, anchor=MSO_ANCHOR.MIDDLE)
        if index < len(layers) - 1:
            add_arrow(slide, MARGIN + 1.2, top + 0.78, MARGIN + 1.2, top + 0.9)
    add_card(slide, 11.0, 1.9, 1.733, 4.38, PANEL, BLUE)
    add_text(
        slide, 11.1, 1.9, 1.533, 4.38, "schemas.py\n\n106 modelos Pydantic\n\ntransversal a todas las capas",
        12, CREAM, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide, MARGIN, 6.5, CONTENT_WIDTH, 0.3,
        "Las dependencias van hacia abajo: la orquestación recibe funciones para enviar, y no conoce el WebSocket.",
        12, MUTED,
    )


def build_sequence(deck: Presentation) -> None:
    """Vista dinámica: secuencia de un turno por voz.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista dinámica", "Secuencia de un turno por voz")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿en qué orden colaboran las piezas y dónde se va el tiempo?")
    lifelines = (("Carlos", 1.6), ("Interfaz", 4.1), ("Servidor", 6.67), ("Claude", 9.25), ("ElevenLabs", 11.75))
    for name, center in lifelines:
        add_node(slide, center - 0.95, 1.85, 1.9, 0.5, name, accent=CREAM if name == "Servidor" else SKY)
        add_line(slide, center, 2.35, center, 6.55)
    messages = (
        (0, 2, '"Oye Nova…" · Vosk despierta, Whisper transcribe'),
        (2, 1, "heard"),
        (2, 3, "contexto y recuerdos"),
        (3, 2, "texto en streaming"),
        (2, 1, "emotion · token"),
        (2, 4, "oración completa"),
        (4, 2, "MP3"),
        (2, 1, "audio binario, en orden"),
        (1, 0, "voz y animación"),
    )
    for index, (source, target, label) in enumerate(messages):
        y = 2.85 + index * 0.44
        x1, x2 = lifelines[source][1], lifelines[target][1]
        add_arrow(slide, x1, y, x2, y, LILAC if x2 < x1 else BLUE)
        add_text(
            slide, min(x1, x2), y - 0.24, abs(x2 - x1), 0.22, label, 9.5, TEXT, font=LABEL_FONT,
            align=PP_ALIGN.CENTER,
        )
    add_text(
        slide, MARGIN, 6.7, CONTENT_WIDTH, 0.3,
        "Los pasos de Claude y ElevenLabs se traslapan: la voz de la primera oración sale mientras Claude sigue escribiendo.",
        11.5, MUTED,
    )


def build_data(deck: Presentation) -> None:
    """Vista de datos: qué se guarda y dónde.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de datos", "Una fuente de la verdad y sus derivados")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿qué se guarda, dónde vive y qué puede salir de la Mac?")
    add_table(
        slide,
        Row("Almacén", "Qué guarda", "Regla"),
        (
            Row("SQLite · messages", "Historial de la conversación", "Fuente de la verdad"),
            Row("SQLite · memories", "Recuerdos con importancia y emoción", "Se extraen al cerrar cada turno"),
            Row("SQLite · mood", "Estado de ánimo", "Persiste y se desvanece con el tiempo"),
            Row("SQLite · visual_observations", "Observaciones con campos fijos", "Nunca fotos"),
            Row("SQLite · api_usage", "Tokens, búsquedas y caracteres de voz", "Por propósito de cada llamada"),
            Row("Qdrant y Obsidian", "Vectores, y notas para leer la memoria", "Derivados: se reconstruyen"),
            Row("Turso", "Réplica de la base", "Cada 30 s; la web usa otra base"),
            Row("Archivos locales", "Huellas de cara y de voz", "Fuera de la base: no suben a la nube"),
        ),
        widths=(3.7, 4.6, 4.033), top=1.85, row_height=0.54,
    )


def build_deployment(deck: Presentation) -> None:
    """Vista de despliegue: dónde corre cada pieza.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de despliegue", "Un núcleo, tres anfitriones")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿en qué máquina corre cada pieza y cómo se conectan?")
    nodes = (
        Item("MacBook", "Electron: ventana flotante\n\nserver.py con aiohttp en 127.0.0.1:8787\n\nModelos locales: Vosk, Whisper, InsightFace\n\ndata/: SQLite, Qdrant, huellas"),
        Item("Chrome", "Extensión Manifest V3\n\nPanel lateral: la interfaz de React\n\nService worker: ejecuta las acciones del navegador\n\nID fijo por su llave pública"),
        Item("Vercel", "Función de Python: web/app.py con FastAPI\n\nInterfaz compilada como estático\n\nCopia de la base en /tmp\n\nCorta la conexión a los 300 s"),
    )
    width, gap = 3.45, 0.89
    for index, node in enumerate(nodes):
        left = MARGIN + index * (width + gap)
        add_card(slide, left, 1.9, width, 3.75, PANEL_STRONG if index == 1 else PANEL)
        add_text(slide, left + 0.2, 2.05, width - 0.4, 0.35, node.title, 17, (SKY, LILAC, CREAM)[index], True)
        add_text(slide, left + 0.2, 2.55, width - 0.4, 3.0, node.body, 12, TEXT)
    add_arrow(slide, MARGIN + width, 3.6, MARGIN + width + gap, 3.6, both=True)
    add_text(slide, MARGIN + width, 3.0, gap, 0.5, "ws local\n/browser", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_arrow(slide, MARGIN + 2 * width + gap, 3.6, MARGIN + 2 * (width + gap), 3.6, both=True)
    add_text(slide, MARGIN + 2 * width + gap, 3.0, gap, 0.5, "wss\n+ token", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_card(slide, MARGIN, 5.85, CONTENT_WIDTH, 0.85, PANEL_STRONG)
    add_text(
        slide, MARGIN + 0.3, 5.85, CONTENT_WIDTH - 0.6, 0.85,
        "ServerFeatures decide qué se enciende: micrófono, escritorio, caras, búsqueda por significado y "
        "Obsidian solo existen en la Mac.",
        13, TEXT, anchor=MSO_ANCHOR.MIDDLE,
    )


def build_quality(deck: Presentation) -> None:
    """Atributos de calidad según ISO/IEC 25010.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Calidad del producto · ISO/IEC 25010", "Cada atributo con su táctica y su evidencia")
    add_table(
        slide,
        Row("Característica", "Táctica de arquitectura", "Evidencia"),
        (
            Row("Eficiencia de desempeño", "Streaming, sin razonamiento previo, voz en paralelo", "Primera palabra en 0.96 a 1.9 s"),
            Row("Seguridad", "Reglas delicadas en código; orígenes y tokens verificados", "Otra extensión recibe 403"),
            Row("Fiabilidad", "Reconexión, cancelación de turnos y tiempos límite", "Reconecta en 1.5 s; abandona a los 90 s"),
            Row("Mantenibilidad", "Un servicio por responsabilidad y contratos con Pydantic", "106 modelos validados"),
            Row("Flexibilidad", "Un núcleo con ServerFeatures", "Mac, web, Chrome y consola"),
            Row("Compatibilidad", "Un solo protocolo por WebSocket", "La misma interfaz en tres clientes"),
            Row("Capacidad de interacción", "Voz, emociones visibles y palabra de activación", "10 de 10 llamadas detectadas"),
            Row("Adecuación funcional", "Capacidades como herramientas con esquema", "16 de 16 decisiones de búsqueda"),
        ),
        widths=(3.3, 5.2, 3.933), top=1.7, row_height=0.58,
    )


def build_failures(deck: Presentation) -> None:
    """Documentación al fallo: causa raíz, corrección y estado.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Documentación al fallo", "Cada fallo con su causa raíz y su estado")
    add_table(
        slide,
        Row("Fallo", "Causa raíz", "Corrección · estado"),
        (
            Row("Tardaba 10 s en hablar", "El modelo razonaba antes de la primera palabra", "Modelo sin razonamiento · Cerrado"),
            Row("Inventaba precios", "Decidía buscar con una etiqueta de texto", "Búsqueda como herramienta · Cerrado"),
            Row('"Oye Nova" se activaba sola', "La gramática solo tenía la frase exacta", "Palabras parecidas · Cerrado"),
            Row("El navegador moría al quinto paso", "Recortar el historial rompía la firma del razonamiento", "Historial que solo crece · Cerrado"),
            Row("Dos copias, una memoria", "Mac y web numeran sus mensajes por separado", "Bases separadas · Mitigado"),
            Row("No reconocía mi voz", "La huella se parecía cada vez menos", "Reconocimiento apagado · Abierto"),
            Row("El servidor de la Mac se cae", "Electron no vuelve a conectarse solo", "Hay que reabrir la ventana · Abierto"),
        ),
        widths=(3.6, 4.7, 4.133), top=1.7, row_height=0.6,
    )
    add_text(
        slide, MARGIN, 6.45, CONTENT_WIDTH, 0.4,
        "Cada fallo queda en el changelog con su causa y su prueba, y los que cambian la historia, en la bitácora.",
        12, MUTED,
    )


def build_architecture(deck: Presentation) -> None:
    """Diagrama general de piezas y conexiones.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de contenedores", "El servidor es el único que tiene las claves")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 2 · Inquietud: ¿qué procesos existen y por dónde se comunican?")

    # Oído: corre completo dentro de la Mac.
    add_node(slide, 0.6, 1.8, 2.3, 0.8, "Micrófono", "sounddevice · 16 kHz")
    add_node(slide, 0.6, 3.0, 2.3, 0.8, "Vosk", 'solo detecta "Oye Nova"')
    add_node(slide, 0.6, 4.2, 2.3, 0.8, "Whisper", "transcribe en la Mac")
    add_arrow(slide, 1.75, 2.6, 1.75, 3.0)
    add_arrow(slide, 1.75, 3.8, 1.75, 4.2)

    # Lo que se ve.
    add_node(slide, 3.5, 1.8, 2.5, 1.0, "Interfaz React", "Canvas, Web Audio, MediaPipe, three.js", LILAC)
    add_node(slide, 3.5, 3.1, 2.5, 0.8, "Electron", "ventana flotante · IPC", LILAC)
    add_node(slide, 3.5, 4.2, 2.5, 0.8, "Extensión de Chrome", "panel y service worker", LILAC)
    add_arrow(slide, 4.75, 3.1, 4.75, 2.8, LILAC)

    # Servidor.
    add_card(slide, 6.75, 1.8, 2.85, 3.2, PANEL_STRONG, BLUE)
    add_text(slide, 6.95, 1.92, 2.5, 0.3, "Servidor · NovaServer", 14, CREAM, True)
    add_text(slide, 6.95, 2.24, 2.5, 0.3, "aiohttp en la Mac · FastAPI en Vercel", 10, MUTED)
    add_text(
        slide, 6.95, 2.68, 2.5, 2.3,
        "AgentManager\nFiltros de emoción y nombre\nChunkingService\nSpeechPipeline\nBrowserAgent\n"
        "MemoryService\nUsageService",
        12, TEXT, spacing=1.2,
    )
    add_arrow(slide, 2.9, 4.6, 3.3, 5.25)
    add_arrow(slide, 3.3, 5.25, 6.95, 5.25)
    add_arrow(slide, 6.95, 5.25, 6.95, 5.0)
    add_arrow(slide, 6.0, 2.3, 6.75, 2.3, both=True)
    add_text(slide, 6.0, 2.0, 0.75, 0.25, "/ws", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_arrow(slide, 6.0, 4.6, 6.75, 4.6, both=True)
    add_text(slide, 5.95, 4.3, 0.85, 0.25, "/browser", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)

    # Servicios externos.
    add_node(slide, 10.35, 1.8, 2.38, 0.9, "Claude Haiku 5.5", "conversación y memoria", CREAM)
    add_node(slide, 10.35, 2.95, 2.38, 0.9, "Claude Sonnet 5.5", "navegador y reportes", CREAM)
    add_node(slide, 10.35, 4.1, 2.38, 0.9, "ElevenLabs", "voz, frase por frase", CREAM)
    for y in (2.25, 3.4, 4.55):
        add_arrow(slide, 9.6, y, 10.35, y, both=True)

    # Lo que guarda y lo que toca.
    add_text(slide, 0.6, 5.5, 4, 0.25, "MEMORIA Y SISTEMA", 10, LILAC, font=LABEL_FONT)
    add_node(slide, 0.6, 5.85, 2.75, 0.85, "SQLite", "fuente de la verdad", SKY, PANEL)
    add_node(slide, 3.75, 5.85, 2.0, 0.85, "Turso", "copia cada 30 s", SKY, PANEL)
    add_node(slide, 6.1, 5.85, 2.0, 0.85, "Qdrant", "busca por significado", SKY, PANEL)
    add_node(slide, 8.4, 5.85, 2.0, 0.85, "Obsidian", "bóveda para leerla", SKY, PANEL)
    add_node(slide, 10.7, 5.85, 2.03, 0.85, "macOS", "captura y tecleo", SKY, PANEL)
    add_arrow(slide, 3.35, 6.28, 3.75, 6.28, both=True)


def build_protocol(deck: Presentation) -> None:
    """Mensajes del WebSocket.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Interfaces y contratos", "Todo viaja por un solo WebSocket")
    column = 5.85
    add_card(slide, MARGIN, 1.75, column, 4.25)
    add_text(slide, MARGIN + 0.25, 1.92, 5, 0.3, "LA INTERFAZ MANDA", 11, LILAC, font=LABEL_FONT)
    add_text(
        slide, MARGIN + 0.25, 2.35, 1.9, 3.5,
        "chat\nphoto\nbrowser_result\nauth\ngesture\ninterrupt\nmic_gate\nbrain · usage",
        14, SKY, font=LABEL_FONT, spacing=1.62,
    )
    add_text(
        slide, MARGIN + 2.3, 2.35, 3.4, 3.5,
        "Un mensaje escrito\nLa foto que pidió el servidor\nQué pasó en el navegador\nToken de la extensión\n"
        "Gesto de la mano\nCortarla mientras habla\nMicrófono\nDatos de cada vista",
        14.5, TEXT, spacing=1.5,
    )
    right = MARGIN + column + 0.433
    add_card(slide, right, 1.75, column, 4.25)
    add_text(slide, right + 0.25, 1.92, 5, 0.3, "EL SERVIDOR MANDA", 11, LILAC, font=LABEL_FONT)
    add_text(
        slide, right + 0.25, 2.35, 2.1, 3.5,
        "token\nemotion\nbinario\nphoto_request\nbrowser_action\nmove\nrecall · brain\ndone · error",
        14, CREAM, font=LABEL_FONT, spacing=1.62,
    )
    add_text(
        slide, right + 2.45, 2.35, 3.25, 3.5,
        "Texto, conforme llega\nMezcla de emociones\nEl MP3 de cada frase\nPide una foto\n"
        "Pide una acción a Chrome\nA dónde volar\nRecuerdos encendidos\nFin del turno",
        14.5, TEXT, spacing=1.5,
    )
    add_text(
        slide, MARGIN, 6.2, CONTENT_WIDTH, 0.7,
        "Contrato: 26 eventos del servidor y 14 peticiones del cliente, cada uno un modelo de Pydantic "
        "en una unión discriminada por el campo type. La voz viaja como binario. Lo que no valida, "
        "se rechaza.",
        12.5, MUTED,
    )


def build_decisions(deck: Presentation) -> None:
    """Decisiones de diseño y su motivo.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Registro de decisiones · ADR", "Qué se eligió, contra qué y por qué")
    add_table(
        slide,
        Row("Decisión", "En lugar de", "Motivo"),
        (
            Row("ADR-01 · Haiku 5.5 sin razonamiento", "Modelos que razonan", "En una plática en vivo importa empezar a hablar pronto"),
            Row("ADR-02 · Herramientas para buscar y mirar", "Etiquetas de texto", "Las etiquetas fallaban: inventaba el precio del dólar"),
            Row("ADR-03 · SQLite como fuente de la verdad", "Solo base de vectores", "Qdrant y Obsidian se pueden borrar y reconstruir"),
            Row("ADR-04 · Vosk y Whisper en la Mac", "Un servicio de pago", "Sin costo y sin mandar audio a internet"),
            Row("ADR-05 · Emoción como etiqueta del modelo", "Analizar el texto después", "La emoción llega antes que las palabras"),
            Row("ADR-06 · Redactor aparte para teclear", "Darle la captura a Nova", "Un texto en pantalla no puede darle órdenes a Nova"),
            Row("ADR-07 · Reglas delicadas en código", "Confiar en el prompt", "Una instrucción se puede ignorar; el código, no"),
            Row("ADR-08 · Electron", "Tauri", "Sin instalar Rust y con el mismo Chromium ya probado"),
        ),
        widths=(4.6, 2.8, 4.933), top=1.7, row_height=0.58,
    )


def build_closing(deck: Presentation) -> None:
    """Cierre.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck)
    # El recorte trae el fondo del recuadro "DETALLE": el panel de atrás lo continúa.
    add_card(slide, 5.12, 0.85, 3.1, 2.4, "0C1131")
    slide.shapes.add_picture(crop(CROP_HEAD), Inches(5.42), Inches(1.0), width=Inches(2.5))
    add_text(slide, 1.5, 3.5, 10.333, 1.0, '"Oye Nova"', 60, TEXT, True, TITLE_FONT, PP_ALIGN.CENTER)
    add_text(
        slide, 2.5, 4.75, 8.333, 0.8,
        "Carlos se queda a resolver sus dudas.", 22, SKY, align=PP_ALIGN.CENTER,
    )
    add_text(
        slide, 2.5, 6.3, 8.333, 0.3, "README.md · docs/Funcionamiento de Nova.md · CHANGELOG.md", 11, MUTED,
        font=LABEL_FONT, align=PP_ALIGN.CENTER,
    )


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
