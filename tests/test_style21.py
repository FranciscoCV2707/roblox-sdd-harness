import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import gameplan as gp, release, scaffold, scene, style21, toolchain as tc, uispec


class ProjectIdentityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / style21.FILE

    def save(self, preset="patrulla"):
        data = style21.preset(preset)
        self.path.write_bytes(gp.encode(data).encode())
        return data

    def test_four_presets_and_detection(self):
        seen = set()
        for key in style21.PRESETS:
            data = self.save(key)
            self.assertEqual(data, style21.load(self.root))
            design = style21.apply_ui(uispec.generate("uno", "Sala"), data)
            folder = self.root / key
            scene.save(scene.restyle(scene.generate("Sala"), style21.palette(data)), folder)
            self.assertTrue(style21.check(self.root, data, folder, design)["passed"])
            wrong = dict(design, style=dict(design["style"], radius=23))
            self.assertEqual(style21.check(self.root, data, folder, wrong)["differences"], ["ui.style.radius"])
            seen.add(data["theme"]["accent"])
        self.assertEqual(len(seen), 4)
        self.assertFalse(style21.check(self.root, self.save("faro"), self.root / "barrio")["passed"])

    def test_private_hints_and_rights_separation(self):
        data = self.save()
        with patch.dict(os.environ, {"RBX_CONFIDENTIAL": "0"}):
            self.assertIsNone(style21.hint(self.root, ["datos"]))
            self.assertNotIn(data["notes"]["shape"], style21.hint(self.root, ["audio"]))
            self.assertIn(data["notes"]["sound"], style21.hint(self.root, ["audio"]))
            for policy in ({"confidential": True}, {"protected_paths": [style21.FILE]},
                           {"protected_terms": ["tela y metal"]}):
                (self.root / "privacy.json").write_text(json.dumps(policy))
                self.assertIsNone(style21.hint(self.root, ["audio"]))

    def test_quoted_private_note_is_not_included_in_context(self):
        data = self.save()
        data["notes"]["shape"] = 'api_key="dummy-element"'
        self.path.write_bytes(gp.encode(data).encode())
        with patch.dict(os.environ, {"RBX_CONFIDENTIAL": "0"}):
            self.assertIsNone(style21.hint(self.root, ["ui"]))

    def test_sampling_covers_columns_of_a_large_texture(self):
        theme = style21.preset("faro")["theme"]
        bg, accent = (bytes.fromhex(theme[key][1:] + "FF") for key in ("bg", "accent"))
        with patch.object(pixels, "load", return_value=(512, 512, (bg*32 + accent*32)*4096)):
            result = style21.distribution(self.root / "atlas.png", theme)
        self.assertEqual(result["percent"], {"bg": 50, "accent": 50})

    def test_reference_integrity_and_palette_distribution(self):
        image = self.root / "foto.png"
        data = self.save()
        image.write_bytes(pixels.png(2, 1, bytes.fromhex("FBC451FF0000FFFF")))
        ref = dict(path="foto.png", sha256=tc.file_sha(image), rights="own", proof="folio de prueba")
        data["references"].append(ref)
        style21.validate(data, self.root)
        report = style21.check(self.root, data)
        self.assertNotIn(ref["proof"], str(report))
        self.assertEqual(report["references"][0]["percent"], {"accent": 50.0, "outside": 50.0})
        self.assertFalse(report["approved"])
        for bad in (dict(ref, rights="pending"), dict(ref, path="../foto.png"), dict(ref, proof="")):
            with self.assertRaises(ValueError):
                style21.validate(dict(data, references=[bad]), self.root)
        image.write_bytes(b"otro")
        with self.assertRaises(ValueError):
            style21.validate(data, self.root)

    def test_derived_game_routes_and_limits(self):
        game = scaffold.create(self.root / "Estación ñ", "Estación")
        def run(*args):
            return json.loads(release.invoke(game, *args))
        run("style", "init", "--preset", "faro")
        run("scene", "create", "Puerto", "--project-style")
        run("ui", "init", "puerto", "--project-style", "--screens", "menu", "hud")
        self.assertTrue(run("style", "check", "--scene", "build/scene", "--ui", "puerto")["passed"])
        self.assertTrue(run("ui", "build", "puerto")["passed"])
        args = ("skills", "--query", "volumen percibido", "--json", "--offline")
        result = run(*args)
        self.assertEqual(result["project_style"], "included")
        tight = run(*args, "--budget", str(result["estimated_tokens"]))
        self.assertEqual(tight["project_style"], "deferred")
        self.assertLessEqual(tight["context_tokens"], tight["budget"])
        with self.assertRaises(ValueError):
            run("style", "init", "--preset", "barrio")
        self.assertEqual(run("style", "check")["style"]["family"], "journal")
