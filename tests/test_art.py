"""Arte procedural y formato del GLB opcional, sin iniciar Blender."""

import json
import struct
import unittest

from tools.art import build


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.model = json.loads(build.MODEL.read_text(encoding="utf-8"))

    def test_reproducible_mesh(self):
        files, count = build.generate(self.model)
        self.assertGreater(count, 0)
        self.assertEqual(count, files["pc.obj"].count("\nf "))
        self.assertLessEqual(count, self.model["budget"])
        for name, content in files.items():
            self.assertEqual((build.FOLDER / name).read_text(encoding="utf-8"), content)

    def test_budget_enforced(self):
        self.model["budget"] = 10
        with self.assertRaisesRegex(ValueError, "excedieron"):
            build.generate(self.model)

    def test_bad_parameters(self):
        for key, value in [("material", "missing"), ("size", [1, 0, 2]),
                           ("origin", [float("nan"), 2, 1]), ("count", 9999)]:
            block = self.model["blocks"][0]
            with self.subTest(field=key), self.assertRaises(ValueError):
                build.generate(dict(self.model, blocks=[dict(block, **{key: value})]))

    def test_inverted_or_open_mesh(self):
        vertices, faces = build.loft([build.ring(0, y, 0, 1, 1) for y in [0, 1]])
        for bad in [faces[:-1], [f[::-1] for f in faces], [(1, 1, 2)], [(1, 2, 99)]]:
            with self.assertRaises(ValueError):
                build.validate(vertices, bad)

    def test_glb_has_single_mesh_and_no_external_buffers(self):
        path = build.FOLDER / "pc.glb"
        if not path.is_file():
            self.skipTest("GLB opcional ausente")
        raw = path.read_bytes()
        magic, version, size, length, tag = struct.unpack_from("<4sIII4s", raw)
        self.assertEqual((magic, version, size, tag), (b"glTF", 2, len(raw), b"JSON"))
        data = json.loads(raw[20:20 + length])
        self.assertEqual(len(data["meshes"]), 1)
        self.assertEqual(len(data["nodes"]), 1)
        self.assertTrue(all("uri" not in b for b in data["buffers"]))
        count = sum(data["accessors"][p["indices"]]["count"]
                    for p in data["meshes"][0]["primitives"])
        self.assertLessEqual(count, 3 * self.model["budget"])


if __name__ == "__main__":
    unittest.main()
