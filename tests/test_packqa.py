from pathlib import Path
import tempfile
import unittest
from tools.rbx import director, gameplay, production, toolchain as tc, worldqa
from test_worldqa import sample, design


class PackQA(unittest.TestCase):
    def test_telemetry(self):
        meta = dict(ticket="qa", players=1, rooms=["drive"], simulated_milestones=["drive"])
        spec = design(1)
        observation = sample(spec,"qa")
        self.assertTrue(worldqa.validate(observation,meta,spec,worldqa.DEFAULTS))
        observation.update(rooms={"drive":20}, simulated=1)
        self.assertFalse(worldqa.validate(observation,meta,spec,worldqa.DEFAULTS))
        for error in [dict(rooms={"drive":True}),dict(rooms={}),dict(simulated=0)]:
            self.assertTrue(worldqa.validate(dict(observation,**error),meta,spec,worldqa.DEFAULTS))

    def test_full_kit_and_gates(self):
        if not tc.resolve("lune") or not tc.resolve("rojo"):
            self.skipTest("Requiere herramientas locales")
        keys = list(gameplay.AVAILABLE)
        spec = director.normalize(dict(id="mix",title="Islas",genre="Aventura",players=16,
                                  goals=[dict(kind="quest",label=k,requires=k) for k in keys]))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp).resolve()/"game"
            report = production.assemble(spec,out)
            meta = worldqa.prepare(spec,out,out.parent/"qa")
            self.assertEqual(report["mechanics"]["available"],keys)
            self.assertEqual(meta["simulated_milestones"],keys)
            self.assertEqual(len(report["tests"]),6+len(keys))
            self.assertNotIn(b"simulated =", (out/"game.rbxlx").read_bytes())
            self.assertIn(b"simulated =", (out.parent/"qa/copy.rbxlx").read_bytes())
            self.assertEqual(report["size"]["place_bytes"],(out/"game.rbxlx").stat().st_size)
