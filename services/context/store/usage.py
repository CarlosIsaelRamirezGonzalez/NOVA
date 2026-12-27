"""Lo que cuesta cada llamada a las APIs, para la vista de gastos."""

from services.context.store.database import Database, serialized
from services.schemas import UsageDayRow, UsageRecord


class UsageTable(Database):
    """El gasto de cada llamada."""

    @serialized
    def add_usage(self, record: UsageRecord) -> None:
        """Guarda lo que gastó una llamada a una API.

        Args:
            record: Registro de la llamada.
        """
        with self.connection:
            self.connection.execute(
                "INSERT INTO api_usage (purpose, input_tokens, output_tokens, searches, credits, "
                "cost_usd, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record.purpose,
                    record.input_tokens,
                    record.output_tokens,
                    record.searches,
                    record.credits,
                    record.cost_usd,
                    self.clock(),
                ),
            )

    @serialized
    def usage_by_day(self, first_day: str) -> list[UsageDayRow]:
        """Suma el gasto por día y servicio.

        Args:
            first_day: Primer día que se incluye, en formato `YYYY-MM-DD`. Ejemplo:
                `"2026-11-28"`.

        Returns:
            Una fila por cada día y servicio que tuvieron gasto.
        """
        rows = self.connection.execute(
            "SELECT date(created_at, 'unixepoch', 'localtime') AS day, purpose, COUNT(*), "
            "SUM(input_tokens), SUM(output_tokens), SUM(searches), SUM(credits), SUM(cost_usd) "
            "FROM api_usage WHERE day >= ? GROUP BY day, purpose",
            (first_day,),
        ).fetchall()
        return [
            UsageDayRow(
                day=row[0],
                purpose=row[1],
                calls=row[2],
                input_tokens=row[3],
                output_tokens=row[4],
                searches=row[5],
                credits=row[6],
                cost_usd=row[7],
            )
            for row in rows
        ]
