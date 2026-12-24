import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from tools.rbx import rehearsal as r


class RehearsalTests(unittest.TestCase):
    def test_faro_requires_both_votes_and_both_panels(self):
        client = dict(frames=60, fps=31, memoryMb=500, worstFrameMs=40, hud=1)
        report = dict(ticket="Faro_ID", players=2, clients=[client, dict(client)],
                      firstWaits=True, replay=True, victory=True)
        self.assertEqual(r.st.validate(report, "Faro_ID"), [])
        report["firstWaits"] = False
        report["clients"][1]["hud"] = 0
        self.assertEqual(len(r.st.validate(report, "Faro_ID")), 2)

    def test_only_local_qa_and_no_stale_output(self):
        client = MagicMock()
        client.execute.return_value = "WRONG"
        with self.assertRaises(ValueError):
            r.play(client, "s", "sample", 1)
        client.execute.return_value = "RBX_COPY_OK"
        client.call.return_value = "RBX_PLAY_sample"
        with self.assertRaises(ValueError):
            r.play(client, "s", "sample", 1)
        client.play.assert_not_called()

    def test_errors_timeout_and_capture_always_stop(self):
        for log, limit in [("error", 1), ("", 0), ("RBX_PLAY_sample", 1)]:
            client = MagicMock()
            client.execute.return_value = "RBX_COPY_OK"
            client.call.side_effect = ["", log, []]
            with self.assertRaises(ValueError):
                r.play(client, "s", "sample", limit)
            client.play.assert_called_with("s", False)

    def test_success_and_exclusive_control(self):
        with tempfile.TemporaryDirectory() as folder:
            client = MagicMock()
            client.execute.return_value = "RBX_COPY_OK"
            client.call.side_effect = ["", "RBX_PLAY_sample", []]
            img = Path(folder) / "screen.png"
            img.write_bytes(b"data")
            with patch.object(r.mcp, "save_image", return_value=dict(image=str(img))), r.control(folder):
                with self.assertRaises(FileExistsError), r.control(folder):
                    self.fail()
                self.assertEqual(r.play(client, "s", "sample", 1)["sha256"], r.tc.sha(b"data"))
                client.play.assert_called_with("s", False)
