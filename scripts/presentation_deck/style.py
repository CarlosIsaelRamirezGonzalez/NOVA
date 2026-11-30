"""La paleta, las medidas y los recortes de la hoja del personaje que usa la presentación."""

from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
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
