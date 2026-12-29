"""Inspección local de Roblox XML, ajustes medidos en copias y trazas declaradas."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from . import gameplan, performance, rebirthxml as xml, scene, toolchain as tc

# Presupuestos orientativos de esta herramienta. No son límites del motor.
PROFILES = {
    "low": dict(shadows=80, shadow_lights=1, lights=12, dynamic=40, particles=500, rate=25),
    "mobile": dict(shadows=240, shadow_lights=3, lights=30, dynamic=120, particles=1500, rate=60),
    "desktop": dict(shadows=800, shadow_lights=8, lights=80, dynamic=320, particles=5000, rate=180),
}
PARTS = {"Part", "SpawnLocation", "TrussPart", "WedgePart", "CornerWedgePart",
         "Seat", "VehicleSeat", "MeshPart", "UnionOperation"}
LIGHTS = {"PointLight", "SpotLight", "SurfaceLight"}
ADVICE = {
    **performance.ADVICE,
    "overlap": "Comprueba la intersección de ambos sólidos y revisa el paso con un avatar.",
    "z_fighting": "Separa las caras coincidentes o elimina una tras verificar sus referencias.",
    "wall_gap": "Comprueba la junta de muros y alinea los extremos si la abertura es accidental.",
    "clearance": "Prueba el paso estrecho con el avatar más ancho o ciérralo si es una ranura.",
    "dynamic_wall": "Comprueba si el muro debe anclarse o estar unido a una estructura.",
    "dynamic": "Revisa piezas móviles, soldaduras y propiedad de red.",
    "invisible_collision": "Confirma que la barrera invisible sea intencional.",
    "keyframes": "Revisa fotogramas vacíos, tiempos repetidos y continuidad de poses.",
    "exposure": "Compara los extremos claros y oscuros de la escena con una exposición más cercana a cero.",
    "light_range": "Reduce el alcance de la luz y comprueba la lectura de los objetivos.",
    "lights": "Usa luces locales en puntos focales y reduce las repetidas.",
    "shadow_lights": "Reserva las sombras para las luces que explican la forma y la ruta.",
    "shadows": "Revisa las sombras de detalles y objetos distantes en el dispositivo objetivo.",
    "decor_shadow": "Compara el detalle pequeño con y sin sombra.",
    "particles": "Acorta la vida de partículas secundarias o reduce su emisión simultánea.",
    "rate": "Reduce Rate y conserva los momentos clave del efecto.",
    "scale": "Revisa las dimensiones en studs y la escala de importación.",
    "no_geometry": "Exporta la geometría del mundo a XML o usa scene create. Los scripts quedan sin ejecutar.",
    "partial_geometry": "Inspecciona aparte piezas sin dimensiones, no rectangulares o con rotación libre.",
    "pair_budget": "Divide el mapa por zonas para completar la prueba de contactos.",
}


def _number(value):
    if value is None:
        raise ValueError("Falta una coordenada o medida XML.")
    result = float(value)
    if not math.isfinite(result) or abs(result) > 1e9:
        raise ValueError("Valor XML no finito o fuera de rango.")
    return result


def _amount(props, key, default):
    value = _number(props[key].text) if key in props else default
    if value < 0:
        raise ValueError(f"{key} no puede ser negativo.")
    return value


def _flag(props, key, default):
    if key not in props:
        return default
    prop = props[key]
    if prop.tag != "bool" or prop.text not in ("true", "false"):
        raise ValueError(f"{key} requiere un booleano XML.")
    return prop.text == "true"


@dataclass
class Box:
    index: int
    lo: tuple
    hi: tuple
    visible: bool
    solid: bool
    anchored: bool
    aligned: bool
    wall: bool


def _box(index, kind, props):
    size = props.get("size", props.get("Size"))
    cf = props.get("CFrame")
    if kind not in ("Part", "SpawnLocation") or _amount(props, "shape", 1) != 1 or cf is None or size is None:
        return None
    dims = [_number(size.findtext(a)) for a in "XYZ"]
    pos = [_number(cf.findtext(a)) for a in "XYZ"]
    if min(dims) <= 0:
        raise ValueError("Hay dimensiones nulas o negativas.")
    # Solo cajas ortogonales. Una envolvente de una pieza oblicua daría falsos contactos.
    matrix = [[_number(cf.findtext(f"R{r}{c}")) for c in range(3)] for r in range(3)]
    axes = [max(range(3), key=lambda i: abs(row[i])) for row in matrix]
    if len(set(axes)) < 3 or any(abs(abs(v) - (i == axis)) > 1e-6
                                for row, axis in zip(matrix, axes) for i, v in enumerate(row)):
        return None
    x, y, z = widths = [dims[i] for i in axes]
    lo = tuple(c - w/2 for c, w in zip(pos, widths))
    hi = tuple(c + w/2 for c, w in zip(pos, widths))
    return Box(index, lo, hi, _amount(props, "Transparency", 0) < 1,
               _flag(props, "CanCollide", True), _flag(props, "Anchored", False),
               axes == [0, 1, 2], y >= 4 and min(x, z) <= 2 and max(x, z) >= 3)


def _panel(a, b, fixes):
    # Solo una placa plana parcialmente empotrada, paralela al soporte.
    if not (a.aligned and b.aligned and a.anchored and b.anchored):
        return
    sizes = [h-l for l, h in zip(a.lo, a.hi)]
    i = sizes.index(min(sizes))
    width = sizes[i]
    if (a.solid or width > .25 or width * 1.5 > b.hi[i] - b.lo[i]
            or not all(b.lo[k] <= a.lo[k] and a.hi[k] <= b.hi[k] for k in range(3) if k != i)):
        return
    # Ajuste al ras de la cara exterior sin cambiar escala, dimensiones o pivote.
    if abs(a.hi[i]-b.hi[i]) <= .002:
        fixes["surface"].append((a.index, b.index, i, b.hi[i] - a.lo[i]))
    elif abs(a.lo[i]-b.lo[i]) <= .002:
        fixes["surface"].append((a.index, b.index, i, b.lo[i] - a.hi[i]))


def _contacts(boxes, note, fixes):
    if not boxes:
        return
    # Barrido por el eje más extendido. El límite también acota escenas degeneradas.
    axis = max(range(3), key=lambda i: max(b.hi[i] for b in boxes) - min(b.lo[i] for b in boxes))
    ordered = sorted(boxes, key=lambda b: b.lo[axis])
    pairs = 0
    for n, a in enumerate(ordered):
        for j in range(n+1, len(ordered)):
            b = ordered[j]
            if b.lo[axis] - a.hi[axis] >= 2.5:
                break
            pairs += 1
            if pairs > 200000:
                note("pair_budget")
                return
            span = [min(a.hi[i], b.hi[i]) - max(a.lo[i], b.lo[i]) for i in range(3)]
            if min(span) > .0001:
                if a.solid and b.solid:
                    note("overlap", a.index, b.index)
                if a.visible and b.visible and any(
                    abs(u-v) <= .002 for face in ("lo", "hi")
                    for u, v in zip(getattr(a, face), getattr(b, face))
                ):
                    note("z_fighting", a.index, b.index)
                    _panel(a, b, fixes)
                    _panel(b, a, fixes)
                continue
            if not (a.wall and b.wall and a.visible and b.visible and a.solid and b.solid):
                continue
            i = span.index(min(span))
            if i == 1 or not .0001 < -span[i] < 2.5 or span[1] < 3 or span[2-i] < .05:
                continue
            if -span[i] > .25:
                note("clearance", a.index, b.index)
                continue
            note("wall_gap", a.index, b.index)
            if (a.aligned and b.aligned and a.anchored and b.anchored
                    and all(a.lo[k] == b.lo[k] and a.hi[k] == b.hi[k] for k in range(3) if k != i)):
                left, right = sorted((a, b), key=lambda box: box.lo[i])
                fixes["seal"].append((right.index, left.index, i, -span[i]))


def _inspect(raw, target):
    root, total = xml._tree(raw)
    items = list(root.iter("Item"))
    fields = [xml._item(item) for item in items]
    world = root.find("./Item[@class='Workspace']")
    visible = set((root if world is None else world).iter("Item"))
    limits = performance.limits(target) | PROFILES[target]
    metrics = Counter(dict.fromkeys(("parts", "collidable", "neon", "mesh_instances",
                                     "shadows", "shadow_lights", "dynamic", "lights", "particles"), 0))
    issues, fixes = {}, defaultdict(list)
    boxes, lights, emitters = [], [], []

    def note(key, *ids):
        row = issues.setdefault(key, dict(count=0, examples=[], advice=ADVICE[key]))
        row["count"] += 1
        if ids and len(row["examples"]) < 5:
            row["examples"].append([dict(index=k, name=fields[k][1]) for k in ids])

    for index, (kind, _, props) in enumerate(fields):
        item = items[index]
        if kind == "KeyframeSequence":
            keys = [_amount(xml._item(child)[2], "Time", 0) for child in item.findall("Item[@class='Keyframe']")]
            if len(keys) < 2 or len(keys) != len(set(keys)):
                note("keyframes", index)
        if kind == "Lighting" and "ExposureCompensation" in props:
            if abs(_number(props["ExposureCompensation"].text)) > 2.5:
                note("exposure", index)
        if item not in visible:
            continue
        if kind in PARTS:
            metrics["parts"] += 1
            metrics["collidable"] += _flag(props, "CanCollide", True)
            metrics["dynamic"] += not _flag(props, "Anchored", False)
            metrics["neon"] += _amount(props, "Material", 0) == 288
            metrics["mesh_instances"] += kind == "MeshPart"
            casts = _flag(props, "CastShadow", True) and _amount(props, "Transparency", 0) < 1
            metrics["shadows"] += casts
            box = _box(index, kind, props)
            if box is None:
                note("partial_geometry", index)
                continue
            boxes.append(box)
            dims = [hi-lo for hi, lo in zip(box.hi, box.lo)]
            if min(dims) < .01 or max(dims) > 2048:
                note("scale", index)
            if box.solid and not box.visible:
                note("invisible_collision", index)
            if box.wall and not box.anchored:
                note("dynamic_wall", index)
            if (casts and box.anchored and not box.solid and not _flag(props, "CanTouch", True)
                    and max(dims) <= 4 and math.prod(dims) <= 1 and kind == "Part"):
                note("decor_shadow", index)
                fixes["decor"].append((index, "CastShadow", "bool", "false"))
        if kind in LIGHTS and _flag(props, "Enabled", True):
            metrics["lights"] += 1
            radius = _amount(props, "Range", 8)
            if radius > 40 and target != "desktop":
                note("light_range", index)
            if _flag(props, "Shadows", False):
                lights.append((_amount(props, "Brightness", 1) * radius, index))
        if kind == "ParticleEmitter" and _flag(props, "Enabled", True):
            rate = _amount(props, "Rate", 20)
            low, high = (map(_number, (props["Lifetime"].text or "").split())
                         if "Lifetime" in props else (5, 10))
            if low < 0 or high < low:
                raise ValueError("Rango de Lifetime inválido.")
            if rate > limits["rate"]:
                note("rate", index)
            metrics["particles"] += rate * high
            emitters.append((index, rate))
    metrics["shadow_lights"] = len(lights)
    for _, index in sorted(lights, reverse=True)[limits["shadow_lights"]:]:
        fixes["light"].append((index, "Shadows", "bool", "false"))
    factor = min(1, limits["particles"] / max(1, metrics["particles"]))
    for index, rate in emitters:
        budget = min(limits["rate"], rate * factor)
        if budget < rate and math.floor(budget*100) >= 100:
            fixes["fx"].append((index, "Rate", "float", str(math.floor(budget*100)/100)))
    if not boxes:
        note("no_geometry")
    _contacts(boxes, note, fixes)
    # Las correcciones geométricas dependen de un barrido completo.
    if "pair_budget" in issues:
        fixes.pop("seal", None)
        fixes.pop("surface", None)
    for k, value in metrics.items():
        if value > limits[k]:
            note(k)
    report = dict(sha256=tc.sha(raw), target=target, instances=total, boxes=len(boxes),
                  metrics=dict(metrics), limits={k: limits[k] for k in (*metrics, "rate")},
                  findings=issues, static_passed=not issues, studio_verified=False, trace=None,
                  scripts_executed=False, sent=False, charges=0)
    return report, root, fixes


def _trace(data, digest, target):
    keys = {"place_sha256", "frame_ms", "response_ms", "missed", "joints", "max_pose_deg",
            "max_speed_delta", "memory_mb", "parts", "collidable", "shadow_lights", "particles"}
    if not isinstance(data, dict) or set(data) != keys or data["place_sha256"] != digest:
        raise ValueError("Traza incompleta o de otro lugar.")
    for key in ("missed", "joints", "parts", "collidable", "shadow_lights"):
        if type(data[key]) is not int or not 0 <= data[key] <= 10**7:
            raise ValueError("Contador inválido en la traza.")
    for key in ("max_pose_deg", "max_speed_delta", "memory_mb", "particles"):
        if not performance.numeric(data[key]) or data[key] < 0:
            raise ValueError("Medida no válida.")
    frames, responses = data["frame_ms"], data["response_ms"]
    if (not isinstance(frames, list) or not 60 <= len(frames) <= 600
            or not isinstance(responses, list) or len(responses) + data["missed"] > len(frames)
            or not all(performance.numeric(x) and 0 < x <= 60000 for x in frames)
            or not all(performance.numeric(x) and 0 <= x <= 60000 for x in responses)
            or data["collidable"] > data["parts"] or data["max_pose_deg"] > 180.01
            or data["memory_mb"] <= 0 or (not data["joints"] and data["max_pose_deg"])):
        raise ValueError("Muestra insuficiente o incoherente.")
    limits = performance.limits(target) | PROFILES[target]
    fps = 1000 * len(frames) / sum(frames)
    alerts = [k for k in ("parts", "collidable", "particles", "shadow_lights") if data[k] > limits[k]]
    missing = []
    if not data["joints"]:
        missing.append("animation")
    if not responses:
        missing.append("response")

    def p95(values):
        return sorted(values)[math.ceil(.95 * len(values))-1] if values else None

    for key, failed in (("frame", max(frames) > limits["max_frame_ms"]),
                        ("fps", fps < limits["min_fps"]), ("memory", data["memory_mb"] > limits["max_memory_mb"]),
                        ("response", data["missed"] or responses and p95(responses) > 150),
                        ("animation", data["max_pose_deg"] > 60), ("physics", data["max_speed_delta"] > 70)):
        if failed:
            alerts.append(key)
    return {k: data[k] for k in sorted(keys - {"frame_ms", "response_ms"})} | dict(
        origin="declared", frames=len(frames), fps=round(fps, 2), frame_p95_ms=p95(frames),
        worst_frame_ms=max(frames), responses=len(responses), response_p95_ms=p95(responses),
        alerts=alerts, missing=missing)


def audit(raw, target="mobile", trace=None):
    report = _inspect(raw, target)[0]
    if trace is not None:
        report["trace"] = _trace(trace, report["sha256"], target)
    return report


def _edit(root, group, actions):
    items = list(root.iter("Item"))
    changed = []
    if group in ("seal", "surface"):
        parents = {child: node for node in items for child in node.findall("Item")}
        references = Counter(row[0] for row in actions)
        for index, other, axis, gap in actions:
            node, left = items[index], items[other]
            if (references[index] != 1 or node.get("class") != "Part" or left.get("class") != "Part"
                    or parents.get(node) is not parents.get(left) or node.find("Item") is not None):
                continue
            props = xml._item(node)[2]
            dim = props.get("size", props.get("Size")).find("XYZ"[axis])
            pos = props["CFrame"].find("XYZ"[axis])
            if group == "seal":
                dim.text = str(_number(dim.text) + gap)
                pos.text = str(_number(pos.text) - gap/2)
            elif not _flag(props, "CanTouch", True):
                pos.text = str(_number(pos.text) + gap)
            else:
                continue
            changed.append(index)
    else:
        for index, key, kind, text in actions:
            node = items[index]
            field = xml._item(node)[2].get(key)
            if field is None:
                container = node.find("Properties")
                if container is None:
                    container = ET.SubElement(node, "Properties")
                field = ET.SubElement(container, kind, name=key)
            if field.tag == kind and not len(field):
                field.text = text
                changed.append(index)
    return changed


def _validate_diff(before, after):
    # Verifica también scripts sin nombre exportable, referencias y propiedades ajenas.
    _, old, _ = xml._read(before)
    _, new, _ = xml._read(after)
    if old.keys() != new.keys():
        raise ValueError("La copia cambia la jerarquía.")
    allowed = {"Part": {"CFrame", "Size", "size", "CastShadow"}, "ParticleEmitter": {"Rate"},
               **{kind: {"Shadows"} for kind in LIGHTS}}
    for path, (kind, fields) in old.items():
        current, props = new[path]
        keys = {k for k in fields.keys() | props.keys() if fields.get(k) != props.get(k)}
        if current != kind or keys - allowed.get(kind, set()):
            raise ValueError("La copia contiene cambios fuera del ajuste permitido.")


def refine(raw, target="mobile", passes=5, seal=False, separate=False):
    if type(passes) is not int or not 1 <= passes <= 5:
        raise ValueError("Elige entre una y cinco pasadas.")
    before, root, fixes = _inspect(raw, target)
    current, result, steps = before, raw, []
    groups = ["decor", "light", "fx"]
    if seal:
        groups.append("seal")
    if separate:
        groups.append("surface")
    for group in groups:
        if len(steps) == passes or not fixes[group]:
            continue
        changed = _edit(root, group, fixes[group])
        if not changed:
            continue
        candidate = ET.tostring(root, encoding="utf-8").replace(b"\r", b"&#13;")
        observed, proposed, next_fixes = _inspect(candidate, target)
        previous = Counter({k: v["count"] for k, v in current["findings"].items()})
        following = Counter({k: v["count"] for k, v in observed["findings"].items()})
        keep = following < previous and all(v <= current["metrics"][k] for k, v in observed["metrics"].items())
        steps.append(dict(group=group, changed=len(changed), indices=changed[:20], accepted=keep,
                          before=previous.total(), proposed=following.total(), sha256=observed["sha256"]))
        if keep:
            current, root, fixes, result = observed, proposed, next_fixes, candidate
        else:
            # Relee el último estado aceptado antes de intentar el grupo siguiente.
            _, root, fixes = _inspect(result, target)
    if result != raw:
        _validate_diff(raw, result)
    return result, dict(before=before, after=current, steps=steps, changed=raw != result, approved=False)


def _path(value):
    path = Path(value).absolute()
    if path.resolve() != path:
        raise ValueError("Usa rutas locales sin enlaces.")
    return path


def process(action, source, *, target="mobile", out=None, passes=5, seal=False, separate=False, trace=None):
    source = _path(source)
    if source.is_dir():
        scene.verified_scene(source)
        source = source / "scene.rbxmx"
    suffix = source.suffix.lower()
    if suffix not in (".rbxmx", ".rbxlx"):
        raise ValueError("Usa un modelo .rbxmx, un lugar .rbxlx o una carpeta de scene create.")
    raw = scene._read(source, xml.MAX_BYTES)
    if action == "audit":
        data = None
        if trace is not None:
            path = _path(trace)
            if not path.is_file() or path.stat().st_size > 65536:
                raise ValueError("Se esperaba una traza JSON local de hasta 64 KiB.")
            data = gameplan.read(path)
            if not isinstance(data, dict):
                raise ValueError("Se esperaba un objeto de mediciones.")
        return audit(raw, target, data)

    dest = _path(out)
    if dest.exists():
        raise FileExistsError("Usa una carpeta de salida nueva.")
    if action == "refine":
        candidate, report = refine(raw, target, passes, seal, separate)
        filename = "candidate" + suffix
        files = {filename: candidate}
        report["file"] = filename
    elif action == "probe" and suffix == ".rbxlx":
        xml._tree(raw)
        digest = tc.sha(raw)
        script = gameplan.local(tc.ROOT, "tools/polish21/probe.client.luau").read_bytes()
        files = {"Polish.client.luau": script.replace(b"__PLACE_SHA256__", digest.encode())}
        report = dict(place_sha256=digest, probe_sha256=tc.sha(files["Polish.client.luau"]),
                      file="Polish.client.luau", studio_verified=False, sent=False)
    else:
        raise ValueError("La sonda requiere un lugar .rbxlx.")
    files["report.json"] = gameplan.encode(report).encode()
    dest.mkdir(parents=True)
    try:
        for name, data in files.items():
            with (dest/name).open("xb") as stream:
                stream.write(data)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return report


def run(args):
    result = process(args.polish_action, args.source, target=getattr(args, "target", "mobile"),
                     out=getattr(args, "out", None), passes=getattr(args, "passes", 5),
                     seal=getattr(args, "seal_gaps", False), separate=getattr(args, "separate_faces", False),
                     trace=getattr(args, "trace", None))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    if args.polish_action == "audit" and args.strict:
        trace = result["trace"]
        if not result["static_passed"] or (trace and (trace["alerts"] or trace["missing"])):
            raise ValueError("Revisa los hallazgos o las mediciones pendientes de pulido.")


def register(sub):
    group = sub.add_parser("polish", help="Inspeccionar escenarios, efectos y respuesta en copias locales")
    group.set_defaults(handler=run)
    actions = group.add_subparsers(dest="polish_action", required=True)
    for name in ("audit", "refine", "probe"):
        parser = actions.add_parser(name, allow_abbrev=False)
        parser.add_argument("source", type=Path, help="Carpeta de scene create, modelo .rbxmx o lugar .rbxlx")
        if name != "probe":
            parser.add_argument("--target", choices=PROFILES, default="mobile")
        if name != "audit":
            parser.add_argument("--out", required=True, type=Path, help="Carpeta nueva")
        if name == "refine":
            parser.add_argument("--passes", type=int, default=5)
            parser.add_argument("--separate-faces", action="store_true", help="Probar el ajuste de placas coplanares")
            parser.add_argument("--seal-gaps", action="store_true", help="Probar el cierre de juntas de hasta 0.25 studs")
        if name == "audit":
            parser.add_argument("--strict", action="store_true")
            parser.add_argument("--trace", type=Path, help="JSON declarado por el cliente de prueba")
