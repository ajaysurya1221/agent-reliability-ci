"""Primary array generation, checksum and isolation checks."""

from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from bench.tuned.archive import digest, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.confirm_arrays import (
    HORIZON,
    VERSION,
    generate,
    generate_cell,
    labels,
    seed,
    verify,
)
from bench.tuned.worlds import World, primary, reference


class TestStudyLimits(TestCase):
    def test_registered_streams_are_disjoint_and_pinned(self) -> None:
        seeds = {seed(stage, s) for stage in ("dev2", "confirm") for s in primary()}
        self.assertEqual(len(seeds), 24)
        for s in primary():
            expected = sha256(f"arci-bellman-1|confirm|{s.name}".encode()).hexdigest()
            self.assertEqual(seed("confirm", s), expected)
        with self.assertRaises(ValueError):
            seed("confirm", reference()[0])
        with self.assertRaises(ValueError):
            seed("dev", primary()[0])

    def test_no_short_confirmation_or_overwriting(self) -> None:
        with TemporaryDirectory() as folder:
            out = Path(folder) / "study"
            with self.assertRaises(ValueError):
                generate("confirm", out, 1, 1)
            self.assertFalse(out.exists())
            out.mkdir()
            with self.assertRaises(FileExistsError):
                generate("dev2", out, 1, 1)

    def test_wrong_stage_and_modified_files_are_detected(self) -> None:
        with TemporaryDirectory() as folder:
            out = Path(folder)
            rows: dict[str, object] = {}
            for s in primary():
                path = out / f"{s.name}.npz"
                path.write_bytes(b"checksum fixture")
                rows[s.name] = dict(
                    seed_sha256=seed("dev2", s), verified_full=1, reps=1, file_sha256=digest(path)
                )
            write(
                out / "manifest.json",
                dict(
                    version=VERSION,
                    stage="dev2",
                    comparator=COMPARATOR,
                    horizon=HORIZON,
                    scenarios=rows,
                ),
            )
            self.assertEqual(verify(out, "dev2"), 12)
            with self.assertRaises(ValueError):
                verify(out, "confirm")
            (out / f"{primary()[0].name}.npz").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(out, "dev2")


@skipUnless(find_spec("agentstats"), "external agentstats validator only")
class TestPrimaryArrays(TestCase):
    def test_joint_distribution_boundaries(self) -> None:
        np = import_module("numpy")
        for s in primary():
            table = np.asarray(World(s).tables[0])
            u = np.vstack([np.zeros(s.tasks), table.T])
            before, after = labels(u, table)
            self.assertEqual(before.all(axis=1).tolist(), [True, True, False, False])
            self.assertEqual(after.all(axis=1).tolist(), [True, False, True, False])

    def test_saved_counts_against_scalar_reconstruction(self) -> None:
        np = import_module("numpy")
        s = primary()[0]
        with TemporaryDirectory() as folder:
            out = Path(folder)
            info = generate_cell(s, stage="dev2", out=out, reps=1)
            rng = np.random.default_rng(int(seed("dev2", s), 16))
            table = World(s).tables[0]
            buf = bytearray()
            with np.load(out / f"{s.name}.npz", allow_pickle=False) as data:
                self.assertEqual(data["comparator"].shape, (1,))
                self.assertEqual(data["comparator"].dtype, np.int8)
                self.assertIn(data["comparator"][0], (-1, 0, 1))
                for r in range(20):
                    pair = []
                    for both, p, either in table:
                        u = rng.random()
                        pair.append(int(u < p) + 2 * int(u < both or p <= u < either))
                    buf.extend(pair)
                    for key, expected in (
                        ("losses", pair.count(1)),
                        ("gains", pair.count(2)),
                        ("baseline_successes", pair.count(1) + pair.count(3)),
                    ):
                        self.assertEqual(data[key].shape, (1, 20))
                        self.assertEqual(data[key].dtype, np.uint8)
                        self.assertEqual(data[key][0, r], expected)
            self.assertEqual(sha256(buf).hexdigest(), info["draw_sha256"])
