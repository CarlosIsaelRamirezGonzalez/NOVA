"""Los diagramas de los reportes: Mermaid dibujado como imagen en la Mac con mermaid-cli.

Los clientes de correo no muestran Mermaid ni SVG, así que cada diagrama se dibuja como PNG. Si
Mermaid rechaza uno, Claude Haiku lo corrige una vez; si aun así falla, se deja como texto.
"""

import asyncio
import re
import tempfile
import traceback
from email.utils import make_msgid
from pathlib import Path

from anthropic import AsyncAnthropic

from services.agents.claude_api import ApiMessage, OutputConfig
from services.agents.llms_service import claude_usage
from services.context.usage_service import UsageService
from services.schemas import ReportDiagram

MERMAID_CLI = Path(__file__).resolve().parents[2] / "tools" / "mermaid" / "node_modules" / ".bin" / "mmdc"
MERMAID_TIMEOUT_SECONDS = 90
MERMAID_BLOCK = re.compile(r"```mermaid[ \t]*\n(.*?)```", re.DOTALL)
# Si Mermaid rechaza un diagrama, un modelo barato lo corrige una vez con el mensaje de error.
REPAIR_MODEL = "claude-haiku-5-5"
REPAIR_MAX_TOKENS = 4000
REPAIR_PROMPT = """Fix this Mermaid diagram so mermaid-cli 12 can render it. Keep its meaning and labels.
Reply with only the corrected Mermaid code, without code fences or comments.

Error:
{error}

Diagram:
{source}"""
CODE_FENCE = re.compile(r"^```(?:mermaid)?\s*|\s*```$")


class DiagramDrawer:
    """Dibuja los diagramas Mermaid de un reporte y los cambia por sus imágenes."""

    def __init__(self, client: AsyncAnthropic, usage: UsageService | None = None) -> None:
        """Prepara el dibujo.

        Args:
            client: Cliente de Claude, para corregir un diagrama que Mermaid rechace.
            usage: Registro de gastos; sin él, no se lleva la cuenta.
        """
        self.client = client
        self.usage = usage

    @property
    def available(self) -> bool:
        """Indica si mermaid-cli está instalado en este equipo.

        Returns:
            Si existe `tools/mermaid/node_modules/.bin/mmdc`. Ejemplo: `False` si no se instaló.

        """
        return MERMAID_CLI.exists()


    async def draw_all(self, body: str) -> tuple[list[ReportDiagram], str]:
        """Dibuja cada diagrama Mermaid y lo cambia por su imagen.

        Si un diagrama no se puede dibujar, se deja su texto: el reporte sale igual.

        Args:
            body: Reporte en Markdown. Ejemplo:
                `"# Resumen\\n\\n```mermaid\\ngraph TD\\n  A[Idea] --> B[Prototipo]\\n```"`.

        Returns:
            Las imágenes y el Markdown que ya las muestra.
        """
        diagrams: list[ReportDiagram] = []
        parts: list[str] = []
        position = 0
        for match in MERMAID_BLOCK.finditer(body):
            parts.append(body[position : match.start()])
            position = match.end()
            png = await self._draw(match.group(1)) if self.available else None
            if png is None:
                parts.append(f"_(Diagrama sin dibujar)_\n\n```\n{match.group(1)}```")
                continue
            content_id = make_msgid(domain="nova.local")
            diagrams.append(ReportDiagram(content_id=content_id, png=png))
            parts.append(f'\n<img src="cid:{content_id[1:-1]}" alt="Diagrama" style="max-width:100%;">\n')
        parts.append(body[position:])
        return diagrams, "".join(parts)

    async def _draw(self, source: str) -> bytes | None:
        """Dibuja un diagrama; si Mermaid lo rechaza, lo corrige una vez y lo intenta de nuevo.

        Args:
            source: Texto del diagrama. Ejemplo: `"graph TD\\n  A[Idea] --> B[Prototipo]\\n"`.

        Returns:
            La imagen, o `None` si no se pudo. Ejemplo: `b"\\x89PNG\\r\\n\\x1a\\n..."`.
        """
        png, error = await self._render(source)
        if png is not None or not error:
            return png
        try:
            response = await self.client.messages.create(
                model=REPAIR_MODEL,
                max_tokens=REPAIR_MAX_TOKENS,
                output_config=OutputConfig(effort="low").api(),
                messages=[ApiMessage(role="user", content=REPAIR_PROMPT.format(error=error, source=source)).api()],
            )
        except Exception:
            traceback.print_exc()
            return None
        if self.usage:
            self.usage.record_claude("report", claude_usage(response.usage), REPAIR_MODEL)
        fixed = "".join(block.text for block in response.content if block.type == "text").strip()
        fixed = CODE_FENCE.sub("", fixed).strip()
        if not fixed:
            return None
        png, _ = await self._render(fixed + "\n")
        print(f"[Report] diagram repaired: {png is not None}", flush=True)
        return png

    @staticmethod
    async def _render(source: str) -> tuple[bytes | None, str]:
        """Dibuja un diagrama Mermaid en PNG con mermaid-cli, dentro de la Mac.

        Args:
            source: Texto del diagrama. Ejemplo: `"graph TD\\n  A[Idea] --> B[Prototipo]\\n"`.

        Returns:
            La imagen, o `None` si falló, y el error de Mermaid si lo hubo.

        """
        with tempfile.TemporaryDirectory(prefix="nova-diagram-") as folder:
            source_path = Path(folder) / "diagram.mmd"
            image_path = Path(folder) / "diagram.png"
            source_path.write_text(source, encoding="utf-8")
            process = await asyncio.create_subprocess_exec(
                str(MERMAID_CLI),
                "--input", str(source_path),
                "--output", str(image_path),
                "--backgroundColor", "white",
                "--scale", "2",
                "--quiet",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, errors = await asyncio.wait_for(process.communicate(), MERMAID_TIMEOUT_SECONDS)
            except TimeoutError:
                process.kill()
                print("[Report] diagram timed out", flush=True)
                return None, ""
            if process.returncode != 0 or not image_path.exists():
                error = errors.decode(errors="replace")[:600]
                print(f"[Report] diagram failed: {error[:200]}", flush=True)
                return None, error
            return image_path.read_bytes(), ""
