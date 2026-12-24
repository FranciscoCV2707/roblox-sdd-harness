"""Comparación local del contrato de diseño y actualización transaccional de documentos SDD."""
import json
import re
import unicodedata

from . import gameplan as gp, toolchain as tc
from .quality import verify_graph

BOARD = "feature_list.json"
STATUS = "STATUS.md"
CONFIG = "rbx.json"
PROJECT = "default.project.json"
GLOBAL = ("name", "genre", *gp.FIELDS)
NUMBER = r"(\d+|un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|one|two|three|four)"
NUMBERS = dict(un=1, una=1, uno=1, dos=2, tres=3, cuatro=4, cinco=5, seis=6, siete=7, ocho=8,
               one=1, two=2, three=3, four=4)


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def mismatches(data):
    """Solo detecta expresiones acotadas. La revisión humana decide los casos ambiguos."""
    multiplayer = normalized(data["multiplayer"])
    slots = re.search(r"\b(?:exactamente |hasta |maximo de |at most |de \d+ a |solo |^)" + NUMBER
                      + r" (?:jugador(?:es)?|personas?|plazas?|players?)\b", multiplayer)
    cap = None
    if slots:
        n = slots.group(1)
        cap = int(n) if n.isdigit() else NUMBERS[n]
    elif re.search(r"\b(?:un solo jugador|un jugador por servidor|single.player|sin multijugador)\b", multiplayer):
        cap = 1
    floor = re.search(r"\b(?:al menos|minimo de|at least) (\d+) fps\b", normalized(data["performance"]))
    no_save = re.search(r"\b(?:sin (?:persistencia|guardado)|no hay guardado|no se guarda|"
                        r"se descarta al salir|no persistence)\b", normalized(data["persistence"]))
    for f in data["features"]:
        for i, c in enumerate(f["criteria"], 1):
            where = f"{f['slug']} R{i}"
            for sentence in (c["accept"], c["test"]):
                line = normalized(sentence)
                needs = re.search(r"\b(?:requiere|exige|necesita|jugar con|probar con|requires|play with) "
                                  + NUMBER + r" (?:jugadores|personas|clientes|players|clients)\b", line)
                if needs and cap is not None:
                    n = needs.group(1)
                    if (int(n) if n.isdigit() else NUMBERS[n]) > cap:
                        yield f"{where} requiere más jugadores que el máximo de multiplayer ({cap})"
                        break
                top = re.search(r"\b(?:maximo de|como maximo|at most) (\d+) fps\b", line)
                if top and floor and int(top.group(1)) < int(floor.group(1)):
                    yield f"{where} limita los FPS por debajo del mínimo de performance"
                    break
                if no_save and re.search(r"\b(?:guardar de forma permanente|debe persistir entre sesiones|"
                                         r"se conserva entre sesiones|must persist across sessions)\b", line):
                    yield f"{where} exige guardado permanente y contradice persistence"
                    break


def baseline(data):
    """Guarda huellas, sin duplicar el texto del diseño ni depender de Git."""
    board = gp.rows(data)
    return {
        "fields": {key: gp.digest(data[key]) for key in GLOBAL},
        "tasks": {f["slug"]: gp.digest(f) for f in data["features"]},
        "board": gp.digest(board),
        "studio": {key: gp.digest(case["test"]) for row, f in zip(board, data["features"])
                   for _, key, case in gp.cases(row, f) if case["mode"] == "studio"},
    }


def impact(data, history, board):
    fields = [key for key in GLOBAL if gp.digest(data[key]) != history["fields"][key]]
    names = [f["slug"] for f in data["features"]]
    original = [row["name"] for row in board]
    if names[:len(original)] != original:
        raise ValueError("Conserva el orden y los nombres anteriores para mantener los ID. Añade tareas al final.")
    direct = {f["slug"] for f in data["features"] if f["slug"] in original
              and (fields or gp.digest(f) != history["tasks"][f["slug"]])}
    affected = set(direct)
    while True:
        children = {f["slug"] for f in data["features"] if f["slug"] in original
                    and affected.intersection(f["depends_on"])}
        if children <= affected:
            break
        affected.update(children)
    return dict(fields=fields, added=names[len(original):], changed=sorted(direct),
                dependents=sorted(affected - direct), preserved=sorted(set(original) - affected))


def contents(root, path):
    target = gp.local(root, path)
    return target.read_bytes() if target.exists() else None


def text_hash(blob):
    return tc.sha(blob.replace(b"\r\n", b"\n")) if blob is not None else None


def merge_studio(config, previous, new_plan, old_board):
    # El proyecto puede tener casos propios y adaptadores configurados después de generar el plan.
    studio = config["studio"]
    for key, stamp in previous["studio"].items():
        if key not in studio or gp.digest(studio[key]) != stamp:
            raise ValueError(f"El caso manual {key} tiene cambios locales. Reconcílialo antes de aplicar.")
        del studio[key]
    ids = {key: case for row, f in zip(gp.rows(new_plan), new_plan["features"])
           for _, key, case in gp.cases(row, f)}
    reserved = {r["external_id"] for r in old_board}
    for key in config["tests"]:
        if key.rpartition("-R")[0] in reserved and (key not in ids or ids[key]["mode"] != "luau"):
            raise ValueError(f"El cambio dejaría huérfana la prueba registrada {key}. Revisa su correspondencia.")
    for key, case in ids.items():
        if key in studio or (key in config["tests"] and key.rpartition("-R")[0] not in reserved):
            raise ValueError(f"El ID {key} está reservado en rbx.json por una prueba local.")
        if case["mode"] == "studio":
            studio[key] = case["test"]
    config["name"] = new_plan["name"]


def prepare(root, source=None):
    """Calcula exactamente los bytes propuestos. La vista previa no crea archivos."""
    from .scaffold import initial_files
    old = {p: contents(root, p) for p in (gp.PLAN, gp.LOCK, gp.APPROVAL, BOARD, CONFIG, STATUS, PROJECT)}
    current = gp.read(gp.local(root, gp.PLAN)) if old[gp.PLAN] else None
    data = gp.validate(gp.read(source) if source else current)
    lock = gp.read(gp.local(root, gp.LOCK)) if old[gp.LOCK] is not None else None
    config = json.loads(old[CONFIG])
    previous = initial_files(config["name"])
    output = gp.generate(data, initial_files(data["name"]))
    updated_lock = json.loads(output[gp.LOCK])
    if config["name"] != data["name"]:
        output[PROJECT] = initial_files(data["name"])[PROJECT]
    for path in output:
        if path not in old:
            old[path] = contents(root, path)
    revision = gp.digest({"inputs": {path: tc.sha(blob) if blob is not None else None
                                      for path, blob in old.items()}, "plan": gp.digest(data)})
    report = dict(revision=revision, digest=gp.digest(data), fields=[], added=[], changed=[], dependents=[],
                  preserved=[], archive=[], needs_revision=False, writes=[])
    if source and current is not None and current != data:
        if not (lock and lock["digest"] == gp.digest(current)) and current != gp.blank(config["name"]):
            raise ValueError("Hay un borrador local. Conserva sus cambios antes de importar otro archivo.")
    if lock is None:
        report["added"] = [f["slug"] for f in data["features"]]
        for path in output:
            if path not in (gp.PLAN, gp.LOCK):
                expected = tc.sha(previous[path].encode()) if path in previous else None
                if text_hash(old[path]) != expected:
                    raise ValueError(f"Se conservaron los cambios locales en {path}. Usa new --plan en otra carpeta.")
    else:
        if lock["digest"] == gp.digest(data) and current == data:
            if not gp.dashboard(root)["applied"]:
                raise ValueError("El proyecto ya no coincide con el diseño aplicado. Revisa plan check.")
            report["preserved"] = [f["slug"] for f in data["features"]]
            return report, old, {}
        history = lock.get("baseline")
        if history is None:
            if current is None or gp.digest(current) != lock["digest"]:
                raise ValueError("Para migrar una versión anterior, restaura el plan aplicado y pasa la propuesta por archivo.")
            history = baseline(gp.validate(current))
        board = verify_graph(json.loads(old[BOARD]))
        normalized_rows = [dict(r, status="pending", priority="P1") for r in board]
        if gp.digest(normalized_rows) != history["board"]:
            raise ValueError("El tablero contiene cambios fuera de estado o prioridad. Se conserva sin modificar.")
        report.update(impact(data, history, board))
        if any(r["status"] == "in_progress" for r in board):
            raise ValueError("Pausa y cierra las tareas en curso antes de revisar el plan.")
        merged = gp.rows(data)
        keep = set(report["preserved"])
        for row in board:
            slug = row["name"]
            target = merged[row["id"] - 1]
            target["priority"] = row["priority"]
            if slug in keep:
                target["status"] = row["status"]
            elif row["status"] != "pending":
                report["needs_revision"] = True
        output[BOARD] = gp.encode(verify_graph(merged))
        merge_studio(config, history, data, board)
        output[CONFIG] = gp.encode(config)
        done = sum(r["status"] == "done" for r in merged)
        status = old[STATUS].decode("utf-8")
        pattern = r"(?m)^\*\*Features completadas\*\*: \d+/\d+(?=\r?$)"
        if len(re.findall(pattern, status)) != 1:
            raise ValueError("El contador de STATUS.md requiere revisión.")
        output[STATUS] = re.sub(pattern, f"**Features completadas**: {done}/{len(merged)}", status)
        for path in list(output):
            if not path.startswith(("docs/", "specs/")):
                continue
            prior = lock["files"].get(path)
            if not prior:
                if old[path] is not None:
                    raise ValueError(f"Conflicto con un archivo local · {path}")
                continue
            if not old[path] or not old[path].strip():
                raise ValueError(f"Falta un archivo previo · {path}")
            if path.startswith("specs/") and path.split("/")[1] in keep:
                del output[path]
            elif path.startswith("docs/") and prior == updated_lock["files"][path]:
                del output[path]
            elif text_hash(old[path]) != prior:
                report["needs_revision"] = True
        if PROJECT in output:
            raise ValueError("Cambia el nombre del proyecto en otra carpeta para preservar las rutas de Rojo.")
        # Impide reutilizar una aprobación antigua al restaurar una versión anterior.
        updated_lock["revision"] = revision
        output[gp.LOCK] = gp.encode(updated_lock)
    writes = {path: text.encode() for path, text in output.items() if text.encode() != old[path]}
    report["writes"] = sorted(writes)
    if lock:
        # El archivo de revisión conserva el trabajo anterior, incluidas las especificaciones manuales.
        report["archive"] = [path for path in sorted(writes) if old[path] is not None]
    return report, old, writes


def commit(root, report, old, writes, revision):
    if (revision or report["needs_revision"]) and revision != report["revision"]:
        raise ValueError("Revisa plan diff y aplica con --revision HUELLA para reabrir trabajo revisado.")
    if not writes:
        return
    backup = {f"progress/revisions/{report['revision']}/{path}": old[path] for path in report["archive"]}
    for path in backup:
        if contents(root, path) is not None:
            raise ValueError("Ya existe un archivo para esta revisión. Se conserva intacto.")
        old[path] = None
    if any(contents(root, k) != value for k, value in old.items()):
        raise ValueError("Cambio simultáneo al preparar la revisión.")
    completed = {}
    try:
        for path, blob in {**backup, **writes}.items():
            if contents(root, path) != old[path]:
                raise ValueError(f"Cambio simultáneo en {path}")
            tc.write(gp.local(root, path), blob)
            completed[path] = blob
        if any(contents(root, k) != completed.get(k, value) for k, value in old.items()):
            raise ValueError("Se detectaron ediciones durante la revisión.")
    except Exception:
        for path, blob in reversed(list(completed.items())):
            if contents(root, path) == blob:
                if old[path] is None:
                    gp.local(root, path).unlink(missing_ok=True)
                else:
                    tc.write(gp.local(root, path), old[path])
        raise
