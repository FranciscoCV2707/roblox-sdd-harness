"""Pruebas acústicas con señales de laboratorio y partituras del harness."""
from array import array
from math import sin, tau
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave

from tools.rbx import audioqa, audioscore


class AudioQATests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name)/"entrada.wav"
        self.dest = self.source.with_name("otra.wav")
        self.signal = [round(3200*sin(tau*i/80)) for i in range(32000)]

    def write(self, samples, rate=32000):
        data = array("h", samples)
        if sys.byteorder == "big":
            data.byteswap()
        with wave.open(str(self.source), "wb") as f:
            f.setparams((1, 2, rate, len(data), "NONE", "PCM"))
            f.writeframes(data)

    def test_pcm_levels_and_duration(self):
        self.write(self.signal)
        report = audioqa.inspect(self.source, True, 32000)
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["seconds"], 1)
        self.assertAlmostEqual(report["peak_dbfs"], -20.21, places=1)
        self.assertAlmostEqual(report["rms_dbfs"], -23.22, places=1)
        self.assertFalse(audioqa.inspect(self.source, False, 31999)["passed"])
        self.write(self.signal, 44100)
        self.assertFalse(audioqa.inspect(self.source, False)["passed"])

    def test_metadata_allowed_but_not_a_second_stream(self):
        self.write(self.signal)
        raw = self.source.read_bytes()
        for extra, ok in ((b"JUNK" + struct.pack("<I", 3) + b"abc\x00", True),
                          (raw[36:], False)):
            payload = b"RIFF" + struct.pack("<I", len(raw)+len(extra)-8) + raw[8:] + extra
            self.source.write_bytes(payload)
            self.assertEqual(audioqa.inspect(self.source, True)["passed"], ok)

    def test_rejects_malformed_and_truncated(self):
        self.write(self.signal)
        raw = self.source.read_bytes()
        for payload in (b"", b"RIFF", raw[:25], raw[:-2], raw+b"extra",
                        raw[:40] + struct.pack("<I", 63999) + raw[44:],
                        raw[:40] + struct.pack("<I", 64500) + raw[44:]):
            self.source.write_bytes(payload)
            report = audioqa.inspect(self.source, True)
            self.assertFalse(report["passed"])
            self.assertTrue(report["blockers"])
            with self.assertRaises(ValueError):
                audioqa.correct(self.source, self.dest, True)
        self.assertFalse(self.dest.exists())
        with self.source.open("wb") as fp:
            fp.truncate(20_000_000)
        self.assertFalse(audioqa.inspect(self.source, False)["passed"])

    def test_refuse_to_invent_lost_samples(self):
        for signal in ([0]*3200, [4200]*3200, [32767]+self.signal, self.signal+[-32768]):
            self.write(signal)
            self.assertFalse(audioqa.inspect(self.source, False)["passed"])
            with self.assertRaises(ValueError):
                audioqa.correct(self.source, self.dest, False)
        self.assertFalse(self.dest.exists())
        self.write(self.signal + [0]*128000)
        self.assertTrue(audioqa.inspect(self.source, False)["warnings"])

    def test_taper_dc_headroom_and_protect_original(self):
        self.write([round(29800*sin(tau*i/80))+2000 for i in range(32020)])
        original = self.source.read_bytes()
        self.assertFalse(audioqa.inspect(self.source, True)["passed"])
        with self.assertRaises(ValueError):
            audioqa.correct(self.source, self.source, True)
        result = audioqa.correct(self.source, self.dest, True)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["frames"], 32020)
        self.assertLessEqual(result["peak_dbfs"], -3)
        self.assertLess(abs(result["dc_offset"]), 0.001)
        self.assertEqual(result["seam_jump"], 0)
        with self.assertRaises(ValueError):
            audioqa.correct(self.source, self.dest, True)

    def test_repetition_is_only_advice(self):
        plan = dict(style="ambient", seed=77, bpm=110, bars=8, key="C", mode="minor")
        score = audioscore.compose(plan)
        self.assertFalse(audioqa.review_score(score))
        phrase = [n for n in score["stems"]["lead"] if n["tick"] < 960]
        score["stems"]["lead"] = [dict(n, tick=n["tick"]+960*i) for i in range(8) for n in phrase]
        self.assertTrue(any("lead" in hint for hint in audioqa.review_score(score)))
