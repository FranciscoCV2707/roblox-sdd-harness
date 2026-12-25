import argparse
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from tools.rbx import audioplan, audioplayer, audiotake


class AudioPlayerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        parser = argparse.ArgumentParser()
        audioplan.options(parser)
        plan = audioplan.design(parser.parse_args(["mina", "--prompt", "subsuelo"]))
        plan["title"] = 'Una "obra" & </script><script>peligro()</script>'
        ids = ("base", "click")
        for name in (*ids, "preview"):
            with wave.open(str(self.root / (name + ".wav")), "wb") as f:
                f.setparams((1, 2, 32000, 0, "NONE", "PCM"))
                f.writeframes(b"\xa3\x00\x12\xff" * 2000)
        self.doc = audiotake.seal(self.root, plan, dict.fromkeys(ids, {}), {}, ["preview.wav"])

    def read(self):
        page = audioplayer.write(self.root, self.doc).read_text(encoding="utf-8")
        script = page.split("<script>")[1].split("</script>")[0]
        script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + script_hash + "'", page)
        self.assertIn("connect-src 'none'", page)
        self.assertNotIn("peligro()</script>", page)
        data = json.loads(page.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(data["title"], self.doc["plan"]["title"])
        self.assertEqual(set(data["tracks"]), {"base", "click"})
        self.assertNotIn("brief", data)
        return data

    def test_self_contained(self):
        data = self.read()
        self.assertEqual(base64.b64decode(data["tracks"]["base"]["audio"]), (self.root / "base.wav").read_bytes())
        self.assertTrue(data["tracks"]["base"]["peaks"])

    def test_file_fallback(self):
        with patch.object(audioplayer, "LIMIT", 100):
            data = self.read()
        for name, item in data["tracks"].items():
            self.assertIsNone(item["audio"])
            self.assertEqual(item["sha"], self.doc["files"][name + ".wav"])

    def test_changed_wav(self):
        (self.root / "click.wav").write_bytes(b"externo")
        with self.assertRaises(ValueError):
            audioplayer.write(self.root, self.doc)
        self.assertFalse((self.root / "player.html").exists())
