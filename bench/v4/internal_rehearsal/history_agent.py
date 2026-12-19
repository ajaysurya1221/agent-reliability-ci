"""Persistent, stateless fixture process. One response is one simulated launch."""

import sys


def respond(revision: int) -> bytes:
    if revision == -1:
        return b"!"  # Injected command failure
    # Fixed transitions include ties, cold-start truncation and prolonged uncertainty.
    cycle = revision % 32
    count = (75, 74, 72, 70, 68, 60)[cycle] if cycle < 6 else 75
    return bytes(65 + (i * 7 + 3) % 26 if (i * 37) % 100 < count else 63 for i in range(100))


if __name__ == "__main__":
    for position, command in enumerate(sys.stdin.buffer, 1):
        ordinal, version = map(int, command.split())
        if ordinal != position or not -1 <= version <= 1000:
            raise ValueError("invalid synthetic command")
        sys.stdout.buffer.write(command.rstrip() + b" " + respond(version) + b"\n")
        sys.stdout.buffer.flush()
