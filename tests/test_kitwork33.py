"""Kit aplicado con recibos de disco y Herdr simulado. Sin clientes ni cuentas reales."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from tools.rbx import (budget19, diagnostics, dispatch27, gameplan as gp, herdr25, kit33,
                       native_client, policy25, quality, scaffold, team, toolchain as tc)


class KitWork33(unittest.TestCase):
    def use(self, context):
        obj = context.start()
        self.addCleanup(context.stop)
        return obj

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "Juego con kit"
        self.use(patch.object(tc, "ROOT", self.root))
        self.use(patch.object(quality, "ROOT", self.root))
        self.use(patch.object(dispatch27.tempfile, "tempdir", str(base)))
        self.use(patch.dict("os.environ", {**dict.fromkeys(policy25.OVERRIDES, ""),
                                          "RBX_CONFIDENTIAL": "0", "HARNESS_SPEND_POLICY": "subscription"}))
        self.use(patch.object(diagnostics, "resources", return_value=dict(free_ram_mib=8192, free_disk_mib=16384)))
        self.use(patch.object(policy25, "capacity", return_value=4))
        self.use(patch.object(budget19, "status", return_value=dict(over_budget=False)))
        self.use(patch.object(team, "availability", return_value=dict(state="included")))
        self.use(patch.object(native_client, "check"))
        self.use(patch.object(native_client, "executable", return_value="local"))
        self.client = self.use(patch.object(herdr25, "Herdr", autospec=True)).return_value
        self.client.start.return_value = dict(workspace_id="w1", pane_id="w1:p1")
        self.client.close.return_value = True
        for agent in policy25.AGENTS:
            team.save(self.root / ".agent-team" / f"availability-{agent}.json",
                      dict(state="included", until=int(time.time())+300, left=None))
        self.cli = argparse.ArgumentParser()
        kit33.register(self.cli.add_subparsers())
        self.plan = gp.read(scaffold.ROOT / "examples/plans/cooperativo.json")
        self.plan["features"][0]["files"].append("tests/luau/Cabins.luau")
        self.apply_plan()
        self.flags = ["--run", "--included", "--no-overage", "--max-turns", "2"]

    def apply_plan(self):
        initial = scaffold.initial_files(self.plan["name"])
        for path, text in {**initial, **gp.generate(self.plan, initial)}.items():
            tc.write(self.root / path, text.encode())
        gp.approve(self.root, gp.digest(self.plan))
        rows = gp.rows(self.plan)
        for row in rows:
            row["status"] = "spec_ready"
            spec = self.root / "specs" / row["name"] / "requirements.md"
            approved = (spec.read_text(encoding="utf-8").replace("status: draft", "status: approved")
                        .replace("[ ] Aprobado", "[x] Aprobado").replace("____-__-__", "2026-01-01"))
            tc.write(spec, approved.encode())
        self.board = self.root / "feature_list.json"
        tc.write(self.board, gp.encode(rows).encode())
        self.slug = rows[0]["name"]
        self.code = {path: "--!strict\nreturn {}\n" for path in rows[0]["files_affected"]}

    def work(self, *args):
        opts = self.cli.parse_args(["kit", "work", "--opencode-model", "opencode-go/demo", *args, "--json"])
        with redirect_stdout(io.StringIO()) as output:
            opts.handler(opts)
        return json.loads(output.getvalue())

    def reply(self, data):
        _, agent, folder, _ = self.client.start.call_args.args
        self.assertFalse(folder.is_relative_to(self.root))
        (folder / "answer.json").write_bytes(gp.encode(data).encode())
        ticket = folder.name.removeprefix("rbx27-")
        (folder / "DONE").write_text(f"ok {ticket}\n", encoding="utf-8")
        return agent

    def test_preview_author_review_and_repeat(self):
        before = self.board.read_bytes()
        preview = self.work()
        self.assertEqual(preview["ready"], ["RBX-001"])
        self.assertEqual(len(preview["blocked"]), 2)
        self.assertEqual(preview["authorized_extra_cents"], 0)
        self.client.start.assert_not_called()
        first = self.work(*self.flags)
        self.assertIn("impl-RBX-001-1", first["waiting"])
        self.work(*self.flags)
        self.client.start.assert_called_once()
        author = self.reply(self.code)
        review = self.work(*self.flags)
        self.assertIn("review-RBX-001-1", review["waiting"])
        self.assertFalse(review["proposed"])
        reviewer = self.reply(dict(cases={"RBX-001-R1": True}, issues=[]))
        self.assertNotEqual(reviewer, author)
        result = self.work(*self.flags)
        self.assertFalse(result["integrated"] or result["published"])
        candidate = gp.read(self.root / result["proposed"][self.slug])
        self.assertEqual(candidate["files"], self.code)
        self.assertEqual(candidate["digest"], gp.digest(self.code))
        self.assertEqual((candidate["author"], candidate["reviewer"]), (author, reviewer))
        self.assertEqual(candidate["tests"], "pending")
        self.assertFalse(candidate["integrated"])
        self.assertEqual(self.work(*self.flags)["ready"], [])
        again = self.work(*self.flags, "--task", self.slug)
        self.assertEqual(sum(v["reserved"] for v in again["agents"].values()), 2)
        self.assertEqual(self.client.prompt.call_count, 2)
        self.assertEqual(self.board.read_bytes(), before)
        self.assertTrue(all(not (self.root / rel).exists() for rel in self.code))
        # Recalcular la huella del candidato no sustituye el recibo del autor.
        candidate["files"][next(iter(self.code))] = "--!strict\nreturn 42\n"
        candidate["digest"] = gp.digest(candidate["files"])
        tc.write(self.root / result["proposed"][self.slug], gp.encode(candidate).encode())
        with self.assertRaises(ValueError):
            self.work(*self.flags)
        self.assertEqual(self.client.start.call_count, 2)

    def test_approval_and_limits_before_launch(self):
        for opts in (["--run"], ["--run", "--included"], ["--run", "--no-overage"]):
            with self.assertRaises(ValueError):
                self.work(*opts)
        spec = self.root / "specs" / self.slug / "requirements.md"
        before = spec.read_bytes()
        tc.write(spec, before.replace(b"status: approved", b"status: draft"))
        self.assertFalse(self.work(*self.flags)["ready"])
        self.client.start.assert_not_called()
        tc.write(spec, before)
        with self.assertRaises(ValueError):
            self.work(*self.flags[:-1], "1")
        self.client.start.assert_not_called()
        tc.write(spec, before + b"Contacto de prueba: jugador@example.com\n")
        with self.assertRaises(ValueError):
            self.work(*self.flags)
        self.client.start.assert_not_called()
        tc.write(spec, before)
        self.work(*self.flags)
        with self.assertRaises(ValueError):
            self.work(*self.flags[:-1], "10")
        self.client.start.assert_called_once()

    def test_extension_preserves_reservations_and_guards_old_ceiling(self):
        with self.assertRaises(ValueError):
            self.work(*self.flags, "--extend-from", "1")
        result = self.work(*self.flags)
        self.assertEqual(result["budget"]["remaining"], 1)
        with self.assertRaises(ValueError):
            self.work(*self.flags[:-1], "6", "--extend-from", "2", "--agent-turns", "claude=2")
        result = self.work(*self.flags[:-1], "6", "--extend-from", "2")
        self.assertEqual(result["budget"]["remaining"], 5)
        self.assertEqual(self.work()["budget"]["limit"], 6)
        with self.assertRaises(ValueError):
            self.work(*self.flags[:-1], "10", "--extend-from", "2")
        self.client.start.assert_called_once()

    def test_four_independent_authors_without_duplicate_reservations(self):
        tasks = self.plan["features"]
        for task in tasks:
            task["depends_on"] = []
        tasks.append(dict(tasks[0], slug="mostrar-luces", files=["src/client/Lights.client.luau"],
                          goal="Mostrar las luces del faro al recibir la señal del servidor."))
        self.apply_plan()
        flags = [*self.flags[:-1], "8"]
        preview = self.work()
        self.assertEqual(len(preview["ready"]), 4)
        first = self.work(*flags)
        self.assertEqual(set(first["waiting"]), {f"impl-RBX-{i:03d}-1" for i in range(1, 5)})
        self.assertEqual({c.args[1] for c in self.client.start.call_args_list}, set(policy25.AGENTS))
        self.assertEqual(len({c.args[2] for c in self.client.start.call_args_list}), 4)
        second = self.work(*flags)
        self.assertEqual(self.client.start.call_count, 4)
        self.assertEqual(self.client.prompt.call_count, 4)
        self.assertEqual(sum(v["reserved"] for v in second["agents"].values()), 4)

    def test_changed_spec_does_not_reuse_a_stale_author(self):
        self.work(*self.flags)
        self.reply(self.code)
        spec = self.root / "specs" / self.slug / "design.md"
        tc.write(spec, spec.read_bytes() + b"Nuevo contrato.\n")
        result = self.work(*self.flags)
        self.assertIn("request_changed", result["waiting"].values())
        self.client.start.assert_called_once()
        self.assertFalse(result["proposed"])

    def test_no_execution_or_review_of_reserved_capabilities(self):
        self.work(*self.flags)
        self.code["tests/luau/Cabins.luau"] = "--!strict\nreturn require('@lune/process')"
        self.reply(self.code)
        with self.assertRaises(ValueError):
            self.work(*self.flags)
        self.client.start.assert_called_once()
        self.assertFalse(list(self.root.rglob("candidates/*.json")))

    def test_wrong_scope_is_never_applied(self):
        self.work(*self.flags)
        self.reply({**self.code, "../escape.luau": "--!strict\nreturn {}"})
        with self.assertRaises(ValueError):
            self.work(*self.flags)
        self.client.start.assert_called_once()
        self.assertFalse((self.root.parent / "escape.luau").exists())
        self.assertFalse(list(self.root.rglob("candidates/*.json")))

    def test_incomplete_review_has_no_candidate(self):
        self.work(*self.flags)
        self.reply(self.code)
        self.work(*self.flags)
        self.reply(dict(cases={}, issues=[]))
        result = self.work(*self.flags)
        self.assertIn(self.slug, result["skipped"])
        self.assertFalse(result["proposed"])
        self.assertFalse(list(self.root.rglob("candidates/*.json")))
