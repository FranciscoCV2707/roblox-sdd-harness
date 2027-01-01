"""Reutilización de derivados verificados de otras compilaciones del mismo juego."""
from copy import deepcopy
import os
from pathlib import Path
import re
import sys
import tempfile
import zlib

from . import gameplan as gp, toolchain as tc

TOOLS = Path(__file__).resolve().parents[1]
MODELING = ("rbx/models28.py", "rbx/meshcheck.py", "art/pixels.py", "art/sculpt.py", "rbx/eyes.py")
TEXTURES = ("rbx/artstage29.py", *MODELING)
BLENDER = ("rbx/model21.py", "art/finish21.py", "art/surface.py", "art/atelier.py", "art/puppet.py")
SOUND = ("rbx/soundstage29.py", "rbx/audioexternal.py", "rbx/audiofx.py", "rbx/audioplan.py",
         "rbx/audioqa.py", "rbx/audiowave.py")
SHAPES = ("recipe.json", "model.glb", "preview.png")
FINISH = tuple("blender/" + name for name in (
    "candidate.blend", "candidate.glb", "report.json", "source-front.png", "source-side.png",
    "result-front.png", "result-side.png", "shape-front-diff.png", "shape-side-diff.png"))
MAPS = ("recipe.json", "color.png", "normal.png", "roughness.png", "metalness.png", "mr.png")
SURFACE = ("surface.glb", "surface.blend", "surface.json")


def fresh():
    return any(os.getenv(name) == "1" for name in ("RBX_FRESH_MEDIA", "HARNESS_FRESH"))


def _renderer(files, executable=None):
    sources = {p: tc.file_sha(gp.local(TOOLS, p)) for p in (*files, "rbx/cache33.py")}
    return gp.digest([tc.VERSION, sys.platform, sys.version, zlib.ZLIB_RUNTIME_VERSION, sources, executable])


def _blender():
    from . import model21
    binary = Path(model21.engine()).resolve()
    if binary.is_relative_to(tc.ROOT):
        raise ValueError("Usa Blender instalado fuera del proyecto.")
    return tc.file_sha(binary)


def _audio_files(spec):
    files = ["report.json"]
    if spec.get("soundfont"):
        files.append("music-skill/song.json")
    if spec.get("previews"):
        files.append("sfx-skill/project.json")
        for key in sorted(spec["previews"]):
            files.extend(f"previews/{key}-{n}.wav" for n in (1, 2))
    return files


def _report(build, label):
    if label == "audio":
        return build["workshops"]["soundstage"]
    items = (build["models"]["items"] if label.startswith("models/") else
             build["workshops"]["artstage"]["surfaces"])
    return next(item for item in items if item["path"] == label)


def _seal(key, report, hashes):
    return gp.digest([key, report, hashes])


class Media:
    """Un índice de huellas en el propio recibo. No hay un almacén global de contenido."""

    def __init__(self, state):
        self.game = state["id"]
        self.keys, self.files = {}, {}
        self.reused, self.rechecked = [], []
        self.fresh = fresh()
        self.previous = state.get("builds", {}) if not self.fresh else {}

    def prepare(self, state):
        # Se llama después de validar las recetas, muestras, alias y XML con sus permisos.
        if state.get("schema", 0) < 7:
            return
        plan, assets = state["plan"], state["assets"]
        models = {m["id"]: m for m in plan.get("models") or []}
        surfaces = (plan.get("artstage") or {}).get("surfaces", [])
        profile = plan.get("model_profile", "mobile")
        blender = _blender() if state.get("blender") and models else None
        if models:
            engine = _renderer(MODELING + (BLENDER if blender else ()), blender)
            for key, model in models.items():
                label = "models/" + key
                self.files[label] = SHAPES + (FINISH if blender else ())
                self.keys[label] = gp.digest([self.game, profile, engine, gp.encode(model)])
        if surfaces:
            engines = {}
            for row in surfaces:
                label = "art/" + row["id"]
                model = models.get(row.get("model"))
                linked = blender if model else None
                if linked not in engines:
                    engines[linked] = _renderer(TEXTURES + (BLENDER if linked else ()), linked)
                self.files[label] = MAPS + (SURFACE if linked else ())
                self.keys[label] = gp.digest([self.game, profile, engines[linked], gp.encode(row), model])
        audio = plan.get("soundstage")
        if audio:
            # Los WAV comparten la semilla de la receta completa, incluidos los eventos.
            aliases = set(audio.get("layers", {}).values())
            aliases.update(row["alias"] for row in audio.get("samples", {}).values())
            aliases.update(k for names in audio.get("events", {}).values() for k in names)
            rights = {name: assets[name] for name in aliases}
            self.files["audio"] = _audio_files(audio)
            self.keys["audio"] = gp.digest([self.game, _renderer(SOUND), gp.encode(audio), rights])
        self.rechecked = [key for key in ("environment", "kitstage") if plan.get(key)]

    def _entry(self, label, build):
        names = {label + "/" + name for name in self.files[label]}
        hashes = {path: build["hashes"][path] for path in names}
        report = _report(build, label)
        return hashes, report, _seal(self.keys[label], report, hashes)

    def restore(self, label, destination):
        if label not in self.keys:
            return None
        for marker, old in reversed(self.previous.items()):
            try:
                index = old.get("media_cache", {})
                if index.get("keys", {}).get(label) != self.keys[label]:
                    continue
                if not re.fullmatch("[0-9a-f]{64}", marker) or old["marker"] != marker:
                    continue
                base = f"build/games/{self.game}/{marker[:16]}"
                if old["root"] != base:
                    continue
                hashes, report, seal = self._entry(label, old)
                if index["seals"][label] != seal:
                    continue
                source = gp.local(tc.ROOT, base)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
                    stage = Path(tmp) / "verified"
                    # Las rutas salen del plan actual, nunca de un manifiesto del disco.
                    for name in self.files[label]:
                        path = gp.local(source, label + "/" + name)
                        info = path.stat()
                        if not path.is_file() or info.st_nlink != 1 or not 0 < info.st_size <= 64*1024**2:
                            raise ValueError("Derivado incompleto.")
                        data = path.read_bytes()
                        if tc.sha(data) != hashes[label + "/" + name]:
                            raise ValueError("Derivado modificado.")
                        tc.write(stage/name, data)
                    stage.rename(destination)
                self.reused.append(label)
                return deepcopy(report)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
                # Una pérdida de caché solo afecta al derivado. El constructor vuelve a validarlo.
                continue
        return None

    def record(self, info):
        if self.keys or self.rechecked:
            info["media_cache"] = dict(keys=self.keys, reused=sorted(self.reused),
                generated=sorted(self.keys.keys() - set(self.reused)), rechecked=self.rechecked,
                seals={label: self._entry(label, info)[2] for label in self.keys})
