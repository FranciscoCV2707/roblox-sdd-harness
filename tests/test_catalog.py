import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import acquire as a, catalog as c, toolchain as tc


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "copia local"
        cache = patch.object(c, "CACHE", self.root / "cache")
        cache.start()
        self.addCleanup(cache.stop)
        self.row = next(c.curated())

    def test_licenses(self):
        for unknown in ["free", "", None, "CC-BY-NC-4.0", "CC-BY-ND-4.0", "CC0?"]:
            self.assertEqual(c.policy(unknown), "blocked")
        self.assertEqual(c.policy("CC-BY-4.0"), "review")
        rows = [dict(self.row, license="CC-BY-4.0"), self.row]
        self.assertEqual(c.search("rack", rows), [self.row])
        self.assertFalse(c.search("rack", rows, low=True))
        self.assertEqual(c.search("Tecládo", c.curated(), low=True)[0]["author"], "Kenney")

    def test_separate_media(self):
        card = next(r for r in c.index()[0].values() if r["kind"] == "sound")
        with self.assertRaises(ValueError):
            a.store(self.root, card, (tc.ROOT / "assets/pc-beige/pc.glb").read_bytes(), {}, "falsa")
        self.assertFalse(self.root.exists())

    def test_conflicting_terms(self):
        self.assertEqual(c.parse(c.PH, b'{"pc":{"type":2,"license":"CC-BY-NC-4.0"}}'), [])
        self.assertEqual(c.parse(c.ACG, b'{"assets":[{"id":"pc","licenseId":"unknown"}]}'), [])

    def test_indices_and_offline(self):
        with patch.object(c, "offline", return_value=True), patch.object(c, "get") as get:
            self.assertIn("server-2u", c.index(True)[0])
            get.assert_not_called()
        with patch.object(c, "offline", return_value=False), patch.object(c, "get", side_effect=[
                b'{"pc":{"type":2, "name":"PC", "polycount":200}}', b'{"assets":[{"id":"3DApple002"}]}']) as get:
            self.assertTrue(c.index(True)[0]["ph-pc"]["low_poly"])
            self.assertIn("acg-3DApple002", c.index(True)[0])
            self.assertEqual(get.call_count, 2)
            with self.assertRaises(ValueError):
                c.NoRedirect().redirect_request(None)

    def test_reject_dependencies_and_invalid_glb(self):
        with patch.object(c, "offline", return_value=False):
            with self.assertRaises(ValueError):
                c.get("https://other.example/files", 32)
        for raw in (b"glTF", b"x" * 42):
            with self.assertRaises(ValueError):
                a.validate(raw)
        with self.assertRaises(ValueError):
            a.polyhaven("../../local")

    def test_assemble_binary_and_hashes(self):
        buf, jpg = b"1234", b"\xff\xd8\xffmock"
        doc = json.dumps(dict(asset={"version":"2.0"}, buffers=[dict(byteLength=4, uri="a.bin")],
                              meshes=[{}], images=[{"uri":"image.jpg"}], bufferViews=[])).encode()
        def file(name, data):
            return dict(url="https://dl.polyhaven.org/file/ph-assets/Models/" + name, size=len(data),
                        md5=hashlib.md5(data, usedforsecurity=False).hexdigest())
        gltf = dict(file("a", doc), include={"a.bin":file("b",buf), "image.jpg":file("c",jpg)})
        meta = json.dumps({"gltf":{"1k":{"gltf":gltf}}}).encode()
        with patch.object(c, "get", side_effect=[meta, doc, buf, jpg]):
            glb, parts = a.polyhaven("example")
            self.assertEqual(a.validate(glb), 1)
            self.assertEqual(parts["a.bin"]["sha256"], tc.sha(buf))
            self.assertNotIn(b'"uri"', glb)
        with patch.object(c, "get", side_effect=[meta, doc, b"5555"]):
            with self.assertRaises(ValueError):
                a.polyhaven("example")

    def test_review_is_never_automatic(self):
        blob = (tc.ROOT / "assets/pc-beige/pc.glb").read_bytes()
        row = self.row
        result = a.store(self.root, row, blob, {}, "fixture")
        self.assertEqual(result["status"], "pending-review")
        dest = self.root / row["id"]
        self.assertEqual(a.audit(dest, {row["id"]:row}), result)
        with self.assertRaises(FileExistsError):
            a.store(self.root, row, blob, {}, "otra")
        (dest / "model.glb").write_bytes(blob + b"!")
        with self.assertRaises(ValueError):
            a.audit(dest, {row["id"]:row})
