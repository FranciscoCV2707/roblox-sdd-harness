import json
from math import dist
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
            for slot in "abcdef":
                with self.subTest(kind=kind, slot=slot):
                    updates, report = layout.render("venue", slot, base, spec)
                    self.assertEqual(set(updates), {layout.VENUE})
                    source = updates[layout.VENUE]
                    metrics = report["metrics"]
                    self.assertEqual(json.loads(json.dumps(report)), report)
                    self.assertGreater(report["score"], 0)
                    self.assertLessEqual(report["score"], 100)
                    self.assertTrue(metrics["connected"])
                    self.assertGreaterEqual(metrics["prompt_clearance"], 1)
                    for name, point in metrics["approaches"].items():
                        for other, location in {**metrics["approaches"], **metrics["points"]}.items():
                            if name != other:
                                radius = 8 if other.startswith("SideQuest") else 7
                                self.assertGreaterEqual(dist(point, location), radius + 1)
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
            self.assertEqual(len(points), 6)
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
            for slot in "abcdef":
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
            self.assertEqual(len(firsts), 6)

    def test_main_station_must_not_trigger_a_side_quest(self):
        with self.assertRaisesRegex(ValueError, "proximidad"):
            layout._clearance({"Fuse3": (25, 9)}, {"Fuse3": (25,14), "SideQuest2": (22,17)})

    def test_driving_gates_and_race_returns_fit_the_ground(self):
        goals = [dict(kind="race" if i%2 else "drive") for i in range(128)]
        spec = dict(seed=5, theme="orbit", layout="citadel", goals=goals)
        template = ART.replace("__LAND__", worldkit._literal(scenery.generate(spec)))
        for slot in "abcdef":
            _, report = layout.render("campaign", slot, {layout.CAMPAIGN:template}, spec)
            data = report["metrics"]
            x0,z0,x1,z1 = data["ground"]
            self.assertEqual(data["race_returns"], [[x,z+10] for x,z in data["points"][1::2]])
            self.assertGreaterEqual(data["reserved_gates"], 8)
            for x,z in data["race_returns"]:
                self.assertTrue(x0+3 <= x <= x1-3 and z0+1.5 <= z <= z1-1.5)
            for x,z in data["points"][::2]:
                self.assertTrue(x0+9 <= x <= x1-9 and z0+9 <= z <= z1-9)

        plan = dict(left=-100, right=111, depth=24, sites=[], points=[[0,-24]])
        for row in (dict(right=64), dict(points=[[104,-24]]), dict(points=[[0,-12]]),
                    dict(points=[[0,13]]), dict(points=[])):
            with self.assertRaises(ValueError):
                layout._footprints(dict(plan, **row), [{"kind":"drive" if row.get("points")==[[104,-24]] else "race"}])

    def test_inaccessible_overlapping_or_out_of_range(self):
        for boxes in ([(0,0,30,1)], [(0,0,4,2), (1,0,4,2)], [(0,13,3,1)], [(0,25,1,1)]):
            with self.assertRaises(ValueError):
                layout._route(boxes, {"goal":(0,-8)}, ["goal"])

    def test_only_recognized_inputs_and_templates(self):
        spec = dict(venue="restaurant")
        for family, slot, sources in (("other", "a", {}), ("venue","g", {layout.VENUE: VENUE}),
                                      ("venue","a", {}), ("venue","a", {layout.VENUE: "stale"})):
            with self.assertRaises(ValueError):
                layout.render(family, slot, sources, spec)
        self.assertEqual(layout.render("venue", "b", {layout.VENUE:VENUE}, spec),
                         layout.render("venue", "b", {layout.VENUE:VENUE.replace("\n","\r\n")}, spec))
