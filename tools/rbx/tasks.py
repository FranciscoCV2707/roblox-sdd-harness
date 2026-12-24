"""Create an unapproved specification and register it in the existing SDD board."""
import json
import re

from .quality import verify_graph
from .toolchain import ROOT, write


def draft(slug, goal, criteria, requires=(), root=ROOT):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,50}", slug):
        raise ValueError("Elige un nombre corto en minúsculas, con números o guiones.")
    if not criteria or any(not s.strip() or len(s) > 500 or len(s.splitlines()) > 1
                           for s in [goal, *criteria]):
        raise ValueError("Usa una línea por texto y hasta 500 caracteres.")
    from .gameplan import required
    if required(root):
        raise ValueError("Añade la tarea a game.plan.json y revisa plan apply. El tablero se genera desde el plan.")
    board, status = root / "feature_list.json", root / "STATUS.md"
    lock = root / ".task-write.lock"
    with lock.open("x"):
        pass
    try:
        old = board.read_bytes()
        old_status = status.read_bytes()
        rows = verify_graph(json.loads(old))
        num = max([0] + [f["id"] for f in rows]) + 1
        key = f"RBX-{num:03d}"
        rows.append(dict(id=num, external_id=key, name=slug, status="pending", priority="P1",
                         description=goal, acceptance_criteria=criteria,
                         files_affected=[], depends_on=list(requires)))
        verify_graph(rows)
        done = sum(row["status"] == "done" for row in rows)
        counter = f"**Features completadas**: {done}/{len(rows)-1}"
        text = old_status.decode()
        if text.splitlines().count(counter) != 1:
            raise ValueError("Verifica primero el contador de STATUS.md.")
        new_status = text.replace(counter, f"**Features completadas**: {done}/{len(rows)}")
        header = f"---\nfeature: {slug}\nstatus: draft\n---\n\n"
        content = {
            "requirements": f"# {key} · {slug}\n\n{goal}\n\n" +
                "\n".join(f"- **R{i}**: {c}" for i, c in enumerate(criteria, 1)) +
                "\n\n- [ ] Aprobado por humano (fecha: ____-__-__)",
            "design": "# Diseño\n\nPendiente de definir el flujo, los límites de confianza y los archivos afectados.",
            "tasks": "# Pruebas y cambios\n\n" + "\n".join(
                f"- [ ] R{i} · Reproducir el fallo, implementar, verificar y registrar evidencia."
                for i in range(1, len(criteria) + 1)),
            "traceability": "# Trazabilidad\n\n| Requisito | Test | Commit |\n| --- | --- | --- |\n" +
                "\n".join(f"| R{i} | pendiente | pendiente |" for i in range(1, len(criteria) + 1)),
        }
        folder = root / "specs" / slug
        if folder.parent.is_symlink():
            raise ValueError("La carpeta specs debe ser local.")
        folder.mkdir()
        created = []
        payload = (json.dumps(rows, indent=2, ensure_ascii=False) + "\n").encode()
        try:
            for name, body in content.items():
                path = folder / (name + ".md")
                with path.open("x", encoding="utf-8", newline="\n") as f:
                    created.append(path)
                    f.write(header + body + "\n")
            if board.read_bytes() != old or status.read_bytes() != old_status:
                raise ValueError("Se detectaron cambios simultáneos. Revisa el tablero.")
            write(board, payload)
            write(status, new_status.encode())
        except Exception:
            if board.read_bytes() == payload:
                write(board, old)
            for path in created:
                path.unlink(missing_ok=True)
            folder.rmdir()
            raise
        return key
    finally:
        lock.unlink(missing_ok=True)
