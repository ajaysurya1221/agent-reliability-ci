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
# character, ${...}, a comment and plain text. Left out is all that can hide where a quote begins or
# ends, such as a here-document, a backtick, $'...' and quotes inside "$(...)" or ${...}. A # behind
# other text is not always a comment, as in [[ $a =~ [^ #] ]], so no quote may follow it.
_NAME = r"""\$\{[^'"`\\${}]+\}"""
_OUTPUT = r"""\$\((?![^)]*\bcase\b)(?:[^'"`\\$(){}\#<]|\$(?![({'"]))*\)"""
_CLEAR = re.compile(
    rf"""'[^']*'
    | "(?:[^"\\`$] | \\[\s\S] | {_NAME} | {_OUTPUT} | \$(?![({{]|\\\n))*"
    | \\[^\n]\#* | \\\n(?!\#)
    | {_NAME} | \$(?![{{']|\\\n)
    | (?:^|\n)[ \t]*\#[^\n]* | (?<=[ \t])\#[^'"`\\<\n]*(?=\n|$) | (?<=[^\s;&|()<>])\#
    | \n | [^'"`\\$\#<{{\n]+ | \{{ | <(?!<|\\\n)""",
    re.VERBOSE,
)
_VARIABLE = re.compile(r"(?:^|[\s;&|()])\w+\+?=$")  # as in OUT={out}, for use later in the script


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

    In all other scripts it goes in as it is. Quotes around some of several {out} would be worse
    than none: a part of the results could go to another file, and the rest would look complete.
    """
    place = script.find(OUT)
    simple = script.count(OUT) == 1 and not _VARIABLE.search(script[:place])
    if simple and _SPECIAL.search(path):
        index = 0
        while index < place and (part := _CLEAR.match(script, index)):
            index = part.end()
        if index == place:
            path = shlex.quote(path)
    return script.replace(OUT, path)
