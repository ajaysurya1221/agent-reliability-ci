"""Exact instants in the Claude plugin eval timestamp grammar."""

import re
from datetime import datetime
from decimal import Decimal
from fractions import Fraction

_TIMESTAMP = re.compile(
    r"(?P<local>[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:[.,](?P<fraction>[0-9]+))?"
    r"(?:[Zz]|(?P<sign>[+-])(?P<hours>[01][0-9]|2[0-3]):(?P<minutes>[0-5][0-9])"
    r"(?::(?P<seconds>[0-5][0-9]))?)"
)


def parsed_timestamp(value: str) -> Fraction:
    match = _TIMESTAMP.fullmatch(value)
    if match is None:
        raise ValueError("expected full date-time with UTC offset")
    local = datetime.fromisoformat(match["local"])
    seconds = ((local.toordinal() * 24 + local.hour) * 60 + local.minute) * 60 + local.second
    if match["sign"]:
        offset = (int(match["hours"]) * 60 + int(match["minutes"])) * 60 + int(
            match["seconds"] or 0
        )
        seconds += offset if match["sign"] == "-" else -offset
    return seconds + Fraction(Decimal("0." + (match["fraction"] or "0")))
