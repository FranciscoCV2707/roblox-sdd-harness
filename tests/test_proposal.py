"""Cambios Luau acotados, con pruebas declarativas previas al código."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import proposal as p

MODULE = "src/shared/Bonus.luau"
SOURCE = """--!strict
local Bonus = {}

function Bonus.add(a: number, b: number): number
	return a + b
end

return Bonus
"""
KEY = "RBX-001-R1"


class ProposalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        swap = patch.object(p.tc, "ROOT", self.root)
        swap.start()
        self.addCleanup(swap.stop)
        self.source = self.root / MODULE
        self.script = self.root / "tests/luau/run.luau"
        self.config = self.root / "rbx.json"
        self.script.parent.mkdir(parents=True)
        self.script.write_bytes(b'--!strict\nassert(true)\nprint("ok 1 - BASE-R1 Base")\nprint("1..1")\n')
        self.config.write_bytes(b'{"tests":["BASE-R1"],"studio":{"play":"Play"}}')
        self.feature = dict(slug="bonus", files=[MODULE, "src/server/Other.luau"],
                            criteria=[dict(mode="luau"), dict(mode="studio")])
        self.row = dict(name="bonus", external_id="RBX-001", files_affected=self.feature["files"])
        self.save()
        self.case = dict(module=MODULE, fn="add", args=[1, 2], expected=3)
        self.proposal = dict(files={MODULE: SOURCE}, tests={KEY: self.case})

    def save(self):
        (self.root / p.gp.PLAN).write_bytes(json.dumps(dict(features=[self.feature])).encode())

    def parse(self):
        return p.parse(self.row, json.dumps(self.proposal))

    def test_red_then_green_preserves_previous_tests(self):
        self.feature["criteria"].append(dict(mode="luau"))
        self.save()
        prompt = p.contract(self.row)
        self.assertIn("RBX-001-R3", prompt)
        self.assertNotIn("RBX-001-R2", prompt)
        with self.assertRaises(ValueError):
            self.parse()
        self.proposal["tests"]["RBX-001-R3"] = dict(self.case, args=[4, -2], expected=2)
        parsed = self.parse()
        original = self.script.read_bytes().split(b'print("1..')[0]
        p.apply_tests(self.root, self.row, parsed)
        self.assertFalse(self.source.exists())
        self.assertEqual(p.gp.read(self.config), dict(tests=["BASE-R1", KEY, "RBX-001-R3"], studio={"play": "Play"}))
        run = self.script.read_bytes()
        self.assertTrue(run.startswith(original))
        self.assertIn(b'assert(subject.add(1, 2) == 3, "RBX-001-R1")', run)
        self.assertTrue(run.endswith(b'print("ok 3 - RBX-001-R3 add")\nprint("1..3")\n'))
        p.apply_source(self.root, self.row, parsed)
        self.assertEqual(self.source.read_bytes(), SOURCE.encode())
        with self.assertRaises(ValueError):
            p.apply_tests(self.root, self.row, parsed)
        self.assertEqual(self.script.read_bytes(), run)

    def test_missing_invalid_or_duplicate_json(self):
        for raw in ("[]", "{}", '{"files":{},"files":{},"tests":{}}', "["*1200, " " * 66000):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                p.parse(self.row, raw)
        for change in (dict(args=[True, 2]), dict(args=[1]), dict(fn="missing"), dict(fn="add()"),
                       dict(args=[1e300, 1]), dict(expected=float("nan")), dict(expected="3"),
                       dict(module="src/shared/Other.luau"), dict(extra=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.proposal["tests"][KEY] = dict(self.case, **change)
                self.parse()

    def test_allowlist_rejects_side_effects_and_dynamic_calls(self):
        self.proposal["files"][MODULE] = SOURCE.replace("a + b", "math.max(0, a - b)")
        self.parse()
        for expr in ('require("module")', 'print(a)', 'a()','a -- b', 'a + b\n\tprint(1)',
                     'getfenv()', 'game.PlaceId', 'os.time()', 'math.random()', 'math.floor(a())',
                     'a .. b', 'a or b', 'a[1]', 'a + b; while true do end', 'loadstring(a)()'):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                self.proposal["files"][MODULE] = SOURCE.replace("a + b", expr)
                self.parse()

    def test_revalidate_even_after_parse(self):
        parsed = self.parse()
        for name in ("src/server/Other.luau", "src/shared/Other.luau", "src/shared/../Bonus.luau",
                     "src/shared/CON.luau", "src/shared/Bonus.server.luau", "src/shared/init.luau"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                parsed["files"] = {name: SOURCE}
                parsed["tests"][KEY]["module"] = name
                p.apply_source(self.root, self.row, parsed)
        self.assertFalse((self.root / "src").exists())

    def test_no_links_in_source_or_runner(self):
        parsed = self.parse()
        target = self.root / "other"
        target.mkdir()
        try:
            (self.root / "src").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Sin privilegios para crear enlaces")
        with self.assertRaises(ValueError):
            p.apply_source(self.root, self.row, parsed)
        self.assertEqual(list(target.iterdir()), [])
        (self.root / "src").unlink()
        self.script.rename(target / "test")
        self.script.symlink_to(target / "test")
        with self.assertRaises(ValueError):
            p.apply_tests(self.root, self.row, parsed)

    def test_tap_and_config_rollback(self):
        parsed = self.parse()
        original = self.script.read_bytes()
        write = p.tc.write

        def fail(path, data):
            if path == self.config:
                raise OSError("Sin espacio")
            write(path, data)

        with patch.object(p.tc, "write", side_effect=fail), self.assertRaises(OSError):
            p.apply_tests(self.root, self.row, parsed)
        self.assertEqual(original, self.script.read_bytes())
        self.script.write_bytes(original.replace(b"1..1", b"1..2"))
        with self.assertRaises(ValueError):
            p.apply_tests(self.root, self.row, parsed)
