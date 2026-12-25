"""La partitura editable, los tres bucles y su mezcla proceden de los mismos eventos."""
from array import array
import json
from pathlib import Path
import sys
import tempfile
import unittest
import wave

from tools.rbx import audioscore

PLAN = dict(style="organic", key="D#", mode="minor", seed=147, bpm=173, bars=4)


class AudioScoreTests(unittest.TestCase):
    def test_controlled_variation(self):
        score = audioscore.compose(PLAN)
        self.assertEqual(score, audioscore.compose(dict(PLAN, title="Otro título")))
        self.assertNotEqual(score["stems"], audioscore.compose(dict(PLAN, seed=90))["stems"])
        for style in ("retro", "cinematic", "organic", "electronic", "ambient"):
            large = audioscore.compose(dict(PLAN, bars=32, bpm=60, style=style, key="B", mode="major"))
            for events in large["stems"].values():
                self.assertTrue(events)
                for event in events:
                    self.assertTrue(0 <= event["tick"] < event["tick"] + event["duration"] <= large["ticks"])
                    self.assertTrue(0 < event["note"] <= 127)
                    self.assertTrue(0 < event["velocity"] <= 127)

    def test_limits_before_render(self):
        for k, value in dict(style="unknown", seed=True, bars=9999, bpm=1, key="X", mode="auto").items():
            with self.assertRaises(ValueError, msg=k):
                audioscore.compose(dict(PLAN, **{k: value}))

    def test_loop_stems_and_midi(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Con espacio"
            paths = audioscore.render_music(PLAN, folder)
            self.assertEqual(set(paths), {"base", "pulse", "lead"})
            score = json.loads((folder / "score.json").read_text(encoding="utf-8"))
            self.assertEqual(score, audioscore.compose(PLAN))
            midi = (folder / "score.mid").read_bytes()
            self.assertTrue(midi.startswith(b"MThd"))
            self.assertEqual(midi.count(b"MTrk"), 4)
            takes = {}
            for stem, path in dict(paths, preview=folder / "preview.wav").items():
                with wave.open(str(path)) as f:
                    self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (32000, 1, 2))
                    self.assertEqual(f.getnframes(), round(32000 * 60 * 16 / PLAN["bpm"]))
                    data = array("h", f.readframes(f.getnframes()))
                    if sys.byteorder == "big":
                        data.byteswap()
                self.assertGreater(max(map(abs, data)), 1500)
                self.assertLess(max(map(abs, data)), 30000)
                self.assertLess(abs(data[0] - data[-1]), 700)
                takes[stem] = data
            self.assertEqual(takes["preview"], array("h", map(sum, zip(*(takes[k] for k in paths)))))
