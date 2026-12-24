"""Contrato del juego. La cobertura mide entradas, nunca tareas terminadas ni autorizaciones."""
from contextlib import contextmanager
from datetime import date
import json
from pathlib import Path
import re

from . import toolchain as tc

PLAN = "game.plan.json"
UNAPPLIED = "Aplica la versión actual con plan apply"
LOCK = "game.plan.lock.json"
APPROVAL = "game.approval.json"
FIELDS = {
    "vision": "Experiencia del jugador", "audience": "Público y dispositivos",
    "loop": "Ciclo de juego", "rules": "Reglas y resultados", "controls": "Controles y accesibilidad",
    "multiplayer": "Jugadores y autoridad", "persistence": "Estado y guardado",
    "art": "Dirección de arte", "performance": "Presupuesto de rendimiento",
    "scope": "Alcance y exclusiones", "completion": "Condiciones de entrega", "risks": "Riesgos y mitigaciones",
}
RESERVED = re.compile(r"(?:aux|con|prn|nul|com[1-9]|lpt[1-9])(?:\.|$)", re.I)
PENDING = re.compile(r"^(?:tbd|todo(?=[:.]|$)|pendiente|por definir|por decidir|rellenar|n/a|xxx|lorem ipsum)(?:\b|$)", re.I)


def blank(name=""):
    return {"schema": 1, "name": name, "genre": "", **dict.fromkeys(FIELDS, ""),
            "features": [dict(slug="", goal="", files=[], depends_on=[],
                              criteria=[dict(accept="", test="", mode="")])]}


def encode(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def digest(data):
    return tc.sha(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def read(path):
    def unique(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError(f"Campo duplicado · {key}")
            out[key] = value
        return out
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def valid_name(s):
    return (isinstance(s, str) and 1 <= len(s) <= 64 and s.strip() == s and s[0].isalnum()
            and all(c.isalnum() or c in " _-" for c in s))


def meaningful(s, minimum=12, maximum=3000):
    return (isinstance(s, str) and minimum <= len(s.strip()) <= maximum
            and s.isprintable() and not PENDING.match(s.strip()) and not s.lstrip().startswith("TODO ")
            and len(set(s.lower())) >= min(5, minimum) and any(c.isalpha() for c in s))


def safe_path(s):
    if not isinstance(s, str) or len(s) > 200:
        return False
    from .reuse import _safe
    try:
        _safe(s)
    except ValueError:
        return False
    parts = s.split("/")
    return (len(parts) > 1 and parts[0] in {"src", "tests", "assets", "docs", "maps"}
            and all(re.fullmatch(r"[\w-][\w .-]*", p) and not p.endswith((" ", "."))
                    and not RESERVED.match(p) for p in parts))


def inspect(data):
    from .quality import verify_graph
    gaps, total = [], 0

    def check(ok, field, *, structural=False):
        nonlocal total
        # La forma de la plantilla vacía y el nombre de la carpeta no son decisiones de diseño.
        total += int(not structural or not ok)
        if not ok:
            gaps.append(field)
        return ok

    if not isinstance(data, dict):
        raise ValueError("El plan debe ser un objeto JSON.")
    check(type(data.get("schema")) is int and data["schema"] == 1, "schema debe ser 1", structural=True)
    check(valid_name(data.get("name")), "name · de 1 a 64 letras, números, espacios, _ o -", structural=True)
    check(meaningful(data.get("genre"), 2, 120), "genre · género libre")
    for field, label in FIELDS.items():
        check(meaningful(data.get(field)), field + " · " + label)
    check(isinstance(data.get("performance"), str) and re.search(r"\d", data["performance"]),
          "performance · incluye un límite medible")
    features = data.get("features")
    if not check(isinstance(features, list) and 1 <= len(features) <= 500, "features · de 1 a 500 tareas", structural=True):
        features = []
    graph = []
    for i, f in enumerate(features):
        label = f"features[{i}]"
        if not check(isinstance(f, dict), label + " · objeto esperado", structural=True):
            continue
        slug, files, deps, criteria = (f.get(k) for k in ("slug", "files", "depends_on", "criteria"))
        named = check(isinstance(slug, str) and re.fullmatch(r"[a-z][a-z0-9-]{1,50}", slug)
                      and not RESERVED.match(slug), label + ".slug · usa minúsculas y guiones")
        check(meaningful(f.get("goal"), 12, 500), label + ".goal · objetivo observable")
        check(isinstance(files, list) and files and all(map(safe_path, files))
              and len({s.casefold() for s in files}) == len(files), label + ".files · rutas locales únicas")
        dependencies = check(isinstance(deps, list) and all(isinstance(s, str) for s in deps)
                             and len(set(deps)) == len(deps), label + ".depends_on · lista sin duplicados", structural=True)
        if named and dependencies:
            graph.append(dict(id=i+1, name=slug, status="pending", depends_on=deps))
        if not check(isinstance(criteria, list) and criteria, label + ".criteria · incluye al menos un caso", structural=True):
            continue
        used = set()
        for n, case in enumerate(criteria):
            path = f"{label}.criteria[{n}]"
            if not check(isinstance(case, dict), path + " · objeto esperado", structural=True):
                continue
            accept = case.get("accept")
            if check(meaningful(accept, 12, 500) and accept.casefold() not in used,
                     path + ".accept · criterio único"):
                used.add(accept.casefold())
            check(meaningful(case.get("test"), 12, 500) and case["test"] != accept,
                  path + ".test · describe cómo comprobarlo")
            check(case.get("mode") in ("luau", "studio"), path + ".mode · luau o studio")
    try:
        verify_graph(graph)
    except ValueError as exc:
        check(False, str(exc))
    return dict(present=True, percent=100 * (total - len(gaps)) // total, ready=not gaps,
                approved=False, applied=False, gaps=gaps, genre=str(data.get("genre", "")),
                digest=digest(data) if not gaps else None)


def validate(data):
    report = inspect(data)
    if report["gaps"]:
        raise ValueError("Plan incompleto · " + " / ".join(report["gaps"]))
    return data


def rows(data):
    return [dict(id=i, external_id=f"RBX-{i:03d}", name=f["slug"], status="pending", priority="P1",
                 description=f["goal"], acceptance_criteria=[c["accept"] for c in f["criteria"]],
                 files_affected=f["files"], depends_on=f["depends_on"])
            for i, f in enumerate(data["features"], 1)]


def cases(row, feature):
    for i, case in enumerate(feature["criteria"], 1):
        yield f"R{i}", f"{row['external_id']}-R{i}", case


def spec(row, feature):
    slug = row["name"]
    prefix = f"---\nfeature: {slug}\nstatus: draft\n---\n\n"
    req = [f"# {row['external_id']} · {slug}", "", feature["goal"], ""]
    design = ["# Diseño", "", "Consulta game.plan.json para las reglas y los límites del juego.",
              "Dependencias · " + (", ".join(feature["depends_on"]) or "ninguna"), "",
              "## Archivos previstos", "", *["- " + p for p in feature["files"]], "",
              "Documenta el flujo y qué valida el servidor antes de la revisión."]
    todo = ["# Pruebas propuestas", ""]
    links = ["# Trazabilidad", "", "| Requisito | Test | Commit |", "| --- | --- | --- |"]
    for r, key, case in cases(row, feature):
        req.append(f"- **{r}**: {case['accept']}")
        todo.append(f"- [ ] {key} · {case['mode']} · {case['test']}")
        links.append(f"| {r} | {key} ({case['mode']}, propuesto) | pendiente |")
    req.extend(["", "- [ ] Aprobado por humano (fecha: ____-__-__)"])
    return {f"specs/{slug}/{name}.md": prefix + "\n".join(content) + "\n"
            for name, content in (("requirements", req), ("design", design), ("tasks", todo),
                                  ("traceability", links))}


def generate(data, initial):
    """Proyecta un plan a documentos y propuestas SDD. No genera resultados de pruebas."""
    validate(data)
    board = rows(data)
    config = json.loads(initial["rbx.json"])
    output = {PLAN: encode(data), "feature_list.json": encode(board),
              "STATUS.md": initial["STATUS.md"].replace("0/0", f"0/{len(board)}")}
    for row, f in zip(board, data["features"]):
        output.update(spec(row, f))
        for _, key, case in cases(row, f):
            if case["mode"] == "studio":
                config["studio"][key] = case["test"]
    output["rbx.json"] = encode(config)
    for doc, title, fields in (("product", "Producto", [k for k in FIELDS if k != "art"]),
                               ("visual-direction", "Dirección visual", ["art"])):
        text = f"---\nharness: {doc}\nstatus: proposed\n---\n# {data['name']} · {title}\n\n{data['genre']}\n"
        for field in fields:
            text += f"\n## {FIELDS[field]}\n\n{data[field]}\n"
        output[f"docs/{doc}.md"] = text + "\n- [ ] Aprobado por humano (fecha: ____-__-__)\n"
    output[LOCK] = encode({"digest": digest(data), "files": {p: tc.sha(s.encode())
                          for p, s in output.items() if p != PLAN}})
    return output


def local(root, rel):
    path = root / rel
    if path.resolve() != path:
        raise ValueError(f"Usa una ruta local sin enlaces · {rel}")
    return path


def required(root):
    conf = root / "rbx.json"
    return (any((root / name).exists() for name in (PLAN, LOCK, APPROVAL)) or
            (conf.exists() and read(conf).get("planning") == "required"))


def dashboard(root=None):
    root = root or tc.ROOT
    status = dict(present=(root / PLAN).exists(), percent=0, ready=False, approved=False,
                  applied=False, genre="", digest=None, gaps=[])
    try:
        if not status["present"]:
            status["gaps"].append("Falta game.plan.json")
            return status
        data = read(local(root, PLAN))
        status = inspect(data)
        if not status["ready"]:
            return status
        if not (root / LOCK).is_file() or read(local(root, LOCK))["digest"] != status["digest"]:
            status["gaps"].append(UNAPPLIED)
            return status
        from .quality import verify_graph
        actual = verify_graph(read(local(root, "feature_list.json")))
        expected = rows(data)
        if len(actual) != len(expected):
            raise ValueError("El número de tareas ya no coincide con el plan")
        for row, target in zip(actual, expected):
            if any(row.get(k) != v for k, v in target.items() if k not in ("status", "priority")):
                raise ValueError(f"El tablero ya no coincide con el plan · {target['name']}")
        config = read(local(root, "rbx.json"))
        if config["name"] != data["name"]:
            raise ValueError("El proyecto y el plan tienen nombres distintos")
        for row, f in zip(actual, data["features"]):
            for name in ("requirements", "design", "tasks", "traceability"):
                path = local(root, f"specs/{row['name']}/{name}.md")
                if not path.is_file() or not path.read_text(encoding="utf-8").strip():
                    raise ValueError(f"Falta el documento {name} de {row['name']}")
            for _, key, case in cases(row, f):
                if case["mode"] == "studio" and config["studio"].get(key) != case["test"]:
                    raise ValueError(f"Falta el caso de Studio del plan · {key}")
        status["applied"] = True
        if (root / APPROVAL).exists():
            approval = read(local(root, APPROVAL))
            date.fromisoformat(approval["date"])
            status["approved"] = approval["digest"] == status["digest"]
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        status["gaps"].append(f"Revisa los archivos del plan · {exc}")
    return status


def require(root, row=None):
    if required(root):
        state = dashboard(root)
        if not (state["applied"] and state["approved"]):
            raise ValueError("Se necesita un plan al 100 % aplicado y aprobado. Ejecuta plan check.")
        if row is not None:
            if row["status"] not in ("spec_ready", "in_progress"):
                raise ValueError("Solo se implementan especificaciones aprobadas.")
            from .quality import validate_approval
            validate_approval(local(root, "specs/" + row["name"] + "/requirements.md"))
            done = {r["name"] for r in read(root / "feature_list.json") if r["status"] == "done"}
            if set(row.get("depends_on", [])) - done:
                raise ValueError("Aún hay dependencias sin completar.")


def verify_done(root, board, config):
    if not required(root) or not any(r["status"] != "pending" for r in board):
        return
    require(root)
    for row, f in zip(board, read(root / PLAN)["features"]):
        if row["status"] == "done":
            for _, key, case in cases(row, f):
                if case["mode"] == "luau" and key not in config["tests"]:
                    raise ValueError(f"Registra en rbx.json y ejecuta la prueba Luau · {key}")


def context(row):
    if not row.get("name") or not (tc.ROOT / PLAN).is_file():
        return []
    data = read(local(tc.ROOT, PLAN))
    if not inspect(data)["ready"]:
        return []
    for entry, f in zip(rows(data), data["features"]):
        if row["name"] == f["slug"]:
            return [f"Plan · {data['genre']} · {data['loop']}",
                    *[f"{key} · {c['mode']} · {c['test']}" for _, key, c in cases(entry, f)]]
    return []


@contextmanager
def exclusive(root):
    lock = root / ".task-write.lock"
    with lock.open("x"):
        pass
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def apply(root, source=None):
    """No reemplaza borradores modificados ni un tablero en uso."""
    from .scaffold import initial_files
    with exclusive(root):
        current = local(root, PLAN)
        data = validate(read(source or current))
        if source and current.exists() and read(current) not in (blank(read(root / "rbx.json")["name"]), data):
            raise ValueError("Conserva el plan local. Edita game.plan.json o usa new --plan en otra carpeta.")
        if dashboard(root)["applied"] and digest(data) == digest(read(current)):
            return
        config = read(local(root, "rbx.json"))
        before = initial_files(config["name"])
        output = generate(data, initial_files(data["name"]))
        if config["name"] != data["name"]:
            output["default.project.json"] = initial_files(data["name"])["default.project.json"]
        previous = {}
        if local(root, LOCK).exists():
            previous = read(root / LOCK)["files"]
            if not set(previous).issubset(output):
                raise ValueError("El cambio eliminaría especificaciones. Usa new --plan en otra carpeta.")
        old = {}
        for rel in output:
            path = local(root, rel)
            old[path] = path.read_bytes() if path.exists() else None
            if rel in (PLAN, LOCK):
                continue
            expected = previous.get(rel, tc.sha(before[rel].encode()) if rel in before else None)
            actual = tc.sha(old[path].replace(b"\r\n", b"\n")) if old[path] is not None else None
            if actual != expected:
                raise ValueError(f"Se conservaron los cambios locales en {rel}. Usa new --plan en otra carpeta.")
        written = []
        try:
            for rel, text in output.items():
                path = local(root, rel)
                if (path.read_bytes() if path.exists() else None) != old[path]:
                    raise ValueError(f"Cambio simultáneo en {rel}")
                tc.write(path, text.encode())
                written.append(path)
        except Exception:
            for path in reversed(written):
                if old[path] is None:
                    path.unlink(missing_ok=True)
                else:
                    tc.write(path, old[path])
            raise


def approve(root, value):
    with exclusive(root):
        state = dashboard(root)
        if not state["applied"] or state["gaps"] or value != state["digest"]:
            raise ValueError("Revisa el plan aplicado y su huella con plan check.")
        tc.write(local(root, APPROVAL), encode(dict(digest=value, date=date.today().isoformat())).encode())


def commands(sub):
    cmd = sub.add_parser("plan", help="Preparar, revisar o aplicar el diseño de cualquier juego")
    cmd.set_defaults(handler=run)
    actions = cmd.add_subparsers(dest="action", required=True)
    init = actions.add_parser("init", help="Crear una plantilla sin sobrescribir archivos")
    init.add_argument("--name", default="")
    init.add_argument("--out", type=Path, default=Path(PLAN))
    check = actions.add_parser("check", help="Revisar el proyecto o validar un plan externo")
    check.add_argument("file", nargs="?", type=Path)
    check.add_argument("--json", action="store_true")
    actions.add_parser("apply", help="Crear borradores SDD en el proyecto").add_argument("file", nargs="?", type=Path)
    actions.add_parser("approve", help="Solo para el responsable humano").add_argument("--digest", required=True)


def run(args):
    if args.action == "init":
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(encode(blank(args.name)))
        print("Plantilla nueva", args.out)
    elif args.action == "apply":
        apply(tc.ROOT, args.file)
        print("Plan aplicado. Revisa las propuestas y ejecuta plan check.")
    elif args.action == "approve":
        approve(tc.ROOT, args.digest)
        print("Aprobación del plan registrada. Cada especificación requiere su propia revisión.")
    else:
        state = inspect(read(args.file)) if args.file else dashboard()
        if args.json:
            print(encode(state), end="")
        else:
            print(f"Cobertura del plan · {state['percent']} %")
            for gap in state["gaps"]:
                print("-", gap)
            if state["digest"]:
                print("Huella SHA-256", state["digest"])
            if not args.file:
                print("Aplicado", "sí" if state["applied"] else "no",
                      "· Aprobado", "sí" if state["approved"] else "no")
        if not state["ready"] or any(g != UNAPPLIED for g in state["gaps"]):
            raise SystemExit(1)
