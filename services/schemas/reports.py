"""Los reportes por correo: lo que escribe Claude y sus diagramas."""
from pydantic import BaseModel, Field


class ReportDraft(BaseModel):
    """Reporte ya escrito por Claude, antes de convertirlo en correo.

    Attributes:
        subject: Asunto del correo.
        markdown: Cuerpo en Markdown; los diagramas van en bloques ```mermaid.
        sources: Enlaces que Claude citó al investigar.
    """

    subject: str
    markdown: str
    sources: list[str] = Field(default_factory=list)


class ReportDiagram(BaseModel):
    """Un diagrama ya dibujado como imagen para el correo.

    Attributes:
        content_id: Identificador con el que el HTML del correo lo muestra.
        png: Imagen en PNG.
    """

    content_id: str
    png: bytes
