import ctypes as c
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.rbx import observe15 as obs


class Tests(unittest.TestCase):
    def test_windows_job(self):
        def query(handle, code, data, size, n):
            if code == 8:
                self.assertEqual(size, 96)
                a = c.cast(data,c.POINTER(obs._Accounting)).contents
                a.user, a.kernel, a.io.sent = 10000000, 12300000, 42
            if code == 9:
                c.cast(data,c.POINTER(obs._Extended)).contents.peak_job = 3*2**20
            return 1
        kernel = Mock()
        kernel.QueryInformationJobObject.side_effect = query
        row = obs.windows(kernel)
        self.assertEqual((row["write_bytes"],row["peak_commit_mib"],row["cpu_s"]),(42,3,2.23))

    def test_phase_error_and_history(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(obs.tc,"ROOT",Path(tmp).resolve()):
            with obs.session(True) as data:
                with self.assertRaises(ValueError), obs.phase("audio"):
                    raise ValueError("secret")
                info = obs.finish(data)
                self.assertNotIn("secret",str(info))
                self.assertFalse(info["phases"][0]["success"])
                for stamp in range(39):
                    obs.remember(dict(info,at_ns=stamp*3200))
                self.assertEqual(len(obs.history()),32)
                self.assertEqual(obs.history()[0]["at_ns"],38*3200)

    def test_unknown_counters(self):
        self.assertEqual(obs.delta({},{}),{})
        self.assertEqual(obs.delta(dict(scope="job"),dict(scope="different")),{})
