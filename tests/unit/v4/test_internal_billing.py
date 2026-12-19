"""Failure injection for the external-panel fixture journal."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from bench.v4.internal_rehearsal.billing import (
    INPUT,
    OUTPUT,
    PRICE,
    Book,
    Grade,
    Item,
    Launch,
    invoice,
)

START = Launch("natural_arci", "fixture", 1, "baseline")
ITEMS = tuple(Item(str(i), b"fixture") for i in range(100))
GRADES = (Grade("{}", "zero", False),) * 100


def write(path: Path) -> str:
    book = Book(path, "fixture")
    reservation = book.reserve(START, ITEMS)
    # A second reader sees the whole per-task ceiling before any synthetic reply.
    evidence = json.loads((path / "00001-debit.json").read_bytes())["value"]
    assert evidence["cumulative_reserved"] == book.reserved == PRICE * 100
    assert len(evidence["tasks"]) == 100 and evidence["last_ordinal"] == 100
    assert not (path / "00001-provider.json").exists()
    book.settle(reservation, GRADES)
    assert book.reserved == PRICE * 100
    assert book.gross > book.discount > 0
    assert book.close() == invoice(PRICE * 100, book.gross, book.discount)
    return book.anchor


def read(path: Path) -> str:
    book = Book(path, "fixture", replay=True)
    book.settle(book.reserve(START, ITEMS), GRADES)
    book.close()
    return book.anchor


def test_file_chain_and_tax(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    assert write(path) == read(path)
    bill = invoice(1000, 601, 100)
    assert bill.tax == 18 and bill.net == 719
    with pytest.raises(ValueError):
        invoice(1000, 600, 601)
    with pytest.raises(ValueError):
        invoice(1000, 1001, 0)
    with pytest.raises(FileExistsError):
        write(path)


@pytest.mark.parametrize("kind", ["debit", "provider", "invoice"])
def test_all_stages_reject_tamper(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "journal"
    write(path)
    item = path / f"00001-{kind}.json"
    original = json.loads(item.read_bytes())
    if kind == "debit":
        original["value"]["tasks"][0][1] = "other"
    elif kind == "provider":
        original["value"][0][-1] += 1
    else:
        original["value"]["tax"] = 0
    item.write_text(json.dumps(original, sort_keys=True, separators=(",", ":")) + "\n")
    with pytest.raises(ValueError, match="changed"):
        read(path)
    item.unlink()
    with pytest.raises(ValueError, match="missing"):
        read(path)


def test_missing_reply_poisons_book(tmp_path: Path) -> None:
    book = Book(tmp_path / "journal", "fixture")
    reservation = book.reserve(START, ITEMS)
    with pytest.raises(ValueError, match="unacknowledged"):
        book.reserve(replace(START, number=2), ITEMS)
    with pytest.raises(ValueError, match="incomplete"):
        book.close()
    with pytest.raises(ValueError, match="missing"):
        book.settle(reservation, GRADES[:-1])
    with pytest.raises(ValueError, match="closed"):
        book.settle(reservation, GRADES)
    assert book.reserved == PRICE * 100 and book.gross == 0


def test_reject_shifted_ordinal_and_wrong_arm(tmp_path: Path) -> None:
    book = Book(tmp_path / "journal", "fixture")
    with pytest.raises(ValueError):
        book.reserve(replace(START, number=2), ITEMS)
    with pytest.raises(ValueError):
        book.reserve(replace(START, arm="candidate"), ITEMS)
    with pytest.raises(ValueError):
        book.reserve(Launch("natural_k10", "fixture", 21, "baseline"), ITEMS)
    with pytest.raises(ValueError):
        book.reserve(Launch("natural_reference", "fixture", 41, "baseline"), ITEMS)
    book.settle(book.reserve(START, ITEMS), GRADES)
    with pytest.raises(ValueError, match="duplicate"):
        book.reserve(START, ITEMS)
    # Discovery and paired baseline use separate launch identities.
    later = book.reserve(replace(START, number=2), ITEMS)
    with pytest.raises(ValueError, match="stale"):
        book.settle(replace(later, digest="changed"), GRADES)


def test_duplicate_task_and_caps(tmp_path: Path) -> None:
    book = Book(tmp_path / "journal", "fixture")
    with pytest.raises(ValueError, match="duplicate"):
        book.reserve(START, (ITEMS[1], *ITEMS[1:]))
    with pytest.raises(ValueError, match="cap"):
        book.reserve(START, (Item("0", b"a" * (INPUT + 1)), *ITEMS[1:]))
    assert book.reserved == 0
    admission = book.reserve(START, ITEMS)
    with pytest.raises(ValueError, match="output"):
        book.settle(admission, (Grade("x" * (OUTPUT - 3), "snapshot", True), *GRADES[1:]))
    assert book.reserved == 100 * PRICE and book.gross == 0


def test_unexpected_files_and_changed_registration(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    write(path)
    with pytest.raises(ValueError, match="changed"):
        Book(path, "other", replay=True).reserve(START, ITEMS)
    (path / "additional").write_bytes(b"")
    with pytest.raises(ValueError, match="extra"):
        read(path)
