"""Put the path of the results in the place of {out} in a command."""

from __future__ import annotations

import re
import shlex
from collections.abc import Sequence
from pathlib import PurePath

OUT = "{out}"
_SPECIAL = re.compile(r"""[\s!"#$&'()*;<>?\[\\\]^`{|}~]""")  # what a shell does not take as it is
_SHELLS = {"sh", "ash", "bash", "dash", "ksh", "zsh"}
_TAKES_A_VALUE = re.compile(r"[-+][A-Za-z]*[oO][A-Za-z]*|--rcfile|--init-file")
# The parts of a shell script that are easy to tell apart: '...', "...", a backslash with its
# character, a comment and plain text. Left out is all that can hide where a quote begins or ends,
# such as a here-document, a backtick, $'...' and quotes inside "$(...)". A # behind other text is
# not always a comment, as in [[ a =~ [^ #] ]], so no quote may follow it.
_OUTPUT = r"""\$\((?![^)]*\bcase\b)(?:[^'"`\\$(){}\#<]|\$(?![({'"]))*\)"""
_CLEAR = re.compile(
    rf"""'[^']*'
    | "(?:[^"\\`$] | \\[\s\S] | {_OUTPUT} | \$(?![({{]|\\\n))*"
    | \\[^\n]\#* | \\\n(?!\#)
    | \$(?![{{']|\\\n)
    | (?:^|\n)[ \t]*\#[^\n]* | (?<=[ \t])\#[^'"`\\<\n]*(?=\n|$) | (?<=[^\s;&|()<>])\#
    | \n | [^'"`\\$\#<{{\n]+ | \{{ | <(?!<|\\\n)""",
    re.VERBOSE,
)
_VARIABLE = re.compile(r"\$[\w{@*]")
_ASSIGNED = re.compile(r"(?:^|[\s;&|()])\w+\+?=[^\s;&|()<>]*$")  # as in OUT={out} make eval


def fill_out(words: Sequence[str], path: str) -> list[str]:
    """The arguments to start. In a simple shell script the path gets quotes if it needs them."""
    script = _shell_script(words)
    return [
        _fill_script(word, path) if index == script else word.replace(OUT, path)
        for index, word in enumerate(words)
    ]


def _shell_script(words: Sequence[str]) -> int | None:
    """The place of SCRIPT in sh -c SCRIPT, also behind env, uv run or docker run."""
    shell = command = value = False
    for index, word in enumerate(words):
        if value:  # such as pipefail after -o
            value = False
        elif shell and word.startswith(("-", "+")):
            command = command or re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", word) is not None
            value = _TAKES_A_VALUE.fullmatch(word) is not None
        elif command:
            return index if re.search(r"[\s;&|<>()]", word) else None
        else:  # not in --tool bash or --tool=/bin/bash, where it can be a value of another program
            option = word.startswith("-") or (index > 0 and words[index - 1].startswith("-"))
            shell = PurePath(word).name in _SHELLS and not option
    return None


def _fill_script(script: str, path: str) -> str:
    """Quote the path if {out} stands once, as an argument or behind >, and surely not in quotes.

    In all other scripts it goes in as it is. If the path arrives whole in some places and in pieces
    in others, a part of the results goes to another file, and the rest looks complete. This happens
    with several {out}, and with a variable that holds the path and is not always in quotes.
    """
    place = script.find(OUT)
    simple = script.count(OUT) == 1 and not (
        _VARIABLE.search(script) or _ASSIGNED.search(script[:place])
    )
    if simple and _SPECIAL.search(path):
        index = 0
        while index < place and (part := _CLEAR.match(script, index)):
            index = part.end()
        if index == place:
            path = shlex.quote(path)
    return script.replace(OUT, path)


def quotes_hint(words: Sequence[str], path: str) -> str:
    """What to say if there are no results, and the path went into a shell script as it is."""
    index = _shell_script(words)
    if index is None or not _SPECIAL.search(path):
        return ""
    script = words[index]
    if OUT not in script or _fill_script(script, path) != script.replace(OUT, path):
        return ""
    return (
        ". The path of this folder holds a space or another character with a meaning for a shell. "
        'If the script does not have quotes around every "{out}", and around every variable that '
        "holds it, add them"
    )
