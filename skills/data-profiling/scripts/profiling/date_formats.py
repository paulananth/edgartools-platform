"""The ways a source writes a date, and how a doubt about one is settled; shared by the profiler and drafting.

A text value in one of these is a date. ISO spellings come first; a two-digit year comes before the four-digit
one, so that `01/02/26` is never read as the year 26.
"""
import itertools
import re

_ISO = ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"]
EIGHT_DIGITS = "%Y%m%d"  # a date only in a column named one; elsewhere a number or an identifier
_DAYS = [
    *_ISO, EIGHT_DIGITS,
    "%d-%b-%y", "%d %b %y", "%m/%d/%y", "%d/%m/%y", "%m-%d-%y", "%d-%m-%y", "%d.%m.%y",
    "%d-%b-%Y", "%d %b %Y", "%d%b%Y", "%d-%B-%Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y",
    "%Y-%b-%d", "%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y", "%m.%d.%Y", "%d.%m.%Y",
]
_TIMES = [" %H:%M:%S", " %H:%M", " %I:%M:%S %p", " %I:%M %p", " %H:%M:%S.%f", " %H:%M:%S%z", "T%H:%M:%S"]
# An ISO date with a 24-hour time is typed by its shape (`ISO_TIME`), and eight digits are listed alone.
FORMATS = _DAYS + [day + time for day, time in itertools.product(_DAYS, _TIMES)
                   if day != EIGHT_DIGITS and not (day == "%Y-%m-%d" and "%p" not in time)]
ISO_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$")
STAND_INS = ["N/A", "n/a", "NA", "NONE", "None", "NULL", "null", "-", "--"]  # a filer's words for no date
# Three short numbers with dots or dashes are as often a code or a version number as a date.
_CODE_LIKE = re.compile(r"^%[dm]([-.])%[dm]\1%y")
_DATE_NAME = re.compile(r"(^|_)(date|datetime)(_|$)|_(on|at)$|(^|_)(period_end|period_start|ending_period|as_of)$")


def named_date(name: str) -> bool:
    return bool(_DATE_NAME.search(name)) and not name.startswith(("is_", "has_"))


def candidates(name: str) -> list[str]:
    """The formats a column of this name may be read in."""
    if named_date(name):
        return FORMATS
    return [f for f in FORMATS if f != EIGHT_DIGITS and not _CODE_LIKE.match(f)]


def real_year(year: int) -> bool:
    """A year that dates the data: not the 1900 or the 9999 a filer writes for no date."""
    return 1900 < year < 2100


def real_year_sql(text: str, form: str) -> str:
    return f"year(try_strptime({text}, '{form}')) BETWEEN 1901 AND 2099"


def declarable(form: str) -> bool:
    """Whether the reader takes this format: a day, a month, a year, and nothing it would drop."""
    bare = form.replace(".%f", "")
    specifiers = [part[0] for part in bare.split("%")[1:] if part]
    return (all(s in "YymbBdHIMSpz" for s in specifiers) and "d" in specifiers
            and any(s in "Yy" for s in specifiers) and any(s in "mbB" for s in specifiers))


def has_time(form: str) -> bool:
    return "%H" in form or "%I" in form


def order(form: str) -> str | None:
    """Whether a numeric format puts the day or the month first; None where the spelling cannot be misread."""
    if "%b" in form or "%B" in form or form.startswith("%Y"):
        return None
    return "DMY" if form.index("%d") < form.index("%m") else "MDY"


def _separator(form: str) -> str:
    return form[2:3]  # the character after the first of `%d` and `%m`


def settle(column: dict, others: list[dict]) -> tuple[list[str], str | None, str | None]:
    """The formats to read a date column with, how other dates decided it, and the question left, if any.

    A column is `{"formats": [...], "orders": [...], "years": (first, last)}`: the formats that read some value,
    the orders (`DMY`, `MDY`) under which every value is read, and the years read. `others` are the other date
    columns to take evidence from, nearest first: a list of the table's, then of the delivery's.
    """
    formats, how = column["formats"], []
    if any(order(f) for f in formats):
        choices = column["orders"]
        if not choices:
            return formats, None, "some values are day first and others month first: which does the source document?"
        if len(choices) > 1:
            # Only a date written with the same separator: `31.12.2025` says nothing about `01/02/2026`.
            mine = {_separator(f) for f in formats if order(f)}
            seen = {o["orders"][0] for o in others
                    if len(o["orders"]) == 1 and any(order(f) and _separator(f) in mine for f in o["formats"])}
            if len(seen) != 1:
                return formats, None, (f"every value reads day first and month first ({' or '.join(formats)}), and no "
                                       "other date settles it: which is meant?")
            choices = list(seen)
            how.append(f"{choices[0]} from another date")
        formats = [f for f in formats if order(f) in (None, choices[0])]
    if any("%y" in f for f in formats):
        years = [y for o in others if o["years"] and not any("%y" in f for f in o["formats"]) for y in o["years"]]
        # Dates half a century apart would hold either century.
        if (not years or max(years) - min(years) >= 50 or not column["years"]
                or column["years"][0] < min(years) - 5 or column["years"][1] > max(years) + 5):
            return formats, None, "the year has two digits and no other date settles the century: which is meant?"
        how.append("century from the other dates")
    return formats, ", ".join(how) or None, None
