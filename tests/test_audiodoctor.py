import unittest
from unittest.mock import patch

from tools.rbx import audio


class AudioDoctor(unittest.TestCase):
    def test_offline_cpu(self):
        with patch("shutil.which", return_value=None), patch("subprocess.run", side_effect=AssertionError):
            data = audio.doctor()
        self.assertTrue(data["native_ready"])
        self.assertFalse(data["network"] or data["installed"] or data["gpu_required"])
        self.assertFalse(any(data["optional"].values()))
