"""Indicadores estáticos, preferencias cerradas y comparación local de capturas por dispositivo."""
from itertools import combinations
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import (connect24, forgevision, gameplan as gp, parts16, rebirthxml,
               toolchain as tc, variants16 as v)

SCREENS = ("desktop", "mobile")
RANGES = dict(camara=(50, 95), interaccion=(0, 1), iluminacion=(-.25, .25),
              botones=(1, 6), senales=(.1, .8), audio=(-12, 0))
RULES = dict(zip(v.ALL_SLOTS, ("streak", "rescue", "relay", "pulse", "rhythm", "reserve")))
TARGETS = {"mapa": ("compact", "spacious"), "mecanicas": tuple(RULES.values()),
           "interfaz": ("contrast", "compact", "touch")}


def valid(targets):
    """Solo vocabulario de módulos propios y números finitos dentro de sus dominios."""
    if not isinstance(targets, dict) or not targets:
        return False
    for key, value in targets.items():
        if key in TARGETS:
            if value not in TARGETS[key]:
                return False
        elif key in RANGES and type(value) in (float, int):
            low, high = RANGES[key]
            if not low <= value <= high:
                return False
        else:
            return False
    return True


def _save(folder, name, slot, digest, data):
    v.require(slot in v.ALL_SLOTS, "Plaza de revisión desconocida.")
    v.content(folder, digest)
    path = gp.local(folder, f"{name}/{slot}.json")
    raw = gp.encode(dict(schema=1, place_sha256=digest, **data)).encode()
    if path.exists():
        v.require(path.is_file() and tc.file_sha(path) == tc.sha(raw), "La entrega ya tiene otra revisión.")
    else:
        tc.write(path, raw)


def review(folder, slot, digest, targets):
    v.require(valid(targets), "Preferencias del revisor fuera del catálogo.")
    _save(folder, "reviews", slot, digest, dict(targets=dict(sorted(targets.items()))))


def embedded(place):
    """Un bloque inválido se descarta completo. Ningún texto libre llega al dictamen."""
    root = place.named.get("ReplicatedStorage")
    node = place.named.get("ReplicatedStorage/SDD25Behavior")
    if root is None or root.get("class") != "ReplicatedStorage" or node is None:
        return {}
    targets = {}
    for item in node.findall("Item"):
        kind, key, props = rebirthxml._item(item)
        value = props.get("Value")
        if (key in targets or item.find("Item") is not None or value is None or len(value)
                or not value.text or len(value.text) > 32):
            return dict(valid=False)
        if key in RANGES and kind == "NumberValue" and value.tag in ("float", "double"):
            try:
                targets[key] = float(value.text)
            except ValueError:
                return dict(valid=False)
        elif key in TARGETS and kind == "StringValue" and value.tag == "string":
            targets[key] = value.text
        else:
            return dict(valid=False)
    if node.get("class") != "Folder" or not valid(targets):
        return dict(valid=False)
    return dict(valid=True, targets=targets)


def structure(place):
    """Solo instancias inequívocas declaradas en el XML. Las cifras no acreditan una partida."""
    from .synthesis24 import _number, _vector
    hidden, centers = set(), []
    parts = meshes = models = buttons = fixed = small = 0
    for path, item in place.named.items():
        service = path.partition("/")[0]
        if service not in ("Workspace", "StarterGui") or place.rows[service]["class"] != service:
            continue
        kind, _, props = rebirthxml._item(item)
        if path.rpartition("/")[0] in hidden or any(k in props and props[k].text != "true"
                                                     for k in ("Enabled", "Visible")):
            hidden.add(path)
            continue
        if service == "Workspace":
            models += kind == "Model"
            if kind not in ("Part", "MeshPart", "SpawnLocation", "WedgePart", "UnionOperation"):
                continue
            if _number(props.get("Transparency"), 0, 1) == 1:
                continue
            parts += 1
            meshes += kind == "MeshPart"
            point = _vector(props.get("CFrame"), "CoordinateFrame", "XZ", -100000, 100000)
            if point:
                centers.append(point)
        elif kind in ("TextButton", "ImageButton"):
            buttons += 1
            size = _vector(props.get("Size"), "UDim2", ("XS", "YS", "XO", "YO"), 0, 16384)
            if size and size[:2] == [0, 0]:
                fixed += 1
                small += min(size[2:]) < 44
    span = max(max(x)-min(x) for x in zip(*centers)) if len(centers) > 1 else None
    return dict(parts=parts, meshes=meshes, models=models, positioned=len(centers),
                span_studs=round(span, 2) if span is not None else None, buttons=buttons,
                fixed_buttons=fixed, small_fixed_buttons=small)


def metrics(raw):
    """Proyección apta para un revisor sin acceso al XML, nombres, identificadores o fuentes."""
    from .synthesis24 import readings
    place = parts16._Place(raw)
    row = readings(place)
    return dict(**row["structure"], instances=len(place.keys),
                scripts=sum(n.get("class") in rebirthxml.SCRIPTS for n in place.keys),
                observations=row["observations"], targets=row["targets"])


def collect(folder, slot, digest, workspace):
    """Conservar los PNG opcionales en cuarentena. Un PNG inválido no anula el XML."""
    checks, images = {}, {}
    for screen in SCREENS:
        try:
            path = gp.local(workspace, screen + ".png")
            if not path.exists():
                checks[screen] = "missing"
                continue
            raw = connect24._read(path, forgevision.MAX_BYTES)
            # Verificar el mismo contenido que se va a conservar, incluso con un productor activo.
            with TemporaryDirectory() as tmp:
                snapshot = Path(tmp) / "captura.png"
                snapshot.write_bytes(raw)
                forgevision._load(snapshot)
        except (ValueError, OSError):
            checks[screen] = "invalid"
            continue
        images[screen] = v.store(folder, raw, ".png")
        checks[screen] = "stored"
    if set(checks.values()) != {"missing"}:
        _save(folder, "captures25", slot, digest, dict(images=images, checks=checks))
    return checks


def _frame(path, digest, samples, slot, screen):
    v.require(path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size <= forgevision.MAX_BYTES
              and tc.file_sha(path) == digest, "Captura ausente, enlazada, demasiado grande o alterada.")
    if path.suffix != ".png":
        return dict(status="unsupported")
    try:
        row, mini = forgevision._inspect(path)
    except ValueError:
        return dict(status="invalid")
    v.require(tc.file_sha(path) == digest, "Captura alterada durante la evaluación.")
    samples[slot, screen] = mini
    return dict(status=row["status"], sha256=digest, metrics=row["metrics"], findings=row["findings"])


def _comparison(source, slots, samples):
    """Cada imagen se decodifica una vez. Las diferencias no miden calidad artística."""
    pairs = []
    for row in slots.values():
        left, right = (row[s].get("sha256") for s in SCREENS)
        row["same_image"] = left == right if left and right else None
    for a, b in combinations(slots, 2):
        for screen in SCREENS:
            x, y = slots[a][screen], slots[b][screen]
            if not all(r["status"] in ("pass", "review") for r in (x, y)):
                continue
            comparable = all(x["metrics"][k] == y["metrics"][k] for k in ("width", "height"))
            changed = None
            if comparable:
                cells = [(u, w) for u, w in zip(samples[a, screen], samples[b, screen])
                         if max(u[3], w[3]) >= forgevision.VISIBLE]
                if cells:
                    count = sum(max(abs(i-j) for i, j in zip(u, w)) > forgevision.DELTA for u, w in cells)
                    changed = round(100*count/len(cells), 2)
            pairs.append(dict(left=a, right=b, screen=screen, same_size=comparable,
                              identical=x["sha256"] == y["sha256"], changed_pct=changed))
    return dict(source=source, slots=slots, pairs=pairs, grid=forgevision.GRID,
                tolerance=forgevision.DELTA, approved=False)


def compare_donors(folder, records):
    slots, samples = {}, {}
    for slot, row in records.items():
        path = gp.local(folder, f"captures25/{slot}.json")
        slots[slot] = {s: dict(status="missing") for s in SCREENS}
        if not path.exists():
            continue
        data = v.read_json(path, 2048)
        v.require(isinstance(data, dict) and data.get("schema") == 1 and data.get("place_sha256") == row["place_sha256"]
                  and isinstance(data.get("checks"), dict) and set(data["checks"]) == set(SCREENS)
                  and isinstance(data.get("images"), dict)
                  and set(data["images"]) == {s for s in SCREENS if data["checks"][s] == "stored"},
                  "Capturas de otra entrega o manifiesto inválido.")
        for screen, status in data["checks"].items():
            v.require(status in ("missing", "invalid", "stored"), "Estado de imagen desconocido.")
            if status == "stored":
                digest = data["images"][screen]
                v.require(isinstance(digest, str), "Huella de captura inválida.")
                image = v.file(folder, digest, ".png")
                slots[slot][screen] = _frame(image, digest, samples, slot, screen)
            else:
                slots[slot][screen] = dict(status=status)
    return _comparison("unverified", slots, samples)


def compare_studio(report):
    slots, samples = {}, {}
    for slot in report["slots"]:
        slots[slot] = {}
        for screen in SCREENS:
            row = report["captures"][slot][screen]
            v.require(re.fullmatch(r"build/viewport-[0-9]+\.(png|jpg)", row["image"]),
                      "Ruta de captura de Studio no válida.")
            slots[slot][screen] = _frame(gp.local(tc.ROOT, row["image"]), row["image_sha256"],
                                         samples, slot, screen)
    return _comparison("studio", slots, samples)
