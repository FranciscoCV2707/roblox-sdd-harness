import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import panel


class PanelTests(unittest.TestCase):
    def test_read_only_and_manual_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            work = root / ".agent-team"
            work.mkdir()
            (work/"manual-unidad.json").write_text('{"agent":"claude","status":"claimed","ticket":"sensible"}')
            rows = [dict(id=1, name="unidad", status="pending")]
            with patch.object(panel.tc, "ROOT", root), patch.object(
                    panel.skill_state, "directory", return_value=root/".harness-cache/roblox-skills"
            ), patch.object(panel.quality, "backlog", return_value=rows), patch.object(
                panel.team, "availability", side_effect=lambda w,a,n:dict(agent=a, state="unknown", left=None, source="local")
            ):
                snap = panel.snapshot()
                self.assertIsNone(snap["billing"])
                self.assertEqual(snap["tasks"][0]["agent"], "claude")
                self.assertNotIn("sensible", str(snap))
                self.assertEqual(len(list(work.iterdir())), 1)

    def test_control_characters(self):
        data = dict(agents=[], tasks=[], warnings=["a\x1b[33m\t\nb"], billing=None,
                    completed=0, total=0, resources=dict(cores=1, free_gib=4, cpu_pct=0, available_mib=512))
        line = list(panel.wire(data))[-1]
        self.assertNotIn("\x1b", line)
        self.assertNotIn("\n", line)
        self.assertEqual(line.count("\t"), 1)

    @unittest.skipUnless(shutil.which("rustc"), "Compilador opcional de la TUI")
    def test_rust(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / ("panel-tests.exe" if os.name == "nt" else "panel-tests")
            subprocess.run(["rustc", "--test", "--edition=2021", "tui/main.rs", "-o", str(binary)],
                           cwd=panel.tc.ROOT, timeout=90, check=True)
            subprocess.run([str(binary)], capture_output=True, check=True, timeout=10)
