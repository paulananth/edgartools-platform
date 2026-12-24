"""The ways a source writes a date, shared by the profiler and by drafting.

A text value in one of these is a date. ISO spellings come first; a two-digit year comes before the four-digit
one, so that `01/02/26` is never read as the year 26.
"""
import itertools

_DAYS = [
    "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d",
    "%d-%b-%y", "%d %b %y", "%m/%d/%y", "%d/%m/%y", "%m-%d-%y", "%d-%m-%y", "%d.%m.%y",
    "%d-%b-%Y", "%d %b %Y", "%d-%B-%Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y", "%Y-%b-%d",
    "%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y", "%m.%d.%Y", "%d.%m.%Y",
]
_TIMES = ["", " %H:%M:%S", " %H:%M", " %I:%M:%S %p", " %I:%M %p"]
# ISO dates with a time are typed by their shape, not from this list; eight digits are listed once, alone.
FORMATS = _DAYS + [day + time for day, time in itertools.product(_DAYS, _TIMES[1:])
                   if day not in ("%Y-%m-%d", "%Y%m%d")]
EIGHT_DIGITS = "%Y%m%d"  # a date only in a column named one; elsewhere a number or an identifier


def has_time(form: str) -> bool:
    return "%H" in form or "%I" in form


def two_digit_year(form: str) -> bool:
    return "%y" in form
