import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools.rbx import library as lib, acquire, catalog, toolchain as tc


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Mi equipo"
        self.inbox = self.root / "juego"
        self.shared = self.root / "biblioteca"
        row = next(catalog.curated())
        self.key = row["id"]
        self.rows = {self.key: row}
        self.raw = (tc.ROOT / "assets/pc-beige/pc.glb").read_bytes()
        acquire.store(self.inbox, row, self.raw, {}, "prueba aislada")

    def add(self):
        return lib.transfer(self.key, self.inbox, self.shared, self.rows, "reviewed")

    def test_round_trip(self):
        dest = self.root / "Segunda copia"
        self.assertFalse(lib.records(self.inbox))
        self.assertEqual(self.add()["triangles"], 1456)
        cards = lib.records(self.shared)
        used = lib.transfer(self.key, self.shared, dest, cards, "local-copy")
        self.assertEqual(used["sha256"], tc.sha(self.raw))
        lib.usage(self.key, "Sala", dest, cards)
        self.assertTrue((dest / self.key / "usage.json").is_file())
        self.assertFalse((self.shared / self.key / "usage.json").exists())
        with self.assertRaises(ValueError):
            self.add()
        self.assertEqual(len(lib.duplicates(self.root)[used["sha256"]]), 3)

    def test_integrity(self):
        self.add()
        (self.shared / self.key / "model.glb").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            lib.transfer(self.key, self.shared, self.root / "Nuevo", lib.records(self.shared), "local-copy")
        self.assertFalse((self.root / "Nuevo").exists())
        self.assertFalse(lib.allowed(dict(self.rows[self.key], source="https://example.com/")))

    def test_bounds(self):
        with patch.dict("os.environ", {"RBX_ASSET_LIBRARY":str(tc.ROOT / "bad")}):
            with self.assertRaises(ValueError):
                lib.home()
        for key in ("../dir", ".", "con", "A/B"):
            with self.assertRaises(ValueError):
                lib.check_key(key)
