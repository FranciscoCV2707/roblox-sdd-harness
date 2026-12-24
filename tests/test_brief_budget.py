"""Los procedimientos del plan y las guías obligatorias nunca se recortan."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import release, scaffold, skill_cli, skill_router


class BriefBudgetTests(unittest.TestCase):
    def test_three_plans_nine_tasks_with_all_tests(self):
        count = 0
        with tempfile.TemporaryDirectory() as work:
            for name in ("obby", "creativo", "cooperativo"):
                source = scaffold.ROOT / "examples/plans" / (name + ".json")
                root = scaffold.create(Path(work) / name, plan=source)
                for index, task in enumerate(json.loads(source.read_bytes())["features"], 1):
                    key = f"RBX-{index:03d}"
                    text = release.invoke(root, "brief", key, "--agent", "codex", "--offline")
                    self.assertLessEqual(skill_router.tokens(text), 800)
                    self.assertIn(task["goal"], text)
                    for path in task["files"] + task["depends_on"]:
                        self.assertIn(path, text)
                    for i, case in enumerate(task["criteria"], 1):
                        self.assertIn(f"{key}-R{i}", text)
                        self.assertIn(case["test"], text)
                        self.assertIn(case["accept"], text)
                        count += 1
                    if name == "cooperativo" and index == 2:
                        self.assertIn("### seguridad", text)
                        small = release.invoke(root, "skills", key, "--agent", "codex",
                                               "--role", "spec", "--budget", "460", "--context", "--offline")
                        self.assertLessEqual(skill_router.tokens(small), 460)
                        self.assertIn("### seguridad", small)
                        for case in task["criteria"]:
                            self.assertIn(case["test"], small)
                            self.assertIn(case["accept"], small)
        self.assertEqual(count, 16)

    def test_budget_failure_before_search_or_skill_reads(self):
        row = dict(id=1, name="accion", status="pending", description="Validar un RemoteEvent",
                   acceptance_criteria=["Controlar número de eventos por conexión."])
        with patch.object(skill_cli.quality, "backlog", return_value=[row]), patch.object(
            skill_cli.gameplan, "context", return_value=["Plan", "RBX-001-R1 · luau · " + "ñ" * 180]
        ), patch.object(skill_cli, "search", side_effect=AssertionError("consulta")), patch.object(
            skill_router, "load_block", side_effect=AssertionError("lectura")
        ):
            with self.assertRaisesRegex(ValueError, "divide la tarea"):
                skill_cli.brief("accion", "codex", budget=220)
