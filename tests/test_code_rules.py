"""Las reglas del código se cumplen en todo el proyecto: Python, TypeScript y JavaScript.

Corren los mismos validadores que se usan a mano, para que un cambio que rompa una regla falle aquí
y no se note hasta revisarlo.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TS_CHECKER = ROOT / "tools" / "code-rules"


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Corre un validador desde la raíz del proyecto.

    Args:
        command: El comando y sus argumentos. Ejemplo:
            `[".../Nova/.venv/bin/python", "scripts/check_code_rules.py"]`.

    Returns:
        El resultado, con lo que imprimió.
    """
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)


def test_python_follows_the_rules() -> None:
    """Todo el Python tiene docstrings en español, usa Pydantic y respeta los largos."""
    result = run([sys.executable, "scripts/check_code_rules.py"])
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(
    shutil.which("node") is None or not (TS_CHECKER / "node_modules").exists(),
    reason="Falta Node o `npm --prefix tools/code-rules install`",
)
def test_typescript_and_javascript_follow_the_rules() -> None:
    """Todo el TypeScript y JavaScript tiene TSDoc en español y respeta los largos."""
    result = run(["node", str(TS_CHECKER / "check-rules.mjs")])
    assert result.returncode == 0, result.stdout + result.stderr
