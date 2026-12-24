import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import shop


class ShopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        shutil.copytree(shop.tc.ROOT / "tools/shop", self.root / "tools/shop")
        for rel in shop.TARGETS:
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        p = patch.object(shop.tc, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def test_safe_optional_install_and_conflicting_handlers(self):
        self.assertEqual(shop.inspect()["mode"], "absent")
        self.assertTrue(shop.inspect()["ready"])
        path = self.root / "src/server/Other.luau"
        path.write_text("market.ProcessReceipt = other")
        with self.assertRaises(ValueError):
            shop.install()
        self.assertFalse(shop.inspect()["ready"])
        path.write_text("market:PromptProductPurchase(player, id)")
        self.assertFalse(shop.inspect()["ready"])
        path.unlink()
        shop.install()
        self.assertEqual(shop.inspect()["mode"], "sandbox")
        self.assertFalse(shop.inspect()["ready"])
        with self.assertRaises(ValueError):
            shop.install()
        (self.root / shop.TARGETS[1]).unlink()
        self.assertFalse(shop.inspect()["ready"])

    def test_modified_catalog_cannot_enable_sales_on_install(self):
        path = self.root / "tools/shop/ShopCatalog.luau"
        path.write_bytes(path.read_bytes().replace(b"false", b"true"))
        with self.assertRaises(ValueError):
            shop.install()
        self.assertFalse(any((self.root / rel).exists() for rel in shop.TARGETS))

    def test_catalog_uses_explicit_universe_and_two_valid_ids(self):
        base = shop.source(shop.TARGETS[3])
        live = base.replace(b"false", b"true").replace(b"= 0", b"= 123")
        self.assertEqual(shop.catalog_mode(live), "live")
        for broken in (live.replace(b"123", b"0", 1), live.replace(b"123", b"1+1"), live + b"\nprint(1)",
                       live.replace(b"123", b"9007199254740992")):
            with self.assertRaises(ValueError):
                shop.catalog_mode(broken)

    def test_no_partial_or_stale_evidence(self):
        shop.install()
        with patch.object(shop.tc, "run", return_value="ok 1 - first\n1..1\n"):
            with self.assertRaises(ValueError):
                shop.simulate()
        self.assertFalse((self.root / shop.REPORT).exists())
        self.assertFalse(shop.inspect()["ready"])

    def test_actual_lune_ledger_if_available(self):
        if not shop.tc.resolve("lune"):
            self.skipTest("Ejecuta setup para la prueba de integración Lune.")
        self.assertIn("1..6", shop.simulate())
        shop.install()
        self.assertFalse(shop.inspect()["ready"])
        self.assertIn("1..6", shop.simulate())
        self.assertTrue(shop.inspect()["ready"])
        record = json.loads((self.root / shop.REPORT).read_bytes())
        self.assertEqual(record["mode"], "sandbox")
        client = self.root / shop.TARGETS[2]
        before = client.read_bytes()
        client.write_bytes(before + b"\n")
        self.assertFalse(shop.inspect()["ready"])
        client.write_bytes(before)
        self.assertTrue(shop.inspect()["ready"])
        ledger = self.root / shop.TARGETS[0]
        ledger.write_bytes(ledger.read_bytes() + b"\n")
        self.assertFalse(shop.inspect()["ready"])
