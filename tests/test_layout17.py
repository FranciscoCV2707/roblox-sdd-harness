import json
from pathlib import Path
import unittest

from tools.rbx import layout17 as layout, scenery, worldkit

ROOT = Path(__file__).resolve().parents[1]
VENUE = (ROOT/"tools/venue/Scenery.luau").read_text(encoding="utf8")
ART = (ROOT/"tools/production/Visual.luau").read_text(encoding="utf8")


class LayoutTests(unittest.TestCase):
    def test_positions_match_the_measured_plan_and_access(self):
        for kind, stations in (("restaurant", 8), ("tycoon", 8), ("horror", 5)):
            base = {layout.VENUE: VENUE, "src/server/World.server.luau": "unchanged"}
            spec = dict(venue=kind, missions=[{}, {"station":2}, {"station":3}, {"station":4}])
            points, lengths = set(), set()
            for slot in "abc":
                with self.subTest(kind=kind, slot=slot):
                    updates, report = layout.render("venue", slot, base, spec)
                    self.assertEqual(set(updates), {layout.VENUE})
                    source = updates[layout.VENUE]
                    metrics = report["metrics"]
                    self.assertEqual(json.loads(json.dumps(report)), report)
                    self.assertGreater(report["score"], 0)
                    self.assertLessEqual(report["score"], 100)
                    self.assertTrue(metrics["connected"])
                    self.assertEqual(len(metrics["approaches"]), stations+4)
                    self.assertEqual(set(metrics["route"]), set(metrics["points"]))
                    self.assertIn("approach = entry(name)", source)
                    self.assertIn("p = anchors[name] + V(0, p.Y, 0)", source)
                    if kind == "restaurant":
                        self.assertIn('local p = anchors["Table" .. i]', source)
                    for station, (x, z) in metrics["points"].items():
                        self.assertIn(f"{station} = V({x}, 0, {z})", source)
                        ax, az = metrics["approaches"][station]
                        self.assertEqual(ax, x)
                        self.assertEqual(abs(az-z), 5)
                    points.add(json.dumps(metrics["points"]))
                    lengths.add(metrics["route_studs"])
            self.assertEqual(len(points), 3)
            self.assertGreater(len(lengths), 1)
            self.assertEqual(base[layout.VENUE], VENUE)

    def test_campaign_route_extremes_and_boundaries(self):
        self.assertIn("local point = land.points[i]", (ROOT/"tools/worldkit/World.luau").read_text(encoding="utf8"))
        for count, seed in ((1, 0), (15, 21), (128, 1), (128, 2**31-1)):
            spec = dict(theme="orbit", layout="district", seed=seed, goals=[{}] * count,
                        players=4, cycle_seconds=660, weather="mist")
            original = scenery.generate(spec)
            template = ART.replace("__THEME__", "orbit").replace("__LAND__", worldkit._literal(original))
            firsts = set()
            for slot in "abc":
                updates, report = layout.render("campaign", slot, {layout.CAMPAIGN: template}, spec)
                node = report["metrics"]
                source = updates[layout.CAMPAIGN]
                self.assertNotEqual(source, template)
                self.assertEqual(node["stations"], count)
                self.assertGreaterEqual(node["closest_pair"], 21)
                self.assertLessEqual(node["longest_leg"], 72)
                self.assertIn('weather = "mist"', source)
                self.assertIn("cycle = 660", source)
                self.assertIn("points = " + worldkit._literal(node["points"], 1), source)
                firsts.add(tuple(node["points"][0]))
            self.assertEqual(len(firsts), 3)

    def test_inaccessible_overlapping_or_out_of_range(self):
        for boxes in ([(0,0,30,1)], [(0,0,4,2), (1,0,4,2)], [(0,13,3,1)], [(0,25,1,1)]):
            with self.assertRaises(ValueError):
                layout._route(boxes, {"goal":(0,-8)}, ["goal"])

    def test_only_recognized_inputs_and_templates(self):
        spec = dict(venue="restaurant")
        for family, slot, sources in (("other", "a", {}), ("venue","d", {}),
                                      ("venue","a", {}), ("venue","a", {layout.VENUE: "stale"})):
            with self.assertRaises(ValueError):
                layout.render(family, slot, sources, spec)
        self.assertEqual(layout.render("venue", "b", {layout.VENUE:VENUE}, spec),
                         layout.render("venue", "b", {layout.VENUE:VENUE.replace("\n","\r\n")}, spec))
