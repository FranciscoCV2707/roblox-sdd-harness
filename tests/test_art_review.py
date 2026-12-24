from pathlib import Path
import tempfile
import unittest
from tools.art import pixels
from tools.rbx import artreview


class Review(unittest.TestCase):
    def test_silhouette(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.png", Path(tmp)/"b.png"
            a.write_bytes(pixels.png(2, 1, bytes([255]*8)))
            b.write_bytes(pixels.png(2, 1, bytes([255]*4+[0]*4)))
            self.assertEqual(artreview.silhouette(a, b), .5)
            self.assertEqual(artreview.silhouette(b, b), 1)
            b.write_bytes(pixels.png(1, 1, bytes([255]*4)))
            with self.assertRaises(ValueError):
                artreview.silhouette(a, b)
