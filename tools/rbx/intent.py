"""Conceptos locales de juego. El texto está normalizado antes de entrar aquí."""
import re

# Se comparan conceptos completos para evitar interpretar cableado como replicación.
def scoped(text):
    text = re.sub(r"\bred (?:de )?(?:cables?|ethernet|electrica|fisica)\b", "cableado", text)
    ignore = r"(?:audio|musica|sonidos?|sfx|interfaz|animacion\w*|hud|ui|menus?|texturas?|materiales|blender|botones)"
    return re.sub(r"\b(?:sin|without|excepto|no incluir) (?:usar |incluir |la |el )?" + ignore
                  + r"(?: (?:ni|y|or|and) " + ignore + r")*\b", "", text)


def concepts(text):
    def has(pattern):
        return bool(re.search(r"\b(?:" + pattern + r")\b", text))

    result = {}

    def add(keys, why):
        result.update(dict.fromkeys(keys.split(), why))

    currency = has(r"dinero|monedas?|saldo|ventas?|cobr\w*|compr\w*|pag\w*|money|cash|coins?")
    checkpoints = has(r"puntos? de control|checkpoints?")
    progress = currency or checkpoints or has(r"progreso|partida|avances?|niveles?|perfil|inventario|progress|items")
    persistence = has(r"guard\w*|save|pierda\w*|perder|perdi\w*|borr\w*|desconect\w*|"
                      r"cierro|cerrar|salir|salgo|reingres\w*|volver a entrar|rejoin|disconnect\w*|"
                      r"iniciar sesion|entre sesiones|persistence|sesion siguiente")
    if progress and persistence:
        add("datos", "conservación de progreso")
    if currency and has(r"dos veces|doble|duplic\w*|dupliq\w*|repet\w*|falsific\w*|twice|double"):
        add("economia seguridad", "operación económica repetida")
    if has(r"propia|ajena\w*|otro jugador|otra persona|dueno|propietario|someone else|own plot") and has(
            r"parcel\w*|maquina\w*|objetos?|compr\w*|usar|acceder|plot\w*|items?"):
        add("seguridad", "propiedad del recurso")
        add("red", "aislamiento de jugadores")
    if has(r"se traba\w*|se congela\w*|va lento|lague\w*|se alenta\w*|bajones|se pega|stutter\w*|freez\w*"):
        add("rendimiento", "fluidez")
    if has(r"misiones|logros|quests|achievements|comandos del juego|game commands|consola ficticia"):
        add("luau", "mecánica de juego")
    if checkpoints and has(r"reapare\w*|reaparicion|respawn\w*|activar|validar|reiniciar|restart|reset|activate|validate"):
        add("luau", "reglas de puntos de control")
    if has(r"cooperativ\w*|co op|colaborativ\w*|collaborative|jugadores|players") and has(
            r"sincroniz\w*|sync\w*|estado compartido|shared state|al mismo tiempo|simultane\w*"):
        add("red", "estado compartido entre jugadores")
    if has(r"estado compartido|shared state|ambos clientes|both clients|entre jugadores|between players"):
        add("red", "replicación de estado")
    if has(r"validad\w* por el servidor|server validated|solo el propietario|only the owner"):
        add("seguridad", "validación de acciones y permisos")
    if has(r"comunicacion|enviar|mensajes?|signals?|send") and has(r"servidor|server"):
        add("red", "mensajes de juego")
    if has(r"camara controlable|camera controls|vista panoramica|camara en primera persona"):
        add("studio", "cámara y controles en el motor")
    if has(r"mostrar el tiempo|avisos? de duracion|ventana de confirmacion|pedir confirmacion"):
        add("ui", "información en pantalla")
    if has(r"cableado|mueble\w*|teclado mecanico|mouse gamer|gabinete de pc"):
        add("modelado", "objeto físico")
    return result


# Búsqueda por similitud de trigramas sobre ejemplos de intención. Se aplica solo
# a consultas sin señales fuertes para evitar desplazar indicaciones inequívocas.
EXAMPLES = {
    "datos": ["recuperar progreso al iniciar sesion", "save player progress", "olvida mi partida al regresar"],
    "rendimiento": ["optimizar fps de celulares", "el juego va muy lento", "low frame rate on mobile"],
    "modelado": ["construir un gabinete", "diseñar un servidor en blender", "modelar computadora"],
    "seguridad": ["impedir compras ajenas", "evitar duplicar dinero", "impedir robar parcelas"],
    "ui": ["letras muy pequenas en el celular", "botones fuera de pantalla"],
    "animacion": ["mover los brazos al caminar", "personaje bailando"],
}


def vector(text):
    aliases = {"letras": "texto", "letra": "texto", "retornar": "regresar", "recupera": "recuperar",
               "acceder": "iniciar", "cuenta": "sesion", "movil": "celular", "telefono": "celular",
               "ordenador": "computadora", "conservar": "recuperar", "avance": "progreso"}
    words = [aliases.get(w, w) for w in text.split() if len(w) > 3]
    return {w[i:i + 3] for w in words for i in range(len(w) - 2)}


def nearest(text):
    query = vector(text)
    if len(query) < 7:
        return None
    scores = {}
    for topic, examples in EXAMPLES.items():
        scores[topic] = max(len(query & v) / (len(query) * len(v)) ** .5
                            for v in map(vector, examples))
    top, other = sorted(scores, key=scores.get, reverse=True)[:2]
    return top if scores[top] >= 0.62 and scores[top] - scores[other] > 0.12 else None
