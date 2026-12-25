import json
from pathlib import Path
import tempfile
import unittest

from tools.rbx import audioedit, audioscore


PLAN = dict(style="retro", key="F#", mode="major", seed=77, bpm=180, bars=4)


class AudioEditTests(unittest.TestCase):
    def test_edit_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "partitura"
            score = audioscore.compose(PLAN)
            score["stems"]["lead"][0]["note"] -= 1
            paths = audioedit.render(PLAN, score, out)
            self.assertEqual(set(paths), {"base", "pulse", "lead"})
            self.assertEqual(audioedit.load(out / "score.json"), score)
            self.assertEqual((out / "score.mid").read_bytes(), audioscore.midi(score))
            self.assertNotEqual((out / "score.mid").read_bytes(), audioscore.midi(audioscore.compose(PLAN)))

    def test_rejects_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "absent"
            for key, value in (("tick", -1), ("tick", True), ("duration", 961), ("duration", 0),
                               ("note", 131), ("velocity", 128), ("voice", "pad"), ("extra", 1)):
                score = audioscore.compose(PLAN)
                score["stems"]["lead"][0][key] = value
                with self.assertRaises(ValueError, msg=key):
                    audioedit.render(PLAN, score, out)
            for count in (3, 10000):
                score = audioscore.compose(PLAN)
                score["stems"]["lead"] = [score["stems"]["lead"][0]] * count
                with self.assertRaises(ValueError):
                    audioedit.render(PLAN, score, out)
            score = audioscore.compose(PLAN)
            score["stems"]["../other"] = score["stems"].pop("pulse")
            with self.assertRaises(ValueError):
                audioedit.render(PLAN, score, out)
            with self.assertRaises(ValueError):
                audioedit.render(dict(PLAN, bpm=100), audioscore.compose(PLAN), out)
            self.assertFalse(out.exists())

    def test_all_generated_styles(self):
        for style in audioscore.PROGRAMS:
            for bpm in (60, 147, 180):
                plan = dict(PLAN, bars=32, style=style, bpm=bpm)
                audioedit.validate(plan, audioscore.compose(plan))

    def test_bounded_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edit.json"
            for body in ('{"schema": 1, "schema": 2}', json.dumps({"x": " " * 400_000}), '[]'):
                path.write_text(body, encoding="utf-8")
                with self.assertRaises(ValueError):
                    audioedit.load(path)
