"""Cierre documental del piloto tras la revisión independiente y las pruebas del commit."""
import json
import re

from . import gameplan as gp, quality, replanning


def _edit(trace, tasks, key, rid, case, code_sha):
    """Solo sustituye marcadores de la plantilla. Conserva cualquier nota adicional."""
    mode = case["mode"]
    anchor = r"^\|[ \t]*" + rid + r"[ \t]*\|[^\n]*$"
    proposed = f"| {rid} | {key} ({mode}, propuesto) | pendiente |"
    found = re.findall(anchor, trace, re.M)
    if found != [proposed]:
        raise ValueError(f"Revisa la fila de trazabilidad de {key} antes de continuar.")
    todo = f"- [ ] {key} · {mode} · {case['test']}"
    if re.findall(r"^- \[.\] " + re.escape(key) + r"\b[^\n]*$", tasks, re.M) != [todo]:
        raise ValueError(f"Revisa el procedimiento de {key} en tasks.md.")
    if mode == "luau":
        trace = re.sub(anchor, f"| {rid} | {key} (Luau) | {code_sha} |", trace, flags=re.M)
        tasks = re.sub("^" + re.escape(todo) + "$", lambda _: todo.replace("[ ]", "[x]", 1), tasks, flags=re.M)
    return trace, tasks


def apply(root, row, code_sha):
    """El llamador acredita el SHA real y la revisión. Las pruebas de Studio quedan abiertas."""
    if not isinstance(code_sha, str) or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", code_sha) or not int(code_sha, 16):
        raise ValueError("Se requiere el SHA completo de la implementación revisada.")
    with gp.exclusive(root):
        board_file = "feature_list.json"
        board = quality.verify_graph(gp.read(gp.local(root, board_file)))
        if row not in board or row["status"] != "spec_ready":
            raise ValueError("El tablero cambió o la tarea ya no está lista.")
        folder = "specs/" + row["name"] + "/"
        trace_file, task_file = folder + "traceability.md", folder + "tasks.md"
        tracked = [gp.PLAN, gp.LOCK, gp.APPROVAL, board_file, "rbx.json", "STATUS.md",
                   folder + "requirements.md", trace_file, task_file, "build/tests.tap"]
        old = {name: gp.local(root, name).read_bytes() for name in tracked}
        gp.require(root, row)
        if json.loads(old[board_file]) != board:
            raise ValueError("Cambio simultáneo del tablero.")
        plan = json.loads(old[gp.PLAN])
        feature = next(f for f in plan["features"] if f["slug"] == row["name"])
        criteria = list(gp.cases(row, feature))
        config = json.loads(old["rbx.json"])
        registered = config["tests"]
        passed = quality.parse_tap(old["build/tests.tap"].decode("utf-8"), registered)
        ids = [rid for rid, _, _ in criteria]
        requirements = old[folder + "requirements.md"].decode("utf-8")
        trace = old[trace_file].decode("utf-8").replace("\r\n", "\n")
        tasks = old[task_file].decode("utf-8").replace("\r\n", "\n")
        if (sorted(re.findall(r"^- \*\*(R\d+)\*\*:", requirements, re.M)) != sorted(ids)
                or sorted(re.findall(r"^\|[ \t]*(R\d+)[ \t]*\|", trace, re.M)) != sorted(ids)):
            raise ValueError("Los requisitos, la tabla y los casos del plan difieren.")
        for rid, key, case in criteria:
            if case["mode"] == "luau" and (key not in registered or key not in passed):
                raise ValueError(f"Falta registrar y acreditar {key} en Luau.")
            trace, tasks = _edit(trace, tasks, key, rid, case, code_sha)
        count = sum(item["status"] == "done" for item in board)
        status = old["STATUS.md"].decode("utf-8").replace("\r\n", "\n")
        current = f"**Features completadas**: {count}/{len(board)}"
        if re.findall(r"^\*\*Features completadas\*\*: .*$", status, re.M) != [current]:
            raise ValueError("El contador de STATUS.md debe coincidir con el tablero.")
        ready = all(case["mode"] == "luau" for _, _, case in criteria)
        board[board.index(row)]["status"] = "done" if ready else "in_progress"
        changes = {trace_file: trace, task_file: tasks}
        if ready:
            changes["STATUS.md"] = status.replace(current, f"**Features completadas**: {count + 1}/{len(board)}")
        changes[board_file] = gp.encode(quality.verify_graph(board))
        writes = {name: text.encode() for name, text in changes.items()
                  if text.encode() != old[name].replace(b"\r\n", b"\n")}
        # Usa la misma comparación previa, bloqueo de rutas y reversión que plan apply.
        replanning.commit(root, {"needs_revision": False, "archive": []}, old, writes, None)
        return list(writes)
