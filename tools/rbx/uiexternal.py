"""Adaptadores de datos locales. No evalúan scripts, compran ni aprueban ningún activo."""
import json
import re

from tools.art import pixels
from . import art, gameplan as gp, meshcheck, scene, toolchain as tc, uispec


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def document(path):
    need(path.suffix.lower() == ".json" and path.is_file() and path.stat().st_size <= 12*1024**2,
         "Usa JSON local de hasta 12 MiB.")
    try:
        data = gp.read(path)
    except RecursionError:
        raise ValueError("Demasiados niveles de JSON.") from None
    need(isinstance(data, dict), "Se requiere un objeto JSON.")
    return data


def rows(data, key, limit=500):
    items = data.get(key, [])
    need(isinstance(items, list) and len(items) <= limit and all(isinstance(x, dict) for x in items),
         f"Se espera una lista de hasta {limit} registros en {key}.")
    return items


def text(value, size=48):
    need(isinstance(value, str), "Falta texto visible.")
    value = " ".join(value.split())
    need(0 < len(value) <= size and value.isprintable(), f"Revisa los textos de 1 a {size} caracteres.")
    return value


def entry(screen, caption, kind="label", **props):
    items = screen["items"]
    need(len(items) < 24, "Separa los paneles de más de 24 elementos antes de convertirlos.")
    key = f'{screen["id"]}-n{len(items)+1}'
    if kind in ("button", "toggle") and "to" not in props:
        props["action"] = "local-" + key
    items.append(dict(id=key, kind=kind, text=text(caption), **props))


def screen(number, title, layout="panel"):
    return dict(id=f"page-{number}", title=text(title, 40), subtitle="", layout=layout, items=[])


def link(pages, start):
    # Las pantallas aisladas se enlazan explícitamente para tener ida y vuelta.
    home = next(p for p in pages if p["id"] == start)
    for p in pages:
        if p is home:
            continue
        if not any(i.get("to") == p["id"] for i in home["items"]):
            entry(home, p["title"], "button", to=p["id"])
        if not any(i.get("to") == start for i in p["items"]):
            entry(p, "Volver", "button", to=start)
    need(home["items"], "No se encontró contenido compatible.")


def blox(data, warnings):
    need(type(data.get("version")) is int and data["version"] == 1 and isinstance(data.get("meta"), dict),
         "Se requiere Blueprint v1 de BloxUI con meta y screens.")
    raw = rows(data, "screens", 12)
    hud = rows(data.get("hud") or {}, "elements")
    need(raw or hud, "Se requiere al menos una pantalla o HUD.")
    pages = [screen(i+1, s.get("title") or s["id"]) for i, s in enumerate(raw)]
    ids = {text(s["id"], 128): p["id"] for s, p in zip(raw, pages)}
    need(len(ids) == len(raw), "Se repite un identificador de pantalla.")
    if hud:
        pages.append(screen(len(raw)+1, "HUD", "hud"))
    need(len(pages) <= 12, "Máximo doce pantallas incluyendo HUD.")
    start = ids.get(data.get("startScreen"), pages[-1 if hud else 0]["id"])

    def button(p, item):
        action = item.get("action") or {}
        target = ids.get(action.get("target")) if action.get("kind") == "Open" else None
        if target and target != p["id"]:
            entry(p, item["label"], "button", to=target)
        elif action.get("kind") in ("Remote", "Purchase", "GamePass"):
            entry(p, item["label"])
            warnings.add("Acciones remotas y compras reducidas a texto.")
        else:
            entry(p, item["label"], "button")
            warnings.add("Vincula manualmente los eventos locales sin comportamiento importado.")

    def content(p, section, kind):
        if kind == "Button":
            button(p, section)
        elif kind == "CurrencyBar":
            currencies = {text(c["id"], 128): c.get("name") or c["id"] for c in rows(data, "currencies")}
            selected = section.get("currencies", list(currencies))
            need(isinstance(selected, list) and len(selected) <= 24, "Revisa las monedas del HUD.")
            for key in selected:
                entry(p, currencies.get(key, key))
            warnings.add("Los saldos no se importan. Alimenta las etiquetas desde el servidor.")
        elif kind == "HealthBar":
            entry(p, section.get("label") or "Salud")
            warnings.add("La vida requiere conectar la etiqueta al personaje.")
        elif kind in ("Buttons", "MenuButtons"):
            for item in rows(section, "buttons"):
                button(p, item)
        elif kind in ("Inventory", "Products", "Quests", "Hotbar", "Stats"):
            field = dict(Quests="quests", Hotbar="slots", Stats="stats").get(kind, "items")
            for item in rows(section, field):
                entry(p, item.get("name") or item.get("title") or item.get("label"))
            warnings.add("Solo nombres de artículos, estadísticas y objetivos. Revisa la lógica del juego.")
        elif kind == "Settings":
            for item in rows(section, "settings"):
                if item.get("type") == "Toggle" and type(item.get("default")) is bool:
                    entry(p, item["label"], "toggle", value=item["default"])
                else:
                    entry(p, item["label"])
        elif kind in ("Text", "Objective"):
            entry(p, section.get("body") or section.get("text"))
        elif kind == "Banner":
            for name in ("title", "subtitle"):
                if section.get(name):
                    entry(p, section[name])
            if section.get("button"):
                button(p, section["button"])
        elif kind == "XPBar":
            v = section.get("progress", 0)
            need(type(v) in (int, float) and 0 <= v <= 1, "Progreso inválido.")
            entry(p, "Experiencia", "meter", value=v)
        else:
            warnings.add("Se omitieron componentes no compatibles.")
            if section.get("title"):
                entry(p, section["title"])

    for p, source in zip(pages, raw):
        for group in [source] + rows(source, "tabs"):
            if group is not source and group.get("label"):
                entry(p, group["label"])
            for section in rows(group, "sections"):
                content(p, section, section["kind"])
    for element in hud:
        content(pages[-1], element, element["type"])
    return data["meta"].get("title") or pages[0]["title"], pages, start


BUTTON = re.compile(r"_(?:button|close)(?![a-z0-9])|_open:([a-z0-9_.-]+)", re.I)


def figma(data, warnings):
    if "odt" in data:
        need(type(data.get("version")) is int and data["version"] == 1, "Versión de paquete figrbx desconocida.")
        data = data["odt"]
    if "root" in data:
        need(type(data.get("version")) is int and data["version"] == 1, "Se requiere ODT v1.")
        root = data["root"]
    else:
        root = data.get("document", data)
    warnings.add("Reconstrucción semántica sin imágenes, efectos, posiciones ni vínculos externos.")
    seen = 0

    def visible(node):
        return [c for c in rows(node, "children") if c.get("visible", True) is not False]

    def name(node):
        return node.get("rawName") or node.get("name") or ""

    def walk(node, depth=0):
        nonlocal seen
        seen += 1
        need(seen <= 10000 and depth < 48, "Reduce el árbol de Figma.")
        yield node
        for c in visible(node):
            yield from walk(c, depth+1)

    def caption(n):
        return (n.get("text") or {}).get("characters") or n.get("characters")

    def visit(node, p, depth=0):
        need(depth < 48, "Reduce la profundidad de Figma.")
        markers = list(BUTTON.finditer(name(node)))
        if markers:
            value = next((caption(t) for t in walk(node) if caption(t)), BUTTON.sub("", name(node)))
            name_target = next((m.group(1) for m in markers if m.group(1)), None)
            target = destinations.get(name_target)
            if target and target != p["id"]:
                entry(p, value, "button", to=target)
            else:
                entry(p, value, "button")
                warnings.add("Los botones sin destino generan eventos locales pendientes.")
        elif node.get("type") == "TEXT" and caption(node):
            entry(p, caption(node))
        else:
            for child in visible(node):
                visit(child, p, depth+1)

    need(root.get("visible", True) is not False, "El contenedor está oculto.")
    list(walk(root))
    if root.get("type") in ("DOCUMENT", "CANVAS"):
        canvases = visible(root) if root["type"] == "DOCUMENT" else [root]
        frames = [c for page in canvases for c in visible(page) if c.get("type") in ("FRAME", "COMPONENT", "INSTANCE")]
    else:
        need(root.get("type") in ("FRAME", "COMPONENT", "INSTANCE", "GROUP"), "Selecciona un marco de Figma.")
        frames = [root]
    need(1 <= len(frames) <= 12, "Elige entre uno y doce marcos principales.")
    pages = [screen(i+1, re.sub(r"_panel$", "", name(f), flags=re.I)) for i, f in enumerate(frames)]
    destinations = {p["title"]:p["id"] for p in pages}
    need(len(destinations) == len(pages), "Distingue los nombres de los marcos.")
    for frame, p in zip(frames, pages):
        visit(frame, p)
    return data.get("name") or pages[0]["title"], pages, pages[0]["id"]


def save(path, data):
    body = gp.encode(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(body)
    return path.relative_to(tc.ROOT).as_posix()


def convert(args, path):
    key = uispec.identifier(args.id)
    data = document(path)
    if args.source_format == "map":
        need(type(data.get("version")) is int and data["version"] == 1 and data.get("generator") == "BloxMap",
             "Se requiere BloxMap v1.")
        parts = [dict(name=str(i+1)+" "+text(row.get("kind")), position=row.get("p"),
                      size=[1, 2, 1], role="signal", collidable=False)
                 for i, row in enumerate(rows(data, "markers", 1200))]
        zones = [dict(name="Marcadores", parts=parts)]
        scene.generate(key, layout="graybox", zones=zones)
        output = save(art.local(f"build/ui/{key}/zones.json"), dict(zones=zones))
        return dict(zones=output, markers=len(parts), warnings=["Solo posiciones. Sin terreno, modelos ni scripts."])
    warnings = {"Se adopta el tema local. Revisa navegación, etiquetas y derechos de uso."}
    title, pages, start = (blox if args.source_format == "blox" else figma)(data, warnings)
    link(pages, start)
    spec = dict(schema=1, id=key, title=text(title, 40), theme=uispec.THEMES[args.theme], start=start, screens=pages)
    uispec.validate(spec)
    output = save(art.local(f"ui/{key}/ui.json"), spec)
    return dict(spec=output, screens=len(pages), warnings=sorted(warnings))


def pixel(path):
    data = document(path)
    need(data.get("profile") == "portable-v1" and type(data.get("schemaVersion")) is int
         and data["schemaVersion"] == 1 and isinstance(data.get("projectId"), str)
         and isinstance(data.get("entries"), list), "Se requiere manifest.json portable-v1 de Pixel Studio.")
    files = rows(data, "files", 512)
    result, seen, total, area = [], set(), 0, 0
    for row in files:
        if row.get("mime") != "image/png":
            continue
        name = row.get("path")
        need(isinstance(name, str) and name.lower().endswith(".png") and name.casefold() not in seen
             and not name.startswith("/") and all(part not in ("", ".", "..") for part in name.split("/"))
             and re.fullmatch(r"[\w ./-]+", name),
             "Ruta de imagen inválida o repetida.")
        seen.add(name.casefold())
        file = art.local((path.parent/name).relative_to(tc.ROOT).as_posix())
        need(all(type(row.get(k)) is int and row[k] > 0 for k in ("bytes", "width", "height")),
             "Tamaño y dimensiones del PNG deben ser enteros positivos.")
        need(path.parent in file.parents and file.is_file() and file.stat().st_size == row.get("bytes"),
             "Imagen ausente o tamaño distinto del manifiesto.")
        total += file.stat().st_size
        need(total <= 64*1024**2, "Máximo 64 MiB de imágenes.")
        digest = art.fingerprint(file)
        need(digest == row.get("sha256"), "La imagen no coincide con su SHA-256.")
        with file.open("rb") as fp:
            w, h, _ = pixels.size(fp.read(33))
        area += w*h
        need(area <= 16000000 and (w,h) == (row.get("width"), row.get("height")),
             "Dimensiones distintas o más de 16 megapíxeles acumulados.")
        pixels.load(file)
        result.append(dict(path=file.relative_to(tc.ROOT).as_posix(), sha256=digest, width=w, height=h))
    need(result, "No hay PNG verificables en el manifiesto.")
    return dict(png=result, other_files_unchecked=len(files)-len(result),
                attributions_present=bool(data.get("attributions")))


def effigy(path):
    need(path.suffix.lower() == ".glb" and path.is_file() and path.stat().st_size <= 64*1024**2,
         "Selecciona un GLB autocontenido de hasta 64 MiB.")
    model = meshcheck.inspect(path.read_bytes())
    evidence, missing = {}, []
    for name in ("CREDITS.txt", "LICENSES.json"):
        file = gp.local(path.parent, name)
        need(not file.is_symlink(), "Aviso externo no permitido.")
        if not file.is_file() or not file.stat().st_size:
            missing.append(name)
            continue
        need(file.stat().st_size <= 1024**2, "Aviso de licencia demasiado grande.")
        if name.endswith(".json"):
            try:
                content = gp.read(file)
            except RecursionError:
                raise ValueError("Manifiesto de licencias demasiado profundo.") from None
            need(isinstance(content, (list,dict)) and content, "Manifiesto de licencias vacío.")
        else:
            need(file.read_text(encoding="utf-8-sig").strip(), "Créditos vacíos.")
        evidence[name] = art.fingerprint(file)
    return dict(model=model, evidence=evidence, missing=missing)


def run(args):
    path = art.local(args.file)
    if args.source_format == "pixel":
        result = pixel(path)
    elif args.source_format == "effigy":
        result = effigy(path)
    else:
        result = convert(args, path)
    result.update(source_sha256=art.fingerprint(path), rights="pending", approved=False, published=False)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


def options(cmds):
    for kind, label in (("blox", "Convertir Blueprint v1 de BloxUI"), ("figma", "Convertir figrbx o Figma JSON"),
                        ("map", "Convertir marcadores de BloxMap a zonas"), ("pixel", "Comprobar PNG de Pixel Studio"),
                        ("effigy", "Inspeccionar GLB y avisos de Effigy")):
        convert_ui = kind in ("blox", "figma", "map")
        p = cmds.add_parser(("import-" if convert_ui else "inspect-") + kind, help=label)
        if convert_ui:
            p.add_argument("id")
        if kind in ("blox","figma"):
            p.add_argument("--theme", choices=uispec.THEMES, default="laguna")
        p.add_argument("file")
        p.set_defaults(handler=run, source_format=kind)
