import unittest
from tools.rbx import uidirection as d


class Direction(unittest.TestCase):
    def test_independent_profiles(self):
        rows = [d.direction(p) for p in ("Terror","Bosque","Retro","Naves","Carreras","Puzle")]
        self.assertEqual(len({r["style"]["font"] for r in rows}), 6)
        self.assertTrue(all(not r["sent"] and not r["approved"] for r in rows))
        self.assertEqual(rows[0],d.direction("Terror"))

    def test_source(self):
        plan = dict(genre="Carreras",audience="Teléfono y consola",controls="Primera persona",loop="HUD sin tienda")
        item = d.direction(plan=plan)
        self.assertEqual((item["camera"], item["inputs"],item["screens"]),("first",["touch","gamepad"],["hud"]))
        self.assertIn("thumbs",item["reserve"])
        self.assertEqual(d.direction("Exploración",plan)["family"],"journal")
        self.assertEqual(d.direction(plan=plan, family="classic")["family"],"classic")

    def test_no_empty_or_unsafe_sources(self):
        for options in [dict(plan={}),dict(prompt="a"*2001),dict(references=["../bad.png"]),dict(family="who")]:
            with self.assertRaises(ValueError):
                d.direction(**options)

    def test_reference(self):
        from unittest.mock import patch
        import tempfile
        from pathlib import Path
        from tools.rbx import toolchain as tc
        from tools.art import pixels
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()):
            tc.write(tc.ROOT/"a.png",pixels.png(5,6,b"abcd"*30))
            ref = d.direction(references=["a.png"])["references"][0]
            self.assertEqual((ref["size"],ref["rights"]),([5,6],"pending"))
