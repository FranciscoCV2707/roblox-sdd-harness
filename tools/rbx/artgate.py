"""Evidencia local y juicio artístico vinculados a los bytes examinados."""
from . import art, artreview, artstage, delivery, eyes, gameplan as gp, quality, toolchain as tc

THRESHOLD = 85
CAPTURES = ("play", "detail", "mobile")
CHECKS = ["lectura a distancia", "escala y colisión", "materiales y luz", "rendimiento en dispositivo"]


def sheet(args):
    path, info = artstage.current(args.id)
    file = gp.local(path, "human.json")
    if not file.exists():
        row = dict(revision=path.name, reviewer="", approved=False, observations=[], fixes=[], blockers=[],
                   scores=dict.fromkeys(eyes.LIMITS), checks=dict.fromkeys(info["direction"]["checks"], ""))
        with file.open("x", encoding="utf8") as out:
            out.write(gp.encode(row))
    return dict(file=file.relative_to(tc.ROOT).as_posix(), minimum=THRESHOLD, maxima=eyes.LIMITS)


def grade(row, revision, checks):
    if row.get("revision") != revision or not gp.meaningful(row.get("reviewer"), 2, 100):
        raise ValueError("Registra la revisión humana y la versión correcta.")
    validate_checks(row.get("checks"), checks)
    data = eyes.validate_critique({key: row[key] for key in ("scores", "observations", "fixes", "blockers")})
    total = sum(data["scores"].values())
    gaps = list(data["blockers"])
    if total < THRESHOLD:
        gaps.append(f"Calidad {total}/100. Se requieren {THRESHOLD}.")
    if row.get("approved") is not True:
        gaps.append("Falta la decisión favorable del responsable.")
    return total, gaps


def validate_checks(notes, expected):
    if not isinstance(notes, dict) or set(notes) != set(expected) or not all(
            gp.meaningful(x, 8, 1000) for x in notes.values()):
        raise ValueError("Documenta cada comprobación específica del modelo.")


def build():
    data = delivery.verify_build(quality.plan())
    return {k: data[k] for k in ("code", "place", "scope")}


def evidence(path, info, images):
    if set(images) != set(CAPTURES) or any(not s.lower().endswith(".png") for s in images.values()):
        raise ValueError("Se requieren tres capturas PNG de Studio.")
    files = {"studio-" + k: art.local(v) for k, v in images.items()}
    views = artreview.paths(path)
    check = eyes.inspect_views({**views, **files})
    if check["issues"]:
        raise ValueError(" ".join(check["issues"]))
    return dict(revision=path.name, build=build(), images=images,
                fingerprints={k: art.fingerprint(v) for k, v in files.items()}), check


def capture(args):
    path, info = artstage.current(args.id)
    images = {k: getattr(args, k) for k in CAPTURES}
    capture, check = evidence(path, info, images)
    data = dict(**capture, tester="", device="", passed=False, checks=dict.fromkeys(CHECKS, ""))
    file = gp.local(path, "studio-" + gp.digest(capture)[:20] + ".json")
    if not file.exists():
        with file.open("x", encoding="utf8") as out:
            out.write(gp.encode(data))
    if args.vision:
        files = {"studio-" + k: art.local(v) for k, v in images.items()}
        response = eyes.critique({"three": path/"three.png", **files}, artreview.prompt(info), args.vision)
        art.save(gp.local(path, file.stem + "-vision.json"), response)
    art.save(gp.local(path, "captures.json"), images)
    return dict(file=file.relative_to(tc.ROOT).as_posix(), warnings=check["warnings"], studio="manual")


def check_studio(path, info):
    images = gp.read(gp.local(path, "captures.json"))
    expected, _ = evidence(path, info, images)
    file = gp.local(path, "studio-" + gp.digest(expected)[:20] + ".json")
    if not file.exists():
        raise ValueError("Cambiaron la compilación o las capturas. Repite art studio.")
    row = gp.read(file)
    if (any(row.get(k) != v for k, v in expected.items()) or row.get("passed") is not True
            or not gp.meaningful(row.get("tester"), 2, 100) or not gp.meaningful(row.get("device"), 3, 100)):
        raise ValueError("Falta completar la ficha de Studio.")
    validate_checks(row.get("checks"), CHECKS)


def assess(key, studio=False):
    path, info = artstage.current(key)
    result = artreview.inspect(path, info)
    gaps = result["issues"]
    total = None
    try:
        row = gp.read(gp.local(path, "human.json"))
        total, reasons = grade(row, path.name, info["direction"]["checks"])
        gaps.extend(reasons)
    except FileNotFoundError:
        gaps.append("Ejecuta art sheet y registra una revisión humana.")
    except (ValueError, KeyError, TypeError) as err:
        gaps.append("Revisión incompleta · " + str(err))
    if studio:
        try:
            check_studio(path, info)
        except FileNotFoundError:
            gaps.append("Faltan capturas o verificación actual. Repite verify y art studio.")
        except (ValueError, KeyError, TypeError) as err:
            gaps.append("Studio · " + str(err))
    return dict(id=key, revision=path.name, passed=not gaps, blockers=gaps, warnings=result["warnings"],
                human_score=total, studio_required=studio)


def options(command):
    command("sheet", "Crear la rúbrica humana de esta revisión", sheet)
    p = command("studio", "Vincular capturas del lugar verificado a la revisión", capture)
    for key in CAPTURES:
        p.add_argument("--" + key, required=True)
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
    p = command("check", "Exigir controles técnicos y revisión humana", lambda a: assess(a.id, a.studio))
    p.add_argument("--studio", action="store_true")
    p.set_defaults(strict_art=True)
