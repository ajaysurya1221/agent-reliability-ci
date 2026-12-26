"""Put the path of the results in the place of {out} in a command."""

from __future__ import annotations

import re
import shlex
from collections.abc import Sequence
from pathlib import PurePath

OUT = "{out}"
_PLAIN = re.compile(r"[\w@%+=:,./-]+")  # a shell takes these as they are
_SHELLS = {"sh", "ash", "bash", "dash", "ksh", "zsh"}
_TAKES_A_VALUE = re.compile(r"[-+][A-Za-z]*[oO][A-Za-z]*|--rcfile|--init-file")
# The parts of a shell script that are easy to tell apart: '...', "...", a backslash with its
# character, ${...}, a comment and plain text. Left out is all that can hide where a quote begins or
# ends, such as a here-document, a backtick, $'...' and quotes inside "$(...)" or ${...}. A # behind
# other text is not always a comment, as in [[ $a =~ [^ #] ]], so no quote may follow it.
_NAME = r"""\$\{(?!out\})[^'"`\\${}]+\}"""
_OUTPUT = r"""\$\((?![^)]*\bcase\b)(?:[^'"`\\$(){}\#<]|\$(?![({'"]))*\)"""
_CLEAR = re.compile(
    rf"""'[^']*'
    | "(?:[^"\\`$] | \\(?!\{{out\}})[\s\S] | {_NAME} | {_OUTPUT} | \$(?![({{]|\\\n))*"
    | \\(?!\{{out\}}|\n)[\s\S]\#* | \\\n(?!\#)
    | {_NAME} | \$(?![{{']|\\\n)
    | (?:^|\n)[ \t]*\#[^\n]* | (?<=[ \t])\#[^'"`\\<\n]*(?=\n|$) | (?<=[^\s;&|()<>])\#
    | \n | [^'"`\\$\#<{{\n]+ | \{{(?!out\}}) | <(?!<|\\\n)""",
    re.VERBOSE,
)


def fill_out(words: Sequence[str], path: str) -> list[str]:
    """The arguments to start. In a shell script the path gets quotes, or a space would split it."""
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
    """Each {out} gets the path with the quotes that its place needs. From the first place on where
    only a shell can tell what is quoted, it gets the bare path."""
    if _PLAIN.fullmatch(path):
        return script.replace(OUT, path)
    filled: list[str] = []
    index = 0
    while index < len(script):
        if script.startswith(OUT, index):
            text, value = OUT, shlex.quote(path)
        elif part := _CLEAR.match(script, index):
            text, value = part[0], path
            if text.startswith("'"):
                value = path.replace("'", "'\\''")
            elif text.startswith('"'):
                value = re.sub(r'([$`"\\])', r"\\\1", path)
        else:
            break
        filled.append(text.replace(OUT, value))
        index += len(text)
    return "".join(filled) + script[index:].replace(OUT, path)
