"""The additional window audit does not draw or read any scored outcomes."""

from typing import Any

import pytest

from bench.ledger_windows import chronology, windows


def test_late_window_exceeds_even_when_all_prefixes_pass() -> None:
    np: Any = pytest.importorskip("numpy")
    assert windows(np.array([[3] * 4 + [41, 41, 37, 21]], dtype=np.uint8)) == 60
    with pytest.raises(ValueError, match="window"):
        windows(np.array([[3] * 4 + [41] * 3], dtype=np.uint8))
    with pytest.raises(ValueError, match="empty-start"):
        windows(np.array([[21, 3]]))
    with pytest.raises(ValueError, match="charge"):
        windows(np.array([[3, 3, 20]]))


def test_first_unseen_error_is_a_cut_and_observed_error_cannot_earn() -> None:
    np: Any = pytest.importorskip("numpy")
    tape = np.zeros((2, 4, 5), dtype=np.uint8)
    tape[:, :, 0] = [41, 3, 21, 41]
    tape[:, :, 1] = [3, 3, 2, 0]
    order = np.array([[0, 1, 2, 3], [1, 2, 0, 3]])
    used, decisions = chronology(tape, order)
    assert used.tolist() == [[19, 3, 21, 19], [3, 19, 21, 19]]
    assert decisions.tolist() == [[1, 3, 2, 1], [3, 1, 1, 1]]
    assert windows(used) == 1
    order[1, 1] = 0
    with pytest.raises(ValueError, match="order"):
        chronology(tape, order)
