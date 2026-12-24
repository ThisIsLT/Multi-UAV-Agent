"""Regression cases for physical ownership, uninterrupted follows and depth."""
import csv
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import zstandard as zstd

from audit import read_depth
from evaluate import pack, score


class EvaluationCheck(unittest.TestCase):
    def test_delta_depth(self):
        depth = np.array([[0, 65535], [127, 99]], np.uint16)
        delta = np.diff(depth, axis=1, prepend=np.zeros((2, 1), np.uint16))
        raw = zstd.ZstdCompressor().compress(delta.astype("<u2", copy=False))
        np.testing.assert_array_equal(depth, read_depth(raw, 2))

    def session(self, active):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            root = out / "evaluation"
            root.mkdir()
            data = dict(max_frames=len(active), count=2, hz=2.5, case="moving")
            actors = [
                dict(id=1, kind="person", label="ped_red_hat", target=True),
                dict(id=2, kind="vehicle", label="fire_engine", target=False),
            ]
            (root / "actors.json").write_text(pack(actors))
            (out / "config.json").write_text(pack(data))
            with (root / "poses.jsonl").open("w") as truth, (out / "frames.jsonl").open("w") as frames:
                for k, owners in enumerate(active):
                    t = k / 2.5
                    pos = [t, 0.0, 0.0]
                    truth.write(pack(dict(t=t, poses=[pos, [100.0, 0.0, 100.0]])) + "\n")
                    planes = []
                    for i in range(2):
                        key = i + 1
                        visible = i in owners
                        obs = dict(key="ped_red_hat", kind="person", pos=pos, track=key, confidence=0.99)
                        planes.append(
                            dict(
                                i=i,
                                pos=[t + i * 6, 24, 0],
                                skill="follow" if visible else "search",
                                focus=pos if visible else None,
                                track=key if visible else None,
                                box=[0, 0, 5, 5] if visible else None,
                                observations=[obs] if visible else [],
                            )
                        )
                    frames.write(pack(dict(t=t, planes=planes, elapsed_wall_s=t)) + "\n")
            with redirect_stdout(io.StringIO()):
                score(out)
            with (root / "targets.csv").open() as source:
                target = next(csv.DictReader(source))
            return json.loads((out / "summary.json").read_text()), target

    def test_handoff_breaks_interval(self):
        summary, target = self.session([[0]] * 8 + [[1]] * 8)
        self.assertEqual(summary["person"]["qualified"], 0)
        self.assertEqual(summary["actor_owner_changes"], 1)
        self.assertEqual(float(target["best_continuous_s"]), 2.8)

    def test_same_physical_target_with_different_track_ids(self):
        summary, _ = self.session([[0]] * 7 + [[0, 1]] + [[0]] * 7)
        self.assertEqual(summary["double_visible_target_frames"], 1)
        self.assertEqual(summary["double_follow_target_frames"], 1)
        self.assertEqual(summary["person"]["qualified"], 0)

    def test_minimum_duration(self):
        for samples, qualified in ((13, 0), (14, 1)):
            summary, _ = self.session([[0]] * samples)
            self.assertEqual(summary["person"]["qualified"], qualified)


if __name__ == "__main__":
    unittest.main()
