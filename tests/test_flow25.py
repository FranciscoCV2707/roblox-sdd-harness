"""Herdr simulado, seis entregas Rojo y una fusión local con las herramientas verificadas."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import tempfile
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import (herdr25, native_client, policy25, release, scaffold, toolchain as tc,
                       tournament24 as tour, variants16 as variants)


@skipUnless(tc.types_ready() and all(tc.resolve(k) for k in tc.BINARIES), "Faltan las herramientas locales.")
class HerdrFlow(TestCase):
    def test_six_builds_cross_review_and_reproducible_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root = scaffold.create(base / "Juego", "Juego")
            release.reuse_tools(root)
            with patch.object(tc, "ROOT", root), patch.object(tempfile, "tempdir", str(base)), \
                    patch.dict(os.environ, RBX_CONFIDENTIAL="0", RBX_SKILLS_OFFLINE="1"), \
                    patch.object(policy25, "allow"), patch.object(policy25, "capacity", return_value=2), \
                    patch.object(native_client, "send", side_effect=AssertionError("Cliente real")), \
                    patch.object(herdr25, "Herdr", autospec=True) as transport:
                self._exercise(root, transport.return_value)

    def _exercise(self, root, client):
        cli = ArgumentParser()
        tour.register(cli.add_subparsers())
        brief = "Repartir pedidos en equipo"
        model = "opencode-go/mock"
        folders, active, prompted = {}, {}, set()

        def start(name, agent, folder, model_arg):
            self.assertNotIn(name, folders)
            self.assertNotIn(folder, folders.values())
            self.assertEqual(folder.parent, root.parent)
            self.assertNotIn(agent, active.values())
            self.assertLess(len(active), 2)
            self.assertEqual(model_arg, model if agent == "opencode" else None)
            folders[name], active[name] = folder, agent
            return dict(agent=agent, terminal_id=name)

        def prompt(name):
            self.assertNotIn(name, prompted)
            prompted.add(name)
            folder = folders[name]
            text = (folder / "task.md").read_text(encoding="utf-8")
            self.assertIn(brief, text)
            self.assertNotIn("PRIVADO25", text)
            self.assertNotIn("DONANTE25", text)
            match = re.search(r"\bok ([0-9a-f]{32})\b", text)
            self.assertIsNotNone(match)
            ticket = match[1]
            self.assertIn("roblox-ui-review" if "review.json" in text else "roblox-ui-mobile", text)
            if "review.json" in text:
                self.assertIn("generic_labels", text)
                self.assertFalse((folder / "entrega").exists())
                (folder / "review.json").write_bytes(b'{"camara":73}')
            else:
                script = folder / "entrega/src/server/Ronda.server.luau"
                self.assertEqual(list(script.parent.iterdir()), [])
                script.write_bytes(f'--!strict\nerror("DONANTE25_{ticket}")\n'.encode())
            (folder / "DONE").write_bytes(f"ok {ticket}\n".encode())

        def close(name, meta):
            self.assertEqual(meta["terminal_id"], name)
            self.assertEqual(active.pop(name), meta["agent"])
            return True

        client.start.side_effect = start
        client.prompt.side_effect = prompt
        client.close.side_effect = close

        def call(action, *flags):
            return tour.run(cli.parse_args(["tournament", action, "ronda", *flags]))

        flags = ("--included", "--no-overage", "--no-extra-cost", "--wait", "0")
        state = call("run", "--orchestrator", "herdr", "--count", "6", "--autonomous",
                     "--agents", "claude,antigravity,codex,opencode", "--opencode-model", model,
                     "--brief", brief, "--query", "Restaurante para cuatro jugadores PRIVADO25",
                     "--auto-rotate", "--cross-review", *flags)
        self.assertEqual(len(active), 2)
        for _ in range(12):
            if state["phase"] == "done":
                break
            self.assertEqual(state["phase"], "waiting")
            state = call("resume", *flags)
        self.assertEqual(state["phase"], "done")
        self.assertEqual(state["donor_count"], 6)
        self.assertFalse(state["authorized_extra_cents"] or state["published"] or active)
        self.assertEqual(call("resume", *flags), state)
        self.assertEqual(len(prompted), 12)
        self.assertEqual(client.check.call_count, 12)
        jobs = state["jobs"].values()
        self.assertEqual({job["turn"]["agent"] for job in jobs}, set(policy25.AGENTS))
        self.assertEqual(len({job["receipt"]["sha256"] for job in jobs}), 6)
        for job in jobs:
            self.assertNotEqual(job["turn"]["agent"], job["review"]["agent"])
            self.assertEqual(job["review"]["phase"], "received")
            self.assertFalse(job["receipt"]["executed"])
            blob = variants.content(tour.home("ronda"), job["receipt"]["sha256"])
            self.assertIn(b"DONANTE25", blob)
        result = state["result"]
        report = json.loads((root / result["report"]).read_bytes())
        self.assertEqual(len(report["comparison"]["pairs"]), 15)
        self.assertEqual(set(report["hud"]), set("abcdef"))
        self.assertIn("568 × 260", (root / result["summary"]).read_text(encoding="utf-8"))
        for proposal in report["hud"].values():
            self.assertLessEqual(proposal["metrics"]["phone_peak_pct"], 20)
            self.assertGreaterEqual(len(proposal["viewports"]), 10)
        self.assertTrue(all(row["targets"]["camara"] == 73 for row in report["donors"].values()))
        for key in ("export", "summary", "board", "report"):
            self.assertNotIn(b"DONANTE25", (root / result[key]).read_bytes())
        with ZipFile(root / result["bundle"]) as archive:
            self.assertTrue(any(path.startswith("Final/") for path in archive.namelist()))
            for name in archive.namelist():
                self.assertNotIn(b"DONANTE25", archive.read(name))
        audit = call("audit")
        self.assertTrue(audit["passed"] and audit["reproducible"])
        self.assertEqual(audit["donor_count"], 6)
        self.assertEqual(audit["place_sha256"], tc.file_sha(root / result["export"]))
