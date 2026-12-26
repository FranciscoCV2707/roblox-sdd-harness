from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, packages18 as pkg, toolchain as tc


class Packages18(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Red ñ"
        self.root.mkdir()
        root = patch.object(tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.upstream = self.root / "snapshots"
        self.doc = pkg.lock()
        for name, row in self.doc.items():
            files = {"LICENSE": b"test", "ProfileStore.luau" if name == "ProfileStore" else
                     "src/init.luau": b"return {}"}
            row.update(files=len(files), sha256=gp.digest({k:tc.sha(data) for k,data in files.items()}))
            base = self.upstream / pkg.REPOS[name].split("/")[1]
            for k, data in files.items():
                tc.write(base/k, data)
            tc.write(base/"src/Mock.story.luau",b"error()")
        self.fake = patch.object(pkg,"lock",side_effect=lambda: {k:dict(r) for k,r in self.doc.items()})
        self.fake.start()
        self.addCleanup(self.fake.stop)

    def test_status_does_not_fetch_and_dependencies_are_explicit(self):
        self.assertEqual(pkg.select(False, "native"), [])
        self.assertEqual(pkg.select(False, "fusion"), ["Fusion"])
        self.assertEqual(set(pkg.select(True, "onyx")), set(pkg.REPOS))
        with patch.object(pkg, "_fetch", side_effect=AssertionError):
            self.assertFalse(any(x["installed"] for x in pkg.status()["packages"].values()))
            with self.assertRaises(ValueError):
                pkg.sources(["OnyxUI"])
            self.assertFalse((self.root/".rbx").exists())

    def test_copy_only_pinned_sources_and_licenses(self):
        pkg.install(pkg.REPOS, self.upstream)
        self.assertTrue(all(x["verified"] for x in pkg.status()["packages"].values()))
        self.assertEqual(set(pkg.sources(["Fusion"])["Fusion"]), {"LICENSE","src/init.luau"})
        with patch.object(pkg, "_fetch", side_effect=AssertionError):
            pkg.install(["Fusion"])
        dest = pkg.cached("OnyxUI",self.doc["OnyxUI"])
        (dest/"src/init.luau").write_bytes(b"changed")
        for f in (pkg.status, lambda:pkg.install(["OnyxUI"]), lambda:pkg.sources(["OnyxUI"])):
            with self.assertRaisesRegex(ValueError, "huella"):
                f()

    def test_missing_license_or_extra_code_cannot_be_installed(self):
        (self.upstream/"ProfileStore/LICENSE").unlink()
        (self.upstream/"Fusion/src/Extra.lua").write_bytes(b"")
        for k in ("ProfileStore","Fusion"):
            with self.assertRaises(ValueError):
                pkg.install([k], self.upstream)
            self.assertFalse(pkg.cached(k,self.doc[k]).exists())

    def test_only_exact_remote_can_be_used(self):
        self.fake.stop()
        doc = pkg.lock()
        doc["OnyxUI"]["repository"] = "other/project"
        with patch.object(pkg.v,"read_json",return_value=doc), self.assertRaises(ValueError):
            pkg.lock()
