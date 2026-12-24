import tempfile
import unittest
from pathlib import Path
from tools.rbx import blueprint as bp, scaffold, gameplan as gp


class BlueprintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def game(self, name="cooperativo"):
        data = gp.read(scaffold.ROOT / "examples/plans" / (name + ".json"))
        init = scaffold.initial_files(data["name"])
        for path, text in {**init, **gp.generate(data, init)}.items():
            bp.tc.write(self.root / path, text.encode())
        return data

    def test_parallel_for_all_examples_and_exact_criteria(self):
        for name in ("obby", "creativo", "cooperativo"):
            data = self.game(name)
            graph = bp.graph(self.root)
            self.assertGreaterEqual(sum(not j["depends_on"] for j in graph["jobs"]), 2)
            expected = {key for r, f in zip(gp.rows(data), data["features"]) for _, key, _ in gp.cases(r, f)}
            self.assertEqual(expected, {k for j in graph["jobs"] for k in j["criteria"]})
            self.assertFalse(any(j["ready"] for j in graph["jobs"]))
            self.assertTrue(all(j["skills"] and j["automatic"] for j in graph["jobs"]))

    def test_batch_dependency_and_invalidations(self):
        root = self.root
        data = self.game()
        first = bp.graph(root)
        token = first["digest"]
        with self.assertRaises(ValueError):
            bp.update(root, token)
        gp.approve(root, gp.digest(data))
        bp.update(root, token)
        a, b, c = first["jobs"][:3]
        with self.assertRaises(ValueError):
            bp.update(root, token, c["id"])
        for job in (a, b):
            bp.tc.write(root / job["files"][0], b"--!strict\nreturn {}")
            bp.update(root, token, job["id"])
        self.assertTrue(bp.graph(root)["jobs"][2]["ready"])
        bp.tc.write(root / a["files"][0], b"-- changed")
        jobs = bp.graph(root)["jobs"]
        self.assertTrue(jobs[0]["ready"] and jobs[1]["done"])
        self.assertFalse(jobs[2]["ready"])
        bp.tc.write(root / "specs" / a["slug"] / "design.md", b"new")
        self.assertFalse(bp.graph(root)["approved"])
        with self.assertRaises(ValueError):
            bp.update(root, token)

    def test_rojo_conflict(self):
        self.assertEqual(bp.objects("src/server/API/init.server.luau"), bp.objects("src/server/API.luau"))
        self.assertEqual(bp.objects("tests/foo.luau"), [])
