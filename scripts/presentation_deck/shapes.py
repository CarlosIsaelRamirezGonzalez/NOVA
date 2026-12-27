"""Cómo se dibuja cada pieza de una diapositiva: texto, tarjetas, flechas, nodos, tablas y líneas."""

from io import BytesIO

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.slide import Slide
from pptx.util import Inches, Pt

from presentation_deck.style import (
    BACKGROUND,
    BLUE,
    BODY_FONT,
    BORDER,
    CHARACTER_SHEET,
    CONTENT_WIDTH,
    LABEL_FONT,
    LILAC,
    MARGIN,
    MUTED,
    PANEL,
    PANEL_STRONG,
    SKY,
    SLIDE_WIDTH,
    TEXT,
    TITLE_FONT,
    Item,
    Row,
)


def color(value: str) -> RGBColor:
    """Convierte un color hexadecimal al tipo de python-pptx.

    Args:
        value: Color como `RRGGBB`. Ejemplo: `"5844CA"`.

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
        left: Distancia al borde izquierdo, en pulgadas. Ejemplo: `0.6`.
        top: Distancia al borde superior, en pulgadas. Ejemplo: `0.78`.
        width: Ancho, en pulgadas. Ejemplo: `12.133`.
        height: Alto, en pulgadas. Ejemplo: `0.7`.
        content: Texto. Ejemplo: `"Nova y los sistemas que la rodean"`.
        size: Tamaño de letra, en puntos. Ejemplo: `30`.
        tone: Color del texto. Ejemplo: `"ECEEFF"`.
        bold: Si va en negritas. Ejemplo: `True` en los títulos.
        font: Tipografía. Ejemplo: `"Helvetica Neue"`.
        align: Alineación horizontal.
        anchor: Alineación vertical.
        spacing: Interlineado. Ejemplo: `1.08`.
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
        left: Distancia al borde izquierdo, en pulgadas. Ejemplo: `4.6`.
        top: Distancia al borde superior, en pulgadas. Ejemplo: `2.9`.
        width: Ancho, en pulgadas. Ejemplo: `3.3`.
        height: Alto, en pulgadas. Ejemplo: `1.8`.
        fill: Color de fondo. Ejemplo: `"151C4A"`.
        line: Color del borde; `None` lo quita. Ejemplo: `"6077F7"`.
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
        x1: Inicio horizontal, en pulgadas. Ejemplo: `3.1`.
        y1: Inicio vertical, en pulgadas. Ejemplo: `3.8`.
        x2: Fin horizontal, en pulgadas. Ejemplo: `4.6`.
        y2: Fin vertical, en pulgadas. Ejemplo: `3.8`.
        tone: Color. Ejemplo: `"CA83F9"`.
        both: Si lleva punta en los dos extremos. Ejemplo: `True` si el dato va y viene.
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
        end = line.makeelement(qn(tag))
        for attribute, value in (("type", "triangle"), ("w", "med"), ("len", "med")):
            end.set(attribute, value)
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
        left: Distancia al borde izquierdo, en pulgadas. Ejemplo: `0.6`.
        top: Distancia al borde superior, en pulgadas. Ejemplo: `1.8`.
        width: Ancho, en pulgadas. Ejemplo: `2.3`.
        height: Alto, en pulgadas. Ejemplo: `0.8`.
        title: Nombre de la pieza. Ejemplo: `"Micrófono"`.
        detail: Qué hace. Ejemplo: `"sounddevice · 16 kHz"`.
        accent: Color del título. Ejemplo: `"A7CDFE"`.
        fill: Color de fondo. Ejemplo: `"151C4A"`.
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
        label: Sección, en letra de máquina sobre el título. Ejemplo:
            `"Arquitectura · Vista de contexto"`.
        title: Título de la diapositiva. Ejemplo: `"Nova y los sistemas que la rodean"`.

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
        columns: Tarjetas por renglón. Ejemplo: `3`.
        top: Dónde empieza la cuadrícula, en pulgadas. Ejemplo: `1.9`.
        height: Alto de cada tarjeta, en pulgadas. Ejemplo: `2.2`.
        gap: Separación entre tarjetas, en pulgadas. Ejemplo: `0.25`.
        title_size: Tamaño del título de cada tarjeta. Ejemplo: `15`.
        body_size: Tamaño de la explicación. Ejemplo: `12`.
        accents: Colores de los títulos, que se van turnando. Ejemplo: `("A7CDFE", "CA83F9")`.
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
        top: Dónde empieza, en pulgadas. Ejemplo: `1.7`.
        row_height: Alto de cada renglón, en pulgadas. Ejemplo: `0.58`.
        size: Tamaño de letra. Ejemplo: `12`.
    """
    lefts = (MARGIN, MARGIN + widths[0], MARGIN + widths[0] + widths[1])
    for left, width, header in zip(lefts, widths, headers, strict=False):
        add_text(slide, left + 0.15, top, width - 0.3, 0.3, header.upper(), 10.5, LILAC, font=LABEL_FONT)
    y = top + 0.38
    for index, row in enumerate(rows):
        if index % 2 == 0:
            add_card(slide, MARGIN, y, CONTENT_WIDTH, row_height, PANEL, None)
        for position, (left, width, cell) in enumerate(zip(lefts, widths, row, strict=False)):
            add_text(
                slide, left + 0.15, y, width - 0.3, row_height, cell, size,
                SKY if position == 0 else TEXT, position == 0, anchor=MSO_ANCHOR.MIDDLE,
            )
        y += row_height


def add_line(slide: Slide, x1: float, y1: float, x2: float, y2: float, tone: str = BORDER, width: float = 1.25) -> None:
    """Dibuja una línea recta sin puntas.

    Args:
        slide: Diapositiva.
        x1: Inicio horizontal, en pulgadas. Ejemplo: `6.67`.
        y1: Inicio vertical, en pulgadas. Ejemplo: `2.35`.
        x2: Fin horizontal, en pulgadas. Ejemplo: `6.67`.
        y2: Fin vertical, en pulgadas. Ejemplo: `6.55`.
        tone: Color. Ejemplo: `"33288A"`.
        width: Grosor, en puntos. Ejemplo: `1.25`.
    """
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color(tone)
    line.line.width = Pt(width)


def add_viewpoint(slide: Slide, text: str) -> None:
    """Escribe bajo el título qué inquietud responde la vista, como pide ISO/IEC/IEEE 42010.

    Args:
        slide: Diapositiva.
        text: Vista e inquietud. Ejemplo:
            `"ISO 42010 · Inquietud: ¿en qué orden colaboran las piezas y dónde se va el tiempo?"`.
    """
    add_text(slide, MARGIN, 1.4, CONTENT_WIDTH, 0.3, text, 12, MUTED, font=LABEL_FONT)
