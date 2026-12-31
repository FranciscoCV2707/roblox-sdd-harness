"""Contexto técnico de game por tarea. Solo fragmentos del catálogo local verificado."""
import re

from . import catalog29, gameplan as gp, intent, skill_router as router

BUDGET = 300  # tokens estimados por tarea, incluido el contexto obligatorio

# La primera ficha cubre la mecánica. La segunda se usa si la tarea no mezcla disciplinas.
ROUTES = (
    (r"mapas?|maps?|mundo|world|escenarios?|terrenos?|terrain|obby|level design|diseno de niveles",
     "level-design", "brain-building", "world"),
    (r"combates?|combat|melee|golpes?|atac\w*|ataques?|damage|dano|pvp|hitbox(?:es)?|espadas?",
     "roblox-physics", "brain-animation-vfx"),
    (r"disparos?|shooter|balas?|proyectiles?|projectiles?", "fps-shooter", "roblox-physics"),
    (r"hud|hotbar|barra de vida|marcador", "roblox-ui-mobile", "roblox-ui-implementation", "hud"),
    (r"ui|interfaz|interfaces?|menus?|pantallas?|screengui", "game-ui-ux", "roblox-ui-identity"),
    (r"animacion\w*|animar|animat\w*|rigging|poses?", "animacion", "suite-animation"),
    (r"3 ?d|modelos?|models?|modelado|modelar|meshes|mesh|escult\w*", "create-game-assets", "modelado", "model"),
    (r"jugabilidad|gameplay|game loop|mecanicas?|rondas?|ciclo de juego", "game-loop", "game-feel"),
    (r"npc\w*|enemigos?|enem(?:y|ies)|patrull\w*|pathfinding\w*", "game-ai", "suite-npcs"),
    (r"camara|camera|seguimiento de camara", "camera-systems", "brain-camera"),
    (r"revision (?:de (?:la )?calidad )?visual|critica visual|visual review|auditoria visual", "game-visuals", "pruebas", "visual"),
    (r"viento|wind|banderines|rafagas de aire|paper wind", "suite-vfx", "brain-building", "wind"),
    (r"texturas?|textures?|materiales?|materials?|pbr|rugosidad", "materiales", "game-visuals", "surface"),
    (r"luz|luces|iluminacion|lighting|atmosfera|ambiente visual|faroles|lamparas", "game-visuals", "materiales", "light"),
    (r"vfx|particulas?|particles?|efectos visuales", "suite-vfx", "game-visuals"),
    (r"musica|music|banda sonora|soundtrack", "audio-design", "brain-audio", "music"),
    (r"audio|sonidos?|sounds?|sfx", "audio-design", "brain-audio", "effects"),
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
        for pattern, primary, support, *craft in ROUTES:
            match = re.search(r"\b(?:" + pattern + r")\b", text)
            if match:
                hits.append((match.start(), primary, support, craft[0] if craft else ""))
        if hits:
            if any(hit[1] == "roblox-ui-mobile" for hit in hits):
                hits = [t for t in hits if t[1] != "game-ui-ux"]
            hits.sort()
            # «Sonido del viento» no implica animar la escena.
            if hits[0][1] == "audio-design" and not re.search(r"\b(?:anim\w*|mover|agitar|particulas?|vfx)\b", text):
                hits = [hit for hit in hits if hit[3] != "wind"]
            return hits
    return []


# Las dos indicaciones se fijan con la huella del plan. No se leen documentos de terceros.
CRAFT = {
    "world": (
        "Desde el inicio usa una silueta para orientar. Separa rutas, volúmenes y detalles de cerca. Repite el recorrido de regreso.",
        "Reconstruye la ruta en ambos sentidos. Identifica atajos involuntarios y cruces sin referencia."),
    "light": (
        "Define primero la luz del cielo. Reserva los faroles para cruces y entradas. Prueba el contraste del objetivo a contraluz.",
        "Localiza el punto más oscuro del recorrido. Revisa legibilidad del objetivo y coste de sombras simultáneas."),
    "surface": (
        "Distingue superficies con rugosidad y escala del grano. Comprueba las costuras en un mosaico 2 por 2. Usa solo mapas autorizados.",
        "Busca cambios de escala, brillo impropio y repetición evidente. Señala mapas que faltan o no tienen alias."),
    "model": (
        "Compón una silueta propia. Reutiliza uniones y contrasta frente, perfil y vista oblicua a escala de jugador.",
        "Localiza piezas flotantes, uniones imposibles o colisiones que excedan el contorno. Revisa el pivote."),
    "wind": (
        "Comparte la ráfaga entre hojas y partículas. Conserva cada unión y el borde sujeto. Anima en cliente, limita la distancia y reduce el movimiento si se solicita.",
        "Verifica continuidad entre tiras, anclaje y limpieza al salir del radio. Identifica qué ocurre en calma o con movimiento reducido."),
    "music": (
        "Usa pistas originales autorizadas. Alinea las capas con el inicio del bucle. Prevé transiciones y silencio si falta una pista.",
        "Comprueba que reconectar o cambiar de zona no duplique capas. Deja pendiente escuchar la unión si no hay grabación."),
    "effects": (
        "Asigna a cada evento un sonido reconocible. Alterna variantes autorizadas, limita repeticiones y corta las voces al desaparecer el objeto.",
        "Traza el evento al emisor y su final. Detecta sonidos duplicados y sustituciones por avisos ajenos al evento."),
    "hud": (
        "Sitúa la acción principal al alcance del pulgar. Repite un motivo del mundo. Deja visibles objetivo y controles al abrir un aviso largo.",
        "Comprueba el tamaño táctil de 44 px, el área del HUD de hasta 20 % y el texto largo en ambas orientaciones."),
    "visual": (
        "Prepara capturas comparables del mismo recorrido y cámara. Elige hasta tres mejoras en jerarquía, escala o contraste y especifica qué medir.",
        "Distingue defectos demostrables del código de juicios que requieren capturas. No acredites una imagen que no viste."),
}


def guides(plan, *, by_role=False, approved=None, budget=BUDGET, points=None, automatic=None, knowledge=None):
    """Una caché por plan. El presupuesto incluye las indicaciones locales de cada rol."""
    catalog = router.catalog()
    blocks, output = {}, {}

    def pack(keys, mandatory, tip="", support=None, *, cap=BUDGET):
        selected, used = [], 0
        limit = router.MAX_SKILLS + max(0, cap - BUDGET) // 150
        for key in dict.fromkeys(keys):
            if len(selected) == limit:
                break
            size = (len(blocks[key].encode()) if key.startswith(("punto-", "auto31-")) else catalog[key]["block_bytes"]) + (2 if selected else 0)
            if used + size > cap * 4:
                if key in mandatory or not selected:
                    raise ValueError("La guía obligatoria excede el presupuesto de la tarea.")
                continue
            if key not in blocks:
                blocks[key] = router.load_block(key, catalog[key])
            selected.append(blocks[key])
            used += size
        text = "\n\n".join(selected)
        full = text + "\n\n" + tip if tip else text
        if router.tokens(full) > cap:
            full = text
        if support and support not in keys and len(selected) < limit:
            if len(full.encode()) + 2 + catalog[support]["block_bytes"] <= cap * 4:
                if support not in blocks:
                    blocks[support] = router.load_block(support, catalog[support])
                full += "\n\n" + blocks[support]
        return full

    def local_cards(task, role):
        cards, seen = [], set()
        for k, x in (task.items() if knowledge else sorted(task.items(), key=lambda pair: pair[1]["cobertura_revisada"] == "directa")):
            key = "punto-" + k + "-" + role
            content = x["consejo"] if role == "autor" else x["prueba"]
            if content not in seen:
                blocks[key] = f"### {key}\n{x['titulo']} · {content}"
                cards.append(key)
                seen.add(content)
        return cards

    for row in gp.rows(plan):
        ranked, _, mandatory = router.rank(catalog, row, "implement", ())
        # Las fichas del catálogo importadas por el titular requieren selección explícita.
        ranked = [k for k in ranked if not k.startswith("c29-")] or ["luau"]
        extra = catalog29.resolve(catalog, approved, row)
        task = (points or {}).get(row["name"], {})
        if task and automatic:
            related = {"c29-" + x["skill"] for x in task.values() if x["skill"]}
            scoped = dict(row, description=row["description"] + " " +
                          " ".join(x["titulo"] + " " + x["descripcion"] for x in task.values()))
            extra += catalog29.resolve(catalog, {k: p for k, p in automatic.items() if k in related}, scoped)
        hits = _specialties(row)
        topics = list(dict.fromkeys(hit[1] for hit in hits))
        if "roblox-physics" in topics or "fps-shooter" in topics:
            mandatory = list(dict.fromkeys([*mandatory, "seguridad"]))
        key = hits[0][3] if hits else ""
        # Dar preferencia a las instrucciones de seguridad. Una ampliación solo afecta al autor
        # de la especialidad coincidente y no duplica el contexto en la revisión.
        pool = (knowledge or {}).get(row["name"], {})

        def picks(role, prior, tip):
            if not pool:
                return []
            from . import knowledge31
            reserved = [row["description"], *row["acceptance_criteria"], tip]
            for k in prior:
                if k not in blocks:
                    blocks[k] = router.load_block(k, catalog[k])
                reserved.extend(blocks[k].splitlines()[1:])
            candidates = knowledge31.select(pool[role], reserved, prior, budget=budget if role == "author" else BUDGET)
            for name, body in candidates.items():
                blocks[name] = f"### {name}\n{body}"
            return list(candidates)

        def author_pack(keys, **kw):
            if pool:
                cards = local_cards(task, "autor")
                prior = [*mandatory, *cards[:1], *extra]
                auto = picks("author", prior, kw.get("tip", ""))
                return pack([*prior, *auto[:1], *keys, *cards[1:], *auto[1:]], mandatory, cap=budget, **kw)
            if task:
                cards = local_cards(task, "autor")
                return pack([*mandatory, *cards[:1], *extra, *keys, *cards[1:]], mandatory, cap=budget, **kw)
            if not extra:
                return pack(keys, mandatory, cap=budget, **kw)
            return pack([*mandatory, *extra, *keys], mandatory, cap=budget, **kw)

        def review_pack(keys, tip=""):
            cards = local_cards(task, "revision")
            prior = [*mandatory, *cards[:1]]
            auto = picks("review", prior, tip)
            return pack([*prior, *auto[:1], *keys, *cards[1:], *auto[1:]], mandatory, tip)

        if key in CRAFT:
            # Conservar especialidades secundarias explícitas antes de añadir los consejos de oficio.
            author, review = CRAFT[key]
            main = author_pack([*mandatory, *topics], tip=author, support=hits[0][2])
            if by_role:
                main = dict(author=main, review=review_pack(topics, review))
            output[row["name"]] = main
        else:
            wanted = [*topics, hits[0][2]] if hits else ranked
            main = author_pack([*mandatory, *wanted])
            if by_role and (pool or extra or task or budget > BUDGET):
                main = dict(author=main, review=review_pack(wanted))
            output[row["name"]] = main
    return output
