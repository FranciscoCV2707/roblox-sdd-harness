"""Cuaderno de entrega local. Los únicos enlaces son nombres fijos del paquete."""
from html import escape
from pathlib import Path

from . import toolchain as tc

NAV = {"Informe.html": "Entrega", "Licencias.html": "Licencias",
       "Monetizacion.html": "Monetización", "Pendientes.html": "Pendientes"}

GAMES = {
    "restaurant": ("Restaurante", "Carrito de aguas frescas", "grupos",
                   "Organiza las mesas, toma pedidos y cobra las cuentas antes de que se acabe el turno.",
                   ("Abre Mesas con V o Y en el mando. Arrastra un grupo a una mesa libre. "
                    "También puedes seleccionar el grupo y después la mesa.",
                    "Camina hasta la mesa y toma la orden. Enciende la cocina del mismo número.",
                    "Sirve el plato y vuelve a cobrar cuando terminen. Si pierdes tres grupos, acaba el turno.")),
    "tycoon": ("Centro de datos", "Refrigerador de precisión", "racks",
               "Convierte dos racks en un centro de datos y evita que el calor detenga la producción.",
               ("Instala los dos primeros racks a 10 créditos por unidad.",
                "Enfría los racks calientes. Contrata al técnico cuando tengas 20 créditos.",
                "Invierte 30 créditos en la ampliación y completa el resto de los racks.")),
    "horror": ("Terror", "Bomba de salmuera", "objetivos",
               "Busca los fusibles y devuelve la energía al recinto antes de que te encuentre el perseguidor.",
               ("Recorre el perímetro y recoge los tres fusibles. El equipo comparte las piezas.",
                "Usa los tabiques para ocultarte y conserva tus vidas. Activa el panel con los tres fusibles.",
                "Cruza la salida antes de que se agote el tiempo.")),
}

CSS = """
*{box-sizing:border-box}html{background:#f4f4ef;color:#172d38;font:16px/1.52 "Segoe UI",system-ui,sans-serif}
body{max-width:1140px;margin:auto;padding:0 30px 36px}h1,h2,h3,p,ul,ol,dl,figure{margin:0}
a{color:#15634e;text-underline-offset:4px}a:focus-visible,summary:focus-visible,audio:focus-visible{
outline:3px solid #008579;outline-offset:4px}a:hover{text-decoration:underline}
.top,.brand,nav,.row,.primary,footer,.go{display:flex;align-items:center;gap:12px}
.top,footer{justify-content:space-between}.top{padding:24px 0}.brand{font-weight:760;letter-spacing:-.04em;font-size:19px}
nav{flex-wrap:wrap;gap:4px}nav a{color:#47616a;text-decoration:none;font-weight:600;font-size:14px;padding:10px 15px;border-radius:10px}
nav a[aria-current]{color:#173e36;background:#d8ebe1}
.cover{background:#142f37;color:#fbf9ef;border-radius:24px;display:grid;grid-template-columns:1.4fr 1fr;align-items:center;overflow:hidden}
.restaurant{--mark:#ffbf80}.tycoon{--mark:#7de3e9;background:#132842}.horror{--mark:#ffb18d;background:#1c2432}
.copy{padding:40px 0 40px 44px;min-width:0}.poster{width:100%;max-height:338px}
.roll,.eyebrow,dt,th,.node{font:700 12px/1.4 ui-monospace,Consolas,monospace;letter-spacing:.08em;text-transform:uppercase}
.roll{color:var(--mark,#c6eee6)}.copy p{max-width:49ch;color:#e0eaea}
h1{font-size:clamp(2rem,4vw,3.5rem);line-height:1.04;letter-spacing:-.048em;margin:13px 0 17px;text-wrap:balance}
.primary{margin-top:23px;flex-wrap:wrap}.go{padding:12px 18px;background:var(--mark,#c6eee6);color:#142934;
text-decoration:none;font-size:15px;font-weight:700;border-radius:10px}.go:hover{filter:brightness(1.06);text-decoration:none}
.light{color:white;font-size:14px;padding:9px 5px}
.meta,.grid,.gallery{display:grid;gap:18px}.meta{grid-template-columns:repeat(4,1fr);padding:25px 16px;border-bottom:1px solid #ccdad6;gap:0}
.meta>div+div{padding-left:24px;border-left:1px solid #ccdad6}
dt,.eyebrow{color:#52686e}dd{font-size:18px;font-weight:650;line-height:1.25;letter-spacing:-.025em;margin:6px 0 0}
.grid{grid-template-columns:1.08fr 1fr;align-items:start;margin-top:24px}.stack{display:grid;gap:18px}
.grid>*,.stack>*{min-width:0}
section{padding:24px 26px;border:1px solid #dce1dc;background:#fff;border-radius:17px}
h2{font-size:22px;letter-spacing:-.035em;line-height:1.24;margin-bottom:14px}
section p,li{color:#405a65}section>*+*{margin-top:14px}
section p,li,td{font-size:15px}strong{color:#163238}
ol,ul{padding:0;list-style:none}li{display:flex;gap:12px;align-items:baseline}
li+li{margin-top:13px}li:before{content:"";background:#538774;border-radius:50%;width:7px;height:7px;flex:none}
ol{counter-reset:n}ol li:before{counter-increment:n;content:counter(n,decimal-leading-zero);color:#175446;background:#e4f3ed;
font:bold 13px/30px ui-monospace,monospace;width:30px;text-align:center;border-radius:9px}
.note{background:#fff1d8;border:1px solid #e8cba5}.note li:before{background:#9c5112}
.note p,.note li,.note h2{color:#643a16}
kbd,code{font:600 13px/1.4 ui-monospace,Consolas,monospace}kbd{display:inline-block;background:#f0f4f4;
border:1px solid #c8d5d5;border-bottom-width:2px;border-radius:5px;padding:2px 6px;min-width:25px;text-align:center}
table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:10px 4px 10px 0;vertical-align:top}
th{color:#52686e;letter-spacing:.03em}td{border-top:1px solid #e0e7e5}
tr:last-child td{padding-bottom:0}.row{flex-wrap:wrap;font-size:14px}summary{cursor:pointer;font-weight:650;color:#165c50}
meter{width:100%;accent-color:#20775b}details>p{margin:9px 0;font-size:14px}audio{display:block;width:100%;margin-top:16px}
.gallery{grid-template-columns:repeat(3,1fr);gap:8px}.gallery img{width:100%;border-radius:9px;display:block}
footer{margin-top:26px;color:#536972;font-size:13px}footer code{font-size:12px}
body,table{overflow-wrap:anywhere}.skip{position:fixed;top:-120px}.skip:focus{top:4px;background:white;z-index:1}
@media(max-width:800px){body{padding:0 16px 24px}.top{align-items:start;flex-direction:column;padding:16px 0}
.grid{grid-template-columns:1fr}.copy{padding:28px 0 28px 26px}.meta>div+div{padding-left:14px}
.meta{padding:20px 0}dd{font-size:16px}nav a{padding:9px;font-size:13px}}
@media(max-width:620px){.cover{grid-template-columns:1fr;border-radius:18px}.copy{padding:22px 20px 8px}.poster{height:164px}
p,li{font-size:14px}.top{gap:10px}section{padding:20px 17px}.meta{grid-template-columns:1fr 1fr;gap:18px 0}
.meta>div:nth-child(3){padding:0;border:0}nav{display:grid;grid-template-columns:1fr 1fr;width:100%;gap:4px}
nav a{text-align:center;font-size:14px}footer{display:block}.primary{margin-top:18px}.grid{margin-top:16px}
th,td{font-size:13px}td{padding-right:6px}.go{padding:12px}}
@media print{nav,.primary,.poster,.skip,audio{display:none}.cover,.grid,.stack{display:block}
section{break-inside:avoid;margin:16px 0}.copy{padding:10px}body{padding:0}.cover,.cover p,.roll{background:white;color:#111}}
"""

BRAND = """<svg width="32" height="35" viewBox="0 0 32 35" aria-hidden="true">
<path fill="#1e6b59" d="M1 9 16 0l15 9-15 9z"/><path fill="#97cabb" d="M1 12l14 8v15L1 26z"/>
<path fill="#1c3543" d="m31 12-14 8v15l14-9z"/></svg>"""

# Ilustraciones editoriales. No dependen de fuentes, servidores, marcas ni capturas de Studio.
def _restaurant():
    shade = ""
    for i in range(9):
        color = "#eb694e" if i % 2 == 0 else "#ffedc4"
        shade += f'<path fill="{color}" d="M{90+26*i} 67h26l7 40v7a13 13 0 0 1-26 0v-7z"/>'
    return f"""<circle cx="222" cy="149" r="130" fill="#305759"/>
    <ellipse cx="221" cy="259" rx="162" ry="16" fill="#0f2029"/>
    <path stroke="#ddaa60" stroke-width="7" d="M121 85v116M305 85v116"/>
    <path d="M108 175h202v66H108z" fill="#5bafa0"/><path d="M310 175h13v66h-13z" fill="#247561"/>
    <path d="M119 222h178M119 190h178" stroke="#37766f" stroke-width="3"/>
    <path d="M181 164v-21q0-7 8-7h29q8 0 8 7v21z" fill="#ffab45"/>
    <path d="M194 136v-5h20v5" fill="none" stroke="#ffe2a4" stroke-width="5"/>
    <path d="M149 171q-17-29 0-40M148 165q-21-4-18-28 16 1 18 28M149 165q22-8 20-26-18 1-20 26" fill="#69bc7c"/>
    <path d="M250 147h33l-4 21h-26z" fill="#ffcf82"/><path d="M253 149q-7-20 3-15t5-13M272 146q-8-12 2-19" stroke="#cae7dc" fill="none" stroke-width="3"/>
    <rect x="96" y="166" width="236" height="13" rx="4" fill="#ffe5b4"/>
    <path d="M84 67h242l12 40H95z" fill="#88352d"/>{shade}
    <path d="M96 106h235" stroke="#713524" stroke-opacity=".35" stroke-width="3"/>
    <path stroke="#f7cb83" stroke-width="4" fill="none" d="M186 213h49m-45 0a20 20 0 0 1 40 0m-20-20v-6"/>
    <g fill="#ffcc77" stroke="#182e35" stroke-width="9"><circle cx="143" cy="240" r="19"/>
    <circle cx="284" cy="240" r="19"/></g>
    <path d="M62 120v25m-12-13h24m281 37v17m-9-9h17m-56-136v12m-6-6h12" stroke="#f7d99b" stroke-width="3"/>"""


def _tycoon():
    body = '<circle cx="213" cy="148" r="130" fill="#203e5b"/>'
    body += '<path fill="#24506c" d="m44 204 167-74 169 74-169 74z"/>'
    for x, y in ((133, 97), (225, 64), (194, 136)):
        body += f"""<g transform="translate({x} {y})"><path fill="#132137" d="M0 0h69v112H0z"/>
        <path fill="#5996ab" d="M0 0l48-21 69 0-48 21z"/><path fill="#305e7f" d="M69 0l48-21V91l-48 21z"/>
        <path d="M78 9l28-12M78 16l28-12M78 23l28-12" stroke="#102b44" stroke-width="3"/>"""
        for i in range(6):
            light = "#f3b351" if i == 4 else "#66ebdb"
            body += f"""<rect x="6" y="{6+i*17}" width="57" height="14" rx="2" fill="#254562"/>
            <rect x="13" y="{11+i*17}" width="7" height="4" fill="{light}"/>
            <path stroke="#89baca" stroke-width="2" d="M33 {13+i*17}h23"/>"""
        body += "</g>"
    return body + """<path d="M94 181h-44m37 10h-12m245-45h47v45h-19m-174 47h-68l-18-18"
    fill="none" stroke="#79e2d6" stroke-width="3"/><g fill="#ffbf55"><circle cx="47" cy="181" r="5"/>
    <circle cx="344" cy="191" r="5"/><circle cx="85" cy="217" r="5"/></g>"""


def _horror():
    return """<circle cx="222" cy="150" r="131" fill="#3f5a60"/>
    <path fill="#263949" d="m89 181 66-81 76 73 66-84 57 76-27 62H99z"/>
    <circle cx="282" cy="77" r="29" fill="#ffb991"/>
    <path fill="#152432" d="m32 245 57-37 50-3 183 2 73 38z"/>
    <path fill="#101b2a" d="M134 221V112h169v109z"/><path fill="#597267" d="M120 112v-9h195v9z"/>
    <path fill="#365060" d="M140 121h65v97h-65zm96 0h61v97h-61z"/>
    <path stroke="#172d37" stroke-width="4" d="M151 137h42m-42 8h42m-42 8h42m58-16h34m-34 8h34m-34 8h34"/>
    <path fill="#ed9163" d="M213 222v-99h10v99l69 49H147z"/>
    <path d="M208 92h20v10h-20zM66 188h12v7H66zm285-22h15v7h-15z" fill="#ffcea2"/>
    <path fill="#0f1823" d="m64 230 36-36-38 20-20-14zm243-16 26-36 7 37 28-10-9 28z"/>
    <path stroke="#739386" d="M162 95V58h-17V29M58 172H38m272-39h65m-13 10h28M65 143h46" fill="none" stroke-width="4"/>
    <path fill="#181d2e" d="m124 246 32-6 10-31 12 28 37 6 23-8 26 13-18 7-47-8-41 8z"/>"""


def _art(kind):
    draw = {"restaurant": _restaurant, "tycoon": _tycoon, "horror": _horror}[kind]
    return '<svg class="poster" aria-hidden="true" viewBox="0 0 420 300">'+draw()+'</svg>'


def _txt(value):
    return escape(str(value)) if value is not None and value != "" else "—"


def _series(rows, tag="ul", empty="Sin registros."):
    if not rows:
        return f"<p>{_txt(empty)}</p>"
    return f"<{tag}>" + "".join(f"<li><span>{_txt(v)}</span></li>" for v in rows) + f"</{tag}>"


def _table(fields, rows):
    headers = "".join(f'<th scope="col">{_txt(k)}</th>' for k in fields)
    body = "".join("<tr>" + "".join(f"<td>{_txt(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>"


def _section(title, body, note=False):
    return f'<section class="{"note" if note else "info"}"><h2>{_txt(title)}</h2>{body}</section>'


def _grid(left, right):
    return f'<div class="grid"><div class="stack">{left}</div><div class="stack">{right}</div></div>'


def _present(out, name):
    path = out / name
    return path.is_file() and path.resolve().is_relative_to(out.resolve())


def _download(out, names):
    files = [f'<a href="{name}" download>{_txt(name)}</a>' for name in names if _present(out, name)]
    return '<div class="row">' + "".join(files) + '</div>' if files else ""


def _report(out, kind, spec, result):
    launch = ("En Windows también puedes ejecutar <code>ABRIR-JUEGO.cmd</code> desde la carpeta extraída."
              if _present(out, "ABRIR-JUEGO.cmd") else "")
    left = _section("Tu primera partida",
                    "<p>Extrae el paquete. Abre <code>game.rbxlx</code> en Roblox Studio y pulsa "
                    f"<strong>Jugar</strong>. {launch}</p>" + _series(GAMES[kind][4], "ol"))
    test = result.get("rules")
    rows = [("Scripts en el lugar", result.get("scripts")),
            ("Tipos Luau", "Verificados" if result.get("typechecked") is True else "Sin verificar"),
            ("Reglas locales", "Superadas" if str(test).startswith("ok - venue") else "Sin confirmar")]
    evidence = (f"<details><summary>Registro de reglas</summary><p><code>{_txt(test)}</code></p></details>"
                if test else "")
    left += _section("Verificación local", _table(("Prueba", "Resultado"), rows) + evidence
                     + "<p>Las pruebas locales comprueban las reglas. Revisa también los controles, "
                     "la cámara y la legibilidad al jugar.</p>")
    resources = result.get("resources") or {}
    metrics = [("Núcleos lógicos", "cores"), ("RAM libre (MiB)", "free_ram_mib"),
               ("VRAM libre (MiB)", "free_vram_mib"), ("Disco libre (MiB)", "free_disk_mib")]
    measured = [(name, resources[key]) for name, key in metrics if type(resources.get(key)) in (float, int)]
    if measured:
        left += _section("Equipo de compilación", _table(("Recurso", "Medición"), measured))
    right = _section("Controles", """<table><thead><tr><th scope="col">Entrada</th><th scope="col">Acción</th></tr></thead>
    <tbody><tr><td><kbd>E</kbd> o <kbd>R1</kbd> en mando</td><td>Interactuar cerca del objeto</td></tr>
    <tr><td><kbd>C</kbd> o <kbd>R3</kbd> en mando</td><td>Alternar primera y tercera persona</td></tr>
    <tr><td><kbd>M</kbd> o cruceta arriba</td><td>Abrir el menú</td></tr>
    <tr><td>Pantalla táctil</td><td>Tocar los avisos y botones</td></tr></tbody></table>""")
    audio = result.get("audio") or {}
    state = ("La partida queda en silencio hasta autorizar e instalar los IDs de audio."
             if audio.get("silent", True) else "Prueba la mezcla en Studio con los IDs configurados.")
    preview = ('<audio controls preload="none" aria-label="Escuchar mezcla local" src="audio/preview.wav">'
               '<a href="audio/preview.wav">Escuchar mezcla local</a></audio>'
               if _present(out, "audio/preview.wav") else "")
    right += _section("Banda sonora", f"<p>{state}</p>{preview}")
    config = _download(out, ("design.json", "contract.json", "config.json"))
    if config:
        right += _section("Archivos de diseño", config)
    return _grid(left, right)


def _rights(out, kind, result):
    art, audio = result.get("art") or {}, result.get("audio") or {}
    name = GAMES[kind][1]
    material = ", ".join(map(str, art.get("materials") or [])) or "Sin registro"
    views = [f"art/view{i}.png" for i in range(3) if _present(out, f"art/view{i}.png")]
    gallery = ""
    if views:
        links = "".join(f'<a href="{path}"><img src="{path}" alt="{name}, vista {i}"></a>'
                        for i, path in enumerate(views, 1))
        gallery = f'<div class="gallery">{links}</div><p>Vistas del modelo en Blender. Revisa su aspecto dentro de Studio.</p>'
    left = _section(name, _table(("Modelo", "Información"), (
        ("Piezas instaladas", art.get("pieces")), ("Materiales", material),
        ("Origen", "Geometría local" if art.get("origin") == "local" else "Por revisar")))
        + gallery + _download(out, ("art/Set.rbxmx", "art/shape.json")))
    left += _section("Créditos de audio",
                     _table(("Registro", "Valor"), (("Pieza", audio.get("id")), ("Toma", audio.get("take")),
                         ("Sonido en el juego", "Pendiente de IDs" if audio.get("silent", True) else "IDs instalados")))
                     + _series(audio.get("credits"), empty="Sin créditos registrados. Comprueba la autoría antes de distribuir."))
    left += _download(out, ("audio/credits.json",))
    right = _section("Antes de publicar", _series((
        "Relaciona cada modelo, sonido, fuente y textura con su autor y su permiso de uso comercial.",
        "Conserva los avisos y las atribuciones de las bibliotecas utilizadas.",
        "Confirma que la experiencia tiene permiso para usar cada ID de Roblox. Prueba la carga con otra cuenta autorizada.",
        "Comprueba los derechos sobre los recursos que agregues después de exportar."), "ol"))
    right += _section("Alcance de esta revisión", "<p>Este inventario resume archivos locales. "
                      "La autoría y las condiciones de distribución requieren evidencia independiente.</p>", True)
    return _grid(left, right)


def _commerce(result):
    store = result.get("store") or {}
    offers = []
    for key, label in (("products", "Producto"), ("passes", "Pase")):
        for item in store.get(key) or []:
            offers.append((item.get("label") or item.get("key"), label, item.get("id") or "Ensayo"))
    left = _section("Catálogo", _table(("Nombre", "Tipo", "ID"), offers)
                    if offers else "<p>Esta entrega no incluye ofertas en el informe.</p>")
    left += _section("Prueba sin cobros", _series((
        "Completa una ronda sin comprar y guarda el resultado.",
        "Si la partida tiene tienda, abre Menú y Apoyo en Studio. Verifica que indique ensayo antes de probar una oferta.",
        "Comprueba que el título o cosmético se puede equipar y quitar sin alterar el progreso.",
        "Comprueba también los reintentos de recibos y la reconexión en una experiencia de prueba autorizada."), "ol"))
    right = ""
    balance = result.get("balance") or {}
    labels = {"fast":"Rápido", "regular":"Regular", "careful":"Cauteloso", "distracted":"Distraído"}
    for game in balance.get("results") or []:
        data = game.get("profiles") or [game]
        rows = []
        for row in data:
            name = row.get("profile", row.get("kind"))
            rows.append((labels.get(name, name), row.get("sessions"), row.get("wins"), row.get("losses")))
        sessions, wins = game.get("sessions"), game.get("wins")
        summary = ""
        if type(sessions) is int and type(wins) is int and sessions > 0 and 0 <= wins <= sessions:
            summary = (f"<p><strong>{wins} de {sessions}</strong> sesiones completadas con éxito.</p>"
                       f'<meter aria-label="Victorias" min="0" max="{sessions}" value="{wins}"></meter>')
        if game.get("median_seconds") is not None:
            summary += f'<p>Duración mediana de {_txt(game["median_seconds"])} segundos.</p>'
        right += _section("Balance simulado", summary + _table(("Perfil", "Sesiones", "Ganadas", "Perdidas"), rows)
                          + "<p>Las sesiones son simulaciones. Para estimar retención e ingresos hacen falta datos reales.</p>")
    right += _section("Control de ventas", "<p>Verifica el universo de destino, la propiedad del catálogo, "
                      "los precios regionales y la entrega de cada recompensa. La decisión de activar las ventas "
                      "corresponde al titular de la experiencia.</p>", True)
    return _grid(left, right)


def _next(result):
    contract = result.get("contract") or {}
    warnings = list(result.get("warnings") or [])
    warnings.extend(t["requirement"] for t in contract.get("tasks") or [] if t.get("requirement"))
    tests = [t.get("test") for t in contract.get("acceptance") or [] if t.get("test")]
    items = result.get("commercial_blockers") or []
    left = _section("Por resolver en el diseño", _series(warnings, empty="Sin avisos registrados."), bool(warnings))
    left += _section("Qué comprobar al jugar", _series(tests, "ol", "Sin recorrido específico registrado."))
    right = _section("Revisión comercial", _series(items, empty="Sin bloqueos registrados. Confirma los permisos antes de publicar."), bool(items))
    reach = result.get("reach") or {}
    if reach.get("pending"):
        right += _section("Público de destino", _series(reach["pending"]))
    right += _section("Última revisión", _series((
        "Termina la ronda y prueba también una derrota. Comprueba el reinicio.",
        "Si hay cooperación, entra con dos clientes y comprueba las acciones simultáneas.",
        "Prueba los controles táctiles, el mando y el equipo más lento que vayas a admitir.",
        "Conserva las evidencias de esta compilación. Si modificas el juego, repite las pruebas afectadas.")))
    return _grid(left, right)


def pages(out: Path, spec: dict, result: dict):
    """Generar páginas reproducibles del paquete, incluso si faltan medios opcionales."""
    kind = spec.get("venue") or result.get("venue") or "restaurant"
    genre, _, unit, intro, _ = GAMES[kind]
    title = _txt(spec.get("title") or genre)
    number = spec.get("players")
    seats = "Individual" if number == 1 else f"Hasta {_txt(number)}" if number else "Sin datos"
    studio = {"pending": "Pendiente", "observed": "Recorrido observado", "failed": "Falló la prueba"}
    if spec.get('target') == 1:
        unit = unit.rstrip('s')
    facts = (("Jugadores", seats), ("Meta", f'{spec.get("target")} {unit}' if spec.get("target") else None),
             ("Studio", studio.get(result.get("studio"), "Sin verificar")),
             ("Ventas", "Desactivadas" if result.get("sales") is False else "Por verificar"))
    meta = "".join(f"<div><dt>{k}</dt><dd>{_txt(v)}</dd></div>" for k, v in facts)
    launch = ('<a class="go" download href="game.rbxlx">Guardar game.rbxlx <span aria-hidden="true">↓</span></a>'
              if _present(out, "game.rbxlx") else "")
    sections = (
        (intro, _report(out, kind, spec, result)),
        ("Revisa la procedencia de los recursos y los permisos de uso dentro del juego.", _rights(out, kind, result)),
        ("Comprueba las recompensas y el equilibrio del juego antes de habilitar compras.", _commerce(result)),
        ("Resuelve los avisos del diseño y comprueba la partida antes de publicarla.", _next(result)))
    for i, (name, label) in enumerate(NAV.items()):
        summary, content = sections[i]
        nav = ""
        for file, text in NAV.items():
            current = ' aria-current="page"' if file == name else ""
            nav += f'<a href="{file}"{current}>{text}</a>'
        head = _txt(genre) if i == 0 else title
        heading = title if i == 0 else label
        actions = (launch + '<a class="light" href="Pendientes.html">Revisar pendientes →</a>'
                   if i == 0 else '<a class="light" href="Informe.html">← Volver a la entrega</a>')
        document = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:; media-src 'self' file:; base-uri 'none'; form-action 'none'">
<title>{label} · {title}</title><style>{CSS}</style></head>
<body><a class="skip" href="#contenido">Saltar al contenido</a>
<header class="top"><div class="brand">{BRAND}Roblox SDD Harness</div><nav aria-label="Entrega">{nav}</nav></header>
<main id="contenido"><div class="cover {kind}"><div class="copy"><div class="roll">{head}</div>
<h1>{heading}</h1><p>{summary}</p><div class="primary">{actions}</div></div>{_art(kind)}</div>
<dl class="meta">{meta}</dl>{content}</main>
<footer><span>Harness {_txt(result.get("version"))} · Entrega local</span>
<details><summary>Huella del lugar</summary><code>{_txt(result.get("place_sha256"))}</code></details></footer>
</body></html>
"""
        tc.write(out / name, document.encode("utf-8"))
    return list(NAV)
