"""Ruido de calibración y pulsos de prueba. No requieren contenido externo ni un dispositivo."""
import argparse
from array import array
import contextlib
from io import StringIO
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (audiofx, audioplan as ap, audioqa, audiorights, audiotake as at,
                       gameplan as gp, sound21 as snd, toolchain as tc)


class Sound(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        patcher = patch.object(tc, "ROOT", self.project)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.parser = argparse.ArgumentParser()
        snd.register(self.parser.add_subparsers(dest="cmd", required=True))
        config = argparse.ArgumentParser()
        ap.options(config)
        plan = ap.design(config.parse_args(["qa", "--prompt", "prueba", "--bars", "4", "--bpm", "120"]))
        plan["effects"] = {"step": "step"}
        plan["states"] = {k: dict(base=n, pulse=0, lead=0)
                          for k, n in (("explore", .25), ("action", .5), ("mute", 0))}
        self.plan = audiofx.expand(plan, 3, ["wood"])
        self.root = at.folder("qa", "main")
        self.root.mkdir(parents=True)
        sources = {k: dict(origin="synth") for k in ["base", *self.plan["effects"]]}
        for i, key in enumerate(sources):
            samples = self.noise(i, 2*snd.RATE if key == "base" else 2000)
            (self.root / (key + ".wav")).write_bytes(snd._wav(samples))
        self.doc = at.seal(self.root, self.plan, sources, {})
        self.source = self.project / "a.wav"
        self.source.write_bytes(snd._wav(self.noise(456, 1000)))
        self.row = dict(wav="a.wav", author="Ejemplo", license="own", source="archivo de campo",
                        proof="sesión 007", modifications="corte y nivel", gain_db=-3, delay_ms=5, cents=12)
        self.file = self.project / "banco.json"
        self.bank = "bank qa --recordings banco.json --event step --surface wood --to pasos"

    @staticmethod
    def noise(seed, size):
        return array("h", random.Random(seed).choices([-5000, 5000], k=size))

    def args(self, command):
        return self.parser.parse_args(["sound", *command.split()])

    def call(self, command):
        args = self.args(command)
        out = StringIO()
        with contextlib.redirect_stdout(out):
            args.handler(args)
        result = json.loads(out.getvalue())
        self.assertEqual(result["charges"], 0)
        self.assertFalse(result["sent"] or result["published"])
        return result

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg opcional")
    def test_real_meter_transition_and_silence(self):
        report = self.call("compare qa --at 1.81 --sync bar")
        self.assertAlmostEqual(report["delta_lu"], 6.02, delta=.25)
        self.assertTrue(any("action" in w for w in report["warnings"]))
        self.assertGreater(report["states"]["action"]["true_peak_dbtp"], -22)
        self.assertEqual(report["timing"]["start_frame"], 2*snd.RATE)
        self.assertEqual(report["timing"]["loop_frame"], 0)
        self.assertEqual(gp.read(self.root / "loudness.json")["states"], report["states"])
        clip = self.project / report["preview"]
        self.assertEqual(tc.file_sha(clip), report["preview_sha256"])
        self.assertEqual(len(audioqa._read(clip)), 144000)
        report = self.call("compare qa --to-state mute")
        self.assertIsNone(report["delta_lu"])
        self.assertIsNone(report["states"]["mute"]["true_peak_dbtp"])
        self.assertIsNone(report["states"]["mute"]["lufs"])

    def test_limit_failure_and_meter_unavailable(self):
        with patch.object(shutil, "which", return_value=None), self.assertRaisesRegex(ValueError, "FFmpeg"):
            snd.compare(self.args("compare qa"))
        self.assertFalse((self.root / "loudness.json").exists())
        with patch.object(shutil, "which", return_value="ffmpeg"), patch.object(
                snd, "_meter", return_value=dict(lufs=-12, true_peak_dbtp=1)):
            with self.assertRaises(SystemExit):
                self.call("compare qa")
        self.assertFalse(gp.read(self.root / "loudness.json")["passed"])
        for flag in ("--at nan", "--fade-beats 0", "--to-state unknown", "--max-peak 1"):
            with self.assertRaises(ValueError):
                snd.compare(self.args("compare qa " + flag))

    def test_continuous_phase_and_quantization(self):
        start = array("f", [0, .2, .7])
        finish = array("f", [.9, .6, .3])
        samples, sync = snd._cue(start, finish, 123, .51, "beat", 1)
        self.assertEqual(sync["start_frame"], round(2 * 60 * snd.RATE / 123))
        i = sync["preview_frame"]
        self.assertEqual(samples[i], start[sync["loop_frame"]])
        j = sync["fade_frames"]
        self.assertEqual(samples[i+j], finish[(sync["start_frame"] + j) % len(finish)])
        self.assertEqual(snd._cue(start, finish, 120, .5, "beat", 1)[1]["start_frame"], 16000)

    def test_meter_never_passes_file_paths_or_accepts_invalid_metrics(self):
        with patch.object(snd.subprocess, "run") as process:
            process.return_value.stderr = b'{"input_i":"nan", "input_tp":"-8", "input_lra":"1"}'
            with self.assertRaisesRegex(ValueError, "loudnorm"):
                snd._meter("ffmpeg", array("f", [0]))
            argv = process.call_args.args[0]
            self.assertEqual(argv[argv.index("-i")+1], "pipe:0")
            self.assertEqual(argv[argv.index("-protocol_whitelist")+1], "pipe")
            self.assertFalse(process.call_args.kwargs.get("shell", False))

    def test_recordings_are_bound_and_do_not_approve_rights(self):
        second = self.project / "b.wav"
        second.write_bytes(snd._wav(self.noise(700, 1500)))
        licensed = dict(self.row, wav="b.wav", license="CC-BY-4.0", source="https://example.org/sample",
                        proof="https://creativecommons.org/licenses/by/4.0/", credit="Autora de prueba")
        ap.save(self.file, dict(schema=1, files=[self.row, licensed]))
        result = self.call(self.bank)
        self.assertEqual(result["rights"], "pending")
        self.assertEqual(result["preserved"], ["step_wood_v3"])
        self.assertTrue(self.call(self.bank)["cached"])
        root, doc = at.load("qa", "pasos")
        source = doc["sources"]["step_wood_v1"]
        self.assertEqual(source["origin"], "recording")
        self.assertEqual(source["sha256"], tc.file_sha(self.source))
        self.assertEqual(source["declaration_sha256"], gp.digest(self.row))
        self.assertNotIn("proof", source)
        self.assertEqual(doc["sources"]["step_wood_v2"]["origin"], "licensed")
        self.assertFalse(audiorights.verify(doc, audiorights.draft(doc), remote=False)["passed"])
        pcm = audioqa._read(root / "step_wood_v1.wav")
        self.assertFalse(any(pcm[:160]))
        self.assertNotEqual(len(pcm), 1160)
        self.assertLess(max(map(abs, pcm)), 5000)
        self.assertEqual(at.load("qa", "main")[1], self.doc)
        self.assertEqual(doc["files"]["base.wav"], self.doc["files"]["base.wav"])
        self.assertEqual(self.call("listen qa --take pasos")["banks"]["step/wood"]["recorded"], 2)
        self.source.write_bytes(snd._wav(self.noise(701, 1000)))
        with self.assertRaises(ValueError):
            snd.bank(self.args(self.bank))

    def test_rejects_missing_license_bad_paths_duplicates_and_clipping(self):
        for change in (dict(license="CC-BY-NC-4.0"), dict(proof=""), dict(license="AI"), dict(author="<autor>"),
                       dict(wav="../a.wav"), dict(delay_ms=True), dict(sha256="err"),
                       dict(cents=50), dict(gain_db=float("inf"))):
            self.file.write_text(json.dumps(dict(schema=1, files=[dict(self.row, **change)])), encoding="utf-8")
            with self.assertRaises(ValueError):
                snd.bank(self.args(self.bank))
        ap.save(self.file, dict(schema=1, files=[self.row, dict(self.row, gain_db=0)]))
        with self.assertRaisesRegex(ValueError, "idénticas"):
            snd.bank(self.args(self.bank))
        self.assertFalse(at.folder("qa", "pasos").exists())
        with self.assertRaisesRegex(ValueError, "satura"):
            snd._perform([31000], {"gain_db": 3})

    def test_listening_is_manual_bound_and_actionable(self):
        report = self.call("listen qa --init")
        self.assertEqual(report["review"], "pending")
        self.assertNotIn("passed", report)
        with self.assertRaises(FileExistsError):
            snd.listen(self.args("listen qa --init"))
        with self.assertRaises(ValueError):
            snd.listen(self.args("listen qa"))
        path = self.project / report["receipt"]
        data = gp.read(path)
        for session in data["sessions"]:
            session.update(loops=3, fatigue=1, masked=False, repetitive=False, notes="Prueba de escucha")
        ap.save(path, data)
        self.assertTrue(self.call("listen qa")["passed"])
        data["sessions"][0].update(fatigue=4, masked=True, repetitive=True)
        ap.save(path, data)
        report = snd.listen(self.args("listen qa"))
        self.assertFalse(report["passed"])
        self.assertEqual(len(report["blockers"]), 3)
        data["take_sha256"] = "otra"
        ap.save(path, data)
        with self.assertRaises(ValueError):
            snd.listen(self.args("listen qa"))

    def test_timing_and_dynamics(self):
        rows = [dict(tick=tick, voice="drums", velocity=v) for tick, v in [(0, 90), (65, 70), (118, 40)]]
        result = snd._expression(dict(stems=dict(pulse=rows), ppq=240, plan=dict(bpm=120)))["drums"]
        self.assertEqual(result["velocity_span"], 50)
        self.assertGreater(result["timing_sd_ms"], 5)
        self.assertAlmostEqual(result["mean_offset_ms"], 2.08, places=2)

    def test_distinguishes_gain_change_from_new_recording(self):
        samples = audioqa._read(self.root / "step.wav")
        adjusted = snd._perform(samples, dict(delay_ms=8, gain_db=-3))
        (self.root / "step_v2.wav").write_bytes(snd._wav(adjusted))
        at.seal(self.root, self.plan, self.doc["sources"], {})
        report = self.call("listen qa")
        self.assertEqual(report["banks"]["step/default"]["distinct_pcm"], 3)
        self.assertEqual(report["banks"]["step/default"]["distinct_attacks"], 2)
        self.assertTrue(any("ataques parecidos" in message for message in report["warnings"]))
