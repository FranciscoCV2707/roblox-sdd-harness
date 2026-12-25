import unittest
import tempfile
from pathlib import Path

from tools.rbx import produce13 as prod, venue13, toolchain as tc, gameplan as gp


class Builder(unittest.TestCase):
    def test_no_script_from_text(self):
        with tempfile.TemporaryDirectory() as name:
            out=Path(name)
            plan=venue13.plan(dict(venue="horror", title='Texto" .. print(7) --'))
            cfg=prod.config_for(plan["spec"])
            prod.generate(out,plan,cfg)
            self.assertIn('Texto\\"', (out/"src/shared/Config.luau").read_text(encoding="utf-8"))
            self.assertEqual(gp.read(out/"config.json"), cfg)

    def test_standalone(self):
        if not all(tc.resolve(k) for k in ("lune","rojo")):
            self.skipTest("Lune y Rojo")
        for kind in venue13.PROFILES:
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as name:
                out=Path(name)
                spec=venue13.source(design=f"examples/venues/{kind}.json")
                spec["missions"]=[dict(id="build",label="Montar faro",station=1)]
                plan=venue13.plan(spec)
                prod.generate(out,plan,prod.config_for(plan["spec"]))
                result=prod.validate(out,False)
                if tc.resolve("selene"):
                    import subprocess
                    subprocess.run([tc.need("selene"),"src"],cwd=out,timeout=30,check=True,capture_output=True)
                self.assertFalse(result["sales"])
                self.assertEqual(result["studio"],"pending")
                self.assertEqual(tc.sha((out/"game.rbxlx").read_bytes()),result["place_sha256"])
