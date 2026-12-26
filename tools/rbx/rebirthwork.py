"""Intercambio de copias de Studio con el plugin de Rebirth. Nunca opera la cuenta."""
import base64
from difflib import unified_diff
import os
from pathlib import Path
import re
import tempfile

from . import forgevision, gameplan as gp, privacy19, privacyxml19, rebirthbudget as budget, rebirthxml, toolchain as tc


def _file(path, maximum):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("Archivo ausente, vacío, enlazado o demasiado grande.")
    with path.open("rb") as fp:
        raw = fp.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError("El archivo supera el límite de lectura.")
    return raw


def _place(path):
    if path.suffix.lower() != ".rbxlx":
        raise ValueError("Guarda una copia del lugar en XML .rbxlx desde Studio.")
    return _file(path, rebirthxml.MAX_BYTES)


def inspect(path, root=None):
    if path.suffix.lower() not in (".rbxlx", ".rbxmx"):
        raise ValueError("Usa un lugar .rbxlx o un modelo .rbxmx en XML.")
    raw = _file(path, rebirthxml.MAX_BYTES)
    return dict(rebirthxml.inspect(raw), privacy=privacy19.report(root or tc.ROOT, raw), executed=False, approved=False)


def _job(root, key):
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", key) or gp.RESERVED.match(key):
        raise ValueError("Usa un ID de 1 a 48 letras minúsculas, números y guiones. Empieza con una letra.")
    return gp.local(root, ".agent-team/rebirth/jobs/" + key)


def _line(text):
    if not isinstance(text, str) or not text.strip() or not text.isprintable() or len(text) > 3500:
        raise ValueError("El objetivo y cada criterio deben ser líneas de texto de 1 a 3500 caracteres.")
    return text.strip()


def _brief(root, args):
    goal, checks = args.prompt, list(args.accept)
    if args.task:
        rows = gp.read(gp.local(root, "feature_list.json"))
        matches = [r for r in rows if args.task in (r.get("name"), r.get("external_id"), str(r["id"]))]
        if len(matches) != 1:
            raise ValueError("Selecciona una sola tarea del tablero con rebirth prepare --task ID.")
        if any(matches[0].get(k) for k in ("private", "confidential", "protected")) or matches[0].get(
                "visibility") in ("private", "confidential"):
            raise ValueError("La tarea es confidencial. Usa un encargo público independiente.")
        goal = matches[0]["description"]
        checks = matches[0].get("acceptance_criteria", []) + checks
    lines = ["Trabaja solo en esta copia de Studio. " + _line(goal)]
    if checks:
        lines.append("Criterios que debes comprobar")
        lines.extend("- " + _line(check) for check in checks)
    lines.extend(["Conserva el resto del juego, las rutas de Rojo y la autoridad del servidor.",
                  "No publiques, actives ventas, uses datos reales ni instales dependencias externas.",
                  "Al terminar indica qué modificaste y cómo comprobarlo en modo Jugar."])
    brief = "\n".join(lines) + "\n"
    if len(brief) > 6000:
        raise ValueError("Divide el encargo en tareas más pequeñas.")
    return brief.encode()


def prepare(root, args):
    key = args.request
    folder = _job(root, key)
    if args.open and (not args.execute or os.name != "nt"):
        raise ValueError("--open requiere Windows y --execute. Puedes abrir la copia a mano.")
    if args.execute and (args.private or args.no_extra_cost):
        raise ValueError("El modo privado o sin gasto adicional impide preparar un encargo para terceros.")
    if args.cents < 0:
        raise ValueError("La reserva no puede ser negativa.")
    if args.execute:
        privacy19.allow(root)
    brief = _brief(root, args)
    privacy19.check(root, key, brief.decode())
    state = budget.status(root)
    raw = _place(args.place or gp.local(root, "build/game.rbxlx"))
    summary = rebirthxml.inspect(raw)
    targets = args.target or ["StarterGui"]
    template, notice, privacy = privacyxml19.prepare(root, raw, targets)
    brief += notice.encode()
    privacy19.check(root, brief.decode())
    receipt = dict(schema=2, provider="rebirth", request=key, targets=targets, task=args.task,
                   template_sha256=tc.sha(template), input_sha256=tc.sha(brief),
                   original_sha256=summary["sha256"], credits=1, cents=args.cents)
    fits = (not state["blocked"] and not folder.exists() and
            args.cents <= min(state["remaining"]["cents"], state["limits"]["per_cents"]))
    receipt["seal"] = gp.digest(receipt)
    result = dict(receipt, preview=not args.execute, fits_budget=fits, mode=state["mode"],
                  privacy=privacy, requires_human_send=True,
                  place=summary, sent=False, published=False, studio_opened=False)
    if not args.execute:
        return result
    if folder.exists():
        raise ValueError("El encargo ya tiene una copia. Consulta rebirth status --request ID.")
    if not fits:
        raise ValueError("Rebirth apagado o sin presupuesto suficiente. Consulta rebirth status.")
    # El trabajo transferible nunca incluye la copia privada. Se deduplica por huella fuera de jobs.
    base = gp.local(root, ".agent-team/rebirth/bases/" + receipt["original_sha256"] + ".rbxlx")
    if base.exists() and _place(base) != raw:
        raise ValueError("La copia local de respaldo fue alterada.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp)
        for name, body in (("original.rbxlx", template), ("intercambio/trabajo.rbxlx", template),
                           ("intercambio/encargo.txt", brief), ("receipt.json", gp.encode(receipt).encode())):
            tc.write(stage / name, body)
        # No aparece una copia utilizable antes de confirmar la reserva compartida.
        budget.reserve(root, key, args.cents, args.included, args.allow_paid)
        try:
            if not base.exists():
                tc.write(base, raw)
            stage.rename(folder)
        except OSError as exc:
            raise ValueError("No se pudo crear la copia. Revisa la reserva antes de conciliar.") from exc
    working = folder / "intercambio/trabajo.rbxlx"
    result.update(workplace=working.relative_to(root).as_posix(),
                  brief=(folder / "intercambio/encargo.txt").relative_to(root).as_posix(), reserved=True)
    if args.open:
        try:
            os.startfile(str(working))
            result["studio_opened"] = True
        except OSError:
            result["notice"] = "Reserva conservada. Abre la copia de trabajo desde Studio."
    return result


def _capture(args, stage):
    """La única conexión admitida es el MCP local de Roblox, tras elegir la ventana."""
    if args.capture:
        raw = _file(args.capture, forgevision.MAX_BYTES)
    elif args.studio_id:
        from .studio_mcp import Studio
        with Studio() as studio:
            studio.require_local_edit(args.studio_id)
            blocks = studio.call("screen_capture", args.studio_id)
        data = next((b["data"] for b in blocks if b.get("type") == "image"
                     and b.get("mimeType", "image/png") == "image/png"), None)
        if not isinstance(data, str):
            raise ValueError("Studio no devolvió PNG. Usa --capture con una captura local.")
        raw = base64.b64decode(data, validate=True)
    elif args.reference:
        raise ValueError("Para comparar la referencia indica --capture o --studio-id.")
    else:
        return None
    if not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) > forgevision.MAX_BYTES:
        raise ValueError("Usa --capture con un PNG local compatible.")
    capture = stage / "captura.png"
    tc.write(capture, raw)
    visual = forgevision.evaluate(capture, args.reference)
    visual.update(sha256=tc.sha(raw), studio_id_selected=bool(args.studio_id))
    if args.reference:
        visual["reference_sha256"] = tc.sha(_file(args.reference, forgevision.MAX_BYTES))
    return visual


def _mapping(root):
    """Solo rutas de scripts inequívocas de un mapa local de Rojo bajo src/."""
    path = gp.local(root, "build/sourcemap.json")
    if not path.is_file():
        return {}
    mapping, seen = {}, set()

    def visit(node, prefix):
        for item in node.get("children", []):
            name = item["name"]
            if not re.fullmatch("[A-Za-z0-9_][A-Za-z0-9_-]{0,79}", name):
                continue
            key = prefix + name
            paths = [s.replace("\\", "/") for s in item.get("filePaths", [])
                     if s.lower().endswith((".lua", ".luau"))]
            if len(paths) == 1 and re.fullmatch(r"src/(?:[\w-]+/)*[\w-]+(?:\.(?:client|server))?\.luau?", paths[0]):
                value = (paths[0], item["className"])
                mapping[key] = None if key in seen else value
            seen.add(key)
            visit(item, key + "/")

    try:
        if path.stat().st_size <= 4 * 1024**2:
            visit(gp.read(path), "")
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError):
        return {}
    return mapping


def _patch(root, mapping, row, old, new):
    target = mapping.get(row["path"])
    if not target or target[1] != row["class"] or "@class" in row["properties"]:
        return None
    rel = target[0]
    src = gp.local(root, rel)
    if not src.is_file() or src.stat().st_size > 512 * 1024 or not old or len(new) > 512 * 1024:
        return None
    try:
        if src.read_text(encoding="utf8") != old:
            return None
    except UnicodeError:
        return None
    if old.count("\n") > 3000 or new.count("\n") > 3000:
        return None
    parts = unified_diff(old.splitlines(True), new.splitlines(True), "a/" + rel, "b/" + rel)
    text = "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in parts)
    return rel, text


def _changes(root, stage, diff, before, after):
    old, new = rebirthxml.scripts(before), rebirthxml.scripts(after)
    mapping = _mapping(root)
    patches, files = [], []
    cost = 0
    for index, row in enumerate(diff["changes"]):
        path = row["path"]
        if not row["script"] or path not in new or old.get(path) == new[path]:
            continue
        body = new[path].encode()
        cost += len(body)
        if cost > 8 * 1024**2 or len(files) >= 80:
            diff["warnings"].append("Se alcanzó el límite de fuentes de revisión. Conserva el XML completo.")
            break
        # Nombres locales numéricos, nunca rutas suministradas por el XML.
        filename = f"scripts/{index:03d}.luau.txt"
        tc.write(stage / filename, body)
        item = dict(instance=path, text=filename, sha256=tc.sha(body), target=None)
        if row["action"] == "changed" and "Source" in row["properties"]:
            patch = _patch(root, mapping, row, old.get(path), new[path])
            if patch:
                item["target"] = patch[0]
                patches.append(patch[1])
        files.append(item)
    if any(not item["target"] for item in files):
        diff["warnings"].append("Hay fuentes para revisar como texto sin un destino de Rojo verificable.")
    if patches:
        tc.write(stage / "cambios.patch", "".join(patches).encode())
    return files, bool(patches)


def review(root, args):
    """Guardar una revisión independiente y nunca escribir sobre src, la base o la copia de trabajo."""
    folder = _job(root, args.request)
    entry = budget.entry(root, args.request)
    receipt_path = gp.local(folder, "receipt.json")
    if not receipt_path.is_file() or receipt_path.stat().st_size > 131072:
        raise ValueError("Falta el recibo del encargo.")
    receipt = gp.read(receipt_path)
    if receipt.get("schema") != 2 or receipt.pop("seal", None) != gp.digest(receipt):
        raise ValueError("Recibo alterado o anterior a la exportación aislada. Prepara un encargo nuevo.")
    if not re.fullmatch("[a-f0-9]{64}", receipt["original_sha256"]):
        raise ValueError("Huella de origen no válida.")
    before = _place(gp.local(root, ".agent-team/rebirth/bases/" + receipt["original_sha256"] + ".rbxlx"))
    if (receipt["request"] != args.request or receipt["provider"] != "rebirth"
            or receipt["original_sha256"] != tc.sha(before)
            or receipt["template_sha256"] != tc.sha(_place(gp.local(folder, "original.rbxlx")))
            or receipt["input_sha256"] != tc.sha(_file(gp.local(folder, "intercambio/encargo.txt"), 65536))
            or receipt["cents"] != entry["cents"] or entry["credits"] != 1):
        raise ValueError("Cambió la copia original, el encargo o su reserva.")
    returned = _place(args.source or gp.local(folder, "intercambio/trabajo.rbxlx"))
    after, paths = privacyxml19.restore(before, returned, receipt["targets"], receipt["template_sha256"])
    diff = rebirthxml.compare(before, after)
    reviews = gp.local(folder, "reviews")
    reviews.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=reviews) as tmp:
        stage = Path(tmp)
        visual = _capture(args, stage)
        files, patch = _changes(root, stage, diff, before, after)
        changed = any(diff[k] for k in ("added", "removed", "changed"))
        status = visual["status"] if visual else "review"
        if changed and status == "pass":
            status = "review"
        report = dict(provider="rebirth", request=args.request, status=status, comparison=diff, visual=visual,
                      input_sha256=tc.sha(returned), paths=paths,
                      changed=changed, sources=files, patch="cambios.patch" if patch else None,
                      approved=False, applied=False, sent=False, executed=False, published=False)
        tc.write(stage / "resultado.rbxlx", after)
        tc.write(stage / "report.json", gp.encode(report).encode())
        dest = reviews / ("rev-" + stage.name)
        stage.rename(dest)
    return dict(report, directory=dest.relative_to(root).as_posix(), reservation=entry)
