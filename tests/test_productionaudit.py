from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import productionaudit as pa, workflow, director, audioplan as ap, gameplan as gp, toolchain as tc


class AuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for mock in (patch.object(tc, "ROOT", self.root), patch.object(pa.worldqa, "evidence",
                      return_value=dict(studio="pending", passed=False, errors=[], origin=None, place_sha256=tc.sha(b"<roblox/>"))),
                     patch.object(pa, "audio_checks", side_effect=lambda a, s, i, g: g.append("Audio pendiente"))):
            mock.start()
            self.addCleanup(mock.stop)
        spec = director.normalize(dict(title="Taller", id="taller", genre="Prueba", goals=[dict(label="Bolsa", kind="collect")]))
        params = dict(audio="b"*64, quality="standard", groove=None, export=None)
        identity = gp.digest([spec, tc.VERSION, [], False, [], params])
        base = self.root/"build/production/taller"/("main-"+identity[:12])
        self.base = base
        self.args = SimpleNamespace(base=base.relative_to(self.root).as_posix(), commercial=False, init=True)
        services = dict(shop="absent", sales=False)
        def build(out):
            (out/"game.rbxlx").write_bytes(b"<roblox/>")
            (out/"tests.tap").write_text("".join(f"ok {n} - WORLD-R{n} hola\n" for n in range(1,6))+"1..5\n")
            (out/"bots.tap").write_text("ok 1 - PLAY-R1 hola\n1..1\n")
            return dict(sha256=tc.sha(b"<roblox/>"), services=services)
        world, result, _ = workflow.stage(base,"world",identity,build)
        sha = result["sha256"]
        workflow.stage(base,"qa",[identity,sha],lambda out: (out/"qa").write_text("ok"))
        ap.save(base/"design.json",spec)
        def deliver(out):
            with ZipFile(out/"game.zip","w") as z:
                z.writestr("LEEME.md","dato")
                z.write(base/"design.json","design.json")
                for name in workflow.inventory(world):
                    z.write(world/name,"world/"+name)
            return dict(archive_sha256=tc.sha((out/"game.zip").read_bytes()), place_sha256=sha, audio_sha256=params["audio"])
        archive, receipt, _ = workflow.stage(base,"delivery",[identity,sha,params["audio"],[]],deliver)
        self.report = dict(version=tc.VERSION,identity=identity, id="taller",quality="standard", parameters=params,
                           audio=dict(sha256=params["audio"],export_sha256=None,credits=[]),
                           warnings=[],repairs=[],commercial_requested=False,services=services,published=False,sales=False,
                           sha256=sha,place=(world/"game.rbxlx").relative_to(self.root).as_posix(),
                           archive=(archive/"game.zip").relative_to(self.root).as_posix(),archive_sha256=receipt["archive_sha256"])
        ap.save(base/"full.json",self.report)

    def test_pending_review_and_studio(self):
        report = pa.run(self.args)
        self.assertTrue(report["passed"],report)
        self.assertFalse(report["commercial_candidate"])
        self.assertIn("Studio",str(report["commercial_blockers"]))
        path = self.base/"commercial.json"
        doc = gp.read(path)
        self.assertFalse(any(doc["checks"].values()))
        doc["reviewer"] = "Revisor local"
        ap.save(path,doc)
        self.args.commercial=True
        self.assertFalse(pa.run(self.args)["passed"])
        self.assertEqual(gp.read(path),doc)

    def test_changed_place_archive_and_qa(self):
        for rel in ("world/game.rbxlx","delivery/game.zip","qa/qa"):
            path = self.base/rel
            initial = path.read_bytes()
            path.write_bytes(b"changed")
            self.assertFalse(pa.run(self.args)["technical"])
            path.write_bytes(initial)
        self.assertFalse((self.base/"commercial.json").exists())

    def test_stale_warnings_and_path(self):
        ap.save(self.base/"full.json",dict(self.report,warnings=["Sin acción identificada"]))
        self.assertFalse(pa.run(self.args)["passed"])
        self.args.base="../unrelated"
        with self.assertRaises(ValueError):
            pa.run(self.args)


class AudioTests(unittest.TestCase):
    def test_checks_live_audio_and_export(self):
        data = dict(id="taller",take="main",silent=False,sha256=gp.digest({}),export_sha256="abc",credits=[])
        gaps = []
        with patch.object(pa.audiotake,"load",return_value=(Path(),{})), patch.object(
                pa.audiorights,"examine",return_value=(None,None,dict(blockers=["Sin escuchar"],passed=False,
                                                                     credits=[],export_sha256="other"))) as ex:
            pa.audio_checks(data,["-- HarnessAudio/sample"],[],gaps)
            ex.assert_called_once_with("taller","main",live=True)
        self.assertEqual(len(gaps),2)
