"""Comprobar el vínculo entre idea, operación y prueba, sin inferencias remotas.

Es una defensa de coherencia léxica. La revisión independiente y las pruebas
siguen siendo obligatorias incluso cuando hay términos en común.
"""
import re

from . import design27, select30

GUIDE = """Vincula el ciclo principal del diseño a una tarea y un criterio con sus refs S originales.
Nombra la acción u objeto central con el vocabulario del diseño en el objetivo y en la prueba.
Indica qué hace el jugador y qué resultado observable cambia. Comprueba la acción con Luau,
una interacción de Studio o una prueba manual. Una etiqueta, el HUD o una pieza inicial
por sí solos no demuestran la mecánica, aunque sean los únicos puntos de la matriz.
"""


class Mismatch(ValueError):
    """Una propuesta incongruente requiere revisión local antes de gastar otro turno."""


# Sinónimos de acciones y objetos, nunca recetas de juegos ni requisitos nuevos.
_FAMILIES = (
    "pesca pescar pescador anzuelo cana pez peces picada carrete fishing fish angling",
    "mineria minar mineral mena pico extraer excavar mina mining mine ore pickaxe",
    "huevo incubar incubadora eclosionar mascota pet egg hatch hatching",
    "renacer renacimiento rebirth",
    "restaurante fonda mesero camarero comanda pedido comensal servir platillo restaurant waiter order",
    "cocinar cocina cocinero receta chef cooking cook recipe",
    "granja cultivo cultivar cosechar cosecha sembrar siembra semilla farm farming harvest crops",
    "combate combatir ataque atacar golpe golpear espada esgrima duelo dano sword combat fight melee",
    "disparo disparar tirador punteria bala proyectil shooter aim shooting shoot",
    "carrera correr piloto vuelta circuito meta conduccion conducir racing race lap driving",
    "brigada escuadron escuadra tropas tropa unidades soldado squad battler brigade",
    "trepar parkour obby plataforma obstaculo salto saltar checkpoint jumping obstacle",
    "rompecabezas puzzle acertijo resolver enigma solucion solve",
    "escondidas escondite esconder ocultarse ocultar esconderse escondido buscador hide seek hiding",
    "baile bailar coreografia ritmo dance dancing rhythm",
    "fabrica produccion producir automatizar tycoon conveyor factory production",
    "robo robar ladron atraco heist steal",
    "investigacion investigar detective pista sospechoso interrogatorio misterio mystery clue",
    "torre torreta defensa oleada tower turret wave",
    "batalla supervivencia sobrevivir superviviente battle royale survivor survival survive",
    "linux terminal comando shell lab consola",
)
_EQUIVALENT = {word: line.split()[0] for line in _FAMILIES for word in line.split()}
# Las coincidencias de plataforma y presentación nunca acreditan una acción del jugador.
_GENERIC = set("""
un una unas unos el la lo las los de del al se en para sus que mis sin con como sobre solo por donde dentro tienes necesitas ocupa necesita utiliza
muy igual tipo parecido basado inspirada inspirado principal idea objetivo accion mecanica ciclo central
quiero que sea pueda puedan puedas tenga tendra deben debera este esta cada crear crea crearme crearas
necesito me hacer haz hacerme hazme implementar funcionar funciona funcionamiento hacer programa proyecto
partida juego juegos videojuego genero simulador simulacion experiencia completa completo divertido entre
jugador jugadores jugar nivel niveles ganar perder todos multiplayer multijugador cooperativo online otros
tiene hay debe con son desde modo roblox estilo nuevo nueva puede usa usar para ser tener otro otra vez
mobile movil moviles celular celulares telefono telefonos tablet pc pantalla tactil controles teclado hud
gui interfaz menu dispositivos botones barra modelos textura mapa fondo color pantalla visual graficos
quiero simple relajante rapido version documento diseno maestro prompt resumen requisitos titulo nombre
the and for with from where about game play gameplay players player should want need must make create build
simulator design main feature loop goal core action idea concept this that your please using visual screen
""".split())
_EXPLICIT = re.compile(r"\b(?:mecanica (?:central|principal)|ciclo principal|bucle (?:principal|jugable)|"
                       r"core (?:loop|gameplay|mechanic)|main gameplay)\b")
_TOPIC = re.compile(r"\b(?:(?:juego|videojuego|simulador|simulacion) (?:de|sobre)|game about)\b")
_SECONDARY = re.compile(r"\b(?:con|para|with|where)\b")
_DECORATION = re.compile(r"\b(?:fondo|decoracion|adorno|solo visual|de ambientacion|background|scenery)\b")
_STATIC = re.compile(r"\b(?:icono|etiqueta|letrero|hud|menu|titulo|nombre|texto|logo|boton|cartel|imagen|"
                     r"button|label|screen|title|visible|display|aparece|muestra)\b")
_EFFECT = re.compile(r"\b(?:crea|genera|suma|aument\w*|otorg\w*|recib\w*|increment\w*|descuent\w*|reduce|cambi\w*|"
                     r"captur\w*|gan\w*|pierde|entreg\w*|anad\w*|registr\w*|guard\w*|desbloque\w*|"
                     r"consum\w*|sale|abre|cerrar|activa|termina|completa|venc\w*|destruy\w*|"
                     r"reward\w*|gain\w*|increas\w*|add\w*|catch\w*|caught|complet\w*|unlock\w*)\b")


def _words(text):
    for clause in select30.clauses(text):
        for word in clause.split():
            if word in _GENERIC or len(word) < 3 or not word.isalpha():
                continue
            if word not in _EQUIVALENT and word.endswith("s") and len(word) >= 5:
                if word[:-2] in _EQUIVALENT:
                    word = word[:-2]
                else:
                    word = word[:-1]
            yield _EQUIVALENT.get(word, word)


def _focus(refs, matrix):
    # Las referencias sintéticas de --points se añaden al final de inventory.
    # El título del proyecto y las fichas de una plantilla no definen su comportamiento.
    original = len(refs) - len((matrix or {}).get("extra", []))
    explicit, candidate, fallback = [], None, None
    for i, (ref, source) in enumerate(refs.items()):
        if i >= original:
            break
        if select30.MARK.match(source):
            continue
        for clause in select30.clauses(source):
            marked = _EXPLICIT.search(clause)
            subject = marked or _TOPIC.search(clause)
            if not subject and source.lstrip().startswith("#") and ":" not in source:
                continue
            text = clause[subject.end():] if subject else clause
            if _DECORATION.search(text) and not subject:
                continue
            # «Juego de alquimia con mascotas» sigue siendo un juego de alquimia.
            primary = _SECONDARY.split(text, maxsplit=1)[0] if subject else text
            terms = list(_words(primary)) or list(_words(text))
            if not terms:
                continue
            direct = next((x for x in terms if x in _EQUIVALENT), None)
            if marked:
                explicit.append((ref, {direct} if direct else set(terms[:5])))
            elif candidate is None and (direct or subject):
                candidate = ref, {direct} if direct else set(terms[:5])
            if fallback is None:
                fallback = ref, set(terms[:5])
    return explicit or ([candidate or fallback] if candidate or fallback else [])


def _matches(case, goal, anchors):
    # La portada y la etiqueta del género no cuentan. Tampoco una sonda de arranque.
    if case["mode"] == "studio" and case.get("probe") and not case.get("steps"):
        return False
    accept, test = case["accept"], case["test"]
    result = set(_words(accept))
    check = set(_words(test))
    if not (result & anchors or (goal & anchors and check & anchors)):
        return False
    if not ((goal | check) & anchors or (result & anchors and case.get("check"))):
        return False
    visible = " ".join(select30.clauses(accept))
    if _STATIC.search(visible) and not _EFFECT.search(visible):
        return False
    return bool(result - anchors or _EFFECT.search(visible))


def validate(refs, plan, matrix=None):
    """Guardar solo referencias y criterios, sin crear contenido ni certificar la ejecución."""
    entries = (matrix or {}).get("entries", {})
    kinds = {x["tipo"] for x in entries.values() if x["ref"]}
    scope = "genre" if "Género" in kinds else "general" if kinds else "off"
    focus = _focus(refs, matrix)
    if not focus:
        return dict(status="unspecified", refs=[], cases=[], matrix=scope,
                    note="No se pudo identificar una mecánica central. Revisa manualmente la idea y las pruebas.")
    requested = {ref for ref, _ in focus}
    cases = {}
    for _, feature, group in design27.tasks(plan):
        goal = set(_words(feature["goal"]))
        for cid, case in group.items():
            for ref in requested.intersection(case["refs"]):
                cases.setdefault(ref, []).append((cid, case, goal))
    linked, missing = set(), []
    for ref, anchors in focus:
        matches = {cid for cid, case, goal in cases.get(ref, ()) if _matches(case, goal, anchors)}
        if not matches:
            missing.append(ref)
        linked.update(matches)
    if missing:
        raise Mismatch("Falta una prueba del ciclo principal en " + ", ".join(missing[:8]) +
                       ". Usa game revise con el objetivo, la acción y el resultado observable del diseño. "
                       "Una pantalla o una pieza inicial no acreditan la mecánica.")
    note = "Hay criterios vinculados al ciclo principal. Revisa si la acción y el resultado corresponden al diseño."
    if scope == "general":
        note += " La matriz solo aporta requisitos generales."
    return dict(status="linked", refs=sorted(requested), cases=sorted(linked), matrix=scope, note=note)
