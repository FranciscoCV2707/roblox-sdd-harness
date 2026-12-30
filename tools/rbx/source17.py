"""Tomar una instantánea verificada del proyecto interno de produce para todas las compilaciones."""
from dataclasses import dataclass
import json
import re
import subprocess

from . import gameplan as gp, rebirthwork, release, toolchain as tc, variants16 as v

MODELS = ("art/Set.rbxmx", "models/Exhibit.rbxmx")
PROJECT = "default.project.json"
RULES = "src/server/Rules.luau"
SOURCE = re.compile(r"src/(client|server|shared|audio)/(?:Gameplay/)?[A-Za-z0-9_-]+(?:\.(?:server|client))?\.luau")


@dataclass(frozen=True)
class Project:
    family: str
    spec: dict
    files: dict[str, bytes]
    contract: dict
    original: bytes
    scope: dict | None = None

    @property
    def sources(self):
        return {k: data.decode("utf-8") for k, data in self.files.items() if SOURCE.fullmatch(k)}


def produce(design, query):
    v.require(bool(design) != bool(query), "Usa un solo diseño o una idea para generar el juego.")
    source = "--design=" + design if design else "--query=" + query
    try:
        result = json.loads(release.invoke(tc.ROOT, "produce", source, "--professional",
                                           "--auto-fix", "--no-extra-cost", "--team", "local"))
    except (ValueError, subprocess.SubprocessError):
        # El mensaje del subproceso incluye los argumentos originales y rutas privadas.
        raise ValueError("Falló la producción local. Revisa el diseño con design-review "
                         "y comprueba la compilación con produce.") from None
    v.require(result["virtual_qa"]["passed"] and result["typechecked"] and not result["published"]
              and not result["billing"] and not result.get("sales"), "Falló la validación del juego original.")
    place = gp.local(tc.ROOT, result["place"])
    v.require(place.is_relative_to(tc.ROOT / "build") and place.name == "game.rbxlx",
              "Se esperaba el lugar generado en build.")
    raw = rebirthwork._place(place)
    v.require(tc.sha(raw) == result.get("place_sha256", result.get("sha256")),
              "El XML no corresponde a la compilación validada.")
    return result, place.parent, raw


def check_tree(project, files):
    """El proyecto compilado solo depende de las fuentes y modelos autocontenidos."""
    pending = [project["tree"]]
    used = set()
    while pending:
        obj = pending.pop()
        v.require(isinstance(obj, dict), "Árbol Rojo inesperado.")
        for key, child in obj.items():
            if key == "$path":
                v.require(isinstance(child, str) and child in (*MODELS, "src/server", "src/client",
                          "src/shared", "src/audio") and child not in used, "Ruta Rojo inesperada o duplicada.")
                used.add(child)
            elif key.startswith("$"):
                v.require(key == "$className" and isinstance(child, str), "Directiva Rojo no permitida.")
            else:
                pending.append(child)
    needed = {"/".join(name.split("/")[:2]) if SOURCE.fullmatch(name) else name
              for name in files if name != PROJECT}
    v.require(used == needed and {"src/server", "src/client", "src/shared"} <= used,
              "Faltan carpetas o recursos del proyecto.")


def capture(design=None, query=None):
    result, root, raw = produce(design, query)
    base = gp.local(tc.ROOT, result["base"])
    v.require(base.is_relative_to(tc.ROOT / "build") and root in (base, base / "world"),
              "Las fuentes y el juego provienen de compilaciones distintas.")
    family = "venue" if base == root else "campaign"
    spec = v.read_json(gp.local(base, "design.json"))
    v.require(("venue" in spec) == (family == "venue") and spec["id"] == result["id"],
              "El diseño normalizado no coincide con el lugar.")
    manifest = v.read_json(gp.local(root, "checkpoint.json"))
    hashes = manifest["files"]
    v.require(manifest["seal"] == gp.digest([manifest["binding"], hashes, manifest["result"]])
              and hashes["game.rbxlx"] == tc.sha(raw), "La fase de producción perdió su sello.")
    files = {}
    for key, digest in hashes.items():
        if not (key == PROJECT or key in MODELS or SOURCE.fullmatch(key)):
            v.require(not key.startswith("src/"), "Fuente fuera del formato de las plantillas.")
            continue
        path = gp.local(root, key)
        v.require(path.stat().st_size <= 32 * 1024**2, "Recurso demasiado grande.")
        files[key] = path.read_bytes()
        v.require(tc.sha(files[key]) == digest, "Cambió el recurso " + key)
    check_tree(json.loads(files[PROJECT]), files)
    rules = tc.ROOT / "tools" / ("venue" if family == "venue" else "worldkit") / "Rules.luau"
    v.require(files[RULES] == rules.read_bytes(), "Las reglas de entrada deben ser las plantillas locales.")
    scope = result.get("scope", {})
    return Project(family, spec, files, result["contract"], raw,
                   {k:scope.get(k) for k in ("coverage","tasks","contradictions","readiness")})
