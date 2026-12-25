"""La medición local es opcional y conserva el resultado de cada comando."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.rbx import meter14 as m


class MeterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / "datos de prueba" / "medidas.jsonl"
        env = patch.dict(os.environ, RBX_MEASURE_FILE=str(self.log))
        env.start()
        self.addCleanup(env.stop)

    def rows(self):
        return [json.loads(line) for line in self.log.read_bytes().splitlines()]

    def test_disabled_delegates_to_subprocess_unchanged(self):
        del os.environ["RBX_MEASURE_FILE"]
        with patch.object(subprocess, "run") as direct:
            self.assertIs(m.run(["rojo"], check=True), direct.return_value)
            direct.assert_called_once_with(["rojo"], check=True)
        self.assertFalse(self.log.exists())

    def test_real_process_stdin_stdout_and_privacy(self):
        secret = "PRIVATE_VALUE"
        cmd = [sys.executable, "-c", "x=bytearray(4*1024*1024);sum(range(500000));print(input())", secret]
        result = m.run(args=cmd, input=secret, text=True, capture_output=True, check=True, timeout=15)
        self.assertEqual(result.stdout.strip(), secret)
        self.assertEqual(result.stderr, "")
        self.assertNotIn(secret, self.log.read_text())
        self.assertNotIn(str(Path(sys.executable).parent), self.log.read_text())
        row, = self.rows()
        self.assertEqual(row["tool"], "python")
        self.assertEqual(row["parent_pid"], os.getpid())
        self.assertEqual(row["status"], "ok")
        self.assertGreater(row["seconds"], 0)
        if sys.platform.startswith("linux") or sys.platform == "win32":
            self.assertIsNotNone(row["cpu_seconds"])
            self.assertGreaterEqual(row["cpu_seconds"], 0)
            self.assertAlmostEqual(row["cpu_percent"], row["cpu_seconds"] * 100 / row["seconds"] / row["cores"])
        if sys.platform.startswith("linux"):
            self.assertGreaterEqual(row["peak_mib"], 4)

    def test_failure_timeout_and_missing_program(self):
        cmd = [sys.executable, "-c", "import sys;print('bad',file=sys.stderr);sys.exit(7)"]
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            m.run(cmd, check=True, capture_output=True)
        self.assertEqual(raised.exception.returncode, 7)
        self.assertEqual(raised.exception.stderr.strip(), b"bad")
        with self.assertRaises(subprocess.TimeoutExpired):
            m.run([sys.executable, "-c", "import time;time.sleep(5)"], timeout=.1, capture_output=True)
        with self.assertRaises(FileNotFoundError):
            m.run([str(self.log.parent / "SECRET_EXE")])
        self.assertEqual([row["status"] for row in self.rows()], ["failed", "timeout", "error"])
        self.assertNotIn("SECRET_EXE", self.log.read_text())
        stats = m.summary(self.log)["tools"]
        self.assertEqual(stats["python"]["failures"], 2)
        self.assertIsNone(stats["other"]["cpu_seconds"])

    def test_bad_log_path_preserves_result(self):
        self.log.parent.write_text("occupied")
        self.assertEqual(m.run([sys.executable, "-c", "raise SystemExit(9)"]).returncode, 9)
        self.assertEqual(m.summary(self.log), {"calls": 0, "tools": {}})

    def test_incompatible_options(self):
        with self.assertRaises(ValueError):
            m.run(["rojo"], stdin=subprocess.PIPE, input=b"")
        with self.assertRaises(ValueError):
            m.run(["rojo"], capture_output=True, stdout=subprocess.PIPE)

    def test_concurrent_children(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(m.run, [[sys.executable, "-c", "pass"]] * 6))
        report = m.summary(self.log)
        self.assertEqual(report["calls"], 6)
        self.assertEqual(report["tools"]["python"]["failures"], 0)
        if sys.platform.startswith("linux"):
            self.assertEqual(report["tools"]["python"]["measured"], 6)

    def test_grouped_cpu_weighting_missing_samples_and_incomplete_log(self):
        for argv, tool in (([r"C:\Program Files\Lune.exe"], "lune"), (["luau"], "luau"),
                           ([Path("/bin/rojo")], "rojo"), ([b"BLENDER.EXE"], "blender"),
                           ("lune run --secret", "other")):
            self.assertEqual(m._tool(argv), tool)
        self.log.parent.mkdir()
        rows = [dict(tool="lune", status="ok", seconds=1, cpu_seconds=1, cpu_percent=50, peak_mib=12),
                dict(tool="lune", status="ok", seconds=3, cpu_seconds=.6, cpu_percent=10, peak_mib=20),
                dict(tool="lune", status="failed", seconds=5),
                dict(tool="INVALID", status="ok", seconds=1), {"tool": []}]
        self.log.write_text("".join(json.dumps(row) + "\n" for row in rows) + "{")
        self.assertEqual(m.summary(self.log), {"calls": 3, "tools": {"lune": dict(
            calls=3, failures=1, seconds=9, measured=2, cpu_seconds=1.6, cpu_percent=20, peak_mib=20)}})

    def test_windows_counter_widths_and_units(self):
        kernel = Mock()

        def times(handle, start, stop, system, user):
            self.assertEqual(handle, 2**35)
            system._obj.value = 2_500_000
            user._obj.value = 10_000_000
            return True

        def memory(handle, pointer, length):
            self.assertIn(length, (40, 72))
            pointer._obj.PeakWorkingSetSize = 15 * 1024 * 1024
            return True

        kernel.GetProcessTimes.side_effect = times
        kernel.K32GetProcessMemoryInfo.side_effect = memory
        self.assertEqual(m._windows(2**35, kernel), (1.25, 15))
        kernel.GetProcessTimes.side_effect = kernel.K32GetProcessMemoryInfo.side_effect = None
        kernel.GetProcessTimes.return_value = kernel.K32GetProcessMemoryInfo.return_value = False
        self.assertEqual(m._windows(1, kernel), (None, None))

    def test_windows_append_requests_eof_in_one_write(self):
        kernel, runtime = Mock(), Mock()
        runtime.get_osfhandle.return_value = 2**35
        with patch.dict(sys.modules, msvcrt=runtime), patch("ctypes.WinDLL", return_value=kernel, create=True):
            m._windows_append(9, b"{}\n")
        runtime.get_osfhandle.assert_called_once_with(9)
        kernel.WriteFile.assert_called_once()
        handle, data, size, _, control = kernel.WriteFile.call_args.args
        self.assertEqual((handle, data, size), (2**35, b"{}\n", 3))
        self.assertEqual((control._obj.offset, control._obj.offset_high), (0xffffffff, 0xffffffff))
