import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import labeditor, labmechanics, labscene, toolchain as tc


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.spec = dict(schema=2, id="faro", title='La señal </script> "¡"', family="classic", seed=1,
                         players=3, mode="team", layout="ring", count=5,
                         mechanics=labmechanics.load("examples/mechanics/relay.json"),
                         scene=labscene.load("examples/lab/harbor.json"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        ctx = patch.object(tc, "ROOT", self.root)
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_editor_is_portable_and_roundtrips(self):
        first = labeditor.generate(self.spec)
        self.assertEqual(labeditor.checked(first["editor"]), first)
        other = labeditor.generate(self.spec)
        self.assertNotEqual(first["editor"], other["editor"])
        self.assertEqual(labscene.load(first["sceneFile"]), self.spec["scene"])
        html = (self.root/first["editor"]).read_text(encoding="utf-8")
        data = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(data["recipeFile"], first["recipeFile"])
        self.assertEqual(data["recipe"], self.spec)
        self.assertIn(r"\u003c/script\u003e", html)
        self.assertNotIn("__EDITOR_DATA__", html)
        script = html.split("<script>")[1].split("</script>")[0]
        sha = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-"+sha+"'", html)
        self.assertIn("default-src 'none'", html)

    def test_no_loading_unverified_javascript(self):
        data = labeditor.generate(self.spec)
        (self.root / data["editor"]).write_text("<script>bad()</script>", encoding="utf-8")
        for path in (data["editor"], "../index.html", data["recipeFile"]):
            with self.assertRaises(ValueError):
                labeditor.checked(path)
