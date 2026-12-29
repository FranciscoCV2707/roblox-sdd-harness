"""Comparador portátil de variantes. Sin código activo, rutas locales ni recursos externos."""
import base64
from html import escape
from pathlib import Path

from . import forgevision

SLOTS = ("a", "b", "c")
MODES = {"eco": "Eco", "hybrid": "Híbrido", "competitive": "Competitivo", "custom": "Personalizado"}
ORIGINS = {"codex": "Codex · XML declarado", "claude": "Claude Code · XML declarado",
           "opencode": "OpenCode · XML declarado", "promptblox": "PromptBlox · XML declarado",
           "manual": "Autor externo", "local-mist": "Local · niebla", "local-dawn": "Local · amanecer",
           "complete": "Juego completo local", "rojo": "Compilación con Rojo", "xml": "Lugar XML", "produce": "Generador local",
           "xml-local": "XML importado", "local-warm": "Local · tonos cálidos",
           "local-dusk": "Local · atardecer", "local-cool": "Local · tonos fríos", "rebirth": "Rebirth", "forgegui": "ForgeGUI",
           "ropilot": "RoPilot · XML declarado", "reference": "Alternativa local", "baseline": "Base local"}
CSS = """
:root{--ink:#182f36;--muted:#516570;--line:#d9e1df;--green:#006958;--warm:#843811;--paper:#f4f6f4}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif;
overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
main,header,footer{width:min(1152px,94%);margin:auto}
header,nav,.row,.brand,.choice{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{padding:21px 0;font-size:.93rem}
.brand{font-weight:740;letter-spacing:-.02em}
.mark{background:#006958;width:8px;height:22px;transform:skew(-17deg);box-shadow:10px 0 #5ba998,20px 0 #b0ce56;margin:0 23px 0 4px}
a,summary{color:var(--green);font-weight:650;text-underline-offset:4px;cursor:pointer}
:focus-visible{outline:3px solid #ee8d37;outline-offset:4px}
h1,h2,h3,p,ul,figure{margin:0}
h1,h2,h3{line-height:1.15;letter-spacing:-.03em}
h1{font-size:clamp(2rem,4.7vw,3.5rem);margin:.65rem 0 1rem}
h2{font-size:clamp(1.42rem,2vw,1.85rem);margin:36px 0 8px}
h3{font-size:1.17rem}
p,.desc,code,small{font-size:.9rem;color:var(--muted)}
code{font-size:.82rem;display:block;margin-top:6px}
.hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(260px,30%);align-items:center;gap:26px;
background:#10343b;color:#fff;padding:clamp(22px,4vw,42px);border-radius:20px}
.hero .sub{font-size:.81rem;letter-spacing:.08em;text-transform:uppercase;color:#c5efab;font-weight:700}
.pending,.label{display:inline-block;font-size:.8rem;border-radius:7px;padding:4px 10px;font-weight:650}
.pending{background:#fff2ce;color:#623707}
.stats{color:#e3efef;font-size:.86rem}
.grid{display:grid;grid-template-columns:repeat(var(--columns,3),minmax(0,1fr));gap:12px;margin-top:15px}
.stats .grid{gap:8px;margin-top:10px}
.stats b{display:block;color:#fff;font-size:1.8rem;font-weight:630;line-height:1.3}
.stats .grid>div{background:#20464d;border-radius:10px;padding:10px 14px}
section,article{scroll-margin-top:16px}
.card,article,.table{background:white;border:1px solid var(--line);border-radius:15px}
.card,article{padding:clamp(14px,2vw,23px)}
.card b{display:block;margin:10px 0 6px}
.label{background:#e8efee;color:#345560}
.label.ok{background:#d2f5e8;color:#005347}
.label.warn{background:#fff0e4;color:var(--warm)}
article{margin-top:14px}
.choice{gap:7px}
.cell{min-width:0;border:1px solid var(--line);padding:13px;border-radius:11px;background:#f8faf9}
.chosen{background:#f0fcf7;border-color:var(--green);box-shadow:inset 0 0 0 1px var(--green)}
.cell .row{gap:5px}
.cell svg{width:100%;height:126px;display:block;background:#e6eeec;border-radius:8px;margin:10px 0 3px}
.score{font-size:1.44rem;font-weight:700;line-height:1.3}
.cell .score small{font-weight:480;font-size:.8rem}
meter{display:block;width:100%;height:11px;margin-top:8px;accent-color:var(--green)}
meter::-webkit-meter-optimum-value{background:#456976}
.chosen meter::-webkit-meter-optimum-value{background:var(--green)}
figure{display:grid;place-items:center;height:113px;border-radius:7px;margin:0 0 10px;background:#e5ebe9;color:var(--muted);font-size:.83rem;text-align:center}
img{max-width:100%;height:auto;max-height:96px}
ul{padding-left:1.15rem}
li+li{margin-top:5px}
.notice,details{font-size:.89rem;margin-top:12px}
.notice{border-left:3px solid #bc5723;background:#fff5ec;color:#74330d;padding:9px 13px}
.notice ul,details ul{margin-top:6px}
.reason{color:var(--ink);margin-top:12px;font-size:.9rem}
.table{margin-top:14px;overflow:hidden}
table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:.93rem}
th,td{padding:11px clamp(8px,2vw,22px);text-align:right}
th:first-child{text-align:left}
thead{background:#e8efee}
tbody th{font-weight:590}
tbody tr{border-top:1px solid #e6ebea}
footer{padding:26px 0 45px;color:var(--muted);font-size:.9rem}
footer p{margin:6px 0 14px}
.many .grid{grid-template-columns:repeat(3,minmax(0,1fr))}
.many .table{overflow-x:auto}
.many table{min-width:780px}
@media(max-width:720px){
  .many article .grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .many .sources{grid-template-columns:1fr}
  .hero{grid-template-columns:1fr;gap:18px}
  article .grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .sources{grid-template-columns:1fr;gap:6px}
  .card{display:grid;grid-template-columns:minmax(72px,auto) 1fr;gap:4px 10px;padding:12px;align-items:center}
  .card span{justify-self:start}
  .card b{margin:0}
  .card p,.card code{grid-column:2;margin:0;font-size:.8rem}
  .grid{gap:6px}
  .cell{padding:8px}
  .cell .row{display:block}
  .cell .score{display:block;font-size:1.17rem;margin-top:5px}
  .cell small,.label{font-size:.77rem}
  .cell .label{padding:4px;max-width:100%}
  figure{height:85px}
  img{max-height:82px}
  table{font-size:.8rem}
  th,td{padding:10px 5px}
}
@media print{body{background:white}header nav,footer a{display:none}article,.card,tr{break-inside:avoid}
.hero,.stats b,.stats,.hero .sub{background:white;color:#102f35}.stats .grid>div{background:#eee}details>*{display:block}}
"""


def _text(value):
    return escape(str(value)) if value is not None and value != "" else "Sin datos"


def _number(value, unit="", precision=2):
    if type(value) not in (int, float) or not 0 <= value <= 2**53:
        return "Sin datos"
    return f"{value:.{precision}f}".rstrip("0").rstrip(".") + unit


def _source(slot, data):
    origin = data.get("origin")
    name = ORIGINS.get(origin, origin)
    digest = data.get("sha256")
    fingerprint = _text(str(digest)[:12]) if digest else "Sin huella"
    label = "A · Base" if slot == "a" else slot.upper()
    return (f'<div class="card"><span class="label">{label}</span><b>{_text(name)}</b>'
            f'<p>Instancias {_number(data.get("instances"))} · Scripts {_number(data.get("scripts"))}</p>'
            f'<code title="{_text(digest)}">{fingerprint}</code></div>')


def _thumbnail(path, cache, slot, name):
    if not path:
        return '<figure>Sin captura</figure>'
    if path not in cache:
        if path.resolve() != path.absolute():
            raise ValueError("Usa una captura local sin enlaces.")
        cache[path] = base64.b64encode(forgevision.preview(path)).decode("ascii")
    return (f'<figure><img alt="Captura {slot.upper()} de {_text(name)}" '
            f'loading="lazy" src="data:image/png;base64,{cache[path]}"></figure>')


def _list(items):
    return "<ul>" + "".join(f"<li>{_text(text)}</li>" for text in items) + "</ul>"


def _diagram(info):
    """Situar los puestos con sus coordenadas de juego. Solo cifras finitas en atributos SVG."""
    points = info.get("metrics", {}).get("points")
    if not points:
        return ""
    campaign = isinstance(points, list)
    coords = points if campaign else list(points.values())
    if not 1 <= len(coords) <= 128 or any(len(p) != 2 or any(
            type(n) not in (int, float) or not -10000 <= n <= 10000 for n in p) for p in coords):
        raise ValueError("Coordenadas de plano no válidas.")
    xs, zs = zip(*coords)
    low, high = min(*xs, 0), max(*xs, 0)
    top, bottom = min(*zs, 0), max(*zs, 0)
    scale = min(252 / max(1, high-low), 102 / max(1, bottom-top))
    plot = [(140+(x-(low+high)/2)*scale, 63+(z-(top+bottom)/2)*scale) for x,z in coords]
    line = " ".join(f"{x:.2f},{z:.2f}" for x,z in plot)
    trace = f'<polyline points="{line}" fill="none" stroke="#478580" stroke-width="2"/>' if campaign else ""
    r = 2.2 if len(plot) > 16 else 5
    marks = "".join(f'<circle cx="{x:.2f}" cy="{z:.2f}" r="{r}" fill="#10544f" stroke="#fff"/>'
                    for x,z in plot)
    return (f'<svg viewBox="0 0 280 126" role="img" aria-label="Esquema de {len(plot)} estaciones">'
            f'{trace}{marks}</svg><small>Plano de estaciones · {len(plot)} puntos</small>')


def _component(index, name, row, selected, images, cache):
    slots = tuple(k for k in "abcdef" if k in row.get("scores", {})) or SLOTS
    winner = row.get("winner")
    choices = []
    for title, slot, style in (("Recomendación", winner, ""), ("Selección", selected, " ok")):
        label = slot.upper() if slot in slots else "pendiente"
        choices.append(f'<span class="label{style}">{title} {label}</span>')
    cards, blocks = [], []
    captures = any((name, slot) in images for slot in slots)
    for slot in slots:
        points = row.get("scores", {}).get(slot)
        blocked = row.get("blocked", {}).get(slot) or []
        image = _thumbnail(images.get((name, slot)), cache, slot, name) if captures else ""
        if blocked:
            blocks.extend(f"{slot.upper()} · {reason}" for reason in blocked)
        state = " warn" if blocked else " ok" if slot == selected else ""
        tag = slot.upper() + (" · Bloqueada" if blocked else " · Elegida" if slot == selected else "")
        classes = "cell chosen" if selected == slot and not blocked else "cell"
        if type(points) in (int, float) and 0 <= points <= 100:
            value = f'<span class="score">{_number(points, precision=4)}<small> / 100</small></span>'
            meter = f'<meter min="0" max="100" value="{points}" aria-label="Puntos de {slot.upper()}"></meter>'
        else:
            value, meter = "<small>Sin puntuación</small>", ""
        info = row.get("profiles", {}).get(slot)
        technical = ""
        if info:
            technical = (f'{_diagram(info)}<b>{_text(info["name"])}</b><p>Evaluación técnica · {_number(info["score"])} / 100</p>'
                         f'<details><summary>Cómo se evaluó</summary>{_list(info["reasons"])}</details>')
        session_points = row.get("breakdown", {}).get(slot, {}).get("points", {}).get("playtest")
        if session_points is not None:
            technical += f"<p>Pruebas de juego · {_number(session_points)} / 100</p>"
        rubric = row.get("breakdown", {}).get(slot, {}).get("points", {}).get("rubric")
        if rubric is not None:
            technical += f"<p>Rúbrica de la pieza · {_number(rubric)} / 100</p>"
        cards.append(f'<div class="{classes}">{image}<div class="row"><span class="label{state}">'
                     f'{tag}</span>{value}</div>{meter}{technical}</div>')
    notes = "".join(f'<p class="reason">{_text(reason)}</p>' for reason in row.get("reasons", []))
    if blocks:
        notes += f'<div class="notice"><b>Bloqueos</b>{_list(blocks)}</div>'
    warnings = row.get("warnings", [])
    if warnings:
        notes += f'<details><summary>Avisos ({len(warnings)})</summary>{_list(warnings)}</details>'
    return (f'<article aria-labelledby="item-{index}"><div class="row"><div><h3 id="item-{index}">'
            f'{_text(name)}</h3><code>{_text(row.get("path"))}</code></div><div class="choice">'
            f'{"".join(choices)}</div></div><div class="grid">{"".join(cards)}</div>{notes}</article>')


def _performance(records, slots=SLOTS):
    rows, warnings = [], []
    for label, key, unit in (("Fotogramas", "fps", " FPS"), ("CPU", "cpu_pct", " %"),
                             ("Memoria", "ram_mib", " MiB"), ("Carga", "load_ms", " ms"),
                             ("Muestras", "count", ""), ("Dispositivo", "device", None),
                             ("Escenario", "scenario", None), ("Semilla", "seed", "")):
        cells = []
        for slot in slots:
            record = records.get(slot) or {}
            raw = record.get("median", {}).get(key) if unit else record.get(key)
            value = _text(raw) if unit is None else _number(raw, unit)
            cells.append(f"<td>{value}</td>")
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    for slot in slots:
        warnings.extend(f"{slot.upper()} · {w}" for w in (records.get(slot) or {}).get("warnings", []))
    heads = "".join(f'<th scope="col">{k.upper()}</th>' for k in slots)
    notes = '<div class="notice">' + _list(warnings) + "</div>" if warnings else ""
    return ('<div class="table"><table aria-label="Mediciones por variante"><thead><tr>'
            f'<th scope="col">Medida</th>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>{notes}')


def _sessions(report, slots):
    labels = [("Partidas", "count", ""), ("Diversión", "fun", " / 5"), ("Volverían a jugar", "replay_pct", " %"),
              ("Completaron", "completed_pct", " %"), ("Sin incidentes", "stable_pct", " %"),
              ("Cierres", "crashes", ""), ("Errores", "errors", "")]
    heads = "".join(f'<th scope="col">{k.upper()}</th>' for k in slots)
    rows = []
    for label, name, unit in labels:
        cells = "".join("<td>" + _number((report.get("playtests", {}).get(k) or {}).get(name), unit)
                        + "</td>" for k in slots)
        rows.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    states = []
    for k in slots:
        item = report.get("licenses", {}).get(k) or {}
        text = "Declaración registrada" if item.get("status") == "declared" else "Revisión pendiente"
        states.append(f'<td>{text}</td>')
    return ('<div class="table"><table aria-label="Partidas por variante"><thead><tr>'
            f'<th scope="col">Indicador</th>{heads}</tr></thead><tbody>{"".join(rows)}'
            f'<tr><th scope="row">Licencias</th>{"".join(states)}</tr></tbody></table></div>')


def _comparison(report, slots):
    info, rubric = report.get("diversity"), report.get("rubric")
    if not info or not rubric:
        return ""
    heads = "".join(f'<th scope="col">{slot.upper()}</th>' for slot in slots)
    rows = []
    labels = {"diversion": "Diversión y jugabilidad", "mecanicas": "Mecánicas", "mapa": "Mapa",
              "arte": "Arte y modelos 3D", "estabilidad": "Rendimiento y estabilidad", "interfaz": "Interfaz",
              "progresion": "Progreso y rejugabilidad", "audio": "Música y efectos", "respuesta": "Respuesta y animación",
              "accesibilidad": "Accesibilidad"}
    for axis, weight in rubric["weights"].items():
        cells = "".join("<td>" + _number(rubric["entries"].get(k, {}).get("scores", {}).get(axis)) + "</td>" for k in slots)
        rows.append(f'<tr><th scope="row">{_text(labels.get(axis, axis))} · {_number(weight)} %</th>{cells}</tr>')
    totals = []
    for k in slots:
        row = rubric["entries"].get(k)
        message = "Pendiente"
        if row:
            if row["critical"]:
                message = "Bloqueada"
            elif not row["comparable"]:
                message = "Repetir"
            else:
                message = _number(row["total"])
        totals.append(f'<td><b>{message}</b></td>')
    comparisons = []
    for pair in info["pairs"]:
        kind = "XML idéntico" if pair["identical_xml"] else "Revisar similitud" if pair["review"] else "Sin aviso"
        comparisons.append(f'<tr><th scope="row">{_text(pair["left"]).upper()} / {_text(pair["right"]).upper()}</th>'
                           f'<td>{len(pair["same"])} de {_number(pair["comparable"])}</td>'
                           f'<td>{_number(pair["code_pct"], " %")}</td><td>{kind}</td></tr>')
    reasons = {"missing_alternative": "Falta una segunda versión de la pieza",
               "below_target": "Por debajo del objetivo", "duplicate": "Falta una alternativa distinta",
               "needs_playtest": "Falta probar la pieza con jugadores"}
    tasks = [row["component"] + " · " + reasons[row["reason"]] for row in report.get("next_round", [])]
    todos = f'<h3>Siguiente ronda</h3>{_list(tasks)}' if tasks else ""
    return f"""<section><h2>Diferencias entre versiones</h2>
<p>{_number(info["unique_xml"])} lugares XML distintos y {_number(info["unique_contracts"])} combinaciones de piezas.
Compartir librerías o el núcleo de juego puede elevar la coincidencia de código.</p>
<details><summary>Comparar cada par</summary><div class="table"><table><thead><tr><th>Variantes</th>
<th>Piezas idénticas</th><th>Líneas en común</th><th>Revisión</th></tr></thead>
<tbody>{"".join(comparisons)}</tbody></table></div>
<p>Coincidencia aproximada de líneas de código legibles. Se analizan hasta 8192 líneas únicas y 512 Ki caracteres por juego.</p></details>
<h2>Evaluación de jugadores y equipo</h2><p>Notas declaradas sobre 100. Usa el mismo escenario, dispositivo y semilla que A.
Una incidencia crítica bloquea la selección del donante.</p>
<div class="table"><table><thead><tr><th>Criterio y peso</th>{heads}</tr></thead><tbody>{"".join(rows)}
<tr><th scope="row">Total ponderado</th>{"".join(totals)}</tr></tbody></table></div>{todos}</section>"""


def render(report: dict, images: dict[tuple[str, str], Path]) -> str:
    """Mostrar la decisión y su evidencia. No reasignar ganadores ni puntuar datos ausentes."""
    title = _text(report.get("title"))
    mode = report.get("mode")
    components = report.get("components", {})
    selection = report.get("selection", {})
    slots = tuple(k for k in "abcdef" if k in report.get("variants", {})) or SLOTS
    sources = "".join(_source(slot, report.get("variants", {}).get(slot) or {}) for slot in slots)
    counts = "".join(f'<div>{slot.upper()}<b>{sum(selection.get(k) == slot for k in components)}</b></div>'
                     for slot in slots)
    cache = {}
    cards = "".join(_component(i, k, row, selection.get(k), images, cache)
                    for i, (k, row) in enumerate(components.items(), 1))
    if not cards:
        cards = "<article>Sin componentes para comparar.</article>"
    return f"""<!doctype html>
<html lang="es-MX"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · Comparación de variantes</title><style>{CSS}</style></head>
<body id="inicio" class="{'many' if len(slots) > 4 else 'normal'}" style="--columns:{len(slots)}"><header><div class="brand"><span class="mark" aria-hidden="true"></span>Roblox SDD Harness</div>
<nav aria-label="Secciones"><a href="#piezas">Componentes</a><a href="#partidas">Partidas</a><a href="#medidas">Rendimiento</a></nav></header>
<main><section class="hero"><div><div class="sub">Variantes · {_text(report.get("id"))} · {_text(MODES.get(mode, mode))}</div>
<h1>{title}</h1><span class="pending">Prueba pendiente en Studio</span></div>
<div class="stats">Componentes seleccionados por variante<div class="grid">{counts}</div></div></section>
<section class="grid sources" aria-label="Origen y huella de los lugares">{sources}</section>
{_comparison(report, slots)}
<section id="piezas"><h2>Comparación por componente</h2>
<p>La recomendación se basa en la evidencia disponible. La selección indica qué pieza se propone integrar.</p>
{cards}</section>
<section id="partidas"><h2>Pruebas de juego y estabilidad</h2>
<p>Datos declarados por los participantes. Las simulaciones locales no puntúan la diversión.</p>
{_sessions(report, slots)}</section>
<section id="medidas"><h2>Rendimiento del juego</h2>
<p>Medianas de las mediciones aportadas para cada lugar. Compara el mismo recorrido, equipo, semilla y cantidad de muestras.</p>
{_performance(report.get("metrics", {}), slots)}</section></main>
<footer><b>Antes de publicar</b><p>Revisa el código y los permisos de cada recurso. Juega la combinación final en Studio,
comprueba el guardado en un entorno de prueba y repite el recorrido en móvil y escritorio.</p><a href="#inicio">Volver arriba</a></footer></body></html>"""
