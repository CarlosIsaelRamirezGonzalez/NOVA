"""Las últimas diapositivas: calidad, decisiones, fallos documentados y cierre."""

from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from presentation_deck.shapes import add_card, add_table, add_text, crop, new_slide
from presentation_deck.style import (
    CONTENT_WIDTH,
    CROP_HEAD,
    LABEL_FONT,
    MARGIN,
    MUTED,
    SKY,
    TEXT,
    TITLE_FONT,
    Row,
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
