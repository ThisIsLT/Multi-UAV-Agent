"""Optional renderer checks. All data comes from fresh offline episodes."""
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import TASKS
from .runner import run_episode


@unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "Install requirements-render.txt")
class RendererTests(unittest.TestCase):
    def test_oblique_keeps_aircraft_in_view(self):
        from . import geometry as g
        from .render import overview
        from math import radians, tan

        with TemporaryDirectory() as root:
            for task in TASKS:
                run_episode(Path(root) / task, task, 4721603)
                path = Path(root) / task / "events.jsonl"
                for line in path.read_bytes().splitlines():
                    world = json.loads(line)["world"]
                    camera = overview(world)
                    for actor in world["agents"]:
                        point = g.xyz(actor["pos"], g.lane(task, actor["i"]))
                        d = point - camera["pos"]
                        span = (d @ camera["dir"]) * tan(radians(camera["fov"] / 2))
                        for axis in ("right", "up"):
                            self.assertGreater(span, abs(d @ camera[axis]) + 2.1,
                                               (task, world["round"], actor["i"]))

    def test_render_only_annotations_and_empty_input(self):
        from .render import render
        with TemporaryDirectory() as root:
            root = Path(root)
            events = root / "episode" / "events.jsonl"
            run_episode(events.parent, "guided_navigation", 7)
            for flag in (True, False):
                render(events, root / str(flag), "0", "1", 128, False, labels=flag)
            for file in (root / "True").glob("*.png"):
                other = root / "False" / file.name
                self.assertEqual(file.read_bytes() == other.read_bytes(), "-U01-" in file.name)
            bad = root / "empty.jsonl"
            bad.touch()
            with self.assertRaisesRegex(ValueError, "nonempty events"):
                render(bad, root / "empty", "all", "all", 128, False)

    def test_parcels_rest_on_pallets_and_trays(self):
        from . import geometry as g
        with TemporaryDirectory() as root:
            out = Path(root) / "delivery"
            run_episode(out, "collection_delivery", 4721603)
            seen = []
            for line in (out / "events.jsonl").read_bytes().splitlines():
                world = json.loads(line)["world"]
                for event in world["last_events"]:
                    _, start, finish, _, _ = g.safe_operation(world, event)
                    if event["kind"] == "pickup":
                        self.assertAlmostEqual(start[1], g.PALLET, places=5)
                    else:
                        height = g.lane(world["task"], event["to"]) + 0.83 + 0.071
                        self.assertAlmostEqual(finish[1], height, places=5)
                    seen.append(event["kind"])
            self.assertEqual(seen.count("pickup"), 4)
            self.assertEqual(seen.count("delivery"), 4)
