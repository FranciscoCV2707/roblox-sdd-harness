"""Comparación local de versiones a partir de agregados. No consulta cuentas ni cambia precios."""
from datetime import date
from html import escape
import json
import re

from . import audioplan as ap, gameplan as gp, toolchain as tc, worldmetrics as wm

POLICY = "https://create.roblox.com/docs/production/publishing/publish-games-and-places"
BASE = {
    "good_standing": "Cuenta en buen estado",
    "two_days": "Cuenta de al menos dos días",
    "age_check": "Comprobación de edad completada",
    "rating": "Pregunta de contenido restringido y cuestionario si corresponde",
}
ALL = {
    "age_method": "Método de verificación correspondiente a la edad del titular",
    "two_factor": "Verificación en dos pasos",
    "evaluation": "Evaluación para Kids y Select superada",
    "rating_all": "Cuestionario completo y calificación Minimal, Mild o Moderate (9+)",
}
DEVICES = {"mobile": "Teléfono", "desktop": "Computadora", "tablet": "Tableta",
           "console": "Consola", "vr": "Realidad virtual", "other": "Otros"}


def reach(audience="16+", checks=None):
    """Guía de preparación. Solo admite marcas booleanas, nunca datos personales ni pagos."""
    if audience not in ("16+", "all"):
        raise ValueError("Elige 16+ o all para el alcance de la experiencia.")
    controls = BASE | ALL if audience == "all" else BASE
    checks = {} if checks is None else checks
    funding = {"two_months", "fee_covered"} if audience == "all" else set()
    if not isinstance(checks, dict) or set(checks) - controls.keys() - funding or any(
            type(v) is not bool for v in checks.values()):
        raise ValueError("Usa solo verificaciones booleanas correspondientes al alcance elegido.")
    pending = [v for k, v in controls.items() if not checks.get(k)]
    cost = bool(funding and not any(checks.get(k) for k in funding))
    if cost:
        pending.append("Falta acreditar Plus o Premium durante dos meses consecutivos o una tarifa ya cubierta.")
    return dict(audience=audience, pending=pending, declared_complete=not pending, possible_cost=cost,
                verified_online=False, approved=False, billing=False, published=False, policy=POLICY,
                policy_reviewed="2026-12-25")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _day(value):
    _require(isinstance(value, str) and len(value) == 10, "Usa fechas AAAA-MM-DD.")
    day = date.fromisoformat(value)
    _require(day.isoformat() == value, "Fecha de periodo inválida.")
    return day


def _window(data, steps):
    _require(isinstance(data, dict) and set(data) == {"version","start","end","metrics","products","devices"},
             "Revisa el formato y evita datos personales en los informes.")
    version = data["version"]
    _require(isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,31}", version),
             "La versión necesita una etiqueta corta.")
    start, end = _day(data["start"]), _day(data["end"])
    days = (end-start).days + 1
    _require(1 <= days <= 366, "El periodo debe cubrir de uno a 366 días.")
    metrics = data["metrics"]
    base = wm.analyze(metrics)
    _require(len(steps) == len(metrics["funnel"]) and metrics["funnel"][0] <= metrics["players"],
             "Usa un único embudo por jugador y periodo.")
    for key in ("d1","d7"):
        _require(metrics[key]["eligible"] <= metrics["players"], "Cohorte superior a los jugadores del periodo.")
    products = data["products"]
    _require(isinstance(products, dict) and len(products) <= 128, "Se admiten hasta 128 productos agregados.")
    for key, item in products.items():
        _require(isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", key) and isinstance(item, dict)
                 and set(item) == {"units","earned_robux"}, "Usa claves de producto, unidades e ingresos.")
        units, earned = wm.count(item["units"]), wm.count(item["earned_robux"])
        _require((not earned or units) and (not units or metrics["payers"]), "Ventas incompatibles con los datos.")
    extra = metrics["earned_robux"] - sum(p["earned_robux"] for p in products.values())
    _require(extra >= 0, "Los ingresos por producto superan el total.")
    devices = {}
    _require(isinstance(data["devices"], dict) and set(data["devices"]) <= DEVICES.keys(),
             "Revisa las categorías de dispositivo.")
    for device, row in data["devices"].items():
        _require(isinstance(row, dict) and set(row) == {"sessions","crashes","fps_p10","latency_ms_p95","memory_mb_p95"},
                 "Revisa las mediciones por dispositivo.")
        sessions = wm.count(row["sessions"])
        _require(sessions and all(type(row[k]) in (float,int) and 0 < row[k] <= limit for k,limit in
                (("fps_p10",1000),("latency_ms_p95",600000),("memory_mb_p95",1000000))),
                "Mediciones fuera de intervalo o grupo sin sesiones.")
        devices[device] = dict(row, crash_pct=wm.percent(row["crashes"],sessions))
    _require(sum(r["sessions"] for r in devices.values()) <= metrics["sessions"],
             "Las sesiones por dispositivo exceden las registradas.")
    summary = {k:base[k] for k in ("players","payer_pct","completion_pct","minutes_per_session",
                                    "earned_robux","robux_per_active","materials_net")}
    summary.update(sessions=metrics["sessions"], payers=metrics["payers"], **base["retention_pct"])
    funnel = [dict(row,name=steps[i+1],source=steps[i],entered=metrics["funnel"][i],
                   finished=metrics["funnel"][i+1]) for i,row in enumerate(base["funnel"])]
    return dict(version=version,start=data["start"],end=data["end"],days=days,summary=summary,funnel=funnel,
                devices=devices,products=products,unattributed_robux=extra,
                unmeasured_sessions=metrics["sessions"]-sum(r["sessions"] for r in devices.values()),
                cohorts={k:metrics[k] for k in ("d1","d7")})


def _diff(a, b):
    return round(b-a, 3) if a is not None and b is not None else None


def compare(data):
    _require(isinstance(data, dict) and set(data) == {"sample","audience","checks","before","after","steps"}
             and type(data["sample"]) is bool and isinstance(data["checks"],dict), "Informe de versiones inválido.")
    steps = data["steps"]
    _require(isinstance(steps, list) and 2 <= len(steps) <= 10 and all(gp.valid_name(n) for n in steps)
             and len(set(steps)) == len(steps), "Usa de dos a diez nombres de etapa distintos.")
    before, after = [_window(data[k], steps) for k in ("before","after")]
    _require(before["end"] < after["start"] and before["days"] == after["days"]
             and before["version"] != after["version"], "Compara versiones distintas en periodos iguales sin solape.")
    delta = {k:_diff(before["summary"][k],v) for k,v in after["summary"].items()}
    proposals = []

    def trial(label,metric,base,target):
        proposals.append(dict(change=label,metric=metric,baseline=base,target=target,
                              guard="Controlar que la finalización y D1 no bajen", approved=False))

    for previous,current in zip(before["funnel"],after["funnel"]):
        current["change_pp"] = _diff(previous["continued_pct"],current["continued_pct"])
    biggest = max(after["funnel"], key=lambda row:row["lost"])
    if biggest["lost"]:
        rate = biggest["continued_pct"]
        trial("Probar una pista junto al objetivo «"+biggest["name"]+"»",
              "Continuación del paso "+str(biggest["step"])+" (%)",rate,min(100,round(rate+3,2)))
    for device,row in sorted(after["devices"].items()):
        old = before["devices"].get(device,{})
        row["change"] = {k:_diff(old.get(k),row[k]) for k in ("fps_p10","latency_ms_p95","memory_mb_p95","crash_pct")}
        if row["fps_p10"] < 30 or (row["change"]["fps_p10"] or 0) <= -5:
            trial("Reducir partículas en "+DEVICES[device].lower(),"FPS p10",row["fps_p10"],max(30,old.get("fps_p10",0)))
        if row["crash_pct"] > 1:
            trial("Revisar memoria y fallos en "+DEVICES[device].lower(),"Sesiones con fallo (%)",row["crash_pct"],1)
    for k in ("d1","d7"):
        if (delta[k] or 0)<0:
            trial("Ensayar un objetivo de regreso tras la primera victoria" if k == "d1"
                  else "Probar una misión adicional tras la primera semana",
                  "Retención "+k.upper()+" (%)",after["summary"][k],before["summary"][k])
    products = []
    for key in sorted(set(before["products"])|set(after["products"])):
        old,new = before["products"].get(key,{}),after["products"].get(key,{})
        products.append(dict(key=key,units=new.get("units"),earned_robux=new.get("earned_robux"),
                             units_change=_diff(old.get("units"),new.get("units")),
                             earned_change=_diff(old.get("earned_robux"),new.get("earned_robux"))))
    products.sort(key=lambda p: -(p["units"] if p["units"] is not None else -1))
    return dict(sample=data["sample"], before=before,after=after,delta=delta,products=products,
                proposals=proposals,reach=reach(data["audience"],data["checks"]),
                sent=False,published=False,billing=False,prices_changed=False)


def _value(n, suffix="", signed=False):
    if n is None:
        return "—"
    if isinstance(n, str):
        return escape(n)
    label = f"{n:,}" if type(n) is int else f"{n:,.3f}".rstrip("0").rstrip(".")
    return ("+" if signed and n>0 else "") + label + suffix


def _table(labels, rows):
    headers = "".join("<th scope=col>"+escape(label)+"</th>" for label in labels)
    body = "".join("<tr>"+"".join("<td>"+cell+"</td>" for cell in row)+"</tr>" for row in rows)
    if not body:
        return "<p>Sin mediciones para esta sección.</p>"
    return f"<div class=table><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>"


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#142b31;font:15px/1.55 system-ui,sans-serif}
main{max-width:1130px;margin:auto;padding:28px 4% 72px}section{margin-top:32px}header{background:#12383b;
color:white;border-radius:18px;padding:26px}header p{color:#d0e9e1;margin-bottom:0}h1{font-size:clamp(24px,5vw,44px);
line-height:1.1;margin:16px 0;overflow-wrap:anywhere;letter-spacing:-.04em}small{font-weight:700;color:#a1ead5;
letter-spacing:.08em;text-transform:uppercase}h2{margin:0 0 10px;letter-spacing:-.02em;font-size:21px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin-top:12px}
article,.table,aside{background:white;border:1px solid #dce4e1;border-radius:12px}
article{padding:16px;color:#426067;font-weight:550}strong{font-size:28px;color:#163b3e;display:block;
overflow-wrap:anywhere;letter-spacing:-.04em}em{font-size:13px;font-style:normal}
.table{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}
td,th{padding:12px;white-space:nowrap;border-bottom:1px solid #e7ecea}td:first-child,th:first-child{text-align:left;
white-space:normal;min-width:155px;overflow-wrap:anywhere}th{color:#476261;font-size:13px;background:#e6eeea}
tr:last-child td{border:0}meter{height:15px;width:100px;vertical-align:middle;margin-left:6px;accent-color:#117260}
aside{padding:18px 24px;background:#fffaea;border-color:#f0dfb2}aside p,ul{margin:6px 0}ul{padding-left:20px}
p{color:#43585d}footer{margin-top:22px;color:#4a6366;font-size:13px}a{color:#12615f}
@media(max-width:470px){.cards{grid-template-columns:1fr 1fr}article{padding:12px}strong{font-size:22px}}
@media print{main{padding:0}section,aside{break-inside:avoid}td,th{padding:5px}.table{overflow:visible}
header,small,header p{background:white;color:#142b31}body{background:white;font-size:12px}}
"""


def panel(report):
    a,b = report["before"],report["after"]
    title = "Versión "+escape(a["version"])+" → "+escape(b["version"])
    sample = "Ejemplo con datos ficticios" if report["sample"] else "Agregados locales"
    dates = " &nbsp; / &nbsp; ".join(escape(s["start"])+" a "+escape(s["end"]) for s in (a,b))
    cards, rows = [], []
    for key,label,suffix in (("players","Jugadores",""), ("d1","Retención D1"," %"), ("d7","Retención D7"," %"),
                             ("payer_pct","Conversión"," %"), ("earned_robux","Robux ganados",""),
                             ("sessions","Sesiones",""), ("minutes_per_session","Minutos por sesión",""),
                             ("completion_pct","Finalización"," %"), ("payers","Compradores",""),
                             ("robux_per_active","Robux por jugador",""), ("materials_net","Materiales netos","")):
        now = _value(b["summary"][key],suffix)
        diff = _value(report["delta"][key], " pp" if suffix else "", True)
        if len(cards)<5:
            cards.append(f"<article>{label}<strong>{now}</strong><em>Cambio &nbsp; {diff}</em></article>")
        rows.append((label,_value(a["summary"][key],suffix),now,diff))
    summary = _table(["Indicador","Anterior","Actual","Cambio"],rows)
    cohorts = _table(["Retención","Regresaron antes","Elegibles antes","Regresaron ahora","Elegibles ahora"],
                     [(k.upper(),*(_value(v["cohorts"][k][f]) for v in (a,b) for f in ("returned","eligible")))
                      for k in ("d1","d7")])
    rows = []
    for step in b["funnel"]:
        pct = step["continued_pct"]
        bar = "" if pct is None else f'<meter min="0" max="100" value="{pct}" aria-label="Continuación"></meter>'
        rows.append((escape(step["source"]+" → "+step["name"]), _value(step["entered"]),
                     _value(step["finished"]),_value(step["lost"]), _value(pct," %")+bar,
                     _value(step["change_pp"]," pp",True)))
    funnel = _table(["Transición","Inicio","Fin","Abandono","Continúan","Cambio"],rows)
    rows = []
    for key, group in sorted(b["devices"].items()):
        rows.append((DEVICES[key],_value(group["sessions"]),_value(group["fps_p10"]),
                     _value(group["change"]["fps_p10"],"",True),_value(group["latency_ms_p95"]," ms"),
                     _value(group["memory_mb_p95"]," MB"),_value(group["crash_pct"]," %")))
    hardware = _table(["Equipo","Sesiones","FPS p10","Δ FPS","Latencia p95","Memoria p95","Fallos"],rows)
    products = _table(["Producto","Unidades","Δ Unidades","Robux","Δ Robux"],
                      [(escape(r["key"]),_value(r["units"]),_value(r["units_change"],"",True),
                        _value(r["earned_robux"]),_value(r["earned_change"],"",True)) for r in report["products"]])
    tests = _table(["Prueba propuesta","Medición","Punto de partida","Meta"],
                   [(escape(r["change"]),escape(r["metric"]),_value(r["baseline"]),_value(r["target"]))
                    for r in report["proposals"]]) if report["proposals"] else "<p>Sin alertas por estas reglas.</p>"
    checklist = report["reach"]
    pending = "".join("<li>"+escape(v)+"</li>" for v in checklist["pending"])
    scope = "Todas las edades" if checklist["audience"]=="all" else "16+ y amigos de confianza"
    status = ("<ul>"+pending+"</ul>") if pending else "<p>Declaraciones completas. Confirma el estado en Roblox.</p>"
    return f"""<!doctype html><html lang="es-MX"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · Seguimiento</title><style>{STYLE}</style></head><body><main>
<header><small>Seguimiento de juego &nbsp; · &nbsp; {sample}</small><h1>{title}</h1><p>{dates}</p></header>
<div class="cards">{''.join(cards)}</div>
<section><h2>Qué conviene probar</h2>{tests}
<p>Cambia una sola variable por ensayo. Comprueba que la finalización y D1 se mantengan. Las diferencias entre periodos pueden tener otras causas.</p></section>
<section><h2>Del tutorial a la primera victoria</h2>{funnel}</section>
<section><h2>Rendimiento por equipo</h2>{hardware}<p>Sesiones actuales sin medición &nbsp; {_value(b["unmeasured_sessions"])}.</p></section>
<section><h2>Popularidad e ingresos</h2>{products}<p>Robux actuales sin atribuir &nbsp; {_value(b["unattributed_robux"])}.</p></section>
<section><h2>Comparación completa</h2>{summary}<p>Los cambios de porcentajes se expresan en puntos porcentuales (pp). Una raya indica que falta una medición comparable.</p>{cohorts}</section>
<section><aside><h2>Alcance previsto · {scope}</h2>{status}<p>Comprobación local. Revisa los
<a href="{POLICY}" rel="noreferrer">requisitos de publicación</a> antes de decidir.</p></aside></section>
<footer>Datos aportados por el titular o de ejemplo. Sin conexión a cuentas, gastos, cambios de precio ni publicación.</footer>
</main></body></html>"""


def run(args):
    if not args.report:
        return reach(args.audience)
    path = ap.local_file(args.report.replace("\\","/"))
    data = gp.read(path)
    result = compare(data)
    html = panel(result).encode("utf-8")
    relative = "build/liveops/"+tc.sha(html)[:20]+"/index.html"
    target = gp.local(tc.ROOT,relative)
    if target.exists():
        _require(target.read_bytes() == html, "El panel guardado ha cambiado. Revisa la copia antes de regenerarlo.")
    else:
        tc.write(target,html)
    return dict(result, panel=relative, sha256=tc.sha(html))


def _handle(args):
    print(json.dumps(run(args),ensure_ascii=False,indent=2,allow_nan=False))


def register(sub):
    cmd = sub.add_parser("liveops",help="Comparar versiones o revisar requisitos de alcance sin acceso a cuentas")
    group = cmd.add_mutually_exclusive_group(required=True)
    group.add_argument("--report",help="Dos periodos de métricas agregadas en JSON")
    group.add_argument("--audience",choices=("16+","all"),help="Lista local de requisitos de publicación")
    cmd.set_defaults(handler=_handle)
