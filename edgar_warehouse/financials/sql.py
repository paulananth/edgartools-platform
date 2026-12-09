"""SQL text shared by the line items and the measures: literals, inline rows, and
a query run as counted steps."""

from __future__ import annotations

from edgar_warehouse.silver_writer.derived import lit, query, steered, values  # noqa: F401  (shared with the declared builds)


def annual(start: str, end: str) -> str:
    """A period of 364-371 days, counting its first and last day: a year (ticket 35)."""
    return f"{end} - {start} + 1 BETWEEN 364 AND 371"


def fiscal_year(end: str) -> str:
    """Compustat FYEAR of a period's end: an end in January to May is the previous year's (ticket 35)."""
    return (f"CAST(CASE WHEN extract(month FROM {end}) >= 6 THEN extract(year FROM {end})\n"
            f"                         ELSE extract(year FROM {end}) - 1 END AS bigint)")
