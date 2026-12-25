import io
import shutil
import unittest
import wave
from tools.rbx import audioimport


def samples(rate):
    blob = io.BytesIO()
    with wave.open(blob, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "PCM"))
        w.writeframes(bytes(rate*2))
    return blob.getvalue()


class AudioImport(unittest.TestCase):
    def test_conversion_must_be_explicit(self):
        raw = samples(32000)
        self.assertEqual(audioimport.convert(raw, False), raw)
        for bad in (samples(48000), raw[:-2], b"other"):
            with self.assertRaises(ValueError):
                audioimport.convert(bad, False)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg local opcional")
    def test_resample(self):
        result = audioimport.convert(samples(48000), True)
        with wave.open(io.BytesIO(result)) as w:
            self.assertEqual((w.getframerate(), w.getnframes()), (32000, 32000))
