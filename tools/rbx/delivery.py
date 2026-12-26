"""Entrega local de un juego. No publica, firma, aprueba ni inicia sesiones de Studio."""
import json
import math
import re
import struct
import zlib

from tools.art import pipeline, pixels
from . import acquire, bots, gameplan as gp, library, quality as q, studio_test, toolchain as tc

INVALID = (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError, OverflowError,
           RuntimeError, struct.error, zlib.error)


def local(relative):
    return gp.local(q.ROOT, relative)


def require(ok, error):
    if not ok:
        raise ValueError(error)


def inputs_digest():
    """Incluye el tablero, las aprobaciones y especificaciones en la identidad de entrega."""
    paths = [local(p) for p in ("feature_list.json", gp.APPROVAL)]
    paths.extend(local("specs").glob("*/*.md"))
    files = {}
    for path in sorted(paths):
        if path.is_file():
            name = path.relative_to(q.ROOT).as_posix()
            files[name] = tc.sha(local(name).read_bytes())
    return gp.digest(files)


def matrix():
    data = gp.validate(gp.read(local(gp.PLAN)))
    status = {row["name"]: row["status"] for row in q.backlog()}
    return [dict(id=key, task=row["name"], status=status.get(row["name"], "missing"),
                 mode=c["mode"], accept=c["accept"], test=c["test"])
            for row, f in zip(gp.rows(data), data["features"]) for _, key, c in gp.cases(row, f)]


def traceability(row, wanted):
    folder = "specs/" + row["name"]
    spec = local(folder + "/requirements.md")
    q.validate_approval(spec)
    numbers = re.findall(r"^- \*\*(R\d+)\*\*:", spec.read_text(encoding="utf-8"), re.M)
    require(len(numbers) == len(wanted) and {row["external_id"] + "-" + n for n in numbers} == wanted,
            f"Los identificadores de {folder}/requirements.md no coinciden con el plan.")
    table = local(folder + "/traceability.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\|\s*(R\d+)\s*\|([^|\n]*)\|([^|\n]*)\|", table, re.M)
    seen = set()
    for number, case, commit in rows:
        key = row["external_id"] + "-" + number
        require(key not in seen and re.search(r"\b" + re.escape(key) + r"\b", case)
                and not re.search("pendiente|propuesto", case, re.I)
                and commit.strip().casefold() not in ("", "pendiente", "todo", "-"),
                f"Revisa la prueba y el commit de {key} en traceability.md.")
        seen.add(key)
    require(seen == wanted, f"Trazabilidad incompleta en {folder}.")


def verify_build(config):
    for name in ("verification.json", "tests.tap", "game.rbxlx"):
        local("build/" + name)
    sheet = q.studio_sheet()
    log = gp.read(q.OUT / "verification.json")
    tap = (q.OUT / "tests.tap").read_bytes()
    require(log.get("tap_sha256") == tc.sha(tap) and log.get("delivery_sha256") == inputs_digest(),
            "Cambiaron la evidencia, los documentos o el tablero. Repite verify.")
    require(log["lune"] == q.parse_tap(tap.decode(), config["tests"]),
            "El informe TAP y la verificación no coinciden.")
    sheet["scope"] = log["delivery_sha256"]
    return sheet


def check_bots(options, config, code):
    require(isinstance(options, dict) and set(options) == {"players", "rounds", "seed"},
            "Define players, rounds y seed en delivery.bots.")
    bots.validate(**options)
    record = gp.read(local("build/bots.json"))
    require(record["code"] == code and record["engine"] == "Lune", "Repite bots con el código actual.")
    request = dict(options, suite=bots.adapter(config))
    trace = record["trace"]
    require(isinstance(trace, list), "Traza de bots inválida.")
    summary = {key: record[key] for key in (*request, "completed", "events", "rejected")}
    bots.decode("\n".join(json.dumps(r) for r in [*trace, summary]), request, bool(trace))


def check_clients(options):
    require(isinstance(options, dict) and set(options) <= {"min_fps", "max_memory_mb"}
            and all(type(n) in (int, float) and math.isfinite(n) and n >= 0 for n in options.values()),
            "Comprueba los límites de delivery.multiplayer.")
    for f in (studio_test.META, studio_test.QA, studio_test.DRIVER):
        local("build/" + f)
    meta, _ = studio_test.checked()
    doc = gp.read(local(f"build/studio-report-{meta['ticket']}.json"))
    require(all(doc[k] == v for k, v in meta.items()) and doc["errors"] == []
            and doc["origin"] in ("run", "import"), "La sesión de dos clientes no pasó o cambió.")
    issues = studio_test.validate(doc["observed"], meta["ticket"],
                                  options.get("min_fps", 0), options.get("max_memory_mb", 0))
    require(not issues, " ".join(issues))


def model_evidence(config, ids):
    """Verifica solo las importaciones usadas o requeridas, nunca los candidatos descartados."""
    require(isinstance(ids, list), "delivery.models requiere una lista de identificadores.")
    inbox = local("build/imports")
    for key in ids:
        library.check_key(key)
    used = set(ids) | {p.parent.name for p in inbox.glob("*/usage.json")}
    result = {}
    for key in sorted(used):
        library.check_key(key)
        folder = local("build/imports/" + key)
        row = gp.read(local(f"build/imports/{key}/license.json"))
        require(row["id"] == key and library.allowed(row) and row["status"] == "local-copy",
                f"Falta una copia CC0 revisada de {key}.")
        acquire.audit(folder, {key: row})
        usage = gp.read(local(f"build/imports/{key}/usage.json"))
        require(isinstance(usage, list) and usage and all(
            item["project"] == config["name"] and item["sha256"] == row["sha256"] and item["scene"].strip()
            for item in usage), f"Uso del modelo {key} sin proyecto, escena o huella válida.")
        result[key] = gp.digest([row["receipt"], usage])
    return result


def project_assets(entries, board):
    """Archivos de arte del plan y materiales locales que se incluyan expresamente."""
    from . import forgeassets, rights
    require(isinstance(entries, dict), "delivery.assets requiere un objeto de rutas y permisos.")
    declared = {p for r in board for p in r["files_affected"] if p.startswith("assets/")}
    references = set()
    if local("assets/pipeline.json").exists():
        checked = pipeline.audit()
        manifest = gp.read(local("assets/pipeline.json"))
        references = {folder + "/" + name for folder in checked for name in manifest[folder]["files"]}
    for model in local("assets").rglob("*"):
        if model.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj") and model.is_file():
            path = model.relative_to(q.ROOT).as_posix()
            if path not in references:
                declared.add(path)
    require(declared <= set(entries), "Falta procedencia para " + ", ".join(sorted(declared - set(entries))))
    result = {}
    batches = {}
    for rel, record in entries.items():
        parts = rel.split("/")
        generated = (len(parts) >= 3 and parts[0] == "assets" and parts[1].casefold() in forgeassets.PROVIDERS
                     and rel.lower().endswith((".glb", ".png")))
        if generated:
            require(len(parts) == 4 and parts[1] in forgeassets.PROVIDERS, "Usa la ruta original del lote.")
            provider, batch, name = parts[1:]
            key = (provider, batch)
            if key not in batches:
                batches[key] = forgeassets.verify(q.ROOT, batch, provider=provider)
            item = next((r for r in batches[key]["files"] if r["name"] == name), None)
            require(item is not None and item["visual"]["status"] != "reject",
                    f"No se puede entregar el recurso de {forgeassets.PROVIDERS[provider][0]} {rel}.")
            require(record.get("license") == "AI" and not rights.check_row(rel, record, item, entries),
                    f"Revisa procedencia, referencias y permisos de IA de {rel}.")
        require((generated or (gp.safe_path(rel) and rel.startswith("assets/")
                               and record["license"] in ("own", "CC0-1.0")))
                and record["reviewed"] is True and isinstance(record["author"], str) and record["author"].strip()
                and isinstance(record["evidence"], str) and record["evidence"].strip(),
                f"Falta la revisión de derechos de {rel}.")
        if record["license"] == "CC0-1.0":
            require(record["source"].startswith("https://") and record["evidence"].startswith("https://"),
                    f"Falta la fuente o la licencia de {rel}.")
        require(local(rel).stat().st_size <= 192 * 1024 * 1024
                and record["sha256"] == tc.sha(local(rel).read_bytes()), f"Revisa la huella de {rel}.")
        result[rel] = record["sha256"]
    return result


def visual_evidence(options, cases):
    """Una comparación usa los mismos parámetros que assets diff, sin escribir imágenes."""
    require(isinstance(options, dict), "delivery.visual requiere un objeto.")
    result = {}
    for key, spec in options.items():
        require(re.fullmatch("[a-z][a-z0-9-]{1,48}", key) and not gp.RESERVED.match(key)
                and spec["case"] in cases and set(spec) <= {"case", "device", "camera", "tolerance", "max_percent"}
                and all(isinstance(spec[k], str) and spec[k].strip() for k in ("device", "camera")),
                f"Revisa identificador, caso de Studio, dispositivo y cámara de {key}.")
        ref = local("tests/visual/" + key + ".png")
        shot = local("build/captures/" + key + ".png")
        tolerance, limit = spec.get("tolerance", 0), spec.get("max_percent", 0)
        require(type(tolerance) is int and 0 <= tolerance < 255 and type(limit) in (float, int)
                and 0 <= limit < 100, "Umbral visual inválido.")
        diff = pixels.compare(ref, shot, tolerance, limit)
        require(diff["passed"], f"Captura {key} fuera de tolerancia · {diff['percent']:.2f} %.")
        result[key] = dict(device=spec["device"], camera=spec["camera"], case=spec["case"],
                           reference=tc.sha(ref.read_bytes()), actual=tc.sha(shot.read_bytes()))
    return result


def expected_sheet(config, board):
    options = config.get("delivery", {})
    require(isinstance(options, dict) and set(options) <= {"bots", "multiplayer", "models", "assets", "visual"},
            "Opciones delivery desconocidas en rbx.json.")
    sheet = verify_build(config)
    sheet["models"] = model_evidence(config, options.get("models", []))
    sheet["assets"] = project_assets(options.get("assets", {}), board)
    visuals = visual_evidence(options.get("visual", {}), sheet["cases"])
    sheet["visual"] = visuals
    for key, item in visuals.items():
        name = "visual-" + key
        require(name not in sheet["cases"], f"El caso {name} ya existe en studio.")
        step = f"Confirma interfaz y cámara de {item['case']} en {item['device']} · {item['camera']}."
        sheet["cases"][name] = dict(step=step, passed=False, observed="")
    return sheet


def sheet_path(sheet):
    return local("build/delivery-" + gp.digest(sheet)[:20] + ".json")


def report():
    gaps, results = [], []
    output = dict(ready=False, gaps=gaps, criteria=results, published=False)
    try:
        state = gp.dashboard(q.ROOT)
        require(state["ready"] and state["applied"] and not state["gaps"],
                "Revisa plan check y plan apply. Falta un plan completo y aplicado.")
        if not state["approved"]:
            gaps.append("Falta la aprobación del plan vigente.")
        config = q.plan()
        board = q.backlog()
        criteria = matrix()
        require(board and criteria, "No hay criterios de juego.")
        traced = set()
        for row in board:
            if row["status"] != "done":
                gaps.append(f"{row['name']} sigue en estado {row['status']}.")
                continue
            try:
                traceability(row, {c["id"] for c in criteria if c["task"] == row["name"]})
                traced.add(row["name"])
            except INVALID as exc:
                gaps.append(f"{row['name']} · {exc}")
        verified = manual = False
        try:
            sheet = expected_sheet(config, board)
            verified = True
            output["code"], output["place"] = sheet["code"], sheet["place"]
            output["sheet"] = sheet_path(sheet).relative_to(q.ROOT).as_posix()
            actual = gp.read(sheet_path(sheet))
            require(all(actual[k] == sheet[k] for k in ("scope", "assets", "models", "visual"))
                    and set(actual["cases"]) == set(sheet["cases"]), "Ficha de otro alcance o evidencia.")
            q.check_sheet(sheet, actual)
            manual = True
        except INVALID as exc:
            gaps.append(f"Verificación y ficha de Studio · {exc}")
        for c in criteria:
            is_luau = c["mode"] == "luau"
            registered = c["id"] in config["tests"] if is_luau else config["studio"].get(c["id"]) == c["test"]
            if not registered:
                gaps.append(f"Falta registrar {c['id']} en rbx.json.")
            passed = registered and c["task"] in traced and (verified if is_luau else manual)
            results.append(dict(id=c["id"], task=c["task"], mode=c["mode"], passed=passed))
        options = config.get("delivery", {})
        if "bots" in options:
            try:
                check_bots(options["bots"], config, q.fingerprint())
            except INVALID as exc:
                gaps.append(f"Bots · {exc}")
        if "multiplayer" in options:
            try:
                check_clients(options["multiplayer"])
            except INVALID as exc:
                gaps.append(f"Multijugador · {exc}")
        if not gaps:
            require(gp.digest(expected_sheet(q.plan(), q.backlog())) == gp.digest(sheet),
                    "Cambios durante la validación. Repite la comprobación.")
    except INVALID as exc:
        gaps.append(str(exc))
    output["ready"] = not gaps and bool(results) and all(row["passed"] for row in results)
    return output


def run(args):
    if args.operation == "matrix":
        result = dict(criteria=matrix())
    elif args.operation == "sheet":
        gp.require(q.ROOT)
        sheet = expected_sheet(q.plan(), q.backlog())
        path = sheet_path(sheet)
        with path.open("x", encoding="utf-8") as target:
            target.write(gp.encode(sheet))
        result = dict(sheet=path.relative_to(q.ROOT).as_posix(), manual="pending")
    else:
        result = report()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result.get("ready") is False:
        raise SystemExit(1)


def commands(sub):
    cli = sub.add_parser("delivery", help="Matriz de pruebas, ficha y control de entrega del juego")
    cli.add_argument("operation", choices=["matrix", "sheet", "check"])
    cli.add_argument("--json", action="store_true", help="Salida JSON, también por defecto")
    cli.set_defaults(handler=run)
