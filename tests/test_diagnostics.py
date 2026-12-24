import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import diagnostics as d, toolchain as tc


class Diagnostics(unittest.TestCase):
    def test_split_platform_and_windows_files(self):
        with patch.object(tc.platform, "machine", return_value="AMD64"):
            with patch.object(tc.platform, "system", return_value="Windows"):
                self.assertEqual(tc.host_key(), "windows-x86_64")
            with patch.object(tc.platform, "system", return_value="Linux"):
                self.assertEqual(tc.host_key(), "linux-x86_64")
        with tempfile.TemporaryDirectory(prefix="Prueba á ") as folder, patch.dict(d.os.environ, LOCALAPPDATA=folder):
            base = Path(folder) / "Roblox"
            (base / "Versions/mock").mkdir(parents=True)
            (base / "Versions/mock/RobloxStudioBeta.exe").touch()
            (base / "mcp.bat").touch()
            with patch.object(d.sys, "platform", "win32"):
                self.assertEqual(d.studio_paths(), (True, True))

    def test_unavailable_optional_and_required(self):
        with patch.object(tc, "types_ready", return_value=True), patch.object(tc, "need") as need, \
                patch.object(d.shutil, "which", return_value=None), patch.object(d, "studio_paths", return_value=(False, False)):
            self.assertTrue(d.report()["ready"])
            self.assertFalse(d.report("studio")["ready"])
            self.assertFalse(d.report("all")["ready"])
            need.side_effect = ValueError("local")
            self.assertFalse(d.report()["ready"])
            self.assertIn("setup", json.dumps(d.report()))

    def test_wrong_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "CACHE", Path(tmp)):
            (tc.CACHE / "bin").mkdir()
            (tc.CACHE / "bin" / tc.executable("rojo")).write_bytes(b"bad")
            with self.assertRaises(ValueError):
                tc.resolve("rojo")
