"""Selección local de requisitos. Una coincidencia no equivale a evidencia."""
from collections import Counter
import re

from . import design27, gameplan as gp, skill_router, variants16 as v

# Cada grupo sugiere ocho puntos. Solo las señales específicas de acción añaden
# requisitos y únicamente con --auto-coverage y sin una selección explícita.
GROUPS = (
    (r"restaurantes?|restaurants?|meseros?|comandas?|camareros?", "33.01"),
    (r"tycoons?|cadena de produccion|fabricas? automatizadas?", "33.09"),
    (r"educativ[oa]s?|aprendizaje|aprender|ensenar|linux essentials|educational", "33.17"),
    (r"escuadrones?|escuadras?|brigadas?|auto ?battlers?|combate automatico|squads?", "34.01"),
    (r"defensa de torres|tower defense", "34.09"),
    (r"combate cuerpo a cuerpo|melee|shooter|juego de disparos", "34.17"),
    (r"obby|parkour|plataformas moviles", "35.01"),
    (r"carreras de (?:coches|autos|vehiculos)|racing|karting", "35.09"),
    (r"puzzles?|acertijos|escape room", "35.17"),
    (r"rpg|juego de rol|mazmorras?", "36.01"),
    (r"survival|supervivencia", "36.09"),
    (r"mascotas?|pets?|coleccion de criaturas", "36.17"),
)
HUD = "03.03 17.01 17.02 17.03 17.06 17.09 18.08 18.09 18.10 18.11 18.13 18.14 18.16 18.22"
RULES = (
    (r"simulador de restaurantes?|gestionar (?:un |el )?restaurante|restaurant simulator", "33.01 33.02 33.04 33.06"),
    (r"(?:sentar|acomodar|asignar) (?:a )?(?:los )?(?:grupos|clientes|comensales|mesas)|reservar mesas?", "33.02 19.21"),
    (r"(?:filas?|colas?) de (?:clientes|npcs?|comensales)", "19.20"),
    (r"paciencia de (?:los )?(?:clientes|comensales)|clientes impacientes", "33.03"),
    (r"comandas?|tomar (?:el |los )?pedidos?", "33.04"),
    (r"preparar (?:los )?(?:platos|platillos)|estaciones de cocina|cocineros?", "33.05"),
    (r"servir (?:los )?(?:platos|platillos|mesas)|entregar pedidos", "33.06"),
    (r"limpiar (?:las )?mesas|lavar (?:los )?platos", "33.07"),
    (r"(?:cierre|resumen|fin) de turno", "33.08"),
    (r"tycoon|automatizar (?:una )?fabrica", "33.09 33.10"),
    (r"cintas transportadoras|bandas transportadoras", "33.11"),
    (r"cuellos? de botella", "33.13"),
    (r"juego educativo|linux essentials|ensenar a|aprender a", "33.17"),
    (r"terminal simulada|terminal de practica|simulador de terminal", "33.19"),
    (r"ejercicios? guiados?|practica guiada", "33.20"),
    (r"(?:respuestas|comandos|soluciones|rutas) (?:equivalentes|alternativ[ao]s)", "33.21"),
    (r"pistas graduales|ayuda contextual", "33.22"),
    (r"evaluar el aprendizaje|examen de practica", "33.23"),
    (r"repaso espaciado|repeticion espaciada", "33.24"),
    (r"escuadrones?|escuadras?|brigadas?|squads?", "34.01"),
    (r"cost[oe] (?:de |por )?(?:despliegue|soldado|unidad)|espacios por (?:unidad|soldado)", "34.02"),
    (r"formaciones? (?:de combate|militares?|de soldados|de unidades)", "34.03"),
    (r"combates? automaticos?|auto ?battlers?|auto ?battle", "34.07"),
    (r"(?:informe|resumen) de (?:batalla|combate)", "34.08"),
    (r"defensa de torres|tower defense", "34.09 34.10 34.11"),
    (r"combos? de combate|encadenar ataques", "34.20"),
    (r"obby|parkour", "35.01 35.06"),
    (r"fantasma de (?:carrera|record)", "35.16"),
    (r"mascotas?|pets?", "11.05"),
    (r"(?:incubar|abrir|abre|eclosionar) (?:los )?huevos?|hatch eggs?|adoptar mascotas", "36.17"),
    (r"equip(?:ar|a) (?:las )?(?:mascotas|criaturas)|companeros activos|equip pets?", "36.24"),
    (r"rarezas de (?:mascotas|criaturas)|variantes de mascotas", "36.22"),
    (r"rebirths?|renacimientos?|renacer", "20.08"),
    (r"misiones?|quests?", "05.09 05.11"),
    (r"tutorial interactivo", "05.03"),
    (r"dialogos? (?:con|de) (?:personajes|npcs?)", "05.20"),
    (r"hud|interfaz (?:adaptable|movil|tactil)|gui movil", "17.02 18.10"),
    (r"celular(?:es)?|smartphones?|telefonos?|movil(?:es)?|mobile|controles tactiles", "03.03 18.09"),
    (r"movimiento reducido|reduced motion", "18.13"),
    (r"texto (?:largo|variable)|frases largas", "18.22"),
    (r"puntos? de control|checkpoints?", "35.06"),
    (r"pathfinding|busqueda de caminos", "19.11"),
    (r"roles? (?:cooperativos?|de equipo)|elegir rol", "22.05"),
    (r"cooperativ[oa]|co op", "22.09"),
    (r"emparejamiento|matchmaking", "22.03"),
    (r"desempates?", "02.14"),
    (r"tiempo extra|prorroga", "02.13"),
    (r"chat de texto", "23.01 23.11"),
    (r"inventarios?|inventory", "21.01 21.05"),
    (r"autoguardado|guardado automatico|guardar (?:el )?progreso|autosave", "27.09"),
    (r"guardar al salir", "27.14"),
    (r"pruebas? (?:multijugador|con varios clientes)", "30.10"),
    (r"particulas|particle effects", "14.01"),
    (r"viento|banderines al viento", "12.18"),
    (r"iluminacion|lighting", "13.03"),
    (r"modelos? 3d", "09.23"),
    (r"materiales? pbr|texturas? pbr", "10.11"),
    (r"musica adaptativa|musica por capas", "15.04 15.07"),
)
MARK = re.compile(r"^\s*(?:[-*+]\s*)?(?:\[[ xX]\]\s*)?\[(\d\d\.\d\d)\](?!\()")
# Las comas y «ni» pueden continuar una lista excluida. Una inclusión explícita
# empieza otra cláusula aunque siga en la misma línea.
_SCOPE = re.compile(
    r"\b(?:(?P<omit>sin(?! (?:perder|eliminar|quitar))|excepto|evitar|excluir|excluye|nada de|"
    r"no(?! (?:jugador|perder))|without|exclude|excluding|neither|not|ni|nor)|"
    r"pero|but|en cambio|en su lugar|instead|(?:y |and )?con|with|solo|only|y si|and include)\b"
)
_INCLUDE = re.compile(r"^(?:si |incluye |agrega |anade |quiero |usar |activar |add |include |use )")


def clauses(text):
    """Fragmentos positivos sin unir palabras de cláusulas independientes."""
    for sentence in re.split(r"[.;!?\n\r]+", text):
        excluded = False
        for part in sentence.split(","):
            line = skill_router.normalize(part)
            if excluded and _INCLUDE.match(line):
                excluded = False
            start = 0
            for m in _SCOPE.finditer(line):
                if m["omit"]:
                    if not excluded and line[start:m.start()].strip():
                        yield line[start:m.start()].strip()
                    excluded = True
                elif excluded:
                    excluded = False
                    start = m.end()
            if not excluded and line[start:].strip():
                yield line[start:].strip()


def signals(raw, index, *, strengths=None):
    """Escanear una vez por frase, sin comparar 864 expresiones con cada línea."""
    chunks = list(clauses(raw.decode("utf-8-sig")))
    text = "\n".join(x for x in chunks if x)
    selected, suggested = set(), set()

    def has(expr):
        return re.search(r"\b(?:" + expr + r")\b", text)

    for pattern, ids in RULES:
        match = has(pattern)
        if match:
            selected.update(ids.split())
            if strengths is not None:
                for key in ids.split():
                    strengths[key] = max(strengths.get(key, 0), len(match[0].split()))
    for pattern, first in GROUPS:
        if has(pattern):
            suggested.update(k for k, x in index.items() if x["grupo"] == index[first]["grupo"])
    if has(r"mascotas?|pets?"):
        if has(r"huevos?|eggs?"):
            selected.add("36.17")
        if has(r"rarezas?|rarities|variantes"):
            selected.add("36.22")
    if has(r"restaurantes?|restaurants?|meseros?|comandas?"):
        for signal, k in ((r"mesas?", "33.02"), (r"paciencia", "33.03"), (r"cocina", "33.05"),
                          (r"limpieza", "33.07")):
            if has(signal):
                selected.add(k)
    if has(r"hud|interfaz|movil(?:es)?|celular(?:es)?|mobile|tactil"):
        suggested.update(HUD.split())
    # Los títulos de varias palabras fuera de las reglas son sugerencias.
    titles = {skill_router.normalize(x["titulo"]): k for k, x in index.items()}
    limit = max(len(t.split()) for t in titles)
    first_words = {t.split()[0] for t in titles if " " in t}
    for part in chunks:
        words = part.split()
        for i, word in enumerate(words):
            if word not in first_words:
                continue
            for n in range(2, min(limit, len(words)-i)+1):
                key = titles.get(" ".join(words[i:i+n]))
                if key:
                    suggested.add(key)
    return selected, suggested - selected


def parse(rows, index):
    result = set()
    for line in rows or []:
        v.require(isinstance(line, str), "Los IDs deben ser cadenas NN.NN.")
        for part in line.split(","):
            ends = part.strip().split("-")
            v.require(len(ends) in (1, 2) and all(k in index for k in ends) and ends[0] <= ends[-1],
                      "Punto o intervalo inválido · " + part[:60])
            if len(ends) == 1:
                result.add(ends[0])
            else:
                result.update(k for k in index if ends[0] <= k <= ends[1])
    return result


def selection(args, raw, index):
    refs, _ = design27.inventory(raw)
    explicit = parse(args.points, index)
    skip = parse(args.exclude_points, index)
    if args.points_file:
        data = design27.parse(design27.raw_file(args.points_file).decode("utf-8-sig"))
        keys = data.get("ids") if isinstance(data, dict) else data
        v.require(isinstance(keys, list) and 0 < len(keys) <= 864 and
                  all(isinstance(k, str) and k in index for k in keys), "Usa una lista de IDs o un JSON con ids.")
        explicit.update(keys)
    linked = {}
    for ref, line in refs.items():
        mark = MARK.match(line)
        if mark:
            k = mark[1]
            v.require(k in index, "ID desconocido en el diseño · " + k)
            explicit.add(k)
            if index[k]["descripcion"] in line:
                linked.setdefault(k, ref)
    v.require(not (explicit & skip), "No excluyas un ID explícito del diseño o selección.")
    matches, hints = signals(raw, index) if args.auto_coverage or args.auto_skills else (set(), set())
    picked = explicit or (matches - skip if args.auto_coverage else set())
    hints = (hints | matches) - picked - skip
    entries = {}
    for k in sorted(picked | skip):
        x = index[k]
        origin = "excluido" if k in skip else "explícito" if k in explicit else "automático"
        entries[k] = {field: x[field] for field in ("titulo", "descripcion", "area", "tipo", "skill",
                                                   "cobertura", "cobertura_revisada", "prueba", "consejo")}
        entries[k].update(origen=origin, ref=linked.get(k))
    return dict(entries=entries, suggested=[dict(id=k, titulo=index[k]["titulo"], area=index[k]["area"])
                                           for k in sorted(hints)], auto_skills=args.auto_skills,
                auto_coverage=args.auto_coverage)


def _ranges(keys):
    # Un filtro puede dejar huecos. Un intervalo continuo reincorporaría puntos descartados.
    chunks = []
    for key in sorted(keys):
        if not chunks or key[:2] != chunks[-1][-1][:2] or int(key[-2:]) != int(chunks[-1][-1][-2:]) + 1:
            chunks.append([key])
        else:
            chunks[-1].append(key)
    return ",".join(c[0] if len(c) == 1 else c[0]+"-"+c[-1] for c in chunks)


def groups(index):
    """Una línea por grupo. Los intervalos conservan la selección exacta."""
    rows = {}
    for k, x in index.items():
        rows.setdefault((x["area"], x["grupo"]), []).append(k)
    return [dict(ids=_ranges(keys), area=area, grupo=name, titulos=[index[k]["titulo"] for k in keys])
            for (area, name), keys in rows.items()]


def cli(args):
    from . import points30
    index = points30.index()
    ids = parse(args.points, index) if args.points else index.keys()
    query = skill_router.normalize(args.query).split()
    exact = set()
    if args.suggest:
        exact, extra = signals(args.suggest.encode(), index)
        ids = set(ids) & (exact | extra)
    result = []
    for k in sorted(ids):
        x = index[k]
        if args.area and int(k[:2]) != args.area or args.type and x["tipo"] != args.type:
            continue
        if args.coverage and x["cobertura"] != args.coverage:
            continue
        if query and not all(w in skill_router.normalize(" ".join([k, x["area"], x["grupo"], x["titulo"],
                                                                   x["descripcion"], x["skill"] or ""])) for w in query):
            continue
        label = ("automático" if k in exact else "sugerido") if args.suggest else "consulta"
        result.append(dict(x, seleccion=label))
    if args.groups:
        rows = groups({x["id"]: x for x in result})
        if args.json:
            print(gp.encode(dict(count=len(rows), groups=rows)), end="")
            return
        for x in rows:
            print(x["ids"], x["area"], "·", x["grupo"], *(["·", ", ".join(x["titulos"])] if args.detail else []))
        return
    counts = Counter(x["cobertura"] for x in result)
    if args.json:
        selected = [x["id"] for x in result if x["seleccion"] != "sugerido"]
        print(gp.encode(dict(count=len(result), counts=dict(counts), ids=selected, items=result)), end="")
    else:
        print(f'{len(result)} puntos · {counts["directa"]} directos · {counts["parcial"]} parciales · '
              f'{counts["sin skill"]} sin skill')
        for x in result:
            print(x["id"], x["titulo"], "·", x["seleccion"], "·", x["cobertura_revisada"], "·", x["skill"] or "guía local")
            if args.detail:
                print("  Requisito ·", x["descripcion"], "\n  Guía ·", x["consejo"], "\n  Prueba ·", x["prueba"])


def register(cmds):
    p = cmds.add_parser("points", help="Consultar los 864 requisitos y las pruebas propuestas, sin agentes.")
    p.add_argument("--query", default="")
    p.add_argument("--points", action="append", help="Lista o intervalo NN.NN-NN.NN.")
    p.add_argument("--area", type=int, choices=range(1, 37))
    p.add_argument("--type", choices=("Base", "Si aplica", "Género"))
    p.add_argument("--coverage", choices=("directa", "parcial", "sin skill"))
    p.add_argument("--suggest", help="Idea breve para previsualizar la selección local.")
    p.add_argument("--groups", action="store_true",
                   help="Listar los 108 grupos para elegir con --points en géneros que no se detectan.")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(handler=cli)
