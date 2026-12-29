from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import local24 as local, toolchain as tc, triple17, variants16 as v


class LocalRounds(TestCase):
    def _patch(self, guard):
        result = guard.start()
        self.addCleanup(guard.stop)
        return result

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "round"
        self._patch(patch.object(tc, "ROOT", self.root))

    def test_larger_master_document(self):
        data = self.root / "master.md"
        raw = b"Long " * 60000
        data.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "bloque"):
            local.source(self.folder, data.name, None)
        data.write_bytes(raw + b'\n\x60\x60\x60roblox\r\n{"a":1}\r\n\x60\x60\x60\r\n')
        record = local.source(self.folder, data.name, None)
        self.assertEqual(record["document_sha256"], tc.file_sha(data))
        self.assertEqual(local.inputs(self.folder, record), ("round/design.json", None))
        (self.folder / "design.json").write_text("edited")
        with self.assertRaises(ValueError):
            local.inputs(self.folder, record)

    def test_sources_are_local_and_sealed(self):
        for path, query in [("../bad.md", None), ("game.rbxlx", None), (None, None), ("game.json", "two")]:
            with self.assertRaises(ValueError):
                local.source(self.folder, path, query)
        path = self.root / "game.json"
        path.write_text("{}")
        record = local.source(self.folder, "game.json", None)
        path.write_text("edited")
        self.assertEqual(local.inputs(self.folder, record), ("round/design.json", None))
        idea = local.source(self.folder, None, "exercise")
        self.assertEqual(local.inputs(self.folder, idea), (None, "exercise"))
        with self.assertRaises(ValueError):
            local.inputs(self.folder, dict(idea, query="change"))

    def test_resume_checks_source_and_artifacts_before_reuse(self):
        project = SimpleNamespace(files={"file": b"original"}, spec={"seed": 42}, family="venue")
        first = (b"<roblox/>", {"file": b"data"}, {"sha256": tc.sha(b"<roblox/>")})
        generate = self._patch(patch.object(triple17, "candidate", return_value=first))
        validate = self._patch(patch.object(local.build17, "inspect_sources"))
        self._patch(patch.object(local.govern15, "ready"))
        self._patch(patch.object(v, "check_export"))

        def compile_a():
            return local._compile(self.folder, project, "a", None, expanded=True)

        self.assertEqual(compile_a(), first)
        self.assertEqual(compile_a(), first)
        generate.assert_called_once()
        validate.assert_called_once_with(*first[:2])
        project.spec["seed"] += 1
        compile_a()
        self.assertEqual(generate.call_count, 2)
        v.file(self.folder, tc.sha(b"data"), ".bin").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "fuente"):
            compile_a()
