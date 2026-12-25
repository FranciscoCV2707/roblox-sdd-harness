"""El panel de seguimiento recibe conteos locales. No crea cuentas ni cambia la experiencia."""
import argparse
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, liveops as live, toolchain as tc


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.extend(attrs)


class LiveOpsTests(unittest.TestCase):
    def setUp(self):
        self.sample = tc.ROOT / "examples/metrics/versions.json"
        self.data = gp.read(self.sample)

    def test_changes_for_equal_nonoverlapping_windows(self):
        original = deepcopy(self.data)
        report = live.compare(self.data)
        self.assertEqual(self.data, original)
        self.assertTrue(report["sample"])
        self.assertFalse(report["sent"] or report["published"] or report["billing"] or report["prices_changed"])
        self.assertEqual(report["delta"]["d1"], -2)
        self.assertEqual(report["delta"]["d7"], -2)
        self.assertEqual(report["delta"]["minutes_per_session"], -1)
        self.assertEqual(report["delta"]["payer_pct"], 1)
        self.assertEqual(report["delta"]["earned_robux"], 340)
        self.assertEqual(report["after"]["funnel"][1]["lost"], 385)
        self.assertEqual(report["after"]["devices"]["mobile"]["change"]["fps_p10"], -9)
        self.assertEqual(report["products"][0]["key"], "estela")
        self.assertEqual(report["products"][0]["units_change"], 2)
        self.assertEqual(report["products"][1]["earned_change"], 300)
        self.assertIn("Activar generador", report["proposals"][0]["change"])
        self.assertTrue(any(r["metric"] == "FPS p10" for r in report["proposals"]))
        self.assertTrue(all(not r["approved"] for r in report["proposals"]))

    def test_missing_denominators_and_partial_coverage(self):
        now = self.data["after"]
        now["metrics"]["d7"] = dict(eligible=0,returned=0)
        now["devices"].pop("mobile")
        now["products"].pop("pionero")
        report = live.compare(self.data)
        self.assertEqual(report["after"]["unmeasured_sessions"], 800)
        self.assertEqual(report["after"]["unattributed_robux"], 600)
        self.assertIsNone(report["delta"]["d7"])
        self.assertIsNone(report["products"][-1]["units"])
        self.assertNotIn("Retención D7", str(report["proposals"]))
        self.assertIn("—", live.panel(report))

    def test_zero_sessions(self):
        for period in ("before","after"):
            row = self.data[period]
            row["devices"], row["products"] = {}, {}
            zero = dict(eligible=0,returned=0)
            row["metrics"] = dict(players=0,payers=0,sessions=0,minutes=0,earned_robux=0,
                                  d1=zero,d7=zero,funnel=[0]*len(self.data["steps"]),granted=0,spent=0)
        report = live.compare(self.data)
        self.assertEqual(report["proposals"], [])
        self.assertIsNone(report["delta"]["completion_pct"])
        self.assertIn("Sin mediciones", live.panel(report))

    def test_untrusted_and_inconsistent_reports(self):
        for path, value in (("after.start","2026-11-08"), ("before.end","2026-11-07"),
                            ("before.version","1.1.0"), ("after.version","<img src=x>"),
                            ("after.metrics.funnel",[1111,500,200,100]), ("after.metrics.playerIds",[]),
                            ("after.metrics.d1.eligible",50000), ("after.metrics.payers",True),
                            ("after.devices.pc",{}), ("after.devices.mobile.crashes",1200),
                            ("after.devices.mobile.sessions",999), ("after.devices.mobile.fps_p10",float("nan")),
                            ("after.devices.desktop.memory_mb_p95",float("inf")),
                            ("after.products.estela.earned_robux",3000), ("after.products.pionero.units",False),
                            ("after.products.estela.player", "test"), ("checks.token","abc"),
                            ("steps",["A","B","C","<script>"]), ("steps",["A","B","C","A"]),
                            ("sample",1), ("checks",None)):
            with self.subTest(path=path):
                clone = deepcopy(self.data)
                node = clone
                *fields, name = path.split(".")
                for field in fields:
                    node = node[field]
                node[name] = value
                with self.assertRaises(ValueError):
                    live.compare(clone)

    def test_reach_is_only_a_checklist(self):
        common = dict.fromkeys(live.BASE,True)
        self.assertTrue(live.reach("16+",common)["declared_complete"])
        self.assertFalse(live.reach("16+",common)["approved"])
        extra = common | dict.fromkeys(live.ALL,True)
        self.assertTrue(live.reach("all",extra)["possible_cost"])
        for funding in ("two_months","fee_covered"):
            result = live.reach("all",extra | {funding:True})
            self.assertTrue(result["declared_complete"])
            self.assertFalse(result["billing"] or result["approved"] or result["verified_online"])
            self.assertFalse(result["possible_cost"])
        for audience, checks in (("16+",{"two_factor":True}),("all",{"fee_covered":1}),("kids",{})):
            with self.assertRaises(ValueError):
                live.reach(audience,checks)

    def test_offline_command_and_protected_output(self):
        parser = argparse.ArgumentParser()
        live.register(parser.add_subparsers())
        args = parser.parse_args(["liveops","--report","input.json"])
        inputs = self.sample.read_bytes()
        with tempfile.TemporaryDirectory() as td, patch.object(tc,"ROOT",Path(td).resolve()):
            (tc.ROOT/"input.json").write_bytes(inputs)
            output = live.run(args)
            self.assertEqual(output, live.run(args))
            dashboard = tc.ROOT/output["panel"]
            self.assertEqual(output["sha256"], tc.sha(dashboard.read_bytes()))
            html = dashboard.read_text(encoding="utf8")
            self.assertIn("Ejemplo con datos ficticios",html)
            self.assertIn("default-src 'none'",html)
            parsed = Page()
            parsed.feed(html)
            self.assertNotIn("script",parsed.tags)
            self.assertNotIn("iframe",parsed.tags)
            self.assertGreaterEqual(parsed.tags.count("table"),5)
            self.assertFalse(any(k.startswith("on") or k=="src" for k,v in parsed.attrs))
            dashboard.write_text("editado")
            with self.assertRaises(ValueError):
                live.run(args)
            self.assertEqual(dashboard.read_text(),"editado")
            args.report="../input.json"
            with self.assertRaises(ValueError):
                live.run(args)
        self.assertTrue(live.run(parser.parse_args(["liveops","--audience","all"]))["possible_cost"])
