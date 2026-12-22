"""Contrato local de lectura de Herdr. Ninguna prueba lanza el binario real."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import struct
import subprocess
import unittest
from unittest.mock import patch

from tools.integrations import herdr_status as adapter


def reply(*states):
    rows = [{"agent_status": item, "cwd": "privado", "agent_session": "privado"} for item in states]
    return {"result": {"agents": rows}}


class HerdrStatusTests(unittest.TestCase):
    def test_counts_only_known_states(self):
        summary = adapter.summarize(reply(*adapter.STATES, "custom", None))
        self.assertEqual(summary["total"], 7)
        self.assertEqual(summary["by_state"], {
            "unknown": 3, "working": 1, "blocked": 1, "idle": 1, "done": 1,
        })
        self.assertNotIn("privado", json.dumps(summary))
        self.assertEqual(adapter.summarize(reply())["total"], 0)

    def test_unexpected_result_is_not_an_empty_session(self):
        for item in (None, {}, {"error": "privado"}, {"result": {"agents": [None]}}):
            with self.subTest(item=item), self.assertRaises(ValueError):
                adapter.summarize(item)

    @patch.object(adapter.subprocess, "run")
    @patch.object(adapter.shutil, "which")
    @patch.object(adapter.os, "environ", {"HERDR_ENV": "1", "HERDR_SOCKET_PATH": "other"})
    def test_only_calls_list(self, which, run):
        binary = str(Path(__file__).resolve().parents[2] / "herdr.exe")
        which.return_value = binary
        run.return_value.stdout = json.dumps(reply("working")).encode()
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(adapter.main(["--session", "roblox"]), 0)
        run.assert_called_once_with(
            [binary, "--session", "roblox", "agent", "list"],
            check=True, timeout=5, env={}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        self.assertEqual(json.loads(output.getvalue()), adapter.summarize(reply("working")))

    @patch.object(adapter.subprocess, "run")
    @patch.object(adapter.shutil, "which")
    def test_unavailable_and_invalid_replies(self, which, run):
        with redirect_stderr(io.StringIO()) as errors:
            which.return_value = None
            self.assertEqual(adapter.main([]), 2)
            run.assert_not_called()
            which.return_value = str(Path(__file__).resolve().parents[2] / "herdr")
            run.return_value.stdout = b"respuesta-privada"
            self.assertEqual(adapter.main([]), 4)
            run.side_effect = subprocess.TimeoutExpired(["herdr"], 5)
            self.assertEqual(adapter.main([]), 3)
        self.assertNotIn("privada", errors.getvalue())


class BobAssetTests(unittest.TestCase):
    def test_glb_is_self_contained_and_within_budget(self):
        # Lee la cabecera y los índices del modelo entregado sin instalar Bob.
        data = Path(adapter.__file__).with_name("switch.glb").read_bytes()
        magic, version, size, length, kind = struct.unpack_from("<4sIII4s", data)
        self.assertEqual((magic, version, size, kind), (b"glTF", 2, len(data), b"JSON"))
        scene = json.loads(data[20:20 + length])
        for resource in scene["buffers"] + scene.get("images", []):
            self.assertNotIn("uri", resource)
        count = 0
        for mesh in scene["meshes"]:
            for primitive in mesh["primitives"]:
                self.assertEqual(primitive.get("mode", 4), 4)
                indices = scene["accessors"][primitive["indices"]]["count"]
                self.assertEqual(indices % 3, 0)
                count += indices // 3
        self.assertGreater(count, 0)
        self.assertLessEqual(count, 1000)
