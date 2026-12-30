"""Contexto técnico de game por tarea. Solo fragmentos del catálogo local verificado."""
import re

from . import gameplan as gp, intent, skill_router as router

BUDGET = 300  # tokens estimados por tarea, incluido el contexto obligatorio

# La primera ficha cubre la mecánica. La segunda se usa si la tarea no mezcla disciplinas.
ROUTES = (
    (r"mapas?|maps?|mundo|world|escenarios?|terrenos?|terrain|obby|level design|diseno de niveles",
     "level-design", "brain-building"),
    (r"combates?|combat|melee|golpes?|atac\w*|ataques?|damage|dano|pvp|hitbox(?:es)?|espadas?",
     "roblox-physics", "brain-animation-vfx"),
    (r"disparos?|shooter|balas?|proyectiles?|projectiles?", "fps-shooter", "roblox-physics"),
    (r"hud|hotbar|barra de vida|marcador", "roblox-ui-mobile", "roblox-ui-implementation"),
    (r"ui|interfaz|interfaces?|menus?|pantallas?|screengui", "game-ui-ux", "roblox-ui-identity"),
    (r"animacion\w*|animar|animat\w*|rigging|poses?", "animacion", "suite-animation"),
    (r"3 ?d|modelos?|models?|modelado|modelar|meshes|mesh|escult\w*", "create-game-assets", "modelado"),
    (r"jugabilidad|gameplay|game loop|mecanicas?|rondas?|ciclo de juego", "game-loop", "game-feel"),
    (r"npc\w*|enemigos?|enem(?:y|ies)|patrull\w*|pathfinding\w*", "game-ai", "suite-npcs"),
    (r"camara|camera|seguimiento de camara", "camera-systems", "brain-camera"),
    (r"luces|iluminacion|lighting|atmosfera|ambiente visual", "game-visuals", "materiales"),
    (r"vfx|particulas?|particles?|efectos visuales", "suite-vfx", "game-visuals"),
    (r"musica|audio|sonidos?|music|sounds?|sfx", "audio-design", "brain-audio"),
    (r"controles|controls|input|mando|gamepad|controles tactiles", "brain-input", "roblox-ui-mobile"),
    (r"economia|monedas?|coins?|precios?|tienda|shop", "economia", "roblox-simulator-economy"),
    (r"guardado|persistencia|datastore\w*|save|persistence", "roblox-datastores", "brain-data"),
)


def _specialties(row):
    # Separar MapBuilder y HUDController. No usar «.luau» como indicación de especialidad.
    files = " ".join(p.rsplit("/", 1)[-1].split(".")[0] for p in row["files_affected"])
    files = re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[A-Z])(?=[A-Z][a-z])", " ", files)
    # «El HUD no tapa el mapa» en un criterio de aceptación no convierte el encargo
    # de interfaz en un encargo de diseño de niveles.
    for text in (row["name"]+" "+row["description"], files, " ".join(row["acceptance_criteria"])):
        text = intent.scoped(router.normalize(text))
        text = re.sub(r"\b(?:sin|excepto|without|no incluir) (?:el |la )?\w+(?: (?:ni|or) \w+)*", "", text)
        hits = []
        for pattern, primary, support in ROUTES:
            match = re.search(r"\b(?:" + pattern + r")\b", text)
            if match:
                hits.append((match.start(), primary, support))
        if hits:
            if any(key == "roblox-ui-mobile" for _, key, _ in hits):
                hits = [t for t in hits if t[1] != "game-ui-ux"]
            return sorted(hits)
    return []


def guides(plan):
    """Dar prioridad a seguridad y después al trabajo real, sin repetir las fichas de Luau."""
    catalog = router.catalog()
    blocks, output = {}, {}
    for row in gp.rows(plan):
        ranked, _, mandatory = router.rank(catalog, row, "implement", ())
        hits = _specialties(row)
        if hits:
            topics = [name for _, name, _ in hits]
            if "roblox-physics" in topics or "fps-shooter" in topics:
                mandatory = list(dict.fromkeys([*mandatory, "seguridad"]))
            wanted = [*mandatory, *topics, hits[0][2]]
        else:
            wanted = [*mandatory, *ranked]
        selected, used = [], 0
        for key in dict.fromkeys(wanted):
            if len(selected) == router.MAX_SKILLS:
                break
            size = catalog[key]["block_bytes"] + (2 if selected else 0)
            if used + size > BUDGET * 4:
                if key in mandatory or not selected:
                    raise ValueError("La guía obligatoria excede el presupuesto de la tarea.")
                continue
            if key not in blocks:
                blocks[key] = router.load_block(key, catalog[key])
            selected.append(blocks[key])
            used += size
        output[row["name"]] = "\n\n".join(selected)
    return output
