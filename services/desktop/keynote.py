"""Keynote: abrir la presentación de Nova a pantalla completa y pasar sus diapositivas."""

import subprocess
import time
from pathlib import Path

from services.desktop.macos_api import SESSION_EVENT_TAP, core_foundation, core_graphics

COMMAND_TIMEOUT_SECONDS = 10
# Abrir un archivo de PowerPoint en Keynote incluye convertirlo.
KEYNOTE_TIMEOUT_SECONDS = 30
# Lo que se espera, ya con Keynote al frente, a que termine de abrir el archivo.
KEYNOTE_IMPORT_SECONDS = 3.0
KEY_P = 35
KEY_DOWN_ARROW = 125
COMMAND_FLAG = 0x100000
OPTION_FLAG = 0x80000


def _run_keynote(script: str) -> bool:
    """Le da una orden a Keynote con AppleScript.

    La primera vez, macOS pregunta si Nova puede controlar Keynote.

    Args:
        script: Órdenes dentro de `tell application "Keynote"`.

    Returns:
        Si Keynote las ejecutó.
    """
    try:
        subprocess.run(
            ["osascript", "-e", f'tell application "Keynote"\n{script}\nend tell'],
            capture_output=True,
            timeout=KEYNOTE_TIMEOUT_SECONDS,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _post_key(key_code: int, flags: int = 0) -> None:
    """Presiona una tecla, con sus modificadores, en la app que esté al frente.

    Args:
        key_code: Código de la tecla en el teclado de la Mac.
        flags: Modificadores, como Comando u Opción.
    """
    for is_down in (True, False):
        event = core_graphics.CGEventCreateKeyboardEvent(None, key_code, is_down)
        core_graphics.CGEventSetFlags(event, flags)
        core_graphics.CGEventPost(SESSION_EVENT_TAP, event)
        core_foundation.CFRelease(event)


def _keynote_in_front() -> bool:
    """Revisa que Keynote sea la app al frente, para no mandar teclas a otra.

    Busca su nombre en lo que responde `lsappinfo`, porque el formato cambia entre versiones
    de macOS.

    Returns:
        Si Keynote está al frente.
    """
    try:
        front = subprocess.run(
            ["lsappinfo", "front"], capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SECONDS
        ).stdout.strip()
        info = subprocess.run(
            ["lsappinfo", "info", front], capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SECONDS
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "keynote" in info.lower()


def start_slideshow(deck: Path) -> bool:
    """Abre una presentación en Keynote y la pone a pantalla completa desde el inicio.

    Primero con AppleScript. Si macOS no le ha dado a Nova permiso de controlar Keynote, abre el
    archivo y presiona el atajo de reproducir, que solo necesita el permiso de Accesibilidad.

    Args:
        deck: Archivo de la presentación; Keynote también abre `.pptx`.

    Returns:
        Si quedó en modo presentación y se pueden pasar las diapositivas.
    """
    # La ruta va entre comillas de AppleScript: se escapan las que traiga.
    path = str(deck).replace("\\", "\\\\").replace('"', '\\"')
    if _run_keynote(
        f'activate\nset deck to open POSIX file "{path}"\ndelay 1\nstart deck from first slide of deck'
    ):
        print("[Slides] started with AppleScript", flush=True)
        return True
    try:
        subprocess.run(
            ["open", "-a", "Keynote", str(deck)], capture_output=True, timeout=COMMAND_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError):
        print("[Slides] Keynote did not open", flush=True)
        return False
    # Keynote tarda en convertir el archivo: se espera a que esté al frente y un poco más.
    deadline = time.monotonic() + KEYNOTE_TIMEOUT_SECONDS
    while time.monotonic() < deadline and not _keynote_in_front():
        time.sleep(0.5)
    if not _keynote_in_front():
        print("[Slides] Keynote is not in front", flush=True)
        return False
    time.sleep(KEYNOTE_IMPORT_SECONDS)
    _post_key(KEY_P, COMMAND_FLAG | OPTION_FLAG)
    print("[Slides] started with the keyboard shortcut", flush=True)
    return True


def next_slide() -> bool:
    """Pasa a la siguiente diapositiva de la presentación en curso.

    Returns:
        Si se le pidió a Keynote avanzar.
    """
    if _run_keynote("show next"):
        return True
    if not _keynote_in_front():
        print("[Slides] could not advance: Keynote is not in front", flush=True)
        return False
    _post_key(KEY_DOWN_ARROW)
    return True
