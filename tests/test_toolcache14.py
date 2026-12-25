"""Caché de herramientas en carpetas temporales, sin ejecutar binarios ni descargar."""
from concurrent.futures import ThreadPoolExecutor
import io
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.rbx import toolchain as tc


class ToolCache14(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.binary = root / "bin" / tc.executable("lune")
        self.archive = root / "downloads/lune.zip"
        self.binary.parent.mkdir()
        self.archive.parent.mkdir()
        self.asset = {}
        lock = {"lune": {"version": "1.2.3", "platforms": {platform.system(): self.asset}}}
        self.install(b"original")

        def override(target, name, *args, **kwargs):
            replace = patch.object(target, name, *args, **kwargs)
            self.addCleanup(replace.stop)
            return replace.start()

        override(tc, "CACHE", root)
        override(tc, "ROOT", root)
        override(tc, "LOCK", lock)
        self.unpack = override(tc, "unpack", wraps=tc.unpack)
        self.probe = override(tc.subprocess, "check_output", return_value="lune 1.2.3")
        self.addCleanup(tc._expected.cache_clear)
        self.addCleanup(tc._check_version.cache_clear)

    def zipped(self, payload):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(zipfile.ZipInfo("release/" + self.binary.name), payload)
        return buffer.getvalue()

    def install(self, payload):
        data = self.zipped(payload)
        self.archive.write_bytes(data)
        self.binary.write_bytes(payload)
        self.asset["sha256"] = tc.sha(data)

    def test_concurrent_lookups_unpack_and_probe_only_once(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            paths = list(pool.map(tc.need, ["lune"] * 8))
        self.assertEqual(paths, [str(self.binary)] * 8)
        self.assertEqual(tc.resolve("lune"), str(self.binary))
        self.unpack.assert_called_once()
        self.probe.assert_called_once_with([str(self.binary), "--version"], text=True,
                                           timeout=15, cwd=tc.ROOT)

    def test_detect_replacements_even_with_identical_size_and_timestamp(self):
        tc.need("lune")
        for path, replacement, error in (
                (self.binary, b"modified", "Binario alterado"),
                (self.archive, self.zipped(b"modified"), "archivo verificado")):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                before = path.stat()
                path.write_bytes(replacement)
                os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
                self.assertEqual(path.stat().st_size, before.st_size)
                self.assertEqual(path.stat().st_mtime_ns, before.st_mtime_ns)
                with self.assertRaisesRegex(ValueError, error):
                    tc.need("lune")
                path.write_bytes(original)
        self.probe.assert_called_once()
        self.unpack.assert_called_once()

    def test_changed_pin_rechecks_binary_and_version(self):
        tc.need("lune")
        self.install(b"revision")
        tc.need("lune")
        self.assertEqual(self.unpack.call_count, 2)
        self.assertEqual(self.probe.call_count, 2)

    def test_failed_version_probe_is_retried(self):
        self.probe.side_effect = ["lune 1.2.30", "lune 1.2.3"]
        with self.assertRaisesRegex(ValueError, "requiere"):
            tc.need("lune")
        self.assertEqual(tc.need("lune"), str(self.binary))
        self.assertEqual(tc.need("lune"), str(self.binary))
        self.assertEqual(self.probe.call_count, 2)
        self.unpack.assert_called_once()

    def test_path_shim_version_is_never_cached(self):
        self.binary.unlink()
        self.probe.side_effect = ["lune 1.2.3", "lune 0.1.2"]
        with patch.object(tc.shutil, "which", return_value="shim"):
            self.assertEqual(tc.need("lune"), "shim")
            with self.assertRaisesRegex(ValueError, "requiere"):
                tc.need("lune")
        self.unpack.assert_not_called()
