import unittest

from tools.rbx import audiofx, audioplan, audiowave


class Effects(unittest.TestCase):
    def test_recipes(self):
        heads = set()
        for kind in audioplan.FX:
            samples = audiofx.synthesize(kind, "una", 6, "organic")
            self.assertGreater(len(samples), 2000)
            self.assertTrue(5000 < max(map(abs, samples)) <= 12600)
            if kind in audiofx.AMBIENT:
                self.assertEqual(len(samples), 6 * audiowave.RATE)
                self.assertLess(abs(samples[-1]-samples[0]), 8000)
            else:
                self.assertEqual((samples[0], samples[-1]), (0, 0))
            heads.add(samples[:400].tobytes())
        self.assertEqual(len(heads), len(audioplan.FX))

    def test_variation(self):
        wave = audiofx.synthesize("step", 28, 6, "organic")
        self.assertEqual(wave, audiofx.synthesize("step", 28, 6, "organic"))
        self.assertNotEqual(wave, audiofx.synthesize("step", 29, 6, "organic"))
