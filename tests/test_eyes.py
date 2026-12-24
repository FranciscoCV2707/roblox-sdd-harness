"""Vistas de prueba y servidor local simulado. Sin modelos, claves ni acceso a la red."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.art import pixels
from tools.rbx import eyes

MODEL = "visor:3b"
TAG = dict(name=MODEL, size=3700, digest="a" * 64)
INFO = dict(capabilities=["vision", "completion"])
RESULT = dict(scores=eyes.LIMITS, observations=["Frente · se distingue la unión central."], fixes=[], blockers=[])
ANSWER = dict(model=MODEL, done=True, done_reason="stop",
              message=dict(role="assistant", content=json.dumps(RESULT)))


def response(value, status=200):
    obj = Mock(status=status)
    obj.read.return_value = json.dumps(value).encode()
    return obj


class Eyes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.front = self.png("á rea", lambda x, y: (x, y, 48, 255 if 16 <= min(x, y) and max(x, y) < 80 else 0))

    def png(self, name, sample, n=96):
        path = self.root / (name + ".png")
        data = b"".join(bytes(sample(x, y)) for y in range(n) for x in range(n))
        path.write_bytes(pixels.png(n, n, data))
        return path

    def test_invalid_or_identical_pixels_block(self):
        blank = self.png("flat", lambda x, y: (255, 250, 255, 255))
        empty = self.png("invisible", lambda x, y: (x, y, 0, 0))
        copy = self.png("second", lambda x, y: (x, y, 48, 255) if 16 <= min(x, y) and max(x, y) < 80
                        else (1, 2, 3, 0))
        broken = self.root / "broken.png"
        broken.write_bytes(self.front.read_bytes()[:-2])
        result = eyes.inspect_views(dict(front=self.front, side=copy, empty=empty, broken=broken, blank=blank))
        self.assertEqual(len(result["issues"]), 4)
        self.assertEqual(list(result["metrics"]), ["front"])
        self.assertEqual(result["metrics"]["front"]["silhouette"]["bounds"], [16, 16, 79, 79])
        self.assertTrue(eyes.inspect_views({})["issues"])

    def test_silhouette_clipping_and_low_contrast_warn_without_rating(self):
        shot = self.png("edge", lambda x, y: (8, 8, 9, 255 if x < 3 and y < 3 else 0))
        result = eyes.inspect_views(dict(mobile=shot))
        self.assertFalse(result["issues"])
        warnings = " ".join(result["warnings"])
        for word in ("tonal", "borde", "pequeña"):
            self.assertIn(word, warnings)
        self.assertNotIn("scores", result)

    def test_separate_shapes_reported_only_if_large_and_not_attached(self):
        shot = self.png("piezas", lambda x, y: (x, y, 80, 255 if 8 < x < 30 or 45 < x < 64 else 0))
        result = eyes.inspect_views(dict(three=shot))
        self.assertEqual(result["metrics"]["three"]["silhouette"]["groups"], 2)
        self.assertIn("masas separadas", " ".join(result["warnings"]))
        self.assertFalse(result["issues"])

    def test_opaque_screenshot_thumbnail_loses_micro_detail(self):
        shot = self.png("studio", lambda x, y: (255 * (x % 2),) * 3 + (255,), n=192)
        result = eyes.inspect_views(dict(studio=shot))
        self.assertFalse(result["issues"])
        self.assertIsNone(result["metrics"]["studio"]["silhouette"])
        self.assertEqual(result["metrics"]["studio"]["thumbnail_span"], 0)
        self.assertIn("miniatura", " ".join(result["warnings"]))

    def test_no_unasked_calls_or_unusable_input(self):
        with patch.object(eyes.http.client, "HTTPConnection") as conn:
            eyes.inspect_views(dict(front=self.front))
            for model in ("", "ollama/visor:3b", "visor", "visor:cloud", "https://service"):
                with self.assertRaises(ValueError):
                    eyes.critique(dict(front=self.front), "Anillo", model)
            with self.assertRaises(ValueError):
                eyes.critique(dict(front=self.front, other=self.front), "Anillo", MODEL)
            conn.assert_not_called()

    def test_vision_local_requests_have_only_decoded_images_and_prompt(self):
        with patch.object(eyes.http.client, "HTTPConnection") as conn:
            wire = conn.return_value
            wire.getresponse.side_effect = [response(dict(models=[TAG])), response(INFO), response(ANSWER)]
            result = eyes.critique(dict(front=self.front), "Anillo de madera", MODEL)
            self.assertEqual(result, RESULT)
            self.assertTrue(all(c.args[:2] == ("127.0.0.1", 11434) for c in conn.call_args_list))
            self.assertEqual([c.args[1] for c in wire.request.call_args_list], ["/api/tags", "/api/show", "/api/chat"])
            payload = json.loads(wire.request.call_args.args[2])
            self.assertNotIn(str(self.root), str(payload))
            self.assertFalse(payload["stream"])
            self.assertNotIn("tools", payload)
            user = payload["messages"][1]
            self.assertIn("Anillo de madera", user["content"])
            self.assertEqual(pixels.size(base64.b64decode(user["images"][0])), (96, 96, 4))
            self.assertEqual(wire.close.call_count, 3)

    def test_cloud_alias_nonvision_or_redirect_stops_before_sending_images(self):
        for tag, info in ((dict(TAG, remote_host="external"), response(INFO)),
                          (dict(TAG, size=0), response(INFO)), (TAG, response(INFO, 307)),
                          (TAG, response(dict(INFO, remote_model=MODEL))),
                          (TAG, response(dict(capabilities=["completion"])))):
            with patch.object(eyes.http.client, "HTTPConnection") as conn:
                wire = conn.return_value
                wire.getresponse.side_effect = [response(dict(models=[tag])), info]
                with self.assertRaises(ValueError):
                    eyes.critique(dict(front=self.front), "Torre", MODEL)
                self.assertLessEqual(wire.request.call_count, 2)

    def test_incomplete_untrusted_or_malformed_answers_cannot_grade(self):
        for answer in (dict(ANSWER, done=False), dict(ANSWER, model="otro:3b"), dict(ANSWER, done_reason="length"),
                       dict(ANSWER, message=dict(ANSWER["message"], tool_calls=[{}])),
                       dict(ANSWER, message=dict(ANSWER["message"], content="{}")), TimeoutError()):
            with patch.object(eyes, "_post", side_effect=[INFO, answer]), patch.object(
                    eyes.routes, "request", return_value=dict(models=[TAG])):
                with self.assertRaises(ValueError):
                    eyes.critique(dict(front=self.front), "Torre", MODEL)

    def test_rubric_strict_integer_limits_and_notes(self):
        for invalid in (dict(RESULT, observations=[]), dict(RESULT, fixes=[""]), dict(RESULT, passed=True),
                        dict(RESULT, scores={}), dict(RESULT, blockers=["línea\nextra"])):
            with self.assertRaises(ValueError):
                eyes.validate_critique(invalid)
        for key, limit in eyes.LIMITS.items():
            for value in (True, limit + 1, -1, 3.5):
                with self.assertRaises(ValueError):
                    eyes.validate_critique(dict(RESULT, scores={**eyes.LIMITS, key: value}))
