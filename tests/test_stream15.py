"""Pruebas locales de integridad, memoria acotada y caché de derivados."""
from argparse import ArgumentParser
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
from zipfile import ZipFile

from tools.rbx import (audioplan as ap, audioplayer, audioproduction, audioreview, audiorights,
                       audiotake as at, create12, gameplan as gp, stream15 as stream, toolchain as tc, workflow)


class Transfers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="espacio local ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = b"\x00\xff\xf0\x81" * (stream.BLOCK + 3)
        self.path = self.root / "archivo.bin"
        self.path.write_bytes(self.data)
        self.digest = tc.sha(self.data)

    def test_bounded_copy_and_base64_across_chunks(self):
        class Bounded(BytesIO):
            def read(self, count=-1):
                if not 0 < count <= stream.BLOCK:
                    raise AssertionError("Lectura sin límite")
                return super().read(count)

        out = BytesIO()
        stream.transfer(Bounded(self.data), out, self.digest, base64.b64encode)
        self.assertEqual(base64.b64decode(out.getvalue(), validate=True), self.data)

    def test_atomic_copy_preserves_previous_output_on_error(self):
        target = self.root / "old"
        target.write_bytes(b"original")
        with self.assertRaises(ValueError):
            stream.copy(self.path, target, "bad")
        self.assertEqual(target.read_bytes(), b"original")
        self.assertEqual(len(list(self.root.iterdir())), 2)
        with patch.object(Path, "read_bytes", side_effect=AssertionError("archivo completo")):
            self.assertEqual(stream.copy(self.path, target, self.digest), self.digest)
            self.assertEqual(workflow.inventory(self.root)[target.name], self.digest)

    def test_zip_is_reproducible_crc_and_sha_checked_without_bulk_reads(self):
        outputs = []
        with patch.object(ZipFile, "read", side_effect=AssertionError("entrada completa")):
            for label in ("uno", "dos"):
                path = self.root / (label + ".zip")
                with ZipFile(path, "x") as z:
                    stream.add_file(z, self.path.name, self.path, self.digest)
                    with self.assertRaises(ValueError):
                        stream.add_file(z, self.path.name, self.path, self.digest)
                outputs.append(stream.verify(path, {self.path.name: self.digest}))
                with self.assertRaises(ValueError):
                    stream.verify(path, {self.path.name: "bad"})
                with self.assertRaises(ValueError):
                    stream.verify(path, {})
        self.assertEqual(outputs[0], outputs[1])


class AudioDerived(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.mock(tc, "ROOT", root)
        env = patch.dict(os.environ, RBX_FRESH_MEDIA="0", RBX_ACTIVE_PROFILE="eco")
        env.start()
        self.addCleanup(env.stop)
        parser = ArgumentParser()
        audioproduction.register(parser.add_subparsers(dest="audio_cmd"))
        self.args = parser.parse_args(["production", "prueba", "--prompt", "pruebas de calidad", "--studio"])
        self.folder = at.folder(self.args.id, "main")
        self.folder.mkdir(parents=True)
        self.track = self.folder / "base.wav"
        with wave.open(str(self.track), "wb") as track:
            track.setparams((1, 2, 32000, 0, "NONE", "PCM"))
            track.writeframes(b"\x00\x10\x00\xf0" * 66010)
        self.doc = at.seal(self.folder, ap.design(self.args), {"base": {}}, {})
        self.mock(ap, "prepare", return_value={"path": "plan.json"})
        self.mock(at, "render", return_value=at.summary(self.folder, self.doc, True))
        self.rojo = root / "rojo.exe"
        self.rojo.write_bytes(b"mock")
        self.mock(tc, "need", return_value=str(self.rojo))
        stage = root / "tools/audio"
        stage.mkdir(parents=True)
        for name in ("Mixer.luau", "Start.client.luau", "default.project.json"):
            (stage / name).write_bytes(b"mock")

        def build(*args, **options):
            Path(args[-1]).write_bytes(b"model")
        self.build = self.mock(tc, "run", side_effect=build)
        self.audit = self.mock(audioreview, "audit", wraps=audioreview.audit)

    def mock(self, *args, **kwargs):
        change = patch.object(*args, **kwargs)
        self.addCleanup(change.stop)
        return change.start()

    def run_audio(self):
        return audioproduction.run(self.args)

    def test_independent_reuse_and_force(self):
        first = self.run_audio()
        self.assertFalse(first["qa_cached"] or first["player_cached"] or first["rehearsal"]["cached"])
        again = self.run_audio()
        self.assertTrue(again["qa_cached"] and again["player_cached"] and again["rehearsal"]["cached"])
        self.assertEqual((self.audit.call_count, self.build.call_count), (1, 1))
        self.assertFalse(again["approved"] or again["published"])
        self.assertEqual(again["commercial"], "pending")
        with patch.dict(os.environ, RBX_FRESH_MEDIA="1"):
            fresh = self.run_audio()
        self.assertFalse(fresh["qa_cached"] or fresh["player_cached"] or fresh["rehearsal"]["cached"])
        self.assertEqual((self.audit.call_count, self.build.call_count), (2, 2))
        self.args.fresh = True
        self.run_audio()
        self.assertEqual((self.audit.call_count, self.build.call_count), (3, 3))
        with self.assertRaises(ValueError):
            audiorights.examine("prueba", "main")
        self.assertEqual(self.audit.call_count, 4)

    def test_external_player_and_integrity(self):
        self.run_audio()
        with patch.dict(os.environ, RBX_ACTIVE_PROFILE="ultraeco"):
            report = self.run_audio()
            self.assertTrue(report["qa_cached"] and report["rehearsal"]["cached"])
            self.assertFalse(report["player_cached"])
            page = (self.folder / "player.html").read_text(encoding="utf-8")
            payload = json.loads(page.split('id="data">')[1].split("</script>")[0])
            self.assertIsNone(payload["tracks"]["base"]["audio"])
            self.assertEqual(payload["tracks"]["base"]["sha"], tc.file_sha(self.track))
        with patch.object(Path, "read_bytes", side_effect=AssertionError("archivo completo")):
            html = audioplayer.write(self.folder, self.doc).read_text(encoding="utf-8")
        data = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(base64.b64decode(data["tracks"]["base"]["audio"], validate=True), self.track.read_bytes())

    def test_tampering_derivatives_does_not_hide_changes(self):
        first = self.run_audio()
        self.rojo.write_bytes(b"changed")
        self.assertFalse(self.run_audio()["rehearsal"]["cached"])
        (self.folder / "player.html").write_bytes(b"changed")
        self.assertFalse(self.run_audio()["player_cached"])
        (self.folder / "qa.json").write_bytes(b'{"passed":true}')
        self.assertFalse(self.run_audio()["qa_cached"])
        model = tc.ROOT / first["rehearsal"]["model"]
        model.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.run_audio()
        self.assertEqual(model.read_bytes(), b"bad")

    def test_tampered_source_fails_even_with_unchanged_size_and_date(self):
        self.run_audio()
        info = self.track.stat()
        with self.track.open("r+b") as handle:
            handle.seek(100)
            handle.write(b"bad")
        os.utime(self.track, ns=(info.st_atime_ns, info.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, "Ha cambiado"):
            self.run_audio()

    def test_campaign_package_streams_nested_zip_and_preserves_manifest(self):
        folder = tc.ROOT / "package"
        folder.mkdir()
        world = tc.ROOT / "world.zip"
        with ZipFile(world, "x") as z:
            z.writestr("world/game.rbxlx", b"game")
        game = dict(archive=world.name, archive_sha256=tc.file_sha(world), ui={"alternatives": 0},
                    audio=dict(id="prueba", take="main", sha256=gp.digest(self.doc)))
        self.mock(create12, "page", return_value="page")
        with patch.object(ZipFile, "read", side_effect=AssertionError("entrada completa")):
            report = create12.export(folder, game, {}, {}, {})
        archive = folder / "proyecto.zip"
        self.assertEqual(report["sha256"], tc.file_sha(archive))
        with ZipFile(archive) as check:
            manifest = json.loads(check.read("archivos.json"))
            self.assertEqual(manifest["world/game.rbxlx"], tc.sha(b"game"))
            self.assertEqual(manifest["audio/base.wav"], tc.file_sha(self.track))
            self.assertEqual(set(check.namelist()), set(manifest) | {"archivos.json"})
