"""Diagnóstico sin iniciar proveedores, Blender, Studio ni Herdr."""
import ctypes
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools.rbx import budget13 as b, toolchain as tc


class Budget13(unittest.TestCase):
    def test_windows_cpu_and_linux_idle_are_not_work(self):
        def sample(idle, kernel, user):
            for arg, val in zip([idle, kernel, user], [30, 70, 10]):
                ctypes.cast(arg, ctypes.POINTER(ctypes.c_uint64))[0] = val
            return True
        fake = SimpleNamespace(kernel32=SimpleNamespace(GetSystemTimes=sample))
        with patch.object(ctypes, "windll", fake, create=True), patch.object(b.sys, "platform", "win32"):
            self.assertEqual(b._times(), (80, 30))
        self.assertEqual(b._linux_times("cpu  10 20 2 50 7 4 5 2 11 4\ncpu0 0"), (100, 57))
        with patch.object(b.time,"sleep"), patch.object(b, "_times", side_effect=[(80,30),(180,50)]):
            self.assertEqual(b._cpu(), 80)

    def test_windows_gpu_status_and_partial_results(self):
        row = "0, Quadro P4000, 8192, 6900, 33\n1, RTX, 12000, [N/A], N/A\n"
        with patch.object(b,"_monitor",return_value=Path("nvidia-smi.exe")), \
             patch.object(subprocess, "run", return_value=Mock(stdout=row)) as run:
            devices = b._gpu()
            self.assertEqual(devices[0]["free_mib"],6900)
            self.assertEqual(devices[1]["free_mib"],None)
            self.assertIn("memory.free",run.call_args.args[0][1])
            self.assertFalse(run.call_args.kwargs.get("shell"))
            run.side_effect = subprocess.TimeoutExpired("nvidia-smi", 3)
            self.assertEqual(b._gpu(), [])

    def test_cgroup_ceiling(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for f,v in [("cpu.max","200000 100000"),("memory.max",str(6*2**30)),("memory.current",str(3*2**30))]:
                (folder/f).write_text(v)
            self.assertEqual(b._cap(folder,16,16384), (2,3072))
            (folder/"cpu.max").write_text("max 100000")
            (folder/"memory.max").write_text("max")
            self.assertEqual(b._cap(folder,16,16384), (16,16384))

    def report(self, cpu=20, ram=9000, disk=8000, gpu=4500):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()), \
             patch.object(b, "_resources",return_value=dict(cores=6,free_ram_mib=ram,free_disk_mib=disk,
                          cpu_percent=cpu,free_vram_mib=gpu,gpus=[])), \
             patch.object(b,"_installed",return_value=True), \
             patch.object(b.diagnostics,"studio_paths",return_value=(True,True)), \
             patch.object(b.team,"availability",return_value=dict(state="included",left=75)), \
             patch.object(subprocess,"run",side_effect=AssertionError("No activar clientes")):
            return b.plan()

    def test_recommendations_never_authorize_agents(self):
        d=self.report()
        self.assertEqual(d["parallelism"],2)
        self.assertTrue(d["allow_blender"])
        self.assertEqual(d["approved_workers"],0)
        self.assertTrue(d["workstations"]["codex"]["approval_required"])
        self.assertEqual(d["workstations"]["claude"]["remaining_percent"],75)
        self.assertFalse(d["billing"])
        self.assertFalse(self.report(cpu=95)["allow_blender"])
        self.assertEqual(self.report(cpu=70)["parallelism"],1)
        self.assertEqual(self.report(ram=1000)["parallelism"],0)
        self.assertEqual(self.report(disk=1200)["parallelism"],0)
        self.assertEqual(self.report(gpu=600)["render_mode"],"cpu")
        self.assertEqual(self.report(cpu=None,ram=None)["parallelism"],0)
        json.dumps(d,allow_nan=False)

    def test_vram_is_per_board_and_busy_cards_are_excluded(self):
        devices = [dict(free_mib=8000,usage_percent=99),dict(free_mib=1200,usage_percent=3),
                   dict(free_mib=1300,usage_percent=40)]
        with patch.object(b.diagnostics,"resources",return_value=dict(free_ram_mib=4096,cores=4,free_disk_mib=6000)), \
             patch.object(b,"_cpu",return_value=1), patch.object(b,"_gpu",return_value=devices):
            self.assertEqual(b._resources()["free_vram_mib"],1300)
            devices.clear()
            self.assertIsNone(b._resources()["free_vram_mib"])

    def test_quota_expiration_and_bad_local_values(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()), \
                patch.object(b,"_installed",return_value=True), patch.object(b.time,"time",return_value=500):
            home=tc.ROOT/".agent-team"
            home.mkdir()
            record=home/"availability-opencode.json"
            record.write_text(json.dumps(dict(state="included",until=501,left=15)))
            self.assertEqual(b._workstations()["opencode"]["remaining_percent"],15)
            record.write_text(json.dumps(dict(state="included",until=499,left=15)))
            self.assertEqual(b._workstations()["opencode"]["quota"],"unknown")
            record.write_text("[")
            self.assertEqual(b._workstations()["opencode"]["quota"],"unknown")
