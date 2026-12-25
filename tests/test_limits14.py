"""Pruebas del presupuesto sin alterar el proceso de unittest ni abrir Studio."""
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.rbx import limits14 as limits


class Limits14(unittest.TestCase):
    def windows(self, kernel, percent=25, eco=True):
        with patch.object(limits.sys, "platform", "win32"), \
             patch.object(ctypes, "WinDLL", create=True, return_value=kernel), \
             patch.object(ctypes, "get_last_error", create=True, return_value=5):
            result = limits.apply(percent, eco)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["method"], "windows_job")
        return result

    def test_job_rate_layout_handle_size_and_order(self):
        for percent in (25, 50, 85):
            kernel = Mock()
            process, job = -1, 2**36 + 17
            kernel.GetCurrentProcess.return_value = process
            kernel.CreateJobObjectW.return_value = job
            kernel.GetPriorityClass.return_value = 0x20

            def inspect(handle, info, data, size):
                self.assertEqual((handle, info, size), (job, 15, 8))
                words = ctypes.cast(data, ctypes.POINTER(ctypes.c_uint32))
                self.assertEqual(words[:2], [5, percent * 100])
                kernel.AssignProcessToJobObject.assert_not_called()
                return 1

            kernel.SetInformationJobObject.side_effect = inspect
            result = self.windows(kernel, percent, percent == 25)
            self.assertIs(kernel.CreateJobObjectW.restype, ctypes.c_void_p)
            self.assertEqual(kernel.AssignProcessToJobObject.argtypes, (ctypes.c_void_p, ctypes.c_void_p))
            kernel.CreateJobObjectW.assert_called_once_with(None, None)
            kernel.AssignProcessToJobObject.assert_called_once_with(job, process)
            kernel.CloseHandle.assert_called_once_with(job)
            self.assertTrue(result["applied"] and result["hard_cap"])
            self.assertEqual(result["warnings"], [])
            if percent == 25:
                kernel.SetPriorityClass.assert_called_once_with(process, 0x4000)
                self.assertEqual(result["priority"], "below_normal")
            else:
                kernel.SetPriorityClass.assert_not_called()

    def test_windows_failure_never_claims_cap_or_raises_priority(self):
        for failure in ("CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject"):
            kernel = Mock()
            kernel.GetPriorityClass.return_value = 0x40
            getattr(kernel, failure).return_value = 0
            result = self.windows(kernel)
            self.assertFalse(result["applied"] or result["hard_cap"])
            self.assertIn(failure, result["warnings"][0])
            self.assertEqual(result["priority"], "idle")
            kernel.SetPriorityClass.assert_not_called()
            if failure == "CreateJobObjectW":
                kernel.CloseHandle.assert_not_called()
            else:
                kernel.CloseHandle.assert_called_once_with(kernel.CreateJobObjectW.return_value)
            if failure != "AssignProcessToJobObject":
                kernel.AssignProcessToJobObject.assert_not_called()

    def test_job_survives_priority_denied(self):
        kernel = Mock()
        kernel.GetPriorityClass.return_value = 0x20
        kernel.SetPriorityClass.return_value = 0
        result = self.windows(kernel)
        self.assertTrue(result["hard_cap"])
        self.assertEqual(result["priority"], "unchanged")
        self.assertIn("SetPriorityClass", result["warnings"][0])

    @unittest.skipUnless(sys.platform == "win32", "Requiere Job Objects de Windows")
    def test_windows_real_descendant_queries_its_job(self):
        # Consultar el job inmediato del hijo después de cerrar el handle.
        child = """
import ctypes
data = (ctypes.c_uint32 * 2)()
query = ctypes.windll.kernel32.QueryInformationJobObject
assert query(None, 15, ctypes.byref(data), ctypes.sizeof(data), None)
assert data[0] & 5 == 5 and data[1] == 2500
"""
        program = """
import subprocess, sys
from tools.rbx import limits14
report = limits14.apply(25, True)
if not report["hard_cap"]:
    print(report["warnings"])
    sys.exit(77)
subprocess.run([sys.executable, "-c", sys.argv[1]], check=True, timeout=10)
"""
        result = subprocess.run([sys.executable, "-B", "-c", program, child],
                                stdout=subprocess.PIPE, timeout=20,
                                cwd=Path(__file__).resolve().parents[1])
        if result.returncode == 77:
            self.skipTest(result.stdout.decode(errors="replace"))
        result.check_returncode()

    def test_cgroup_v2_parents_v1_and_no_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            membership = root / "membership"
            self.assertIsNone(limits._quota(root, membership))
            membership.write_text("0::/slice/cli\n")
            (root / "slice/cli").mkdir(parents=True)
            (root / "cpu.max").write_text("max 100000")
            (root / "slice/cpu.max").write_text("250000 100000")
            (root / "slice/cli/cpu.max").write_text("400000 100000")
            self.assertEqual(limits._quota(root, membership), 2.5)
            membership.write_text("3:cpu,cpuacct:/cli\n")
            (root / "cpu/cli").mkdir(parents=True)
            (root / "cpu/cli/cpu.cfs_quota_us").write_text("75000")
            (root / "cpu/cli/cpu.cfs_period_us").write_text("100000")
            self.assertEqual(limits._quota(root, membership), 0.75)
            (root / "cpu/cli/cpu.cfs_quota_us").write_text("-1")
            self.assertIsNone(limits._quota(root, membership))

    def linux(self, fake, quota=None, percent=25, eco=True):
        with patch.object(limits.sys, "platform", "linux"), patch.object(limits, "os", fake), \
             patch.object(limits, "_quota", return_value=quota):
            result = limits.apply(percent, eco)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["method"], "linux_affinity")
        self.assertFalse(result["hard_cap"])
        return result

    def test_affinity_intersection_and_nice(self):
        fake = Mock()
        fake.sched_getaffinity.side_effect = [{2, 4, 5, 7, 9, 10, 11, 12}, {2, 4}]
        fake.nice.side_effect = [3, 10]
        result = self.linux(fake, 4.5, 50)
        fake.sched_setaffinity.assert_called_once_with(0, {2, 4})
        fake.nice.assert_called_with(7)
        self.assertEqual((result["cpus_before"], result["cpus_after"]), (8, 2))
        self.assertTrue(result["applied"])

    def test_single_cpu_and_existing_lower_priority(self):
        fake = Mock()
        fake.sched_getaffinity.return_value = {8}
        fake.nice.return_value = 15
        result = self.linux(fake)
        self.assertFalse(result["applied"])
        self.assertTrue(result["warnings"])
        fake.sched_setaffinity.assert_not_called()
        fake.nice.assert_called_once_with(0)

    def test_linux_affinity_failure_and_no_priority_request(self):
        fake = Mock()
        fake.sched_getaffinity.return_value = {1, 2, 3, 4}
        fake.sched_setaffinity.side_effect = PermissionError("denied")
        result = self.linux(fake, eco=False)
        self.assertFalse(result["applied"])
        self.assertTrue(result["warnings"])
        fake.nice.assert_not_called()

    def test_unsupported_or_invalid_is_safe(self):
        with patch.object(limits.sys, "platform", "darwin"):
            result = limits.apply(25, True)
            self.assertFalse(result["applied"])
            self.assertTrue(result["warnings"])
            for invalid in (True, "25", 0, -1, 101):
                with self.assertRaises(ValueError):
                    limits.apply(invalid, False)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Requiere afinidad Linux")
    def test_linux_real_descendant_inherits_budget(self):
        program = """
import os, subprocess, sys
from tools.rbx import limits14
before = os.sched_getaffinity(0)
report = limits14.apply(25, True)
after = os.sched_getaffinity(0)
assert after <= before
if len(before) > 1 and not report["applied"]:
    assert report["warnings"]
else:
    assert len(after) <= max(1, len(before) // 4)
subprocess.run([sys.executable, "-c",
    f"import os; assert os.sched_getaffinity(0) == {after!r} and os.nice(0) == {os.nice(0)}"],
    check=True, timeout=10)
"""
        subprocess.run([sys.executable, "-B", "-c", program], check=True, timeout=20,
                       cwd=Path(__file__).resolve().parents[1])
