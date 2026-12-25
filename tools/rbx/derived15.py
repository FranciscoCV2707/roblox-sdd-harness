"""Huellas locales de derivados de una toma. Las aprobaciones se validan fuera de esta caché."""
import os
from pathlib import Path

from . import gameplan as gp, toolchain as tc

SOURCES = {
    "qa": ("audioreview.py", "audioqa.py", "audioedit.py", "audiowave.py", "audiofx.py"),
    "player": ("audioplayer.py", "audio-player.html", "stream15.py"),
    "preview": ("audiostudio.py", "audiofx.py"),
}


class Marker:
    """Un archivo pequeño por fase. No se deserializan rutas ni código de la caché."""

    def __init__(self, root, doc, stage, outputs, options=None):
        modules = (*SOURCES[stage], "audioplan.py", "audioproduction.py", "audiotake.py", "derived15.py")
        sources = [tc.file_sha(Path(__file__).with_name(file)) for file in modules]
        self.binding = gp.digest([tc.VERSION, stage, doc, sources, options])
        self.outputs = [gp.local(root, name) for name in outputs]
        self.path = gp.local(root, "cache-" + stage + ".sha256")

    def stamp(self):
        return gp.digest([self.binding, [tc.file_sha(file) for file in self.outputs]]).encode("ascii")

    def hit(self, force=False):
        if (not force and os.getenv("RBX_FRESH_MEDIA") != "1" and self.path.is_file()
                and self.path.stat().st_size == 64 and all(p.is_file() for p in self.outputs)
                and self.path.read_bytes() == self.stamp()):
            return True
        # Una ejecución fallida nunca debe conservar el acierto anterior.
        self.path.unlink(missing_ok=True)
        return False

    def complete(self):
        tc.write(self.path, self.stamp())
