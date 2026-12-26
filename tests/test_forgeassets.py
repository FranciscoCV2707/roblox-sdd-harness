"""Lotes de ForgeGUI con procedencia verificable, sin red, Blender ni Studio."""
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.art import pixels
from tools.rbx import forgeassets as assets, gameplan as gp, toolchain as tc

DARK = bytes([22, 34, 49, 255])
LIGHT = bytes([247, 220, 93, 255])
ICON = pixels.png(32, 32, DARK * 512 + LIGHT * 512)
MODEL = tc.ROOT / "assets/pc-beige/pc.glb"


class Import(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "ícono 1.png"
        self.source.write_bytes(ICON)
        self.file = self.root / "lote.zip"
        self.folder = self.root / "assets/forgegui/hud"

    def archive(self, *entries):
        with zipfile.ZipFile(self.file, "w", compression=zipfile.ZIP_DEFLATED) as out:
            for name, data in entries:
                out.writestr(name, data)
        return self.file

    def test_png_receipt_repeated_import_and_modified_source(self):
        doc = assets.import_asset(self.root, "hud", self.source, request_id="test-01")
        self.assertEqual(doc["status"], "pass")
        self.assertEqual(doc["source"]["sha256"], tc.sha(ICON))
        self.assertEqual(doc["files"][0]["sha256"], tc.sha(ICON))
        self.assertEqual(doc["request_id"], "test-01")
        self.assertEqual(doc["rights"], "pending")
        self.assertFalse(doc["approved"] or doc["published"])
        self.assertNotIn(str(self.root), gp.encode(doc))
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", self.source)
        self.source.unlink()
        self.assertEqual(doc, assets.verify(self.root, "hud"))
        (self.folder / self.source.name).write_bytes(pixels.png(32, 32, LIGHT * 512 + DARK * 512))
        with self.assertRaises(ValueError):
            assets.verify(self.root, "hud")

    def test_private_reference_is_never_copied(self):
        ref = self.root / "privado.png"
        ref.write_bytes(pixels.png(32, 32, LIGHT * 512 + DARK * 512))
        doc = assets.import_asset(self.root, "hud", self.source, reference=ref)
        self.assertEqual(doc["status"], "review")
        self.assertEqual(doc["reference_sha256"], tc.sha(ref.read_bytes()))
        self.assertNotIn(ref.name, gp.encode(doc))
        ref.unlink()
        self.assertEqual(len(list(self.folder.iterdir())), 2)
        self.assertEqual(doc, assets.verify(self.root, "hud"))

    def test_zip_checks_mesh_and_every_png(self):
        package = self.archive(("3D/", b""), ("3D/pc.glb", MODEL.read_bytes()), ("icon.png", ICON),
                               ("3D/preview.png", pixels.png(4, 4, bytes(64))))
        doc = assets.import_asset(self.root, "hud", package)
        self.assertEqual(doc["source"], dict(format="zip", sha256=tc.sha(package.read_bytes())))
        self.assertEqual(doc["status"], "reject")
        self.assertEqual([p["visual"]["status"] for p in doc["files"]], ["pass", "review", "reject"])
        self.assertGreater(doc["files"][1]["mesh"]["triangles"], 0)
        self.assertEqual(doc, assets.verify(self.root, "hud"))
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "other", package, reference=self.source)

    def test_glb_needs_review_and_no_extra_files(self):
        doc = assets.import_asset(self.root, "hud", MODEL)
        self.assertEqual(doc["status"], "review")
        self.assertEqual(doc, assets.verify(self.root, "hud"))
        (self.folder / "rogue.luau").write_text("-- unexpected")
        with self.assertRaises(ValueError):
            assets.verify(self.root, "hud")

    def test_forged_status_fails_even_with_new_receipt(self):
        self.source.write_bytes(pixels.png(32, 32, bytes(4096)))
        doc = assets.import_asset(self.root, "hud", self.source)
        self.assertEqual(doc["status"], "reject")
        doc["status"] = doc["files"][0]["visual"]["status"] = "pass"
        del doc["receipt"]
        doc["receipt"] = gp.digest(doc)
        (self.folder / "manifest.json").write_text(gp.encode(doc), encoding="utf8")
        with self.assertRaises(ValueError):
            assets.verify(self.root, "hud")

    def test_bad_archives_leave_no_partial_folder(self):
        link = zipfile.ZipInfo("link.png")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name, data in [
            ("../../evil.png", ICON), (r"..\evil.png", ICON), ("C:/evil.png", ICON),
            ("/evil.png", ICON), ("a/../evil.png", ICON), ("a/CON.png", ICON), ("x:evil.png", ICON),
            ("bad.luau", ICON), ("bad.png", b"not png"), ("bad.glb", b"glTF"), (link, ICON),
            ("nested/ICON.PNG", ICON), ("nested.zip", b"PK")
        ]:
            with self.subTest(name=name):
                self.archive(("icon.png", ICON), (name, data))
                with self.assertRaises(ValueError):
                    assets.import_asset(self.root, "hud", self.file)
                self.assertFalse(self.folder.exists())
        self.assertFalse((self.root / "evil.png").exists())

    def test_limits_and_invalid_id(self):
        for name in ("", "con", "aux", "a/../b", "../outside", "z" * 49):
            with self.assertRaises(ValueError):
                assets.import_asset(self.root, name, self.source)
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", self.source, request_id="../bad")
        self.archive(*[(f"{n}.png", ICON) for n in range(33)])
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", self.file)
        body = pixels.png(128, 128, DARK * 16384)
        self.archive(*[(f"{n}.png", body) for n in range(2)])
        with patch.object(assets, "MAX_TOTAL", max(self.file.stat().st_size, len(body) * 2 - 1)):
            with self.assertRaises(ValueError):
                assets.import_asset(self.root, "hud", self.file)
        self.file.write_bytes(b"PK")
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", self.file)
        self.assertFalse(self.folder.exists())

    def test_links_blocked_in_source_destination_and_receipt(self):
        path = self.root / "linked.png"
        try:
            path.symlink_to(self.source)
        except OSError:
            self.skipTest("Este sistema no permite crear enlaces.")
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", path)
        (self.root / "assets").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            assets.import_asset(self.root, "hud", self.source)
        (self.root / "assets").unlink()
        assets.import_asset(self.root, "hud", self.source)
        dest = self.folder / self.source.name
        dest.unlink()
        dest.symlink_to(self.source)
        with self.assertRaises(ValueError):
            assets.verify(self.root, "hud")
