import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import art, artrefine as r, eyes, gameplan as gp, toolchain as tc


def row(triangles=100, score=None, blockers=None, span=50):
    vision = None
    if score is not None:
        vision = dict(scores=dict(geometry=score, identity=10), blockers=blockers or [], fixes=["Suavizar el facetado"])
    return dict(info=dict(mesh=dict(triangles=triangles)), vision=vision,
                review=dict(issues=[], warnings=[], metrics=dict(mobile=dict(thumbnail_span=span))))


class Refine(unittest.TestCase):
    def test_rollback(self):
        base = row(score=11)
        for candidate in (row(80, 10), row(80, 15, ["Tope flotante"]), row(70), row(75, 11, span=16)):
            self.assertFalse(r._decide(base, candidate, .99)[0])
        self.assertFalse(r._decide(base, row(80, 14), .93)[0])
        self.assertTrue(r._decide(base, row(100, 14), .99)[0])
        self.assertFalse(r._decide(row(), row(), 1)[0])
        self.assertTrue(r._decide(row(100, span=12), row(100, span=17), 1)[0])

    def test_choices_preserve_intent(self):
        recipe = dict(parts=[dict(sweep=[], crease=0), dict(lathe=[])],
                      palette=dict(a="#788491", b=["#85766a", .42, 0, 0]))
        brief = dict(max_triangles=180, palette=["#788491"])
        tried = {gp.digest(recipe)}
        self.assertIsNone(r._next(recipe, row(span=16), tried, brief))
        improved, change = r._next(recipe, row(score=10), tried, brief)
        self.assertEqual(change, "smooth")
        self.assertEqual(improved["parts"][0]["crease"], 0)
        self.assertNotIn("crease", recipe["parts"][1])
        self.assertIsNone(r._next(recipe, row(score=10), tried | {gp.digest(improved)}, brief))
        contrast = r._change(recipe, "contrast")
        self.assertEqual(contrast["palette"]["b"][1:], [.42, 0, 0])
        self.assertNotEqual(contrast["palette"]["a"], recipe["palette"]["a"])
        self.assertEqual(r._change(recipe, "matte")["palette"]["b"], ["#85766a", .5, 0, 0])
        with self.assertRaises(ValueError):
            r._change(recipe, "execute")
        with self.assertRaises(ValueError):
            r.refine(SimpleNamespace(rounds=4))

    def test_critic_uses_no_history_or_paths(self):
        info = dict(direction=dict(brief=dict(source="secret.glb", references=["secret.png"],
                                               id="secret", purpose="Crear un decorado"), checks=[], refs={}),
                    studs=[1, 2, 3], mesh=dict(triangles=8, materials=1, textures=0, total_visible=8))
        with patch.object(r.artreview, "paths", return_value={}), patch.object(eyes, "critique") as critic:
            r._blind(Path("first"), info, "local:test")
            r._blind(Path("second"), info, "local:test")
            self.assertEqual(*critic.call_args_list)
            self.assertNotIn("secret", critic.call_args.args[1])

    def test_discard_visual_regression(self):
        root = tc.ROOT
        recipe = "tools/art/recipes/beacon.json"

        def render(args, direction, raw, mesh, folder, recipe):
            tc.write(folder.with_suffix(".glb"), raw)
            return dict(mesh=mesh, direction=direction, studs=[3, 4, 2], report=dict(lod=None))

        def opinion(grade):
            return dict(scores=dict(eyes.LIMITS, materials=grade), observations=["Vista lateral"],
                        fixes=["Reducir brillo en el costado"], blockers=[])

        with tempfile.TemporaryDirectory() as temp, patch.object(tc, "ROOT", Path(temp).resolve()):
            tc.write(tc.ROOT/recipe, (root/recipe).read_bytes())
            args = SimpleNamespace(id="demo", kind="prop", purpose="Señalar un camino",
                                   signature="Luz colgante", style="Volumen en tonos claros", width=3,
                                   camera="Vista frontal", budget=5000, copies=2, source="assets/demo.glb",
                                   color=[], reference=[], size=96, ratio=0, recipe=recipe, vision="local:test", rounds=3)
            art.init(args)
            with patch.object(r.artstage, "process", side_effect=render), \
                    patch.object(r.artreview, "inspect", return_value=row()["review"]), \
                    patch.object(r.artreview, "silhouette", return_value=.99), \
                    patch.object(eyes, "critique", side_effect=[opinion(12), opinion(9)]) as critic:
                result = r.refine(args)
            self.assertEqual(critic.call_count, 2)
            self.assertEqual(result["best"], "v00")
            self.assertEqual(result["rounds"][-1]["change"], "matte")
            self.assertFalse(result["rounds"][-1]["keep"])
            self.assertEqual(gp.read(tc.ROOT/result["recipe"]), gp.read(tc.ROOT/recipe))
            self.assertEqual(result["approval"], "pending")

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_budget_without_ollama(self):
        root = tc.ROOT
        recipe = "tools/art/recipes/beacon.json"
        with tempfile.TemporaryDirectory(prefix="Revisión ñ ") as temp, patch.object(tc, "ROOT", Path(temp).resolve()):
            for name in ("tools/art/atelier.py", "tools/art/geometry.py", recipe):
                tc.write(tc.ROOT/name, (root/name).read_bytes())
            args = SimpleNamespace(id="demo", kind="prop", purpose="Señalar un camino",
                                   signature="Luz colgante", style="Volumen en tonos claros", width=3,
                                   camera="Vista frontal", budget=3300, copies=2, source="assets/demo.glb",
                                   color=[], reference=[], size=96, ratio=0, recipe=recipe, vision="local:test", rounds=1)
            art.init(args)
            tc.write(tc.ROOT/args.source, b"original")
            with patch.object(eyes, "critique", side_effect=ValueError("Sin Ollama")) as critic:
                result = r.refine(args)
            critic.assert_called_once()
            self.assertEqual(len(result["rounds"]), 2)
            self.assertTrue(result["notices"])
            self.assertTrue(all(step["score"] is None for step in result["rounds"]))
            self.assertEqual(result["approval"], "pending")
            self.assertFalse(result["installed"])
            self.assertTrue((tc.ROOT/result["board"]).is_file())
            self.assertEqual((tc.ROOT/recipe).read_bytes(), (root/recipe).read_bytes())
            self.assertEqual((tc.ROOT/args.source).read_bytes(), b"original")
            self.assertFalse((art.folder(args.id, True)/"current.json").exists())
            self.assertEqual(r.artmake.compile_recipe(result["recipe"])[1], (tc.ROOT/result["glb"]).read_bytes())
            self.assertLess(result["rounds"][1]["triangles"], result["rounds"][0]["triangles"])
            self.assertEqual(result["best"], "v01")
            self.assertFalse(result["rounds"][1]["issues"])
