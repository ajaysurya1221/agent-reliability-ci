"""Compare parsed ISO timestamps without rounding their fractional seconds."""

import re
from datetime import datetime
from decimal import Decimal
from fractions import Fraction


def parsed_timestamp(value: str, *, require_offset: bool = False) -> tuple[bool, Fraction]:
    instant = datetime.fromisoformat(value)
    # fromisoformat validates the spelling but rounds down to microseconds. Retain the
    # full fractions of both the local second and the UTC offset when comparing instants.
    whole_seconds = (
        (instant.toordinal() * 24 + instant.hour) * 60 + instant.minute
    ) * 60 + instant.second
    offset = instant.utcoffset()
    seconds = Fraction(whole_seconds)
    if offset is not None:
        seconds -= int(offset.total_seconds())
    parts = re.fullmatch(
        r"(?:\d{4}-?(?:W\d{2}(?:-?\d)?|\d{2}-?\d{2}))."
        r"[\d:]+(?:[.,](?P<local>\d+))?"
        r"(?:(?P<sign>[+-])[\d:]+(?:[.,](?P<offset>\d+))?|Z)?",
        value,
        re.DOTALL,
    )
    if require_offset and (not parts or offset is None):
        raise ValueError("an unambiguous UTC offset is required")
    if parts:
        if digits := parts["local"]:
            seconds += Fraction(Decimal("0." + digits))
        if digits := parts["offset"]:
            fraction = Fraction(Decimal("0." + digits))
            seconds += fraction if parts["sign"] == "-" else -fraction
    return offset is not None, seconds
