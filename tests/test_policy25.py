import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import policy25 as p


class Policy(TestCase):
    def cfg(self, **fields):
        defaults = dict(orchestrator="herdr", agents=None, session=None, workers=None, auto_rotate=True,
                        cross_review=False, opencode_model="opencode-go/demo", share_design=False,
                        promptblox_allowance=False, native=False, mode="autonomous", author=[], count="6")
        args = argparse.Namespace(**{**defaults, **fields})
        return args, p.options(args)

    def test_rosters_and_review(self):
        args, cfg = self.cfg()
        self.assertEqual(list(p.roster(args, cfg).values()), [*p.AGENTS, "claude", "codex"])
        args.mode = "diversity"
        self.assertEqual(list(p.roster(args, cfg).values()), [*p.AGENTS, "promptblox", "ropilot"])
        args.author = ["f=rebirth"]
        self.assertEqual(p.roster(args, cfg)["f"], "rebirth")
        args.author = ["f=promptblox"]
        with self.assertRaises(ValueError):
            p.roster(args, cfg)
        cfg["blocked"].append("codex")
        self.assertEqual(p.candidates(cfg, "ropilot"), [])
        self.assertEqual(p.candidates(cfg, "codex", exclude="claude"), ["antigravity", "opencode"])
        cfg["rotate"] = False
        self.assertFalse(p.candidates(cfg, "codex"))

    def test_invalid_options(self):
        for opts in (dict(agents="codex,codex"), dict(agents="auto"), dict(session="bad&name"), dict(session="--help"),
                     dict(opencode_model="opencode/paid"), dict(opencode_model="opencode-go/../paid"),
                     dict(orchestrator="local"), dict(native=True), dict(promptblox_allowance=True)):
            with self.subTest(opts), self.assertRaises(ValueError):
                self.cfg(**opts)

    def test_no_charge_environment(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(p.env_safe())
            for name in (*p.OVERRIDES, "HARNESS_SPEND_POLICY"):
                with patch.dict(os.environ, {name:"external"}):
                    self.assertFalse(p.env_safe())

    def test_requires_positive_fresh_declaration_and_no_block(self):
        with TemporaryDirectory() as tmp, patch.object(p.tc, "ROOT", Path(tmp).resolve()), \
                patch.object(p.time, "time", return_value=1000), patch.object(p.team, "availability") as live:
            live.return_value = dict(state="included")
            for agent in p.AGENTS:
                path = p.tc.ROOT / ".agent-team" / f"availability-{agent}.json"
                self.assertFalse(p.declared(agent))
                for until in (999, 1000, 1001, 87401, True):
                    p.team.save(path, dict(state="included", until=until, left=30))
                    self.assertEqual(p.declared(agent), until == 1001)
                p.team.save(path, dict(state="exhausted", until=1001, left=None))
                self.assertFalse(p.declared(agent))
            p.team.save(path, dict(state="included", until=1001, left=30))
            live.return_value = dict(state="exhausted")
            self.assertFalse(p.declared(agent))

    def test_resource_pressure_limits_new_launches(self):
        info = dict(cores=12, free_ram_mib=16000, cpu_percent=5, free_disk_mib=5000)
        with patch.object(p.budget13, "_resources", return_value=info), \
                patch.object(p.perf14, "workers", return_value=4), \
                patch.object(p.shutil, "disk_usage", return_value=argparse.Namespace(free=20*2**30)):
            self.assertEqual(p.capacity(), 4)
            self.assertEqual(p.capacity(2), 2)
            info.update(cpu_percent=90)
            self.assertEqual(p.capacity(), 1)
            info.update(cpu_percent=99)
            self.assertEqual(p.capacity(), 0)
            info.update(cpu_percent=3, free_ram_mib=1000)
            self.assertEqual(p.capacity(), 0)
            info.update(free_ram_mib=16000, free_disk_mib=400)
            self.assertEqual(p.capacity(), 0)
