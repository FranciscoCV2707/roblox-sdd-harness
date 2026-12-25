import ctypes
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from tools.rbx import govern15 as g, diagnostics, perf14


class Tests(unittest.TestCase):
    def test_auto(self):
        for memory, load, expected in [(2000,10,"ultraeco"), (4000,20,"eco"), (8000,20,"balanceado"),
                                       (16000,5,"rendimiento"), (16000,95,"ultraeco")]:
            self.assertEqual(g.automatic(dict(free_ram_mib=memory,cpu_percent=load,cores=8)), expected)

    def test_lock_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            with g.pool(Path(tmp)):
                with self.assertRaises(ValueError),g.pool(Path(tmp),0):
                    self.fail()
            with g.pool(Path(tmp),0):
                pass

    def test_qos(self):
        kernel=Mock()
        def apply(_, kind, data, size):
            self.assertEqual((kind,size),(4,12))
            self.assertEqual(ctypes.cast(data,ctypes.POINTER(ctypes.c_uint32))[:3],[1,1,1])
            return 1
        kernel.SetProcessInformation.side_effect=apply
        self.assertTrue(g.qos(kernel))

    def test_pause(self):
        with perf14.environment(dict(RBX_ACTIVE_PROFILE="eco", **{k:"2" for k in perf14.THREADS})), \
                patch.object(diagnostics,"resources",return_value=dict(free_ram_mib=100,free_disk_mib=8000)), \
                patch.object(perf14,"save") as save:
            with self.assertRaisesRegex(ValueError,"reanudar"):
                g.ready("render",attempts=1)
            save.assert_called_once()
            self.assertEqual(perf14.workers(),1)
