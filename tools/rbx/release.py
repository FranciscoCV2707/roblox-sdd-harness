"""Verificación de distribución sin cuentas externas o publicación."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from . import meter14, quality, scaffold, skill_state, toolchain as tc


def invoke(root, *parts):
    process = meter14.run([sys.executable, "-E", "-s", "-X", "utf8", "harness.py", *parts],
                             cwd=root, capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "RBX_SKILLS_OFFLINE": "1",
                                  "RBX_ASSET_LIBRARY": str(root.parent / ".release-library")}, timeout=900)
    if process.returncode:
        message = (process.stderr or process.stdout)[-1800:]
        raise ValueError(f"Falló {' '.join(parts)} en {root.name}\n{message}")
    return process.stdout


def reuse_tools(root):
    """Solo tras verify. El juego temporal vuelve a verificar los binarios y definiciones."""
    paths = [Path(tc.TYPES)]
    for name in tc.BINARIES:
        if (tc.CACHE / "bin" / tc.executable(name)).is_file():
            paths.extend((Path("bin", tc.executable(name)), Path("downloads", name + ".zip")))
    for path in paths:
        dest = root / ".rbx" / tc.host_key() / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tc.CACHE / path, dest)


def validate_game(root):
    for step in (("verify",), ("reference",), ("reference", "--check"), ("assets", "audit"),
                 ("studio-test", "prepare"), ("panel", "--json")):
        invoke(root, *step)
    report = quality.read(root / "build/verification.json")
    return {"case_ids": report["lune"], "place_sha256": report["place"], "studio": report["studio"],
            "qa_copy": True, "docs_current": True, "assets_checked": True}


def creative_smoke(root):
    command = ("create", "--design", "examples/production/ruta.md", "--quality", "professional",
               "--commercial", "--herdr", "--autonomous", "--no-extra-cost", "--auto-repair")
    game = json.loads(invoke(root, *command))
    resume = json.loads(invoke(root, *command))
    certificate = json.loads(invoke(root, "production", "audit", game["base"]))
    if (not certificate["technical"] or certificate["commercial_candidate"] or not game["typechecked"]
            or game["simulated_rounds"] != 16 or game["services"]["shop"] != "sandbox"
            or not game["audio"]["silent"] or game["ui"]["alternatives"] != 3
            or not all(resume[key] for key in ("cached","delivery_cached"))
            or not resume["ui"]["cached"] or not resume["audio"]["cached"]
            or game["archive_sha256"] != resume["archive_sha256"] or game["team"]["sent"]
            or not game["profile_steps"] or not resume["package_cached"] or game["package_sha256"] != resume["package_sha256"]
            or not (root/game["package"]).is_file() or not game["ui"]["installed"]
            or game["published"] or game["sales"] or game["billing"] or game["approved"]):
        raise ValueError("Revisa entrega, reanudación y estado comercial en el juego nuevo.")
    expedition = json.loads(invoke(root,"production","build","--design","examples/production/islas.json"))
    if (len(expedition["mechanics"]["available"]) != 7 or len(expedition["tests"]) != 13
            or expedition["studio"] != "pending" or not (root/expedition["place"]).is_file()):
        raise ValueError("Faltan actividades o pruebas de las islas en la plantilla.")
    music = json.loads(invoke(root, "audio", "production", "costa", "--prompt", "Exploración del bosque",
                              "--studio", "--bars", "4", "--bpm", "160"))
    measure = json.loads(invoke(root, "audio", "check", "costa"))
    if (not music["passed"] or not measure["passed"] or music["approved"] or music["agents_sent"]
            or music["commercial"] != "pending" or not music["rehearsal"]["silent"]
            or not (root/music["player"]).is_file() or not (root/music["rehearsal"]["model"]).is_file()
            or not {"base", "pulse", "lead", "click", "rain"} <= measure["tracks"].keys()):
        raise ValueError("Revisa las capas, la escucha y la integración local de audio.")
    prototype = json.loads(invoke(root, "lab", "build", "faro", "--prompt", "Cooperación en el bosque con 5 balizas"))
    check = json.loads(invoke(root, "lab", "check", prototype["report"]))
    preview = json.loads(invoke(root, "lab", "playtest", prototype["report"]))
    if (check != prototype or not check["passed"] or not check["simulation"]["reset"]
            or check["sent"] or check["approved"] or check["recipe"]["mode"] != "team"
            or not preview["preview"] or len(preview["targets"]) != 5 or preview["studio"] != "pending"):
        raise ValueError("Falló la generación o reconstrucción local del laboratorio.")
    delivery = json.loads(invoke(root, "lab", "deliver", "puerto", "--scene", "examples/lab/harbor.json",
                                 "--mechanics", "examples/mechanics/relay.json"))
    repair = json.loads(invoke(root, "lab", "repair", delivery["report"]))
    guard = json.loads(invoke(root, "lab", "guard"))
    if (not delivery["passed"] or delivery["sent"] or delivery["simulation"]["score"] != 100
            or tc.sha((root/delivery["archive"]).read_bytes()) != delivery["sha256"]
            or not repair["preview"] or repair["attempts"] or repair["order"][0] == 1
            or not guard["passed"] or guard["installed"] or not (root/guard["plugin"]).is_file()):
        raise ValueError("Revisa el paquete del laboratorio, el recorrido de objetivos y el plugin local.")
    path = "build/sala-qa"
    invoke(root, "scene", "create", "Mapa QA", "--palette", "eclipse", "--out", path)
    audit = json.loads(invoke(root, "scene", "audit", path, "--palette", "eclipse"))
    sim = json.loads(invoke(root, "bots", "--players", "8", "--rounds", "2"))
    perf = json.loads(invoke(root, "performance", path + "/scene.json", "--strict"))
    if not audit["passed"] or not perf["passed"] or sim["completed"] != 16:
        raise ValueError("Fallaron las pruebas de distribución del escenario.")
    for cmd in (("assets", "resolve", "server rack"), ("media", "search", "teclado", "--kind", "sound")):
        data = json.loads(invoke(root, *cmd))
        if not (data.get("options") or data.get("matches")):
            raise ValueError("Catálogo sin resultados en la plantilla.")
    invoke(root, "panel", "--html", "--scene", path)
    panel = (root / "build/panel.html").read_text(encoding="utf-8")
    if "Escena verificada" not in panel or "16 recorridos" not in panel or "@@" in panel:
        raise ValueError("El panel no reflejó las pruebas del proyecto nuevo.")
    interface = json.loads(invoke(root, "ui", "demo", "--all", "--studio"))
    if (not interface["passed"] or interface["installed"] or interface["screens"] != 12 or
            not all((root/interface[key]).is_file() for key in ("client", "model", "place", "board"))):
        raise ValueError("Revisa la interfaz local y sus exportaciones en el juego nuevo.")
    workshop = json.loads(invoke(root,"ui","production","muestra","--prompt","Menú, HUD e inventario de exploración",
                                 "--studio","--autonomous","--all-devices","--no-extra-cost"))
    if (not workshop["passed"] or len(workshop["candidates"])!=3 or not workshop["simulated"]["passed"]
            or workshop["team"]["sent"] or workshop["approved"] or not (root/workshop["archive"]).is_file()):
        raise ValueError("La producción autónoma de UI no generó tres alternativas aisladas.")
    models = json.loads(invoke(root, "art", "examples", "--mesh-only"))
    if (not models["passed"] or len(models["models"]) != 4 or
            json.loads(invoke(root, "art", "status"))["registered"]):
        raise ValueError("Los ejemplos deben generar cuatro mallas sin instalarse en el juego.")
    invoke(root, "art", "init", "objetivo", "--style", "Piedra y cristal tallado", "--width", "4",
           "--purpose", "Señalar el paso al siguiente nivel", "--signature", "Medallón solar en el dintel",
           "--kind", "environment")
    invoke(root, "art", "make", "objetivo", "tools/art/recipes/arch.json")
    model = json.loads(invoke(root, "art", "inspect", "objetivo"))
    proposal = json.loads(invoke(root, "art", "team", "objetivo"))
    preview = json.loads(invoke(root, "art", "production", "objetivo", "--herdr"))
    guide = json.loads(invoke(root, "art", "guides", "objetivo", "--task", "model"))
    if preview["sent"] or preview["approved"] or "environment-kits" not in guide["specialists"]:
        raise ValueError("Revisa la selección de oficios y la vista previa del equipo.")
    if model["issues"] or proposal["sent"] or len(proposal["jobs"]) != 2:
        raise ValueError("Error en la preparación del taller 3D.")
    return dict(activities=expedition["mechanics"]["available"], production_rounds=game["simulated_rounds"], production_archive=game["archive_sha256"],
                audio_tracks=len(measure["tracks"]), audio_studio="pending", guard_assertions=guard["assertions"], mission_assertions=delivery["simulation"]["assertions"],
                lab_assertions=check["simulation"]["assertions"], ui_candidates=len(workshop["candidates"]), ui_screens=interface["screens"], art_examples=len(models["models"]), art_triangles=model["triangles"], scene_parts=audit["parts"], bot_rounds=sim["completed"], performance=perf["passed"], panel=True)


def smoke(root):
    if json.loads(invoke(root, "status", "--json")) != []:
        raise ValueError("El juego recién creado debe tener el tablero vacío.")
    design = quality.read(root / "examples/plans/obby.json")
    design["features"] = [dict(slug="modelo-puente", goal="Crear un puente en Blender",
                               files=["assets/puente.glb"], depends_on=[],
                               criteria=[dict(accept="Se comprueba el pivote del modelo.",
                                              test="Rotar la pieza sobre su centro y medir el desfase.",
                                              mode="studio")])]
    quality.save(root / "game.plan.json", design)
    invoke(root, "plan", "apply")
    for client in skill_state.AGENTS:
        brief = invoke(root, "brief", "RBX-001", "--agent", client, "--offline")
        if "### modelado" not in brief or "### economia" in brief:
            raise ValueError("El encargo no quedó limitado al trabajo de modelado.")
    invoke(root, "team", "plan", "RBX-001", "--json")
    second = root.parent / "Otro"
    invoke(root, "new", str(second), "--name", "Otro")
    if (json.loads(invoke(second, "status", "--json")) != []
            or any((second / p).exists() for p in
                   (".rbx", "build", ".agent-team", ".harness-cache", ".git", "specs/modelo-puente", "art", "assets/objetivo.glb"))):
        raise ValueError("Se copió estado local a una segunda generación.")
    invoke(second, "skills", "--audit")


def variant_smoke(game):
    """Ejercicio con una copia local real. Las selecciones explícitas no puntúan el diseño."""
    def step(command, *flags):
        return json.loads(invoke(game, "variants", command, "prueba", *flags))

    if (game / ".agent-team/variants").exists():
        raise ValueError("El juego nuevo heredó expedientes del comparador.")
    gen = step("generate", "--place", "build/game.rbxlx", "--private", "--no-extra-cost")
    copies = step("checkout")
    merge = step("merge", "--pick", "luz=b", "--pick", "entrada=c")
    audit = step("audit")
    restore = step("rollback")
    if (gen["providers"] or gen["sent"] or len({i["sha256"] for i in gen["variants"].values()}) != 3
            or any(tc.file_sha(game / f) != gen["variants"][k]["sha256"] for k, f in copies["copies"].items())
            or merge["selection"] != {"luz":"b","entrada":"c"} or not merge["changed"]
            or not merge["checks"]["compiled"] or merge["checks"]["executed"] or not audit["reproducible"]
            or not audit["passed"] or not audit["pending"] or not (game / merge["board"]).is_file()
            or restore["sha256"] != gen["base"] or tc.file_sha(game / "build/game.rbxlx") != gen["base"]):
        raise ValueError("La mezcla, la entrega o la recuperación de A no es reproducible.")
    return dict(candidates=3, selection=merge["selection"], compiled=merge["checks"]["compiled"],
                sent=False, reproducible=True, rollback=True, studio="pending")


def tournament_smoke(project):
    """Verificar los dos modos sobre los archivos de una distribución limpia."""
    def step(*args):
        return json.loads(invoke(project, "tournament", *args))

    design = "examples/venues/restaurant.json"
    first = step("run", "torneo", "--count", "3", "--autonomous", "--private", "--design", design,
                 "--auto-collect", "--auto-merge", "--auto-fix", "--no-extra-cost")
    verified = step("audit", "torneo")
    preview = step("visual", "torneo")
    if (first["phase"] != "done" or first["donor_count"] or first["authorized_extra_cents"]
            or not verified["passed"] or not verified["reproducible"] or verified["published"]
            or preview["executed"] or len(preview["slots"]) != 4 or first != step("resume", "torneo")
            or tc.file_sha(project / first["result"]["bundle"]) != first["result"]["bundle_sha256"]
            or tc.file_sha(project / first["result"]["summary"]) != first["result"]["summary_sha256"]):
        raise ValueError("Falló la entrega autónoma o cambió al reanudar.")
    second = step("run", "diverso", "--diversity", "--count", "6", "--design", design,
                  "--brief", "Repartir pedidos", "--no-extra-cost")
    if (second["waiting"] != list("cdef") or second["phase"] != "waiting" or second["published"]
            or any(j["sent"] for j in second["jobs"].values()) or step("status", "diverso") != second):
        raise ValueError("El modo de diversidad inició un encargo sin autorización.")
    doctor = step("doctor")
    safe = step("run", "equipo", "--orchestrator", "herdr", "--count", "4", "--design", design,
                "--agents", "claude,codex,antigravity,opencode", "--auto-rotate", "--cross-review",
                "--private", "--no-auto-merge", "--wait", "0")
    if (doctor["sent"] or set(doctor["agents"]) != set(skill_state.AGENTS) or safe["waiting"]
            or safe["phase"] != "built" or safe["local_count"] != 4 or safe["review_count"]
            or any(j["sent"] for j in safe["jobs"].values()) or safe["authorized_extra_cents"]):
        raise ValueError("Falló el aislamiento de los cuatro agentes en la plantilla.")
    return dict(autonomous=first["count"], diversity=second["count"], herdr_private=safe["local_count"],
                extra_cents=0, sent=False,
                reproducible=verified["reproducible"], sha256=verified["place_sha256"])


def complete_smoke(project):
    """Ejercicio integral sobre una plantilla de segunda generación con la red de proveedores apagada."""
    result = json.loads(invoke(project, "variants", "auto", "completo",
                               "--design", "examples/venues/restaurant.json", "--count", "6", "--private", "--no-extra-cost"))
    rows = result["versions"]["candidates"]
    multiplayer = result["multiplayer"]
    if (not multiplayer["passed"] or not multiplayer["simulated"] or multiplayer["clients"] != 4
            or set(multiplayer["versions"]) != {*"abcdef", "final"}
            or multiplayer["versions"]["final"]["place_sha256"] != result["sha256"]
            or multiplayer["versions"]["final"]["slot"] != result["selection"]["mecanicas"]):
        raise ValueError("El ensayo multijugador no representa la entrega final.")
    from . import layers23
    parts = ("mapa", "mecanicas", "interfaz", *layers23.TARGETS)
    if (set(rows) != set("abcdef") or set(result["selection"]) != set(parts)
            or result["diversity"]["unique_contracts"] != 6 or len(result["diversity"]["pairs"]) != 15
            or result["rubric"]["ranking"] or result["rubric"]["missing"] != list("abcdef")
            or any(len({r["components"][part]["name"] for r in rows.values()}) != 6 for part in parts)
            or not all(row["typechecked"] and row["simulation"]["wins"] > 0 for row in rows.values())
            or result["providers"] or result["billing"] or result["sent"] or result["published"]
            or not result["project"]["tree_verified"] or not result["audit"]["reproducible"]
            or tc.file_sha(project / result["bundle"]) != result["bundle_sha256"]):
        raise ValueError("No se pudo reconstruir el juego completo desde las variantes locales.")
    check = json.loads(invoke(project, "variants", "audit", "completo"))
    if not check["passed"] or check["studio"] != "pending":
        raise ValueError("Revisar la auditoría del proyecto completo.")
    privacy = json.loads(invoke(project, "variants", "privacy", "completo"))
    rights = json.loads(invoke(project, "variants", "licenses", "completo", "final"))
    budget = json.loads(invoke(project, "budget", "status"))
    if (rights != result["licenses"] or rights["status"] != "pending"
            or budget["spent_cents"] or budget["held_cents"] or budget["configured"]
            or not privacy["private"] or privacy["sent"] or
            privacy["variants"]["d"]["components"]["mecanicas"]["classification"] != "confidential"):
        raise ValueError("Se perdieron la política de privacidad, los permisos o el presupuesto inicial.")
    copies = json.loads(invoke(project, "studio-batch", "prepare", "completo"))
    plan = json.loads(invoke(project, "authors", "plan", "consigna", "--brief", "Atender mesas",
                             "--private", "--count", "6"))
    second = json.loads(invoke(project, "variants", "refine", "completo", "--as", "control", "--component", "mapa"))
    trial = json.loads(invoke(project, "variants", "compare", "control"))
    if (len(copies) != 7 or any(tc.file_sha(project / c["file"]) != c["copy_sha256"] for c in copies)
            or len(plan["jobs"]) != 6 or plan["sent"] or plan["billing"] or not plan["private"]
            or second["base"] != result["sha256"] or trial["diversity"]["unique_xml"] != 6
            or any(set(p["same"]) != set(parts) - {"mapa"} for p in trial["diversity"]["pairs"])):
        raise ValueError("Revisa las copias de Studio, el aislamiento de autores y la segunda ronda.")
    return dict(selection=result["selection"], projects=7, comparisons=15, controlled="mapa",
                checks=result["project"], sent=False,
                published=False, studio=check["studio"])


def design_smoke(root):
    """Una copia nueva debe poder elegir fichas, ensayar y compilar sin credenciales."""
    audit = json.loads(invoke(root, "skills", "--audit", "--json"))
    curves = json.loads(invoke(root, "economy", "--pacing", "--compare"))
    demo = json.loads(invoke(root, "opengame", "prototype"))
    arenas = json.loads(invoke(root, "gamekit", "build", "prueba20", "--four"))
    if (audit["specialized"] != 21 or audit["extended"] != 44 or audit["mobile"] != 10
            or [c["price_pct"] for c in curves] != [80, 100, 120]
            or demo["connected"] or demo["published"] or demo["tools_called"]
            or tc.file_sha(root / demo["html"]) != demo["sha256"]
            or arenas["studio_verified"] or arenas["sent"] or arenas["charges"]
            or set(arenas["variants"]) != set("ABCD") or not (root / arenas["place"]).is_file()):
        raise ValueError("Revisa las guías, los prototipos o la comparación local.")
    for letter, row in arenas["variants"].items():
        place = root / arenas["directory"] / letter / "game.rbxlx"
        if (not row["compiled"] or row["tests_passed"] != ["GAMEKIT-R1", "GAMEKIT-R2"]
                or tc.file_sha(place) != row["sha256"] or sum(row["outcomes"].values()) != 10):
            raise ValueError("Falló la validación de la arena " + letter)
    return dict(guides=audit["total"], selected=arenas["selected"], projects=len(arenas["variants"]),
                local_only=True, studio="pending", prices=[c["price_pct"] for c in curves])


def polish_smoke(root):
    """Verificación de extremo a extremo en un juego desechable, sin cuentas ni gastos."""
    pack = json.loads(invoke(root, "skill-pack", "brain-building", "suite-vfx", "ui", "--project", "mapa"))
    local = json.loads(invoke(root, "skill-find", "sombras", "--offline"))
    if (pack["sent"] or pack["installed"] or len(pack["skills"]) != 3
            or local["matches"][0]["local"] != "brain-building" or local["public_status"]):
        raise ValueError("Revisa la búsqueda y la preparación de guías para Assistant.")
    for item in pack["skills"]:
        doc = root / pack["folder"] / item["file"]
        if item["enabled"] or tc.file_sha(doc) != item["sha256"]:
            raise ValueError("La ficha de Assistant cambió o está activa.")
    invoke(root, "style", "init", "--preset", "faro")
    invoke(root, "scene", "create", "Sala", "--layout", "arcade", "--stations", "2", "--project-style",
           "--out", "build/faro21")
    invoke(root, "ui", "init", "faro21", "--project-style", "--screens", "menu", "hud", "settings")
    style = json.loads(invoke(root, "style", "check", "--scene", "build/faro21", "--ui", "faro21"))
    hud = json.loads(invoke(root, "ui", "build", "faro21", "--studio"))
    polish = json.loads(invoke(root, "polish", "refine", "build/faro21", "--out", "build/pulido21"))
    check = json.loads(invoke(root, "polish", "audit", "build/pulido21/" + polish["file"]))
    if (not style["passed"] or not hud["passed"] or hud["installed"] or not (root/hud["place"]).is_file()
            or not polish["changed"] or polish["after"] != check or check["studio_verified"]
            or check["metrics"]["parts"] != polish["before"]["metrics"]["parts"]
            or check["metrics"]["shadows"] >= polish["before"]["metrics"]["shadows"]):
        raise ValueError("La copia perdió piezas, estilo, interfaz o el ahorro estimado de sombras.")
    listening = json.loads(invoke(root, "sound", "listen", "costa"))
    if listening["review"] != "pending" or listening["sent"] or listening["charges"]:
        raise ValueError("Revisa el estado de la evaluación de audio.")
    return dict(cards=len(pack["skills"]), style=style["digest"], before=polish["before"]["metrics"],
                after=check["metrics"], listening=listening["review"], studio="pending", sent=False)


def run(args):
    path = tc.ROOT / "build" / "release.json"
    path.unlink(missing_ok=True)
    result = {"version": tc.VERSION, "project": validate_game(tc.ROOT)}
    if quality.plan().get("adapters", {}).get("bots") == "pico":
        result["demo"] = json.loads(invoke(tc.ROOT, "economy", "--demo"))
    with tempfile.TemporaryDirectory() as tmp:
        game = scaffold.create(Path(tmp).resolve() / "Juego temporal", "Juego temporal")
        reuse_tools(game)
        result["design"] = design_smoke(game)
        # Un juego nuevo no hereda la identidad, el presupuesto ni los recursos privados.
        inventory = json.loads(invoke(game, "mcp", "status"))
        route = json.loads(invoke(game, "mcp", "route", "gui", "--private", "--no-extra-cost"))
        if (not inventory["forgegui"]["blocked"] or not inventory["ropilot"]["blocked"]
                or inventory["connected"] or route["provider"] != "local" or route["sent"] or route["executed"]):
            raise ValueError("El proyecto nuevo debe iniciar con las integraciones externas bloqueadas.")
        result["mcp"] = dict(default_route=route["provider"], connected=False)
        # Comprobar la configuración sin requerir Node, Playwright ni acceso al editor.
        cfg = json.loads(invoke(game, "guiforge", "config", "menu", "--client", "claude"))
        args = cfg["mcpServers"]["guiforge"]["args"]
        codex = invoke(game, "guiforge", "config", "menu", "--client", "codex")
        if (args[-3:] != ["guiforge", "serve", "menu"] or "[mcp_servers.guiforge]" not in codex
                or any(x in args or f'"{x}"' in codex for x in ("--editor", "--write"))
                or (game / "build/guiforge").exists()):
            raise ValueError("GuiForge debe iniciar sin escritura, editor ni proyectos heredados.")
        result["guiforge"] = dict(clients=["claude", "codex"], connected=False, write=False)
        state = json.loads(invoke(game, "forgegui", "status"))
        trial = json.loads(invoke(game, "forgegui", "generate", "local", "--prompt", "Icono", "--credits", "1"))
        if (state["mode"] != "off" or state["pending"] or trial["sent"] or not trial["preview"]
                or any((game / rel).exists() for rel in (".agent-team/forgegui", "assets/forgegui", "src/shared/ForgeAssets"))):
            raise ValueError("El proyecto nuevo heredó estado de ForgeGUI.")
        result["forgegui"] = dict(mode=state["mode"], sent=False, private_state_copied=False)
        result["new_game"] = validate_game(game)
        rebirth = json.loads(invoke(game, "rebirth", "status"))
        trial = json.loads(invoke(game, "rebirth", "prepare", "local", "--prompt", "Iluminar la entrada"))
        if (rebirth["mode"] != "off" or rebirth["pending"] or trial["sent"] or not trial["preview"]
                or any((game / rel).exists() for rel in (".agent-team/rebirth", "assets/rebirth", "src/shared/RebirthAssets"))):
            raise ValueError("El proyecto nuevo heredó estado de Rebirth o preparó un encargo sin autorización.")
        invoke(game, "rebirth", "configure", "free", "--prompts", "1")
        task = json.loads(invoke(game, "rebirth", "prepare", "local", "--prompt", "Iluminar la entrada",
                                 "--execute", "--included"))
        review = json.loads(invoke(game, "rebirth", "review", "local", "--capture", "assets/pc-beige/preview.png"))
        if (task["sent"] or review["changed"] or review["executed"] or review["reservation"]["settled"]
                or review["visual"]["status"] != "pass" or not (game / review["directory"] / "report.json").is_file()):
            raise ValueError("Falló la revisión aislada de la copia de Studio.")
        result["rebirth"] = dict(mode=rebirth["mode"], sent=False, local_review=True, private_state_copied=False)
        result["variants"] = variant_smoke(game)
        result["creative"] = creative_smoke(game)
        smoke(game)
        result["polish"] = polish_smoke(game)
        planned = Path(tmp).resolve() / "Con plan"
        invoke(game, "new", str(planned), "--plan", "examples/plans/obby.json")
        if (planned / "art-direction.json").exists() or (planned / "art-references").exists():
            raise ValueError("El segundo proyecto heredó la dirección artística privada.")
        state = json.loads(invoke(planned, "plan", "check", "--json"))
        board = json.loads(invoke(planned, "status", "--json"))
        if not state["applied"] or state["approved"] or not board or any(t["status"] != "pending" for t in board):
            raise ValueError("El plan de muestra no generó una cola pendiente.")
        reuse_tools(planned)
        venue = json.loads(invoke(planned, "produce", "--design", "examples/venues/restaurant.json",
                                  "--auto-fix", "--professional", "--commercial", "--no-extra-cost"))
        if (venue["sales"] or venue["published"] or venue["commercial_candidate"] or venue["studio"]!="pending"
                or tc.sha((planned/venue["package"]).read_bytes())!=venue["package_sha256"]):
            raise ValueError("La partida continua se distribuyó sin garantías o cambió el paquete.")
        result["venue"]=dict(scripts=venue["scripts"],sessions=venue["balance"]["sessions"],sales=False)
        result["complete_games"] = complete_smoke(planned)
        result["tournament"] = tournament_smoke(planned)
        result["planned"] = dict(coverage=state["percent"], pending=len(board), approved=False,
                                 validation=validate_game(planned))
    result.update(clean_second_generation=True, briefs=list(skill_state.AGENTS),
                  live_accounts="pending", live_studio="pending", published=False)
    quality.save(path, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def commands(sub):
    p = sub.add_parser("release-check", help="Verificar el proyecto, un juego nuevo y una segunda generación")
    p.set_defaults(handler=run)
