import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import skill_exchange21 as exchange, toolchain as tc


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        shutil.copytree(tc.ROOT / "skills", self.root / "skills", ignore=shutil.ignore_patterns("approved"))

    def index(self, directory, rows):
        dest = self.root / (directory + ".json")
        dest.write_text(json.dumps(dict(directory=directory, skills=rows)), encoding="utf-8")
        return dest

    def test_group_by_origin_with_conflicting_or_missing_license(self):
        a = dict(source="tabooharmony/roblox-brain", skillId="roblox-building", revision="1"*40,
                 license="MPL-2.0", description="NO COPIAR TEXTO", url="https://invalid.example/")
        b = dict(source="alternate/roblox-brain", skillId="roblox-building")
        files = [self.index("tessl", [a, b]), self.index("skillsmp", [dict(a, license="MIT"), b])]
        with patch("urllib.request.build_opener", side_effect=AssertionError("red")):
            report = exchange.find("building", files, root=self.root)
        items = report["matches"]
        self.assertNotIn("NO COPIAR", str(report))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["local"], "brain-building")
        self.assertTrue(items[0]["other_revision"])
        self.assertEqual(items[0]["license_status"], "conflict")
        self.assertEqual(items[1]["license_status"], "unknown")
        self.assertFalse(items[1]["auto_install"])
        self.assertEqual(set(items[0]["via"]), {"tessl", "skillsmp", "github"})

    def test_unknown_license_never_disappears_behind_pinned_source(self):
        for license_id in ("AGPL-3.0-only", "Licencia no identificada", ["MIT"]):
            row = dict(source="nonlooped/roblox-suite", skillId="roblox-audio", license=license_id)
            index = self.index("skillsmp", [row])
            items = exchange.find("audio", [index], root=self.root)["matches"]
            item = next(c for c in items if c["local"] == "suite-audio")
            self.assertEqual(item["license_status"], "conflict")
            self.assertNotIn("Licencia no identificada", str(item))

    def test_reject_paths_and_unknown_directories(self):
        for key, source in [("no-trusted", "ab/cd"), ("tessl", "a/../b")]:
            data = self.index(key, [dict(source=source, skillId="roblox-ui")])
            with self.assertRaises(ValueError):
                exchange.find("ui", [data], root=self.root)

    def test_studio_compatible_pack_offline(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError("red")):
            report = exchange.pack("puerto", ["luau", "brain-building", "game-feel"], self.root)
        folder = self.root / report["folder"]
        self.assertFalse(report["installed"])
        self.assertEqual(set(report["notices"]), {"NOTICE.md", "LICENSE.md", "MIT.md"})
        self.assertEqual(json.loads((folder / "manifest.json").read_bytes()), report)
        for row in report["skills"]:
            doc = folder / row["file"]
            self.assertEqual(tc.file_sha(doc), row["sha256"])
            head, body = doc.read_text(encoding="utf8").split("\n---\n")
            self.assertTrue(head.startswith("---\nname: sdd-puerto-"))
            self.assertIn("enabled: false", head)
            self.assertIn("description:", head)
            self.assertNotIn("name: rbx-", head)
            self.assertNotIn("###", body)
        with self.assertRaises(FileExistsError):
            exchange.pack("puerto", ["luau"], self.root)

    def test_pack_rejects_local_registration_untrusted_or_duplicate(self):
        for project, names in [("a/b", ["ui"]), ("demo", ["ui", "ui"]), ("demo", ["../audio"]),
                               ("demo", ["no-registrada"]), ("demo", ["ui", "red", "audio", "luau"])]:
            with self.assertRaises(ValueError):
                exchange.pack(project, names, self.root)
        (self.root / "skills/guides21/suite-core.md").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "Integridad"):
            exchange.pack("demo", ["suite-core"], self.root)
        self.assertFalse((self.root / "build").exists())
