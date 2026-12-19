"""Authenticate the optional offline source verifier without network or a dataset checkout."""

from __future__ import annotations

import gzip
import hashlib
import json

import pytest

from research.audit import upstream


def test_receipt_populations() -> None:
    doc = json.loads(upstream.RECEIPT.read_bytes())
    assert doc["revision"] == upstream.REVISION
    assert doc["inventory"] == upstream.INVENTORY
    assert doc["csv_fields"] == 18
    assert doc["grade_and_timeout_matches"] == 32803
    assert (
        doc["uncompressed_sha256"]
        == hashlib.sha256(gzip.decompress(upstream.SOURCE.read_bytes())).hexdigest()
    )
    for k, n, nonzero in (("raw", 32803, 4759), ("selected", 32040, 4646)):
        costs = doc["cost_fields"][k]
        assert costs["nonzero"] == nonzero
        assert costs["zero_exported_as_blank"] == 197
        assert sum(costs.values()) == n


def test_pinned_blob_framing() -> None:
    key = hashlib.sha1(b"blob 3\0abc", usedforsecurity=False).hexdigest().encode()
    path = ["job", "file"]
    frame = key + b" blob 3\nabc\n"
    batch = [(key, path)]
    assert list(upstream.unpack(batch, frame)) == [(path, b"abc")]
    for invalid in (frame + b"x", frame[:-1], frame.replace(b"abc", b"def"), key + b" missing\n"):
        with pytest.raises(ValueError):
            list(upstream.unpack(batch, invalid))


def test_inventory_refuses_missing_data_and_links() -> None:
    suffix = b" blob " + b"0" * 40 + b"\t" + upstream.ROOT.encode() + b"x/y/z/result.json\0"
    with pytest.raises(ValueError, match="incomplete"):
        upstream.inventory(b"100644" + suffix)
    with pytest.raises(ValueError, match="file type"):
        upstream.inventory(b"120000" + suffix)
