"""Revisa que el código de Python de Nova cumpla las reglas del proyecto.

Las reglas:

- Cada módulo, clase y función tiene docstring estilo Google, en español.
- Una función con parámetros los documenta en `Args:`; si devuelve algo, en `Returns:`; si produce
  valores uno por uno, en `Yields:`.
- Nada de diccionarios: ni `{...}`, ni `dict(...)`, ni anotaciones `dict[...]`. Se usan modelos de
  Pydantic, y si una librería exige un diccionario, se convierte el modelo justo ahí con
  `model_dump()`. Si la librería solo acepta un diccionario armado a mano, la línea lleva el
  comentario `# frontera:` con la razón.
- Ninguna función pasa de 50 líneas, sin contar su docstring, y ningún archivo de 400.
- Los nombres van en inglés, sin acentos ni eñes.

Uso: `.venv/bin/python scripts/check_code_rules.py`. Sale con código 1 si algo no cumple.
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_LINES = 400
MAX_FUNCTION_LINES = 50
# Marca una línea donde una librería solo acepta un diccionario.
BOUNDARY_MARK = "# frontera:"
# Carpetas que no son código del proyecto.
SKIPPED_FOLDERS = ("tmp/", ".venv/", "node_modules/")
# Palabras muy frecuentes de cada idioma: bastan para saber en cuál está escrito un docstring.
SPANISH_WORDS = frozenset(
    "de la el que en los las para con un una se por si lo su al del es no como más ya o y a".split()
)
ENGLISH_WORDS = frozenset("the and of to is for with an if this that it be are from or by on as".split())


class Violation(BaseModel):
    """Una regla que no se cumple.

    Attributes:
        path: Archivo, relativo a la raíz del proyecto.
        line: Línea donde está.
        rule: Qué regla no se cumple.
    """

    path: str
    line: int
    rule: str

    def __str__(self) -> str:
        """Lo describe como `archivo:línea regla`, para abrirlo desde la terminal.

        Returns:
            La descripción. Ejemplo:
                `"tests/helpers.py:212 usa un diccionario; usa un modelo de Pydantic"`.
        """
        return f"{self.path}:{self.line} {self.rule}"


def python_files() -> list[Path]:
    """Busca los archivos de Python del proyecto, con seguimiento en git o nuevos.

    Returns:
        Sus rutas. Ejemplo: `[Path(".../Nova/audio_manager.py"), Path(".../Nova/config.py")]`.
    """
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [ROOT / name for name in listed if not name.startswith(SKIPPED_FOLDERS) and (ROOT / name).exists()]


def is_spanish(text: str) -> bool:
    """Decide si un texto está en español, contando palabras frecuentes de cada idioma.

    Args:
        text: El docstring. Ejemplo: `"Revisa todas las reglas en un archivo."`.

    Returns:
        Si no parece estar en inglés. Ejemplo: `True` para el texto de arriba; `False` para
        `"Checks all the rules of a file and returns them."`.
    """
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    spanish = sum(word in SPANISH_WORDS for word in words)
    english = sum(word in ENGLISH_WORDS for word in words)
    return not (english >= 2 and english > spanish)


def own_nodes(function: ast.AST) -> list[ast.AST]:
    """Junta los nodos de una función sin entrar a las funciones o clases definidas dentro.

    Args:
        function: La función.

    Returns:
        Sus nodos propios.
    """
    found: list[ast.AST] = []
    pending = list(ast.iter_child_nodes(function))
    while pending:
        node = pending.pop()
        found.append(node)
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            pending.extend(ast.iter_child_nodes(node))
    return found


def is_exempt_from_sections(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Dice si a una función le basta un resumen: pruebas, fixtures y propiedades.

    Una prueba se explica con su nombre y su resumen; sus parámetros son fixtures de pytest.

    Args:
        function: La función.

    Returns:
        Si no necesita `Args:` ni `Returns:`. Ejemplo: `True` para
        `test_python_follows_the_rules` o una fixture.
    """
    decorators = [ast.unparse(decorator) for decorator in function.decorator_list]
    is_fixture = any(decorator.startswith(("pytest.fixture", "fixture")) for decorator in decorators)
    return function.name.startswith("test_") or is_fixture or "property" in decorators


def check_function(function: ast.FunctionDef | ast.AsyncFunctionDef, path: str) -> list[Violation]:
    """Revisa la documentación y el tamaño de una función.

    Args:
        function: La función.
        path: Su archivo. Ejemplo: `"tests/helpers.py"`.

    Returns:
        Las reglas que no cumple.
    """
    found: list[Violation] = []
    docstring = ast.get_docstring(function) or ""
    body = function.body[1:] if docstring else function.body
    if body and body[-1].end_lineno - body[0].lineno + 1 > MAX_FUNCTION_LINES:
        found.append(Violation(path=path, line=function.lineno, rule=f"`{function.name}` pasa de {MAX_FUNCTION_LINES} líneas"))
    if not docstring or is_exempt_from_sections(function):
        return found

    arguments = function.args
    names = [argument.arg for argument in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]]
    names += [argument.arg for argument in (arguments.vararg, arguments.kwarg) if argument]
    names = [name for name in names if name not in ("self", "cls")]
    args_section = docstring.split("Args:", 1)[1] if "Args:" in docstring else ""
    for name in names:
        if not re.search(rf"^\s*\*{{0,2}}{re.escape(name)}\b.*:", args_section, re.MULTILINE):
            found.append(Violation(path=path, line=function.lineno, rule=f"`{function.name}` no documenta `{name}` en Args"))

    nodes = own_nodes(function)
    if any(isinstance(node, (ast.Yield, ast.YieldFrom)) for node in nodes):
        if "Yields:" not in docstring:
            found.append(Violation(path=path, line=function.lineno, rule=f"`{function.name}` no tiene Yields"))
    elif function.name != "__init__":
        returns_value = any(
            isinstance(node, ast.Return) and node.value is not None and not (isinstance(node.value, ast.Constant) and node.value.value is None)
            for node in nodes
        )
        if returns_value and "Returns:" not in docstring:
            found.append(Violation(path=path, line=function.lineno, rule=f"`{function.name}` no tiene Returns"))
    return found


def check_file(file: Path) -> list[Violation]:
    """Revisa todas las reglas en un archivo.

    Args:
        file: El archivo. Ejemplo: `Path(".../Nova/scripts/check_code_rules.py")`.

    Returns:
        Las reglas que no cumple.
    """
    path = str(file.relative_to(ROOT))
    source = file.read_text()
    lines = source.splitlines()
    tree = ast.parse(source)
    found: list[Violation] = []
    if source.count("\n") > MAX_FILE_LINES:
        found.append(Violation(path=path, line=1, rule=f"el archivo pasa de {MAX_FILE_LINES} líneas"))
    if not ast.get_docstring(tree):
        found.append(Violation(path=path, line=1, rule="el módulo no tiene docstring"))

    for node in ast.walk(tree):
        # Documentación, en español.
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            docstring = ast.get_docstring(node)
            if not docstring:
                found.append(Violation(path=path, line=node.lineno, rule=f"`{node.name}` no tiene docstring"))
            elif not is_spanish(docstring):
                found.append(Violation(path=path, line=node.lineno, rule=f"el docstring de `{node.name}` no está en español"))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.extend(check_function(node, path))
        # Nada de diccionarios.
        is_dict = isinstance(node, (ast.Dict, ast.DictComp))
        is_dict_call = isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict"
        is_dict_type = isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in ("dict", "Dict")
        at_boundary = (is_dict or is_dict_call or is_dict_type) and BOUNDARY_MARK in lines[node.lineno - 1]
        if (is_dict or is_dict_call or is_dict_type) and not at_boundary:
            found.append(Violation(path=path, line=node.lineno, rule="usa un diccionario; usa un modelo de Pydantic"))
        # Nombres en inglés, sin acentos.
        name = getattr(node, "name", None) or getattr(node, "id", None) or getattr(node, "arg", None)
        if isinstance(name, str) and not name.isascii():
            found.append(Violation(path=path, line=node.lineno, rule=f"el nombre `{name}` no es ASCII"))
    return found


def main() -> int:
    """Revisa todo el código de Python y muestra lo que no cumple.

    Returns:
        0 si todo cumple, 1 si no. Ejemplo: `0`.
    """
    violations = [violation for file in python_files() for violation in check_file(file)]
    for violation in violations:
        print(violation)
    print(f"{len(violations)} incumplimientos en Python." if violations else "Todo el Python cumple las reglas.")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
