"""Lo que se reconoce en código: despedidas, permiso de escribir y olvidar mi cara."""

import pytest

from services.agents.turn.intents import FACE_FORGET, WRITE_REQUEST, is_farewell


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("gracias, ya es todo", True),
        ("ya me voy", True),
        ("buenas noches nova", True),
        ("me voy a bañar", False),
        ("no es todo", False),
        ("es todo lo que tengo", False),
        ("vete a dormir", False),
    ],
)
def test_farewell(text: str, expected: bool) -> None:
    """Solo una despedida corta oculta a Nova; "me voy a bañar" no es despedirse.

    Args:
        text: Lo que dije. Ejemplo: `"ya me voy"`.
        expected: Si debe contar como despedida. Ejemplo: `True`.
    """
    assert is_farewell(text) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("escríbele a Mia que llego a las cinco", True),
        ("respóndele que sí", True),
        ("pon que voy en camino", True),
        ("mándale un mensaje a Ana", True),
        ("pon música", False),
        ("ya acabé el proyecto", False),
        ("termina de explicarme", False),
    ],
)
def test_write_permission(text: str, expected: bool) -> None:
    """Escribir en otra app solo se ofrece si el mensaje pide escribir algo.

    Args:
        text: Lo que dije. Ejemplo: `"respóndele que sí"`.
        expected: Si se ofrece la herramienta. Ejemplo: `False` para `"pon música"`.
    """
    assert bool(WRITE_REQUEST.search(text)) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("olvida mi cara", True),
        ("olvídate de mi cara", True),
        ("olvida lo que te dije de mi cara de cansado", False),
    ],
)
def test_face_forget(text: str, expected: bool) -> None:
    """La huella de mi cara solo se borra si pido olvidar la cara misma.

    Args:
        text: Lo que dije. Ejemplo: `"olvida mi cara"`.
        expected: Si se borra la huella. Ejemplo: `True`.
    """
    assert bool(FACE_FORGET.search(text)) is expected
