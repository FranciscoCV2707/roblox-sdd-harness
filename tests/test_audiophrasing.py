"""Contraste de estructura, independiente de la afinación y del desplazamiento fino."""
import unittest

from tools.rbx import audioscore, audioedit, audioqa, audiowave


class Phrasing(unittest.TestCase):
    def test_four_voices_for_five_styles(self):
        for style in audioscore.PROGRAMS:
            for seed in range(20):
                plan = dict(style=style, key="D", mode="major", bars=16, seed=seed, bpm=105)
                score = audioscore.compose(plan)
                audioedit.validate(plan, score)
                report = audioqa.rhythms(score)
                for voice in ("bass", "pad", "drums", "melody"):
                    self.assertGreaterEqual(report[voice]["distinct"], 3, (style, seed, voice))
                    self.assertLess(report[voice]["dominant"], .75, (style, seed, voice))

    def test_same_rhythm_with_different_notes_and_timing(self):
        plan = dict(style="organic", key="D", mode="major", bars=16, seed=812, bpm=105)
        score = audioscore.compose(plan)
        score["stems"]["base"] = [dict(voice="bass", tick=960*i+j*240+i, note=30+i, duration=60,
                                        velocity=77-i) for i in range(16) for j in (0, 1, 2)]
        self.assertEqual(audioqa.rhythms(score)["bass"]["distinct"], 1)
        self.assertTrue(any("bass" in t for t in audioqa.review_score(score)))

    def test_percussion_voicing(self):
        for note in (36, 38, 42):
            self.assertNotEqual(audiowave._drum(note, True, 0), audiowave._drum(note, True, 2))

    def test_personal_groove(self):
        from array import array
        from pathlib import Path
        import tempfile
        from tools.rbx import audiogroove
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"golpes.wav"
            samples = array("h", [0]) * 64000
            for i in range(8):
                samples[8000*i+(640 if i % 2 else 0)] = 12000 if i % 2 else 18000
            audiowave._write(path, samples)
            pattern = audiogroove.measure(path, 120)
            self.assertEqual(pattern["beats"][2][0], 10)
            plan = dict(style="organic", key="D", mode="major", bars=8, seed=812, bpm=120)
            score = audiogroove.interpret(plan, pattern)
            raw = audioscore.compose(plan)
            self.assertNotEqual(score, raw)
            for layer in score["stems"]:
                self.assertEqual(sorted(x["note"] for x in score["stems"][layer]),
                                 sorted(x["note"] for x in raw["stems"][layer]))
            with self.assertRaises(ValueError):
                audiogroove.measure(path, 99)
            audiowave._write(path, array("h", [0])*64000)
            with self.assertRaises(ValueError):
                audiogroove.measure(path, 120)
