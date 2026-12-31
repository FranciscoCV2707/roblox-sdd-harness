"""Matriz local legible sin JavaScript. Los filtros no envían nada a los agentes."""
from base64 import b64encode
from hashlib import sha256
from html import escape

from . import studio28

STYLE = """
#puntos{margin:1.5rem 0}
#puntos .filters{display:flex;flex-wrap:wrap;gap:.6rem;align-items:end}
#puntos label{flex:1 1 10rem;min-width:0;font-weight:600}
#puntos :is(input,select,button){font:inherit;color:inherit;border-radius:6px;padding:.45rem;
 background:white;border:1px solid #67818a;min-height:44px;width:100%;box-sizing:border-box}
#puntos button{width:auto;cursor:pointer;background:#124d50;color:white}
#puntos button:disabled{background:#dae2e3;color:#475a60;cursor:default}
#puntos [hidden]{display:none}
#puntos details{margin:.5rem 0;border-left:5px solid #bb610f;padding:.72rem 1rem}
#puntos [data-state=verificado]{border-color:#117257}
#puntos [data-state=excluido],#puntos .extras{border-color:#839095}
#puntos summary{min-height:44px;line-height:1.5}
#puntos summary span{font-weight:400}
#puntos :focus-visible{outline:3px solid #186eb2;outline-offset:2px}
#puntos a{color:#145b87}
@media print{#puntos .filters{display:none}}
"""

# Los datos de los usuarios aparecen en nodos de texto escapados, nunca en el programa.
SCRIPT = r"""
(() => {
  const get = id => document.getElementById(id);
  const simple = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const rows = Array.from(get('puntos').querySelectorAll('details[data-point]'),
    el => ({el, search: simple(el.textContent)}));
  let ids = [];
  function filter() {
    const terms = simple(get('buscar').value).trim().split(/\s+/);
    let count = 0;
    ids = [];
    for (const {el, search} of rows) {
      const d = el.dataset;
      el.hidden = ['state','area','source'].some(k => get(k).value && d[k] !== get(k).value)
        || !terms.every(t => search.includes(t));
      if (!el.hidden) {
        count++;
        if (d.state !== 'excluido') ids.push(d.point);
      }
    }
    get('total').textContent = count + ' puntos visibles · ' + ids.length + ' IDs exportables';
    get('exportar').disabled = !ids.length;
  }
  get('exportar').addEventListener('click', () => {
    const a = document.createElement('a');
    const data = new Blob([JSON.stringify({ids}, null, 2)], {type:'application/json'});
    a.href = URL.createObjectURL(data);
    a.download = 'puntos.json';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 3000);
  });
  get('filtros').addEventListener('input', filter);
  get('limpiar').addEventListener('click', () => {
    for (const id of ['buscar','state','area','source']) get(id).value = '';
    filter();
  });
  filter();
  get('filtros').hidden = false;
})();
"""
CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
       'base-uri \'none\'; form-action \'none\'; style-src \'unsafe-inline\'; script-src \'sha256-'
       + b64encode(sha256(SCRIPT.encode()).digest()).decode() + '\'">')


def _select(key, label, values):
    options = "".join("<option>" + escape(value) + "</option>" for value in sorted(set(values)))
    return f'<label>{label}<select id="{key}"><option value="">Todo</option>{options}</select></label>'


def matrix_html(data):
    rows, counts = data["items"], data["summary"]
    e = escape
    parts = ['<section id="puntos"><h2>Requisitos del proyecto</h2>',
             f'<p>{counts["verificados"]} verificados · {counts["pendientes"]} pendientes de prueba '
             f'· {counts["excluidos"]} excluidos.</p>',
             '<p>La cobertura describe la documentación disponible. La verificación depende de las '
             'pruebas del juego. Comprueba que cada criterio mida lo que pide el punto.</p>',
             '<p><a href="audit.json" download="audit.json">Descargar auditoría completa</a></p>']
    if rows:
        parts.extend(['<div class="filters" id="filtros" hidden>',
                      '<label>Buscar<input type="search" id="buscar" placeholder="ID, guía o prueba"></label>',
                      _select("state", "Estado", (x["estado"] for x in rows)),
                      _select("area", "Área", (x["area"] for x in rows)),
                      _select("source", "Cobertura de guía", (x["cobertura"] for x in rows)),
                      '<button id="limpiar" type="button">Limpiar</button>',
                      '<button id="exportar" type="button">Exportar IDs visibles</button>',
                      '<span id="total" role="status"></span>',
                      '<small>Se omiten los excluidos. Usa <code>--points-file puntos.json</code> '
                      'al crear otro juego para reutilizar los IDs. Las evidencias se quedan en este proyecto.</small></div>'])
    for row in rows:
        attr = " ".join(f'data-{k}="{e(row[v])}"' for k, v in (
            ("point", "id"), ("state", "estado"), ("area", "area"), ("source", "cobertura")))
        links = ", ".join(f'<a href="#test-{e(k)}">{e(k)}</a>' for k in row["criterios"])
        parts.extend([f'<details {attr}><summary>{e(row["id"])} · {e(row["titulo"])}'
                      f' <span>· {e(row["estado"])} · {e(row["area"])}</span></summary>',
                      f'<p>{e(row["tipo"])} · Origen {e(row["origen"])} · Cobertura {e(row["cobertura"])}'
                      f' · Referencia {e(row["skill"] or "sin asignar")} · Ficha local incluida '
                      + ("sí" if row["guia"] else "no") + '</p>'])
        if row.get("ref"):
            ref = e(row["ref"])
            parts.append(f'<p><a href="#ref-{ref}">{ref}</a> · {e(row["descripcion"])}</p>')
        if row["nota"]:
            parts.append("<p>Guía · " + e(row["nota"]) + "</p>")
        if row["estado"] != "excluido":
            parts.append(f'<p>Prueba sugerida · {e(row["prueba"])}</p>')
            parts.append(f'<p>Criterios · {links or "Falta vincular un criterio al plan."}</p>')
            for evidence in row["evidencia"]:
                parts.append("<p>Evidencia · " + e(evidence) + "</p>")
        parts.append("</details>")
    extras = data["sugeridos"]
    if extras:
        parts.append(f'<details class="extras"><summary>{len(extras)} sugerencias fuera del alcance</summary>'
                     '<p>Son opcionales y no afectan al resultado. Revisa si encajan antes de incluirlas.</p><ul>')
        parts.extend("<li>" + e(" · ".join((x["id"], x["titulo"], x["area"]))) + "</li>" for x in extras)
        parts.append("</ul></details>")
    if rows:
        parts.append('<script type="text/javascript">' + SCRIPT + '</script>')
    return "\n".join(parts) + "</section>"


def _scene_warnings(plan):
    """Los centros fuera del suelo pueden ser intencionales. No bloquean ni activan correcciones."""
    env = plan.get("environment") or {}
    world = env.get("world")
    if not world:
        return []
    width, depth = world["size"]
    centers = [(f"Sendero {n}", points) for n, points in enumerate(env.get("paths", []), 1)]
    centers.extend((f"Farol {n}", [pos]) for n, pos in enumerate(env.get("lamps", []), 1))
    for model in plan.get("models") or []:
        origin = model["at"]
        centers.append((model["id"], [[a+b for a, b in zip(origin, part["at"])] for part in model["parts"]]))
    centers.extend((x["id"], [x["at"]]) for x in (plan.get("artstage") or {}).get("meshes", []))
    return [name + " · Revisa los centros fuera del terreno en el plano XZ."
            for name, points in centers if any(2*abs(x) > width or 2*abs(z) > depth for x, _, z in points)]


def visual_audit(state):
    """Referencias de arte, medidas locales y observaciones de Studio, sin llamar a IA ni puntuar dos veces."""
    plan = state.get("plan") or {}
    build, qa, ui = (state.get(k) or {} for k in ("build", "studio", "ui"))
    env = plan.get("environment") or {}
    models = build.get("models") or {}
    alerts = _scene_warnings(plan)
    for item in models.get("items", []):
        for source in (item, item.get("preview", {}), item.get("blender", {})):
            alerts.extend(item["id"] + " · " + w for w in source.get("warnings", []))
    views = {}
    for case, rows in [("inicio", qa.get("captures", {})), *qa.get("interactions", {}).items()]:
        for profile, row in rows.items():
            layout = row.get("layout", {})
            menu = row.get("menu", False)
            visual = row.get("visual", {})
            views[case + " · " + profile] = dict(
                composition=visual.get("status", "pending"), contrast=visual.get("metrics", {}).get("luma_span"),
                gui=layout.get("status", "unavailable"), menu=menu,
                occupancy=layout.get("metrics", {}).get("coverage_pct"),
                findings=visual.get("findings", []) + studio28.layout_errors(layout, menu))
    return dict(systems=sorted(env), generated="environment" in build.get("workshops", {}),
                models_planned=len(plan.get("models") or []), models_inspected=len(models.get("items", [])),
                meshes_planned=len((plan.get("artstage") or {}).get("meshes", [])),
                estimate=ui.get("technical_score"), alerts=alerts, views=views)


def visual_html(data):
    parts = ['<h2>Revisión visual</h2><details><summary>Escenario, modelos, interfaz y composición</summary>']
    if data["systems"]:
        stage = "Generador compilado" if data["generated"] else "Generación pendiente"
        parts.append(f'<p>{stage} · {escape(", ".join(data["systems"]))}</p>')
    parts.append(f'<p>Modelos con inspección local · {data["models_inspected"]}/{data["models_planned"]}. '
                 f'Mallas externas previstas · {data["meshes_planned"]}. Confirma la escala y los materiales en Studio.</p>')
    if data["estimate"] is not None:
        parts.append(f'<p>Puntuación técnica de la interfaz estimada · {escape(str(data["estimate"]))}</p>')
    parts.extend("<p>" + escape(note) + "</p>" for note in data["alerts"])
    if not data["views"]:
        parts.append("<p>Faltan las capturas de Studio. Comprueba la ruta, el encuadre y el HUD al jugar.</p>")
    else:
        parts.append("<p>El contraste se mide en la miniatura completa. La ocupación corresponde a los "
                     "elementos visibles de PlayerGui. Comprueba también el texto y los controles en un teléfono.</p>")
    for name, row in data["views"].items():
        desc = [name, "Captura " + row["composition"], "PlayerGui " + row["gui"]]
        if row["contrast"] is not None:
            desc.append(f'Rango de luminancia {row["contrast"]}')
        if row["occupancy"] is not None:
            desc.append(("Menú" if row["menu"] else "HUD") + f' ≈ {row["occupancy"]} %')
        parts.append("<p>" + escape(" · ".join(desc)) + "</p>")
        parts.extend("<p>" + escape(note) + "</p>" for note in row["findings"])
    parts.append("</details>")
    return "\n".join(parts)
