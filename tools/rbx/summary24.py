"""Resumen local, sin contenido aportado por clientes ni dependencias de red."""
from html import escape
import os
from pathlib import Path

from . import gameplan as gp, scope27, toolchain as tc, variants16 as v

AUTHORS = dict(antigravity="Antigravity CLI", codex="Codex", claude="Claude Code", opencode="OpenCode Go", promptblox="PromptBlox",
               ropilot="RoPilot", rebirth="Rebirth", local="Generador local")
REASONS = dict(service_not_authorized="Servicio sin autorización", quota_exhausted="Cuota agotada",
               scope_pending="Solo local por requisitos pendientes",
               declined="El agente declinó", launch_blocked="No se confirmó el inicio de Herdr",
               confidential="Modo confidencial", local_only="Generación local", native_off="Cliente desactivado",
               assistance_required="Requiere una sesión asistida", preflight_blocked="Control previo bloqueado",
               never_resend="Turno interrumpido, sin reenvío", unconfirmed_quota="Falta confirmar la cuota",
               receipt_or_xml_invalid="Entrega sin verificar", deadline_or_fallback="Sin entrega al cerrar",
               response_unverified="Respuesta incierta o inválida")
DECISIONS = dict(conflict="Preferencias en conflicto", unavailable="Sin equivalente compatible",
                 preserved_evidence="Se conservó la evidencia de juego", matched="Coincidía con la selección",
                 accepted="Cambio validado", repaired="Selección corregida", failed_validation="Se descartó el cambio")
LABELS = dict(mecanicas="Mecánicas", iluminacion="Iluminación", camara="Cámara",
              senales="Señales", interaccion="Interacción")


def readiness(result):
    review = scope27.readiness(result.get("readiness"))
    counts = review["coverage"]
    lines = "".join("<li>" + escape(text) + "</li>" for text in review["reasons"])
    title = "Diseño provisional" if review["provisional"] else "Alcance del diseño"
    return f"""<aside><strong>Comparación terminada · Juego pendiente de validación</strong>
<p>{title} · {escape(review["notice"])}</p>
<p>{counts["mapped"]} de {counts["total"]} casos vinculados al contrato ({counts["percent"]} %).
Requisitos pendientes · {counts["pending"]}. Casos inferidos fuera del cálculo · {counts["inferred"]}.</p>
{"<ul>"+lines+"</ul>" if lines else ""}
<p>{escape(review["limit"])}</p>
<p>Para desarrollar el juego desde la idea original usa <code>game create ID --design documento.md</code>
o <code>game create ID --query "idea"</code>. La comparación de variantes es opcional.</p></aside>"""


def hud(result):
    comparison = result.get("hud", {})
    if not comparison:
        return ""
    chosen = result["selection"]["interfaz"]
    rows = []
    for slot, item in sorted(comparison.items()):
        m = item["metrics"]
        if "phone_peak_pct" not in m:
            continue
        fields = [slot.upper() + (" · Final" if slot == chosen else ""), m["identity"] + " · " + item["name"],
                  str(m["phone_median_pct"]) + " %", str(m["phone_peak_pct"]) + " %",
                  str(m["tap_px"]) + " px", m["min_contrast"], m["screens"]]
        rows.append("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in fields) + "</tr>")
    if not rows:
        return ""
    # Dibujar solo rectángulos del generador local. Nunca insertar marcado de un donante.
    diagrams = []
    for view in comparison[chosen].get("viewports", ()):
        w, h = int(view["w"]), int(view["h"])
        if (w, h) not in ((568, 260), (390, 844)):
            continue
        x, y, _, _ = view["panel"]
        shapes = []

        def rect(box, color, dx=0, dy=0):
            left, top, width, height = map(int, box)
            shapes.append(f'<rect x="{left+int(dx)}" y="{top+int(dy)}" width="{width}" '
                          f'height="{height}" rx="4" fill="{color}"/>')

        rect((0, 0, w, h), "#162d36")
        for box in view["reserved"]:
            rect(box, "#735740")
        rect(view["panel"], "#275560")
        for key, box in view["rects"].items():
            rect(box, "#ffe19a" if key == "menu" else "#99dcc8", x, y)
        for box in view["controls"].values():
            rect(box, "#ffe19a")
        label = f'{w} × {h} · {float(view["coverage_pct"]):.2f} %'
        diagrams.append(f'<figure><svg role="img" aria-label="{label}" viewBox="0 0 {w} {h}">'
                        f'{"".join(shapes)}</svg><figcaption>{label}</figcaption></figure>')
    return f"""<h2>Interfaz durante la partida</h2>
<p>Estimación local del espacio útil en teléfonos. El límite del HUD es 20 %. La mediana objetivo es 15 % o menos.
La vista del menú abierto se comprueba aparte. Falta validar las fuentes y la interacción en Studio.</p>
<div><table><thead><tr><th>Proyecto</th><th>Estilo</th><th>Mediana</th><th>Máximo</th>
<th>Menú</th><th>Contraste</th><th>Vistas</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<section>{"".join(diagrams)}</section>
<p>Esquema de la final. El amarillo indica controles, el verde señala información y el marrón reserva espacio
para movimiento y salto. Una baliza proyectada en el mundo cuenta para el área y carece de posición fija.</p>"""


def evidence(result):
    visual = result.get("comparison", {}).get("visual", {})
    if not visual.get("slots"):
        return ""
    states = {"pass":"Analizada", "review":"Revisar", "invalid":"Inválida", "missing":"Sin captura"}
    rows = []
    for slot, item in result["donors"].items():
        frames = visual["slots"][slot]
        metrics = item["structure"]
        cells = [str(metrics[k]) for k in ("parts", "meshes", "models", "buttons", "small_fixed_buttons")]
        cells.extend(str(metrics.get(k, "—")) for k in ("generic_labels", "repeated_boxes", "fixed_overlaps"))
        cells.extend(states.get(frames[s]["status"], "Sin lectura") for s in ("desktop", "mobile"))
        if frames["same_image"]:
            cells[-1] += " · imagen repetida"
        values = "".join(f"<td>{escape(value)}</td>" for value in cells)
        rows.append(f'<tr><th scope="row">{escape(slot.upper())}</th>{values}</tr>')
    pairs = visual["pairs"]
    measured = sum(p["changed_pct"] is not None for p in pairs)
    repeated = sum(p["identical"] for p in pairs)
    return f"""<h2>Escena e interfaz de cada entrega</h2>
<p>Recuento estático del XML. Las piezas incluyen mallas. Un botón fijo se considera pequeño
si alguno de sus lados mide menos de 44 píxeles. Los objetos creados durante la partida pueden faltar.</p>
<div><table><thead><tr><th>Plaza</th><th>Piezas</th><th>Mallas</th><th>Modelos</th><th>Botones</th>
<th>Fijos pequeños</th><th>Etiquetas genéricas</th><th>Cajas repetidas</th><th>Solapes fijos</th><th>Escritorio</th><th>Móvil</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p>{measured} comparaciones de imágenes con resolución común y {repeated} pares idénticos.
El informe JSON contiene el detalle por dispositivo. Las capturas de los autores no acreditan pruebas en Studio.</p>"""


def write(plan, result):
    key = plan["id"]
    root = gp.local(tc.ROOT, "build/tournaments/" + key)
    dest = gp.local(root, result["report_sha256"] + "/Resumen.html")
    merge = result["merge"]

    def link(label, name):
        ref = gp.local(tc.ROOT, name)
        v.require(ref.is_relative_to(tc.ROOT) and ref.is_file(), "Falta un resultado del torneo.")
        url = escape(Path(os.path.relpath(ref, dest.parent)).as_posix(), quote=True)
        return f'<a href="{url}">{label}</a>'

    links = " ".join([link("Juego.rbxlx", merge["export"]), link("Versiones.zip", merge["bundle"]),
                      link("Comparación local", merge["board"]), link("Informe JSON", result["report"])])
    proposals = []
    for slot, job in plan["jobs"].items():
        donor = result["donors"].get(slot)
        if donor is None:
            status = REASONS[job["reason"]]
            values = "—"
        else:
            status = "Entrega en cuarentena"
            values = ", ".join(LABELS.get(k, k.capitalize()) for k in donor["targets"]) or "Sin señales compatibles"
        turn, review = job.get("turn", {}), job.get("review", {})
        client = AUTHORS.get(turn.get("agent"), "—")
        peer = AUTHORS.get(review.get("agent"), "—")
        if review:
            peer += " · " + ("recibida" if review["phase"] == "received" else "pendiente o descartada")
        proposals.append(f'<tr><th>{slot.upper()}</th><td>{AUTHORS[job["author"]]}</td>'
                         f'<td>{client}</td><td>{peer}</td>'
                         f'<td>{status}</td><td>{escape(values)}</td></tr>')
    pieces = []
    decisions = result["second_round"]["decisions"]
    for part, selected in result["selection"].items():
        decision = decisions.get(part, {})
        label = LABELS.get(part, part.capitalize())
        votes = ", ".join(s.upper() for s in decision.get("votes", {})) or "—"
        reason = DECISIONS.get(decision.get("status"), "Comparación local")
        criterion = escape(decision.get("criterion", ""))
        pieces.append(f'<tr><th>{escape(label)}</th><td><b>{escape(selected.upper())}</b></td>'
                      f'<td>{escape(votes)}</td><td>{reason}<small>{criterion}</small></td></tr>')
    mode = "Autónomo" if plan["mode"] == "autonomous" else "Diversidad"
    clients = merge.get("multiplayer", {}).get("clients")
    test = f"Simulación local con {clients} clientes." if clients else "Sin ensayo multijugador."
    html = f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Torneo · {escape(key)}</title>
<style>
*{{box-sizing:border-box}}body{{background:#eff3ee;color:#152e32;margin:auto;max-width:68rem;padding:4vw;font:1rem/1.5 system-ui}}
h1{{font-size:clamp(2rem,5vw,3.4rem);line-height:1.1;margin:.25em 0;overflow-wrap:anywhere}}h2{{margin:2em 0 .25em}}
header{{color:#165d53;font-weight:700}}nav{{display:flex;gap:.4rem;flex-wrap:wrap;margin-top:1.4rem}}
a,b{{background:#104f4b;color:white;border-radius:.4rem;padding:.5rem .85rem;font-weight:600}}a:hover,a:focus{{background:#132f36}}
b{{padding:.2rem .6rem}}div{{overflow:auto;border-radius:.65rem}}table{{background:#fff;text-align:left;border-collapse:collapse;width:100%}}
th,td{{padding:.65rem .8rem;border-bottom:1px solid #e0e6de}}thead{{background:#d7e3d8}}small{{display:block;color:#4b5f5c}}
section{{display:flex;flex-wrap:wrap;gap:1.2em;align-items:center}}figure{{margin:1em 0 0;flex:1 1 220px}}
svg{{width:100%;height:240px}}figcaption{{text-align:center}}
footer{{margin-top:1.7rem;color:#814206}}code{{overflow-wrap:anywhere}}
aside{{background:#fff3dc;border-left:.3rem solid #ac630d;padding:1rem;margin:1rem 0;color:#623707}}
aside p:last-child{{margin-bottom:0}}
</style><header>TORNEO · {mode}</header><h1>{escape(key)}</h1>
<p>{len(plan["jobs"])} proyectos locales · {len(merge["diversity"]["pairs"])} pares comparados ·
{len(result["donors"])} entregas externas · {merge["checks"]["compiled"]} scripts compilados en la final</p>
{readiness(result)}
<nav>{links}</nav>
<h2>Cómo se formó la final</h2>
<p>Las letras de la segunda columna corresponden al proyecto local del que se tomó cada pieza.
Las preferencias de otras propuestas pueden orientar la elección. El código externo se mantiene separado.</p>
<div><table><thead><tr><th>Pieza</th><th>Proyecto local</th><th>Aportes externos</th><th>Decisión</th></tr></thead>
<tbody>{"".join(pieces)}</tbody></table></div>
{hud(result)}
<h2>Participación por plaza</h2>
<p>La asignación inicial no acredita participación. Las entregas externas conservan la revisión de derechos pendiente.</p>
<div><table><thead><tr><th>Plaza</th><th>Autor previsto</th><th>Cliente Herdr</th><th>Revisión</th><th>Resultado</th><th>Señales de diseño</th></tr></thead>
<tbody>{"".join(proposals)}</tbody></table></div>
{evidence(result)}
<footer><strong>Antes de publicar</strong><p>{test} Prueba la copia final en Studio, recoge opiniones de jugadores
y revisa las licencias. Gasto adicional autorizado por el harness de cero centavos. Comprueba las cuotas
consumidas en cada cuenta que hayas usado.</p></footer>
<small>SHA-256 del juego · <code>{escape(merge["sha256"])}</code></small></html>"""
    data = html.encode()
    if dest.exists():
        v.require(tc.file_sha(dest) == tc.sha(data), "Cambió el resumen del torneo.")
    else:
        tc.write(dest, data)
    return dict(summary=v.location(dest), summary_sha256=tc.sha(data))
