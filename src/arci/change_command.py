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
# What a script holds that {out} is put into as it is, or that must not be read as a quote.
_IN_DOUBLE_QUOTES = re.compile(r"\\(?:\{out\}|[\s\S])|`(?:\\[\s\S]|[^`\\])*`")
_IN_CODE = re.compile(
    _IN_DOUBLE_QUOTES.pattern
    + r"""|'[^']*'|\$'(?:\\[\s\S]|[^'\\])*'"""
    + r"""|(?:^|(?<=[\s;&|()]))\#[^\n]*"""
    + r"""|<<<|<<(?P<tabs>-?)[ \t]*(?P<quote>['"\\]?)(?P<end>[\w.-]+)(?P=quote)?|\n"""
)
_CASE = re.compile(r"(?<![\w$./-])case\s(?=[^\n]*\sin\s)")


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
        elif not shell:
            shell = PurePath(word).name in _SHELLS
        elif word.startswith(("-", "+")):
            command = command or re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", word) is not None
            value = _TAKES_A_VALUE.fullmatch(word) is not None
        elif command:
            return index
        else:
            shell = PurePath(word).name in _SHELLS  # the last one was the name of something else
    return None


def _fill_script(script: str, path: str) -> str:
    """Each {out} gets the path in the way that its place in the script needs. In a here-document,
    in backticks and after a backslash it gets the bare path."""
    filled: list[str] = []
    closers: list[str] = []  # what ends each open part, the innermost last
    documents: list[re.Pattern[str]] = []  # the last lines of the here-documents to come
    index = 0
    while index < len(script):
        inner = next((closer for closer in reversed(closers) if closer != "}"), "")
        if script.startswith(OUT, index):
            if inner == '"':
                filled.append(re.sub(r'([$`"\\])', r"\\\1", path))
            else:
                filled.append(path if _PLAIN.fullmatch(path) else shlex.quote(path))
            index += len(OUT)
            continue
        if part := (_IN_DOUBLE_QUOTES if inner == '"' else _IN_CODE).match(script, index):
            text = part[0]
            if text == "\n" and documents:
                last = documents.pop(0).search(script, index + 1)
                text = script[index : last.end()] if last else text
            elif part.lastgroup == "end":
                before = r"^\t*" if part["tabs"] else "^"
                documents.append(re.compile(before + re.escape(part["end"]) + "$", re.M))
            index += len(text)
            single = text.startswith("'")
            filled.append(text.replace(OUT, path.replace("'", "'\\''") if single else path))
            continue
        opened = script[index : index + 2]
        if closers and script.startswith(closers[-1], index):
            closers.pop()
        elif opened in ("$(", "${") and not script.startswith(OUT, index + 1):
            closers.append(")" if opened == "$(" else "}")
            filled.append("$")
            index += 1
        elif script[index] == '"':
            closers.append('"')
        elif inner != '"' and script[index] == "(":
            closers.append(")")
        elif inner != '"' and _CASE.match(script, index):
            closers.append("esac")  # until then, a ) can be the end of a pattern
        filled.append(script[index])
        index += 1
    return "".join(filled)
