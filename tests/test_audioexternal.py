import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import audioexternal as bridge, toolchain as tc


class BridgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.cli = argparse.ArgumentParser()
        bridge.register(self.cli.add_subparsers(dest="audio_cmd"))
        self.plan = tc.ROOT / "build/audio/demo/plan.json"
        self.plan.parent.mkdir(parents=True)
        self.plan.write_text(json.dumps(dict(title="Mar", seed=15, style="retro", mode="minor",
                                             bpm=140, key="F#", bars=8, effects={"coin": "reward"})))

    def export(self, name, *flags):
        data = bridge.run(self.cli.parse_args(["bridge", name, "demo", *flags]))
        self.assertFalse(data["executed"])
        self.assertEqual(data["rights"], "pending")
        path = tc.ROOT / data["project"]
        self.assertEqual(tc.sha(path.read_bytes()), data["sha256"])
        return json.loads(path.read_bytes())

    def test_score_targets(self):
        song = self.export("audio-as-code")
        self.assertEqual(song["beats"], 32)
        self.assertEqual(song, self.export("audio-as-code"))
        project = self.export("music-skill")
        self.assertEqual(project["clock"]["tempo"], [[0, 140]])
        self.assertEqual(set(project["loop"]["layers"]), {"pulse", "base", "lead"})
        for src, dst in zip(song["tracks"], project["tracks"]):
            self.assertEqual(len(src["notes"]), len(dst["performance"]["notes"]))
            for a, b in zip(src["notes"], dst["notes"]):
                self.assertLessEqual(a["start"] + a["duration"], song["beats"])
                self.assertEqual(a["pitch"], b["pitch"])

    def test_effects_and_settings(self):
        fx = self.export("sfx-skill")
        self.assertEqual(fx["sounds"][0]["recipe"], "magic.pickup_chime")
        cfg = self.export("loopsmith")
        self.assertEqual((cfg["targetSeconds"], cfg["scale"]), (30, "natural-minor"))

    def test_input_guards(self):
        for bad in ["../demo", "con", "NUL", "x/y"]:
            with self.assertRaises(ValueError):
                bridge.run(self.cli.parse_args(["bridge", "loopsmith", bad]))
        self.plan.write_text('{"bars": true}')
        with self.assertRaises(ValueError):
            self.export("music-skill")

    def test_preserve_edited_projects(self):
        self.export("music-skill")
        song = next(tc.ROOT.rglob("song.json"))
        song.write_text("manual edit")
        with self.assertRaises(ValueError):
            self.export("music-skill")
        self.assertEqual(song.read_text(), "manual edit")
