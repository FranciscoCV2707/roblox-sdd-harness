"""Regression cases for local contracts and the TAP adapter."""
import copy
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools.rbx import quality as q, toolchain as tc, tasks


class QualityTests(unittest.TestCase):
    def test_task_creation_and_conflicts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "specs").mkdir()
            board = root / "feature_list.json"
            board.write_text("[]")
            status = root / "STATUS.md"
            status.write_text("**Features completadas**: 0/0")
            result = tasks.draft("prueba", "Jugar", ["Puede saltar"], root=root)
            self.assertEqual(result, "RBX-001")
            self.assertIn("0/1", status.read_text())
            self.assertEqual(q.read(board)[0]["status"], "pending")
            self.assertEqual(len(list((root / "specs/prueba").glob("*.md"))), 4)
            for name, parents in (("prueba", []), ("../salida", []), ("otra", ["ausente"])):
                with self.assertRaises(ValueError):
                    tasks.draft(name, "Otra", ["Revisar"], parents, root)
            self.assertEqual(len(q.read(board)), 1)
            self.assertFalse((root / ".task-write.lock").exists())

    def test_tap_complete(self):
        self.assertEqual(q.parse_tap("ok 1 - T-R1 uno\n1..1\n", ["T-R1"]), ["T-R1"])

    def test_reject_tap_false_green(self):
        for bad in ("", "1..0", "ok 1 - T-R1 uso # SKIP\n1..1", "not ok 1 - T-R1 uso\n1..1",
                    "ok 2 - T-R1 uso\n1..1", "ok 1 - T-R1 uso\n1..2", "ok 1 - T-R2 uso\n1..1",
                    "ok 1 - T-R1 a\nok 2 - T-R1 b\n1..2", "ok 1 - T-R1 a\n1..1\n1..1"):
            with self.subTest(tap=bad), self.assertRaises(ValueError):
                q.parse_tap(bad, ["T-R1"])

    def test_dependencies(self):
        one = dict(id=1, name="uno", status="pending")
        two = dict(id=2, name="dos", status="pending", depends_on=["uno"])
        self.assertEqual(q.verify_graph([one, two]), [one, two])
        for bad in [dict(one, depends_on=["dos"]), dict(one, name="dos"), dict(one, id=2),
                    dict(one, name="../uno"), dict(one, status="bogus")]:
            with self.subTest(row=bad), self.assertRaises(ValueError):
                q.verify_graph([bad, two])
        with self.assertRaises(ValueError):
            q.verify_graph([one, dict(two, status="in_progress")])

    def test_server_cannot_be_replicated(self):
        with tempfile.TemporaryDirectory() as d, patch.object(q, "ROOT", Path(d)):
            self.make_project(Path(d), "ReplicatedStorage")
            with self.assertRaisesRegex(ValueError, "replicada"):
                q.validate_source()

    @staticmethod
    def make_project(root, service):
        (root / "src/server").mkdir(parents=True)
        (root / "feature_list.json").write_text("[]")
        tree = {"$className": "DataModel", service: {"Leak": {"$path": "src/server"}}}
        (root / "default.project.json").write_text(json.dumps({"tree": tree}))

    def test_studio_result_must_be_specific(self):
        expected = dict(code="abc", place="def", cases={"join": {"step": "Play"}})
        valid = dict(expected, tester="QA", device="Windows",
                     cases={"join": dict(step="Play", passed=True, observed="Apareció")})
        q.check_sheet(expected, valid)
        for field in ("code", "place", "tester", "device"):
            with self.assertRaises(ValueError):
                q.check_sheet(expected, dict(valid, **{field: ""}))
        for field, replacement in (("observed", " "), ("step", "otro"), ("passed", "true")):
            sheet = copy.deepcopy(valid)
            sheet["cases"]["join"][field] = replacement
            with self.assertRaises(ValueError):
                q.check_sheet(expected, sheet)

    def test_no_untrusted_archive_members_extracted(self):
        mem = io.BytesIO()
        with zipfile.ZipFile(mem, "w") as archive:
            archive.writestr("../malicious", b"not used")
            archive.writestr("nested/demo", b"executable")
        self.assertEqual(tc.unpack(mem.getvalue(), "demo"), b"executable")
        with self.assertRaises(ValueError):
            tc.unpack(mem.getvalue(), "missing")

    def test_changed_download_rejected(self):
        with patch("builtins.print"), patch("urllib.request.urlopen", return_value=io.BytesIO(b"changed")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                tc.fetch({"url": "https://github.com/test/test", "sha256": tc.sha(b"expected")})

    def test_registered_case_is_not_optional(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rbx.json"
            with patch.object(q, "PLAN", path):
                for ids in ([], ["X-R1", "X-R1"], ["OK"]):
                    q.save(path, dict(tests=ids, studio={"play": "Entrar"}))
                    with self.assertRaises(ValueError):
                        q.plan()

    def test_unknown_host_rejected_before_download(self):
        with self.assertRaises(ValueError):
            tc.fetch({"url": "https://example.org/package"})


if __name__ == "__main__":
    unittest.main()
