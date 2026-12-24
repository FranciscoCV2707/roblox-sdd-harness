"""Casos de control simulados. No certifican una ejecución de Studio."""
from argparse import Namespace
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from tools.rbx import quality as q, studio_test as t


def sample(ticket):
    stats = dict(fps=50, frames=60, worstFrameMs=26, memoryMb=300, hud=1, balance=0)
    return dict(ticket=ticket, players=2, respawned=True, purchased=True, duplicateCredits=0,
                hudAfterRespawn=1, resumedStage="PC", onPad=True,
                clients=[dict(stats, stage="Fin", sales=30), dict(stats, stage="Antena", sales=0)])


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for key, value in (("ROOT", self.root), ("OUT", self.root), ("PLACE", self.root / "game.rbxlx"),
                           ("PLAN", self.root / "rbx.json")):
            patcher = patch.object(q, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        q.save(self.root / "tools/rbx/tools.lock.json", {})
        q.save(self.root / "default.project.json", {})
        self.place = b"""<roblox version="4"><Item class="ServerScriptService">
          <Item class="Script"><Properties><string name="Source">prompt.Triggered:Connect(function(player)
\tend)
end
</string></Properties></Item></Item><Item class="StarterPlayer">
<Item class="StarterPlayerScripts" /></Item></roblox>"""
        q.PLACE.write_bytes(self.place)
        if not t.PICO.is_file():
            # La plantilla limpia no redistribuye el escenario opcional de ejemplo.
            fixture = self.root / "pico.luau"
            fixture.write_text("return function() end")
            mocked = patch.object(t, "PICO", fixture)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.save_plan("PICO-R6")

    def save_plan(self, test):
        q.save(q.PLAN, dict(tests=[test], studio={"play": "Play", "clients": "Dos jugadores"}))
        q.save(self.root / "verification.json", dict(code=q.fingerprint(), place=q.tc.sha(self.place)))

    def test_preparation_bound_to_verified_build_and_driver(self):
        meta = t.prepare()
        self.assertEqual(q.PLACE.read_bytes(), self.place)
        self.assertIn(meta["ticket"], t.checked()[1])
        root = ET.parse(self.root / t.QA)
        text = "".join(root.getroot().itertext())
        self.assertIn("prompt.Triggered:Connect(qaTrigger)", text)
        self.assertIn("callback.OnInvoke = qaTrigger", text)
        self.assertIn("EndTest", text)
        self.assertIn("RenderStepped", text)
        (self.root / t.DRIVER).write_text("untrusted")
        with self.assertRaisesRegex(ValueError, "instrumentación"):
            t.checked()
        t.prepare()
        q.PLACE.write_bytes(b"otra copia")
        with self.assertRaisesRegex(ValueError, "Cambió el juego"):
            t.checked()

    def test_base_game_and_mismatched_demo(self):
        self.save_plan("BASE-R1")
        ticket = t.prepare()["ticket"]
        self.assertTrue(ticket.startswith("Base_"))
        self.assertNotIn("qaTrigger", (self.root / t.QA).read_text(encoding="utf-8"))
        self.assertFalse(t.validate(sample(ticket), ticket))
        self.assertTrue(t.validate(dict(sample(ticket), onPad=False), ticket))
        with self.assertRaises(ValueError):
            t.instrument(ET.fromstring("<roblox />"))

    def test_measured_results(self):
        valid = sample("Pico_1")
        self.assertFalse(t.validate(valid, "Pico_1"))
        with self.assertRaises(ValueError):
            t.validate(valid, "Pico_2")
        for field, bad in (("players", 1), ("duplicateCredits", 1), ("purchased", 1),
                           ("hudAfterRespawn", 2), ("respawned", False), ("resumedStage", "Caja")):
            self.assertTrue(t.validate(dict(valid, **{field: bad}), "Pico_1"), field)
        for field, bad in (("fps", float("nan")), ("sales", 30), ("frames", 0), ("balance", False),
                           ("stage", "Fin"), ("worstFrameMs", -1), ("memoryMb", None)):
            sample2 = copy.deepcopy(valid)
            sample2["clients"][1][field] = bad
            self.assertTrue(t.validate(sample2, "Pico_1"), field)
        self.assertTrue(t.validate(valid, "Pico_1", min_fps=60))
        self.assertTrue(t.validate(valid, "Pico_1", max_memory=200))

    def test_mcp_and_offline_report(self):
        ticket = t.prepare()["ticket"]
        report = self.root / f"studio-report-{ticket}.json"
        args = Namespace(action="run", studio_id="demo", min_fps=40, max_memory_mb=0)
        with patch.object(t, "Studio") as studio, patch("sys.stdout", io.StringIO()):
            client = studio.return_value.__enter__.return_value
            client.execute.return_value = dict(result=json.dumps(sample(ticket)))
            t.run(args)
            client.require_local_edit.assert_called_once_with("demo")
            self.assertIn("ExecuteMultiplayerTestAsync(2", client.execute.call_args.args[1])
            self.assertEqual(q.read(report)["manual"], "pending")
            args.action, args.file = "import", self.root / "out.txt"
            args.file.write_text("RBX_RESULT=" + json.dumps(dict(sample(ticket), duplicateCredits=1)))
            with self.assertRaisesRegex(ValueError, "cobro"):
                t.run(args)
            self.assertTrue(q.read(report)["errors"])
            self.assertEqual(q.read(report)["origin"], "import")
            self.assertEqual(studio.call_count, 1)

    def test_manual_duplicate_or_placeholder_rejected(self):
        expected = q.studio_sheet()
        valid = copy.deepcopy(expected)
        valid.update(tester="QA", device="Windows")
        for name, item in valid["cases"].items():
            item.update(observed=f"Ejemplo de prueba {name}", passed=True, measurements=item["expected"].copy())
        q.check_sheet(expected, valid)
        for value in ("OK", valid["cases"]["clients"]["observed"]):
            changed = copy.deepcopy(valid)
            changed["cases"]["play"]["observed"] = value
            with self.assertRaises(ValueError):
                q.check_sheet(expected, changed)
        valid["cases"]["play"]["measurements"]["balance"] = False
        with self.assertRaisesRegex(ValueError, "Mediciones"):
            q.check_sheet(expected, valid)


    def test_game_without_avatars(self):
        q.save(q.PLAN, dict(tests=["PICO-R6"], adapters={"studio": "game"}, studio={"race": "Race"}))
        q.save(self.root / "verification.json", dict(code=q.fingerprint(), place=q.tc.sha(self.place)))
        ticket = t.prepare()["ticket"]
        self.assertTrue(ticket.startswith("Game_"))
        self.assertNotIn("qaTrigger", (q.OUT / t.QA).read_text(encoding="utf-8"))
        valid = sample(ticket)
        del valid["respawned"]
        self.assertFalse(t.validate(valid, ticket))
        self.assertTrue(t.validate(dict(valid, players=1), ticket))
        with self.assertRaises(ValueError):
            t.suite({"adapters": {"studio": "unknown"}})

    def test_custom_studio_evidence(self):
        config = dict(tests=["RACE-R7"], studio={"play":"Primera vuelta"},
                      adapters={"studio":"custom", "studio_checks":["goal", "lap"]})
        q.save(q.PLAN, config)
        q.save(self.root / "verification.json", dict(code=q.fingerprint(), place=q.tc.sha(self.place)))
        with self.assertRaisesRegex(ValueError, "adaptador"):
            t.prepare()
        source = self.root / "tests/luau/Studio.luau"
        source.parent.mkdir(parents=True)
        source.write_text("return function(a,b) return {goal=a~=b,lap=a.Name~=b.Name} end")
        q.save(self.root / "verification.json", dict(code=q.fingerprint(), place=q.tc.sha(self.place)))
        ticket = t.prepare()["ticket"]
        self.assertTrue(ticket.startswith("Custom_"))
        self.assertIn(source.read_text(), (q.OUT / t.QA).read_text(encoding="utf8"))
        valid = sample(ticket)
        self.assertFalse(t.validate(dict(valid, checks=dict(goal=True, lap=True)), ticket))
        for value in [None, {}, dict(goal=True), dict(goal=True, lap=1), dict(goal=False, lap=True)]:
            self.assertTrue(t.validate(dict(valid, checks=value), ticket))
        source.write_text("return function() end")
        with self.assertRaises(ValueError):
            t.checked()
        for value in [[], ["goal","goal"], [None], ["../lap"]]:
            config["adapters"]["studio_checks"] = value
            with self.assertRaises(ValueError):
                t.suite(config)
