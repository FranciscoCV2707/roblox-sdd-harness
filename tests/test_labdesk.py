"""Contratos del escritorio sin requerir pantalla, red, Studio ni binarios de juego."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.rbx import labdesk as desk, labrecipe, toolchain as tc


class LabDesktopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        root = patch.object(tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.report = "build/lab/viaje/run-20261224T160000Z-bd34/report.json"

    def write(self, rel, contents="{}"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def test_form_round_trip_through_cli(self):
        parser = argparse.ArgumentParser()
        labrecipe.flags(parser)
        args = desk.build_args("viaje", "Sigue el sendero de 9 balizas por el bosque.")
        self.assertNotIn("auto", args)
        data, _ = labrecipe.parse(parser.parse_args(args[2:]))
        self.assertEqual((data["mode"], data["family"], data["count"]), ("route", "journal", 9))
        args = desk.build_args("viaje", mode="team", family="sport", layout="court", title="Día de juego",
                               seed="0", players="16", count="3")
        data, _ = labrecipe.parse(parser.parse_args(args[2:]))
        self.assertEqual(data, dict(schema=1, id="viaje", mode="team", family="sport", layout="court",
                                    title="Día de juego", seed=0, players=16, count=3))
        self.assertIn("--from-plan", desk.build_args("viaje", from_plan=True))

    def test_reject_invalid_settings_before_running(self):
        for invalid in (dict(key="../viaje"), dict(key="con"), dict(title="i"*49), dict(prompt="a"*2001),
                        dict(title="x\0y"), dict(prompt=""), dict(count="17"), dict(count="2"), dict(mode="ai"),
                        dict(seed="1000000"), dict(players="0"), dict(players="17"), dict(layout="else"),
                        dict(family="unknown"), dict(seed="1.5")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                desk.build_args(**({"key":"viaje", "prompt":"ruta"} | invalid))

    def test_form_does_not_become_commands_or_flags(self):
        prompt = '--execute\n"á" && echo 1'
        args = desk.build_args("viaje", prompt, title="--from-plan")
        reply = {"passed":True, "report":self.report}
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(reply))) as run, \
                patch.object(desk, "verified") as verify:
            self.assertEqual(desk.invoke(args), (self.report, reply))
        verify.assert_called_once_with(self.report)
        cmd, options = run.call_args.args[0], run.call_args.kwargs
        self.assertEqual(cmd[-len(args):], args)
        self.assertIn('--prompt=--execute "á" && echo 1', cmd)
        self.assertIn("--title=--from-plan", cmd)
        self.assertNotIn("--execute", cmd)
        self.assertFalse(options["shell"])
        self.assertEqual(options["cwd"], self.root)
        self.assertEqual(options["env"]["RBX_ASSETS_OFFLINE"], "1")
        self.assertEqual(options["env"]["RBX_SKILLS_OFFLINE"], "1")
        self.assertEqual(options["stdin"], subprocess.DEVNULL)

    def test_wrong_operation_or_path_never_runs(self):
        with patch.object(subprocess, "run") as run:
            for request in (["setup"], ["lab","advise","--execute"], ["lab","check","../report.json"],
                            ["lab","build","viaje","--agent=codex","--execute"], ["lab","build","viaje","--exe"],
                            ["lab","build","../x"], ["lab","check",self.report,"--extra"]):
                with self.subTest(request=request), self.assertRaises(ValueError):
                    desk.invoke(request)
            run.assert_not_called()

    def test_map_uses_the_generated_world_and_keeps_markers_in_view(self):
        for layout in labrecipe.LAYOUTS:
            for mode in labrecipe.MODES:
                with self.subTest(layout=layout, mode=mode):
                    canvas = Mock()
                    spec = dict(layout=layout, mode=mode, family="arcade", seed=0, count=16)
                    desk.draw_map(canvas, spec, 410, 260)
                    self.assertEqual(canvas.create_oval.call_count, 16)
                    self.assertEqual(canvas.create_polygon.call_count, 1)
                    self.assertEqual(canvas.create_line.called, mode == "route")
                    for oval in canvas.create_oval.call_args_list:
                        x1, y1, x2, y2 = oval.args
                        self.assertTrue(0 < x1 < x2 < 410 and 0 < y1 < y2 < 260)

    def test_reader_revalidates_sources_and_limits_text(self):
        folder = self.write(self.report).parent
        (folder / "Rules.luau").write_text("a"*64001, encoding="utf-8")
        with patch.object(desk, "verified") as verify:
            text = desk.preview(self.report, "Rules.luau")
            self.assertIn("truncada", text)
            verify.assert_called_once_with(self.report)
            verify.side_effect = ValueError("cambió")
            with self.assertRaises(ValueError):
                desk.preview(self.report, "Rules.luau")
            with self.assertRaises(ValueError):
                desk.preview(self.report, "game.zip")

    def test_failed_or_mismatched_result_never_opens(self):
        self.write(self.report)
        with patch.object(subprocess, "run") as run, patch.object(desk, "verified") as verify:
            for code, data in ((1,{}), (0,[]), (0,{"passed":False, "report":self.report}),
                               (0,{"passed":True, "report":self.report.replace("viaje", "otro")})):
                run.return_value = subprocess.CompletedProcess([], code, json.dumps(data), "Falló el proceso")
                with self.assertRaises(ValueError):
                    desk.invoke(["lab", "check", self.report])
            verify.assert_not_called()

    def test_history_ignores_strays_and_orders_newest_first(self):
        self.assertEqual(desk.history(), [])
        other = self.report.replace("viaje","antes")
        os.utime(self.write(other), (1, 1))
        os.utime(self.write(self.report), (2, 2))
        self.write("build/lab/viaje/otro/report.json")
        self.write("build/lab/viaje/run-incomplete/other.json")
        self.assertEqual([row[1] for row in desk.history()], [self.report, other])
        for invalid in ("https://example.org/report.json", "../" + self.report, self.report.replace("viaje",".."),
                        self.report.replace("report.json","game.zip"), self.report.replace("/","\\")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                desk.report_path(invalid)
        with self.assertRaises(ValueError):
            desk.artifact(self.report, "../secrets.txt")

    def test_symlinks_excluded_when_supported(self):
        report = self.write(self.report)
        linked = report.parent.parent / "run-link"
        try:
            linked.symlink_to(report.parent, target_is_directory=True)
        except (NotImplementedError, OSError):
            return
        self.assertEqual([row[1] for row in desk.history()], [self.report])
        (report.parent / "index.html").symlink_to(report)
        with self.assertRaises(ValueError):
            desk.artifact(self.report, "index.html")

    def test_os_open_requires_verification_and_fixed_file(self):
        folder = self.write(self.report).parent
        target = folder / "index.html"
        target.write_text("demo", encoding="utf-8")
        with patch.object(os, "startfile", create=True) as windows, patch.object(subprocess, "Popen") as posix, \
                patch.object(desk, "verified", side_effect=ValueError("cambió")) as verify:
            with self.assertRaises(ValueError):
                desk.launch(self.report, "Rules.luau")
            with self.assertRaises(ValueError):
                desk.launch(self.report, "index.html")
            verify.assert_called_once_with(self.report)
            windows.assert_not_called()
            posix.assert_not_called()
            verify.side_effect = None
            desk.launch(self.report, "index.html")
            if os.name == "nt":
                windows.assert_called_once_with(str(target))
            else:
                self.assertEqual(posix.call_args.args[0][-1], str(target))
                self.assertFalse(posix.call_args.kwargs["shell"])

    def test_doctor_displays_remedy_even_on_nonzero_status(self):
        data = dict(system="test", python="3.10", checks=[
            dict(name="Rojo", required=True, ok=False, action="Ejecuta setup"),
            dict(name="Studio", required=False, ok=False, action=""),
        ])
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1, json.dumps(data))):
            message = desk.diagnostics(desk.invoke(["doctor", "--json"]))
        self.assertIn("Ejecuta setup", message)
        self.assertIn("Opcional", message)

    def test_single_worker_reports_result_and_error_on_main_thread(self):
        ui = object.__new__(desk.Desktop)
        ui.busy, ui.queue = False, desk.Queue()
        ui.status, ui.progress, ui.buttons, ui.root, ui.error = (Mock() for _ in range(5))
        fn, finish = Mock(return_value="OK"), Mock()
        with patch.object(desk, "Thread") as thread:
            ui.start("Probando", fn, finish)
            ui.start("Otra", fn, finish)
            thread.assert_called_once()
            thread.call_args.kwargs["target"]()
            finish.assert_not_called()
            ui.root.after.call_args.args[1]()
            finish.assert_called_once_with("OK")
            self.assertFalse(ui.busy)
            fn.side_effect = ValueError("error")
            ui.start("Otra", fn, finish)
            thread.call_args.kwargs["target"]()
            ui.root.after.call_args.args[1]()
            ui.error.assert_called_once_with(fn.side_effect)
            self.assertFalse(ui.busy)

    def test_cli_fallback_when_tk_is_not_installed(self):
        with patch.dict(sys.modules, {"tkinter": None}), self.assertRaisesRegex(ValueError, "harness.py lab build"):
            desk.run(None)
