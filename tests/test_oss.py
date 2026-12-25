import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.rbx import opensource as oss, toolchain as tc


class Sources(unittest.TestCase):
    def test_read_only(self):
        rows = oss.catalog()["herramientas"]
        self.assertEqual(len(rows),20)
        self.assertEqual(sum("wally" in r["origen"] for r in rows),8)
        self.assertEqual(sum(r["licencia"]=="MIT" for r in rows),18)
        self.assertEqual(oss.select("zonas")[0]["nombre"],"ZonePlus")

    def test_proposal(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()):
            rows = oss.select("ZonePlus")
            result = oss.packet(rows)
            root = tc.ROOT/result["directory"]
            self.assertFalse(result["installed"])
            self.assertIn('1foreverhd/zoneplus@=3.2.0',(root/"wally.toml").read_text())
            self.assertTrue(oss.packet(rows)["cached"])
            (root/"wally.toml").write_text("edit")
            with self.assertRaises(ValueError):
                oss.packet(rows)

    def test_reject_mutated_source(self):
        with patch.object(oss.tc,"sha",return_value="0"*64):
            with self.assertRaises(ValueError):
                oss.catalog()
