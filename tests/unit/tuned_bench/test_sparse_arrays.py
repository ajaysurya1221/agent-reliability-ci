"""Reproducibility, pairing, thinning and installed gate checks on synthetic fixtures."""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from bench import sparse_arrays as sa
from bench.tuned.archive import digest, write
from bench.tuned.worlds import Round
from bench.tuned_history import History


class TestDesign(TestCase):
    def test_independent_design_seeds_and_counts(self) -> None:
        streams = {sa.seed(stage, d) for stage in ("dev", "confirm") for d in sa.DESIGNS}
        self.assertEqual(len(streams), 16)
        for d in sa.DESIGNS:
            expected = sha256(f"arci-sparse-1|confirm|{d.name}".encode()).hexdigest()
            self.assertEqual(sa.seed("confirm", d), expected)
        self.assertEqual([sa.reps("dev", c) for c in sa.CONDITIONS], [8000] * 4)
        self.assertEqual(
            [sa.reps("confirm", c) for c in sa.CONDITIONS], [20000, 20000, 10000, 5000]
        )
        with self.assertRaises(ValueError):
            sa.seed("confirm", sa.Design("other", 100, 2))
        with self.assertRaises(ValueError):
            sa.seed("other", sa.DESIGNS[0])
        with self.assertRaises(ValueError):
            sa.reps("confirm", "other")

    def test_refuse_overwrite_or_unknown_settings(self) -> None:
        with TemporaryDirectory() as folder:
            out = Path(folder)
            with self.assertRaises(FileExistsError):
                sa.generate("dev", out, 1)
            with self.assertRaises(ValueError):
                sa.generate("other", out, 1)
            with self.assertRaises(ValueError):
                sa.generate("dev", out, 0)

    def test_archive_hashes_and_stage(self) -> None:
        with TemporaryDirectory() as folder:
            out = Path(folder)
            rows: dict[str, object] = {}
            for d in sa.DESIGNS:
                for c in sa.CONDITIONS:
                    name = f"{d.name}-{c}"
                    path = out / f"{name}.npz"
                    path.write_bytes(name.encode("ascii"))
                    rows[name] = dict(
                        seed_sha256=sa.seed("confirm", d),
                        verified_full=3,
                        reps=sa.reps("confirm", c),
                        file_sha256=digest(path),
                    )
            write(
                out / "manifest.json",
                dict(
                    version=sa.VERSION,
                    stage="confirm",
                    comparator=sa.COMPARATOR,
                    horizon=sa.HORIZON,
                    historical_commit=sa.COMMIT,
                    input_inventory_sha256=sa.DIGEST,
                    packages=dict(agentstats="0.14.0"),
                    scenarios=rows,
                ),
            )
            self.assertEqual(sa.verify(out, "confirm"), 440000)
            with self.assertRaisesRegex(ValueError, "unexpected benchmark"):
                sa.verify(out, "dev")
            (out / "oa-tool-n100-m2-boundary.npz").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "checksum"):
                sa.verify(out, "confirm")


@skipUnless(find_spec("agentstats"), "requires isolated validator")
class TestResampling(TestCase):
    def test_cutoffs_and_whole_round_swaps(self) -> None:
        np = import_module("numpy")
        table = np.array([[1, 0], [1, 1], [0, 1], [1, 1]], dtype=bool)
        # Uniforms for archived round, swap, shock, first and second task.
        u = np.array([[[0, 0.5, 0.2, 0, 0.2], [0.5, 1, 0, 0.4, 0.39], [0, 0, 0, 0.1, 0]]])
        expected = {
            "unchanged": [[1, 1], [1, 1], [1, 0]],
            "loss_2m": [[0, 1], [1, 1], [0, 0]],
            "boundary": [[0, 1], [1, 1], [1, 0]],
            "incident": [[1, 1], [1, 0], [0, 0]],
        }
        for c, want in expected.items():
            old, new = sa.labels(table, u, 0.2, c)
            self.assertEqual(old.tolist(), [[[1, 0], [0, 1], [1, 1]]])
            self.assertEqual(new.tolist(), [want])
        with self.assertRaises(ValueError):
            sa.labels(table, u, 1.1, "boundary")

    def test_scalar_oracle_and_midpoint_audit(self) -> None:
        np = import_module("numpy")
        d = sa.DESIGNS[0]
        panel = History(
            list(map(str, range(100))),
            [Round("01" * 50, "0011" * 25), Round("1" * 100, "0" * 100)],
        )
        item = d, panel
        flip = float(2 * d.margin / panel.pass_rate)
        with (
            TemporaryDirectory() as folder,
            patch.object(sa, "reps", return_value=7),
            patch.object(sa, "_BUCKET", 4),
        ):
            out = Path(folder)
            rows = sa.generate_design(item, stage="dev", out=out)
            self.assertEqual(sa.audit_design(item, stage="dev", out=out, count=2), 8)
            for c in sa.CONDITIONS:
                stream = np.random.default_rng(int(sa.seed("dev", d), 16))
                name = f"{d.name}-{c}"
                fingerprint = bytearray()
                with np.load(out / f"{name}.npz", allow_pickle=False) as data:
                    losses, gains, totals = (
                        data[k] for k in ("losses", "gains", "baseline_successes")
                    )
                    self.assertEqual(losses.shape, (7, sa.HORIZON))
                    self.assertEqual(losses.dtype, np.uint8)
                    self.assertEqual(data["comparator"].dtype, np.int8)
                    for i in range(7):
                        for r in range(sa.HORIZON):
                            old, new = panel.rounds[int(stream.random() * len(panel.rounds))]
                            if stream.random() < 0.5:
                                old, new = new, old
                            incident = stream.random() < 0.2
                            rate = {
                                "incident": 0.4 if incident else 0.0,
                                "boundary": flip / 2,
                                "loss_2m": flip,
                                "unchanged": 0.0,
                            }[c]
                            pairs = []
                            for a, b in zip(old, new, strict=True):
                                u = stream.random()
                                pairs.append(int(a) + 2 * int(b) * int(u >= rate))
                            fingerprint.extend(pairs)
                            self.assertEqual(losses[i, r], pairs.count(1))
                            self.assertEqual(gains[i, r], pairs.count(2))
                            self.assertEqual(totals[i, r], old.count("1"))
                    self.assertEqual(rows[name]["draw_sha256"], sha256(fingerprint).hexdigest())
