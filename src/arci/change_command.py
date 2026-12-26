"""Put the path of the results in the place of {out} in a command."""

from __future__ import annotations

import re
import shlex
from collections.abc import Sequence
from pathlib import PurePath

OUT = "{out}"
_PLAIN = re.compile(r"[\w@%+=:,./-]+")  # a shell takes these as they are
_SHELLS = {"sh", "ash", "bash", "dash", "ksh", "zsh"}


def fill_out(words: Sequence[str], path: str) -> list[str]:
    """The arguments to start. In a shell script the path gets quotes, or a space would split it."""
    script = _shell_script(words)
    return [
        _fill_script(word, path) if index == script else word.replace(OUT, path)
        for index, word in enumerate(words)
    ]


def _shell_script(words: Sequence[str]) -> int | None:
    """The place of SCRIPT in sh -c SCRIPT, also behind env, uv run or docker run."""
    shell = command = False
    for index, word in enumerate(words):
        if not shell:
            shell = PurePath(word).name in _SHELLS
        elif word.startswith(("-", "+")):
            command = command or re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", word) is not None
        elif command:
            return index
        elif re.fullmatch(r"[-+][A-Za-z]*[oO]", words[index - 1]) is None:
            shell = PurePath(word).name in _SHELLS  # the last one was the name of something else
    return None


def _fill_script(script: str, path: str) -> str:
    """Each {out} gets the path in the way that its place in the script needs."""
    filled: list[str] = []
    quote = ""
    index = 0
    while index < len(script):
        char = script[index]
        if script.startswith(OUT, index):
            if quote == "'":
                filled.append(path.replace("'", "'\\''"))
            elif quote == '"':
                filled.append(re.sub(r'([$`"\\])', r"\\\1", path))
            else:
                filled.append(path if _PLAIN.fullmatch(path) else shlex.quote(path))
            index += len(OUT)
            continue
        if char == "\\" and quote != "'" and not script.startswith(OUT, index + 1):
            filled.append(script[index : index + 2])
            index += 2
            continue
        if char == quote:
            quote = ""
        elif not quote and char in "'\"":
            quote = char
        filled.append(char)
        index += 1
    return "".join(filled)
