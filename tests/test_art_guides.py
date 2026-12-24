import unittest
from tools.rbx import art, artguide, artsource


class Guides(unittest.TestCase):
    def test_coverage(self):
        files = {e["path"] for e in artsource.pin(2)["entries"] if e["path"].endswith("SKILL.md")}
        self.assertEqual(len(files), 28)
        for k in art.KINDS:
            for task in artguide.TASK:
                items = artguide.select(dict(kind=k, style="cartoon"), task)
                self.assertEqual(len(set(items)), 3)
                for x in items:
                    self.assertIn("skills/blender-"+x+"/SKILL.md", files)

    def test_text_only(self):
        self.assertEqual(artguide.excerpt(b"# Test\nA [sample](url)\n```\ncode", 20), "A sample")
        self.assertEqual(artguide.excerpt(b"x"*123, 8), "xxxxxxxx")
