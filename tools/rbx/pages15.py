"""Cuaderno de pruebas portátil. Solo se publican los campos y enlaces definidos aquí."""
import base64
import hashlib
from html import escape
import math
from pathlib import Path
import re

from . import gameplan as gp, toolchain as tc

PAGES = {"Informe.html": "Resumen", "Calidad.html": "Calidad",
         "Rendimiento.html": "Rendimiento", "Monetizacion.html": "Monetización"}
FILES = {"Juego.rbxlx": "Lugar para Studio", "Proyecto.zip": "Proyecto editable",
         "Pruebas.json": "Evidencias", "ABRIR-JUEGO.cmd": "Lanzador de Windows",
         "Licencias.md": "Créditos y derechos", "Pendientes.md": "Lista de revisión"}
PROFILES = {"beginner": "Principiante", "experienced": "Experimentado", "competitive": "Competitivo",
            "explorer": "Explorador", "cooperative": "Cooperativo", "mobile": "Entrada táctil",
            "buyer": "Comprador simulado", "disconnect": "Reconexión"}
STAGES = {"missions": "Misiones", "audio": "Audio", "models": "Modelos", "render": "Vistas 3D",
          "compile": "Compilación", "package": "Empaquetado", "qa": "Pruebas", "studio": "Studio",
          "production": "Producción", "plan": "Diseño", "build": "Construcción", "delivery": "Entrega",
          "balance": "Balance", "art": "Arte", "verify": "Verificación", "ui": "Interfaz"}
TOOLS = {"python": "Python", "luau": "Luau", "lune": "Lune", "rojo": "Rojo", "blender": "Blender",
         "luau-lsp": "Luau LSP", "selene": "Selene", "stylua": "StyLua", "ffmpeg": "FFmpeg"}

CSS = """
*{box-sizing:border-box}
:root{--ink:#162e32;--teal:#066b5d;--muted:#50656a;--line:#d5dfd9;--lime:#d5ff78}
body{background:#f2f5f0;margin:0;font:16px/1.55 "Segoe UI",system-ui,sans-serif;color:var(--ink);
  overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
a{color:var(--teal);text-underline-offset:4px}
a:focus-visible{outline:4px solid #d57525;outline-offset:4px}
h1,h2,h3,p,ul,dl,dd,ol{margin:0}
h1,h2,h3{line-height:1.1;letter-spacing:-.035em;text-wrap:balance}
h1{font-size:clamp(2rem,4.5vw,3.8rem);max-width:20ch}
h2{font-size:1.38rem;margin-bottom:18px}
h3{font-size:1.08rem;letter-spacing:-.015em}
header,main,footer{width:min(1120px,92%);margin:auto}
header,.row,nav,.links,.quick{display:flex;align-items:center;flex-wrap:wrap;gap:12px}
header,.row{justify-content:space-between}
header{padding:24px 0}
.brand{display:flex;gap:10px;align-items:center;font-weight:750;letter-spacing:-.02em}
.brand span,small,.note,dt,footer{color:var(--muted);font-size:.9rem}
.brand svg{width:31px}
nav{gap:3px}
nav a,.links a{display:inline-block;padding:10px 16px;color:inherit;text-decoration:none;font-weight:650;
  font-size:.92rem;border-radius:10px}
nav a:hover{background:#e0e8e1}
nav a[aria-current]{background:var(--ink);color:white}
.hero{background:linear-gradient(115deg,#102d33 18%,#13434a);color:white;position:relative;
  display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);align-items:center;
  border-radius:25px;overflow:hidden;padding:clamp(26px,4vw,50px);min-height:230px}
.hero p{margin-top:16px;max-width:54ch;color:#e3efec}
.hero .kicker{font-size:.78rem;color:var(--lime);font-weight:700;letter-spacing:.1em;text-transform:uppercase;margin-bottom:18px}
.links{margin-top:24px}
.links a{border:1px solid #92aba8}
.links a:first-child{color:#142d31;background:var(--lime);border-color:transparent}
.links a:hover{border-color:white;color:var(--ink);background:white}
.land{position:absolute;right:0;top:0;width:43%;height:100%}
.facts,.split,.pair{display:grid;gap:16px;margin-top:18px}
.facts{grid-template-columns:repeat(3,minmax(0,1fr))}
.split{grid-template-columns:minmax(0,1.4fr) minmax(0,1fr)}
.pair{grid-template-columns:repeat(2,minmax(0,1fr))}
.card,.facts>div{border:1px solid var(--line);background:white;border-radius:19px;padding:clamp(18px,2.3vw,30px)}
dd{font-size:clamp(1.2rem,2.35vw,1.8rem);font-weight:720;letter-spacing:-.035em;line-height:1.15;margin-top:8px}
.facts small{display:block;margin-top:8px}
main>section{margin-top:18px}
.split>section,.pair>section{margin:0}
ul,ol{padding-left:1.25rem}
li+li{margin-top:11px}
li::marker{font-weight:700;color:var(--teal)}
.item{padding:13px 0;border-top:1px solid var(--line)}
.item:last-child{padding-bottom:0}
.item a{font-weight:650}
.item small,.note{display:block;margin-top:5px}
.tag{background:#eaf0ed;color:#425b5a;font-size:.78rem;font-weight:700;padding:4px 10px;border-radius:8px}
.ok{background:#def6e7;color:#00563a}
.wait{background:#fff0d3;color:#80420e}
.bad{background:#fce4df;color:#902d16}
.callout{border-left:4px solid #dc8243;padding:3px 0 3px 16px;margin:14px 0}
.scenario p{margin-top:12px}
meter{width:100%;height:16px;accent-color:var(--teal)}
footer{border-top:1px solid var(--line);padding:19px 0 40px;margin-top:24px}
footer code{font-size:.83rem;word-break:break-all;user-select:all}
.quick{margin-top:12px}
.skip{position:absolute;left:-9999px;background:white;color:var(--ink)}
.skip:focus{top:0;left:4%;z-index:1;padding:8px}
@media(max-width:820px){
  nav{width:100%;display:grid;grid-template-columns:repeat(4,1fr);text-align:center}
  .facts,.pair,.split{gap:10px}
  .split{grid-template-columns:1fr}
  .hero{grid-template-columns:minmax(0,1.8fr) minmax(0,1fr)}
  .land{width:36%}
}
@media(max-width:640px){
  nav{grid-template-columns:repeat(2,minmax(0,1fr))}
  nav a{padding:9px 4px}
  header{padding:15px 0}
  .hero,.pair,.facts{grid-template-columns:1fr}
  .hero{border-radius:18px}
  .land{display:none}
  .facts>div{display:grid;grid-template-columns:1fr 1.25fr;align-items:center;gap:2px 8px;padding:13px 17px}
  dd{margin:0;text-align:right;font-size:1.12rem}
  .facts small{grid-column:1/-1;margin-top:2px}
}
@media print{
  body{background:white;font-size:11pt}header,footer,main{width:100%}
  nav,.links,.land,.quick,.skip{display:none}
  .hero{background:white;color:black;border:1px solid #ccc;min-height:0;display:block;padding:18px}
  .hero .kicker,.hero p{color:#333}
  .card,.facts>div,.item{break-inside:avoid}
}
"""


def _landscape():
    """Ilustración abstracta del informe. No representa una captura del juego."""
    label = '<svg class="land" aria-hidden="true" viewBox="0 0 390 310" fill="none">'
    parts = [label, '<path d="M0 186 195 87 390 186 195 285Z" fill="#0d333d"/>']
    colors = (("#82dab7", "#217b75", "#175863"), ("#c8f883", "#78bf7e", "#398b76"),
              ("#fdb97d", "#db7a4a", "#b5544e"), ("#4d9f98", "#1a636c", "#0c4b5b"))
    heights = ((0, 23, 36, 22, 0), (38, 62, 89, 42, 13), (33, 57, 63, 42, 22),
               (20, 44, 33, 25, 10), (0, 13, 24, 12, 0))
    for i, row in enumerate(heights):
        for j, h in enumerate(row):
            if not h:
                continue
            x, y = 194 + (j-i)*35, 104 + 17*(i+j) - h
            top, left, right = colors[2 if (i, j) == (3, 1) else 1 if h > 50 else 3 if h < 22 else 0]
            parts.append(f'<g transform="translate({x} {y})">'
                         f'<path fill="{left}" d="M-34 0 0 17v{h}l-34-17Z"/>'
                         f'<path fill="{right}" d="M34 0 0 17v{h}l34-17Z"/>'
                         f'<path fill="{top}" d="M-34 0 0-17 34 0 0 17Z"/></g>')
    parts.append('<path stroke="#f2f7e4" stroke-width="4" d="M229 66V11"/>'
                 '<path fill="#ff905d" d="M231 11h42l-8 10 8 10h-42z"/>'
                 '<path stroke="#d5ff78" stroke-width="2.5" d="M89 49v16m-8-8h16M338 88v10m-5-5h10M44 124v10m-5-5h10"/>')
    return "".join(parts) + "</svg>"


def _text(value, default="Sin datos"):
    if isinstance(value, str):
        clean = " ".join(value.split())
        if clean:
            return clean
    return default


def _e(value):
    return escape(_text(value))


def _obj(value):
    return value if isinstance(value, dict) else {}


def _rows(value):
    return value if isinstance(value, (list, tuple)) else []


def _strings(*groups):
    return list(dict.fromkeys(_text(v, "") for group in groups for v in _rows(group) if _text(v, "")))


def _number(value):
    return type(value) in (int, float) and 0 <= value < math.inf


def _num(value, unit="", digits=0):
    if not _number(value):
        return "Sin datos"
    if unit == "s" and 0 < value < 0.01:
        return f"{value*1000:.1f} ms"
    return f"{value:,.{digits}f} {unit}".strip()


def _flag(value, yes, no, missing="Sin datos"):
    return yes if value is True else no if value is False else missing


def _tag(label, tone=""):
    return f'<span class="tag {tone}">{_e(label)}</span>'


def _section(title, body):
    return f'<section class="card"><h2>{_e(title)}</h2>{body}</section>'


def _list(values, empty):
    if not values:
        return f'<p class="note">{_e(empty)}</p>'
    return "<ul>" + "".join(f"<li>{_e(v)}</li>" for v in values) + "</ul>"


def _facts(*rows):
    return '<dl class="facts">' + "".join(
        f"<div><dt>{_e(name)}</dt><dd>{_e(value)}</dd><small>{_e(note)}</small></div>"
        for name, value, note in rows) + "</dl>"


def _item(name, value, detail=""):
    short = f"<small>{_e(detail)}</small>" if detail else ""
    return (f'<div class="item"><div class="row"><strong>{_e(name)}</strong>'
            f'<span>{_e(value)}</span></div>{short}</div>')


def _studio(data):
    return {"observed": "Prueba observada", "failed": "Prueba fallida", "pending": "Pendiente"}.get(
        _text(data.get("studio")), "Sin evidencia")


def _qa(data):
    report = _obj(data.get("qa"))
    if report.get("place_sha256") and report["place_sha256"] != data.get("place_sha256"):
        return dict(blockers=["La huella de las pruebas difiere de la del lugar. Repite la validación."])
    return report


def _queue(data):
    qa = _qa(data)
    pending = _strings(data.get("tasks"), qa.get("pending"))
    if data.get("studio") != "observed" and not any("studio" in t.lower() for t in pending):
        pending.append("Abre el lugar en Studio y prueba la partida hasta terminar una ronda.")
    return pending


def _hero(kicker, title, intro, actions):
    links = "".join(f'<a href="{path}">{_e(label)}</a>' for path, label in actions)
    buttons = f'<div class="links">{links}</div>' if links else ""
    return (f'<div class="hero"><div><div class="kicker">{_e(kicker)}</div>'
            f'<h1>{_e(title)}</h1><p>{_e(intro)}</p>{buttons}</div>{_landscape()}</div>')


def _overview(data, files):
    qa = _qa(data)
    blockers = _strings(qa.get("blockers"))
    commerce = _strings(data.get("commercial_blockers"))
    passed = _flag(qa.get("passed"), "Superadas", "Con fallos", "Pendientes")
    if blockers:
        passed = "Con incidencias"
    intro = {"observed": "Consulta el resultado de Studio y revisa las tareas pendientes antes de distribuir esta copia.",
             "failed": "La última prueba en Studio detectó problemas. Consulta Calidad antes de repetir el recorrido."}
    text = intro.get(_text(data.get("studio")),
                     "Extrae la carpeta completa, abre Juego.rbxlx en Roblox Studio y pulsa Jugar para probar una ronda.")
    if "Juego.rbxlx" not in files:
        text = "Falta el lugar editable en esta carpeta. Revisa los pendientes antes de volver a generar la entrega."
    actions = [(path, label) for path, label in (("Juego.rbxlx", "Abrir lugar ↗"),
                                               ("Proyecto.zip", "Proyecto editable")) if path in files]
    state = {"review": "En revisión", "ready": "Para pruebas", "failed": "Con incidencias",
             "pending": "Pendiente", "blocked": "Bloqueada", "paused": "En pausa",
             "incomplete": "Incompleta"}.get(_text(data.get("status")), "Copia local")
    main = _hero("Entrega  /  " + state, data["title"], text, actions)
    main += _facts(("Pruebas locales", passed, "Perfiles simulados · " + _num(qa.get("sessions"))),
                   ("Roblox Studio", _studio(data), "Controles y partida en el motor"),
                   ("Ventas", _flag(data.get("sales"), "Activas", "Desactivadas"),
                    _flag(data.get("published"), "Publicación registrada", "Sin publicar", "Publicación sin confirmar")))
    issue = _section("Próximas acciones", _list(_strings(blockers, _queue(data)), "Sin tareas de juego registradas.")
                     + f'<p class="note"><a href="Monetizacion.html">Revisión comercial</a> · {len(commerce)} pendientes registrados</p>')
    options = "".join(f'<div class="item row"><a href="{key}">{key}</a><small>{FILES[key]}</small></div>'
                      for key in files)
    side = _section("Archivos de la entrega", options)
    return main + f'<div class="split">{issue}{side}</div>'


def _result(profile, result):
    if profile == "buyer":
        return "Productos · " + _num(result.get("products")) + "  /  Pases · " + _num(result.get("passes"))
    if profile == "disconnect":
        return _flag(result.get("saved_once"), "Guardado único", "Fallo de guardado") + "  /  " + _flag(
            result.get("stale_write_rejected"), "Se rechazó la escritura obsoleta", "Escritura obsoleta aceptada")
    info = [_num(result.get("actions")) + " acciones", _num(result.get("seconds"), "s", 2)]
    if _number(result.get("rejected")):
        info.append("Rechazadas · " + _num(result.get("rejected")))
    if result.get("timeout_loss") is True:
        info.append("Derrota por tiempo comprobada")
    return "  /  ".join(info)


def _quality(data, files):
    qa = _qa(data)
    profiles = _obj(qa.get("profiles"))
    intro = "Se prueban las reglas del juego con acciones simuladas. Los controles físicos, la cámara y la red requieren pruebas en el motor."
    main = _hero("01  /  Calidad", "Pruebas de juego", intro,
                 [("Pruebas.json", "Ver evidencias")] if "Pruebas.json" in files else [])
    issues = _strings(qa.get("blockers"))
    state = "Con incidencias" if issues else _flag(qa.get("passed"), "Superadas", "Con fallos", "Pendientes")
    main += _facts(("Reglas locales", state, "Perfiles simulados · " + _num(qa.get("sessions"))),
                   ("Studio", _studio(data), "Evidencia de la partida"),
                   ("Audio", _flag(_obj(data.get("audio")).get("silent"), "En silencio", "IDs configurados"),
                    "Confirma permisos y escucha en Studio"))
    cards = []
    for key, name in PROFILES.items():
        if key not in profiles:
            continue
        item = _obj(profiles[key])
        result = _obj(item.get("result"))
        status = item.get("status")
        label = _tag("Sin evidencia", "wait")
        if status == "simulated" and result:
            label = _tag("Simulado", "ok")
        elif status == "not_applicable":
            label = _tag("No aplica")
        body = f'<div class="row"><h3>{name}</h3>{label}</div><p>{_e(item.get("scenario"))}</p>'
        if status == "simulated" and result:
            body += f'<small class="note">{_e(_result(key, result))}</small>'
        cards.append(f'<article class="card scenario">{body}</article>')
    if cards:
        main += '<div class="pair">' + "".join(cards) + "</div>"
    else:
        main += _section("Perfiles de juego", "<p>Sin resultados de simulación para esta compilación.</p>")
    failures = _section("Fallos de prueba", _list(issues, "Sin fallos registrados."))
    tasks = _section("Por comprobar", _list(_queue(data), "Sin comprobaciones pendientes registradas."))
    return main + f'<div class="pair">{failures}{tasks}</div>'


def _phases(rows):
    longest = max((r["seconds"] for r in rows if _number(r.get("seconds"))), default=0)
    items = []
    for row in rows:
        key = _text(row.get("stage") or row.get("name"), "Etapa")
        seconds = row.get("seconds")
        status = _text(row.get("status"), "")
        label = _flag(row.get("success"), "Completada", "Fallida", "Sin estado")
        if row.get("success") is False or status in ("failed", "error"):
            label = "Fallida"
        elif row.get("cached") is True or status == "cached":
            label = "Reutilizada"
        elif status in ("ok", "passed", "done", "completed"):
            label = "Completada"
        elif status in ("deferred", "pending", "skipped", "paused"):
            label = "Pendiente"
        name = _e(STAGES.get(key, key))
        bar = ""
        if longest and _number(seconds):
            bar = f'<meter aria-label="{name}" min="0" max="{longest}" value="{seconds}"></meter>'
        items.append(f'<div class="item"><div class="row"><strong>{name}</strong><span>{label} · '
                     f'{_num(seconds, "s", 2)}</span></div>{bar}</div>')
    return "".join(items) or '<p class="note">Sin tiempos por etapa.</p>'


def _performance(data):
    metrics = _obj(data.get("metrics"))
    counters = _obj(metrics.get("counters"))
    limits = _obj(metrics.get("limits"))
    host = _obj(metrics.get("host"))
    profile = {"ultraeco": "Ultra Eco", "eco": "Eco", "balanceado": "Balanceado",
               "rendimiento": "Rendimiento"}.get(_text(metrics.get("profile")), "Sin perfil registrado")
    main = _hero("02  /  Rendimiento", "Recursos del equipo",
                 "Estas mediciones corresponden a la generación local. Para evaluar la fluidez durante la partida, revisa los tiempos de fotograma en Studio.", [])
    if not metrics:
        main += _section("Sin medición", "<p>Ejecuta la producción con <code>--measure</code> antes del comando. "
                         "Consulta la última medición local con <code>perf report</code>.</p>")
    else:
        cpu, scope = counters.get("cpu_s"), "Tiempo de procesador"
        if not _number(cpu):
            cpu, scope = metrics.get("harness_cpu_seconds"), "Solo el coordinador"
        peak, kind = counters.get("peak_commit_mib"), "Memoria comprometida del grupo"
        if not _number(peak):
            peak, kind = counters.get("coordinator_peak_rss_mib"), "Memoria residente del coordinador"
        main += _facts(("Tiempo transcurrido", _num(metrics.get("seconds"), "s", 2), profile),
                       ("CPU", _num(cpu, "s", 2), scope), ("Pico de memoria", _num(peak, "MiB", 1), kind))
    phases = [_obj(row) for row in (_rows(metrics.get("phases")) or _rows(data.get("phases"))) if isinstance(row, dict)]
    times = _section("Tiempo por etapa", _phases(phases) + (
        '<p class="note">Cada barra se compara con la etapa más larga. Algunas tareas pueden coincidir en el tiempo.</p>'
        if any(_number(p.get("seconds")) for p in phases) else ""))
    numbers = [("Perfil", profile), ("Objetivo de CPU", _num(limits.get("target_percent"), "%")),
               ("RAM libre al inicio", _num(host.get("free_ram_mib"), "MiB")),
               ("Procesos de trabajo", _num(metrics.get("workers")))]
    for key, label in (("read_bytes", "Lecturas"), ("write_bytes", "Escrituras")):
        if _number(counters.get(key)):
            numbers.append((label, _num(counters[key] / 2**20, "MiB", 2)))
    for i, gpu in enumerate(_rows(host.get("gpu")), 1):
        if _number(_obj(gpu).get("free_mib")):
            numbers.append((f"VRAM libre · GPU {i}", _num(gpu["free_mib"], "MiB")))
    facts = _section("Equipo y límites", "".join(_item(k, v) for k, v in numbers))
    main += f'<div class="split">{times}{facts}</div>'
    tools = _obj(metrics.get("tools"))
    rows = []
    for key, title in TOOLS.items():
        if key in tools:
            t = _obj(tools[key])
            detail = "Llamadas · " + _num(t.get("calls")) + "  /  Fallos · " + _num(t.get("failures"))
            detail += "  /  Pico individual · " + _num(t.get("peak_mib"), "MiB", 1)
            rows.append(_item(title, _num(t.get("seconds"), "s", 2), detail))
    if rows:
        main += _section("Herramientas", "".join(rows) + '<p class="note">Los tiempos de las herramientas '
                         'pueden incluir procesos hijos. Evita sumar sus duraciones o picos de memoria.</p>')
    return main


def _commercial(data):
    store = _obj(data.get("store"))
    blockers = _strings(data.get("commercial_blockers"))
    candidate = data.get("commercial_candidate")
    main = _hero("03  /  Monetización", "Catálogo y ventas",
                 "Comprueba los permisos, los identificadores y los recibos antes de activar compras. "
                 "El informe describe la copia local y no modifica tu experiencia.", [("Licencias.md", "Revisar créditos")])
    eligibility = "Con pendientes" if blockers else _flag(candidate, "Candidata", "Pendiente", "Sin evaluar")
    if candidate is True and not blockers and (data.get("studio") != "observed" or _qa(data).get("passed") is not True):
        eligibility = "Revisar pruebas"
    universe = store.get("universe")
    identifier = str(universe) if type(universe) is int and universe > 0 else "Sin vincular"
    main += _facts(("Revisión comercial", eligibility, "Pendientes registrados · " + str(len(blockers))),
                   ("Ventas", _flag(data.get("sales"), "Activas", "Desactivadas"), "Estado de la copia"),
                   ("Universo", identifier, "Identificador declarado"))
    main += _section("Antes de vender", _list(blockers, "Sin bloqueos comerciales registrados. Confirma las condiciones de publicación con el titular."))
    catalog = []
    for key, title in (("products", "Productos"), ("passes", "Pases")):
        items = []
        for record in _rows(store.get(key)):
            item = _obj(record)
            label = _text(item.get("label"), _text(item.get("key"), "Sin nombre"))
            identifier = item.get("id")
            state = f"ID {identifier}" if type(identifier) is int and identifier > 0 else "Sin ID"
            extra = ""
            if key == "products" and _number(item.get("amount")):
                extra = "Unidades que otorga · " + _num(item["amount"])
            items.append(_item(label, state, extra))
        catalog.append(_section(title, "".join(items) or '<p class="note">Sin entradas registradas.</p>'))
    return (main + '<div class="pair">' + "".join(catalog) + '</div><p class="note">Las cantidades indican '
            'recompensas del juego. Consulta el precio vigente en Roblox y prueba compras con el simulador.</p>')


def _md(text):
    # Evitar enlaces, HTML o líneas de control aportados por títulos y descripciones.
    return re.sub(r"([\\*_\[\]()!|#>~])", r"\\\1", escape(_text(text), quote=False)).replace(chr(96), "&#96;")


def _notes(folder, data):
    title = _md(data["title"])
    qa = _qa(data)
    body = [f"# Pendientes de {title}", "", "Estado de Studio · " + _studio(data)]
    for heading, rows in (("Fallos de las pruebas locales", _strings(qa.get("blockers"))),
                          ("Juego y dispositivos", _queue(data)),
                          ("Revisión comercial", _strings(data.get("commercial_blockers")))):
        body.extend(("", "## " + heading, ""))
        body.extend(["- [ ] " + _md(v) for v in rows] or ["Sin pendientes registrados en esta sección."])
    tc.write(folder / "Pendientes.md", ("\n".join(body) + "\n").encode())
    audio, art = _obj(data.get("audio")), _obj(data.get("art"))
    lines = [f"# Créditos y derechos de {title}", "",
             "Revisa cada fuente y conserva la prueba de autorización antes de distribuir la obra comercialmente.",
             "", "## Audio", "", "- Pieza · " + _md(audio.get("id")), "- Toma · " + _md(audio.get("take")),
             "- Reproducción · " + _flag(audio.get("silent"), "Silencio", "IDs configurados"), ""]
    for label, resource in (("Créditos de audio", audio), ("Arte y modelos", art)):
        lines.extend(("## " + label, ""))
        if resource.get("origin") == "local":
            lines.extend(("Origen declarado en la entrega · local", ""))
        credits = _strings(resource.get("credits"))
        lines.extend(["- " + _md(v) for v in credits] or ["Sin créditos registrados. Confirma la procedencia y los permisos."])
        lines.append("")
    lines.extend(("## Comprobaciones del titular", "",
                  "- Comprueba autoría, licencias comerciales y atribución de modelos, tipografías, texturas e interfaces.",
                  "- Confirma los derechos de composición, grabación, interpretación y muestras de cada pista y efecto.",
                  "- Prueba los permisos de los recursos en el universo de destino.", "",
                  "Este inventario no concede licencias ni autoriza la publicación."))
    tc.write(folder / "Licencias.md", ("\n".join(lines) + "\n").encode())


def _page(key, data, body):
    navigation = "".join(f'<a href="{path}"' + (' aria-current="page"' if path == key else "") + f'>{title}</a>'
                         for path, title in PAGES.items())
    signature = base64.b64encode(hashlib.sha256(CSS.encode()).digest()).decode()
    digest = _text(data.get("place_sha256"))
    identity = digest if re.fullmatch(r"[a-fA-F0-9]{64}", digest) else "Sin registrar"
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{signature}'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{PAGES[key]} · {_e(data["title"])}</title><style>{CSS}</style></head>
<body><a class="skip" href="#contenido">Ir al contenido</a>
<header><div class="brand"><svg viewBox="0 0 32 34" aria-hidden="true">
<path d="M16 0 32 8 16 16 0 8Z" fill="#138876"/><path d="M0 10 15 18V34L0 26Z" fill="#13434a"/>
<path d="M32 10 17 18V34L32 26Z" fill="#80ae3e"/></svg>Roblox SDD <span>v{_e(data.get("version"))}</span></div>
<nav aria-label="Informes">{navigation}</nav></header>
<main id="contenido">{body}</main>
<footer><strong>{_e(data["title"])}</strong><br>SHA-256 del lugar · <code>{identity}</code>
<div class="quick"><a href="Pendientes.md">Lista de revisión</a>
<a href="Licencias.md">Créditos y derechos</a></div></footer></body></html>
"""


def write(folder, summary):
    """Devuelve nombres relativos estables. No abre rutas o direcciones recibidas en el informe."""
    folder = Path(folder).absolute()
    folder.mkdir(parents=True, exist_ok=True)
    data = dict(summary, title=_text(summary.get("title"), "Juego de Roblox"))
    for name in (*PAGES, *FILES):
        gp.local(folder, name)
    _notes(folder, data)
    files = [name for name in FILES if (folder / name).is_file()]
    bodies = (_overview(data, files), _quality(data, files), _performance(data), _commercial(data))
    for key, body in zip(PAGES, bodies):
        tc.write(folder / key, _page(key, data, body).encode())
    return (*PAGES, "Licencias.md", "Pendientes.md")
