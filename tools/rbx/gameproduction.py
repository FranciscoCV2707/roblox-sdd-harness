"""Orquesta música, diseño, servicio, verificación y entrega local sin publicar."""
from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import (meter14, perf14, audioplan as ap, audioproduction, audiorights, audiostudio, audiotake, audioteam,
               gameplan as gp, jobqueue, production, release, toolchain as tc, workflow, worldart)

SURFACES = {"harbor": ["wood", "concrete"], "grove": ["grass", "dirt"],
            "orbit": ["metal", "concrete"], "dusk": ["dirt", "concrete"]}
THEMES = {"harbor": "laguna", "grove": "bosque", "orbit": "orbita", "dusk": "tinta"}


def register(cmds):
    cmd = cmds.add_parser("full", help="Generar juego, sonido, interfaz, pruebas y paquete de revisión")
    options(cmd)


def options(cmd):
    production.options(cmd)
    cmd.add_argument("--quality", choices=("standard", "professional"), default="professional")
    cmd.add_argument("--autonomous", action="store_true", help="Paralelizar UI y audio si hay capacidad")
    cmd.add_argument("--no-extra-cost", action="store_true", help="Política permanente, sin API de pago")
    cmd.add_argument("--groove", help="WAV local propio de percusión para el pulso de esta obra")
    cmd.add_argument("--use-reviewed-audio", action="store_true", help="Exigir IDs y permisos revisados")
    cmd.add_argument("--herdr", action="store_true", help="Preparar revisión de audio con Codex y Claude")
    cmd.add_argument("--execute-team", action="store_true", help="Enviar métricas de audio y, en produce, requisitos de misiones a sesiones autorizadas")
    cmd.add_argument("--session", default="roblox")
    cmd.add_argument("--budget", type=int, default=4000)


def soundtrack(spec, key, args, groove):
    professional = args.quality == "professional"
    name = "ost-" + key
    opts = SimpleNamespace(audio_cmd="production", id=name, take="main", style=spec["music"],
                           prompt=spec["genre"]+" · "+spec["title"]+" · "+spec["brief"], from_plan=False,
                           seed=spec["seed"], bars=16 if professional else 8, variation=0, recipe=None,
                           bpm=None, mode=None, key=None, score=None, studio=True, groove=args.groove,
                           variants=4 if professional else 2, surface=SURFACES[spec["theme"]])
    response = audioproduction.run(opts)
    if not response["passed"]:
        raise ValueError("Audio sin validar · " + ", ".join(response["blockers"]))
    take = response["take"]
    root, doc = audiotake.load(name, take)
    if groove and not all(doc["sources"][k].get("performance_sha256") == groove for k in ap.STEMS):
        raise ValueError("No coincide la interpretación de percusión.")
    token, credits = None, []
    if args.use_reviewed_audio:
        _, _, record = audiorights.examine(name, take)
        if not record["passed"]:
            raise ValueError("Audio sin permisos completos · " + ", ".join(record["blockers"][:3]))
        receipt = gp.read(audiorights.path(name, take))
        if receipt["experience"] != spec["id"] or audiorights.verify(doc, receipt)["export_sha256"] != record["export_sha256"]:
            raise ValueError("La revisión debe estar ligada al id de este diseño.")
        token, credits = record["export_sha256"], record["credits"]
    return dict(id=name, take=take, sha256=gp.digest(doc), silent=token is None, export_sha256=token,
                player=response["player"], preview=production.relative(root/"preview.wav"),
                report=response["report"], effects=len(doc["plan"]["effects"]), bars=doc["plan"]["bars"],
                warnings=response["warnings"], corrected=response["corrected"], credits=credits,
                cached=response["render"]["cached"], next=response["next"])


def install_audio(out, audio):
    name, take, token = audio["id"], audio["take"], audio["export_sha256"]
    ids, tag = None, "preview"
    if token is not None:
        root, doc, review = audiorights.examine(name, take)
        if not review["passed"] or token != review["export_sha256"]:
            raise ValueError("Los permisos han cambiado durante la compilación.")
        ids, tag = review["ids"], f"{name}/{take}/{token}"
    else:
        root, doc = audiotake.load(name, take)
    if audio["sha256"] != gp.digest(doc):
        raise ValueError("La toma actual ya no coincide con la verificada.")
    # Solo plantillas del proyecto. No incorporar scripts editables del directorio de escucha.
    for source in ("audio/Mixer.luau", "audio/Start.client.luau", "production/Footsteps.client.luau"):
        tc.write(out/"src/audio"/source.split("/")[-1], gp.local(tc.ROOT,"tools/"+source).read_bytes())
    tc.write(out/"src/audio/AudioConfig.luau", audiostudio.tagged(root, doc, ids, tag))
    project = gp.read(out/"default.project.json")
    project["tree"]["StarterPlayer"]["StarterPlayerScripts"]["AdaptiveAudio"] = {"$path": "src/audio"}
    ap.save(out/"default.project.json", project)


def analyze(out):
    if not tc.types_ready():
        raise ValueError("Instala las definiciones con setup antes de una compilación profesional.")
    mapping = out/"sourcemap.json"
    try:
        for cmd in [[tc.need("rojo"), "sourcemap", "default.project.json", "--output", mapping.name],
                    [tc.need("luau-lsp"), "analyze", "--definitions="+str(tc.CACHE/tc.TYPES),
                     "--sourcemap="+mapping.name, "src"]]:
            job = meter14.run(cmd, cwd=out, capture_output=True, text=True, encoding="utf-8", timeout=120)
            if job.returncode:
                raise ValueError("Análisis del juego · " + (job.stderr + job.stdout)[-1800:])
    finally:
        mapping.unlink(missing_ok=True)


def alternatives(spec, key, out):
    screens = ["menu", "hud", "inventory", "quests", "settings", "results"]
    if spec["monetization"] != "free":
        screens.append("shop")
    data = json.loads(release.invoke(tc.ROOT, "ui", "production", "ui-"+key,
                          "--prompt="+spec["genre"], "--title="+spec["title"][:40].strip(), "--theme", THEMES[spec["theme"]],
                          "--studio", "--autonomous", "--all-devices", "--no-extra-cost", "--screens", *screens))
    if (not data["passed"] or not data["simulated"]["passed"] or len(data["candidates"]) != 3
            or data["team"]["sent"]):
        raise ValueError("Falló la comparación de interfaces. Revisa build/ui.")
    raw = gp.local(tc.ROOT, data["archive"]).read_bytes()
    tc.write(out/"interfaces.zip", raw)
    return dict(alternatives=3, devices=6, screens=screens, sha256=tc.sha(raw),
                candidates=data["candidates"])


def package(base, out, game, audio, spec):
    folder = base/"world"
    assets = workflow.inventory(folder)
    if assets != gp.read(folder/"checkpoint.json")["files"] or assets["game.rbxlx"] != game["sha256"]:
        raise ValueError("Los archivos cambiaron antes del empaquetado.")
    note = ("# Ensayo en Roblox Studio\n\nAbre world/game.rbxlx y pulsa Jugar. Sigue la señal de cada estación. "
            "Al completar la ronda, comprueba el marcador y espera el reinicio. "
            "Para editar usa una copia de world con Rojo. El plano está en world/direction.html.\n\n"
            "La tienda no procesa compras reales. Antes de publicar verifica derechos, permisos, guardado, "
            "controles, audio y rendimiento en dispositivos reales.\n\n")
    if game.get("prop"):
        note += "## Modelo de la entrada\n\n" + "\n".join(game["prop"]["credits"]) + "\n\n"
    activities = game["mechanics"]["available"]
    if activities:
        from . import gameplay
        note += "## Actividades junto a la salida\n\n"
        for key in activities:
            note += "- " + gameplay.TITLES[key] + " · " + gameplay.PACKS[key][3] + ".\n"
        note += "\nRegresa a la ruta para entregar cada misión. Prueba cada sala antes de publicar. "
        note += ("El perfil conserva parcela, taller, historia e hitos. Studio solo simula la sesión.\n\n"
                 if spec["persistence"] else "Al salir se descarta el progreso.\n\n")
    note += ("Este archivo de prueba no reproduce la banda sonora. Escúchala en el reproductor local."
             if audio["silent"] else "Esta copia usa los identificadores revisados. Prueba permisos y volumen en Studio.")
    payload = {"LEEME.md": note.encode(), "design.json": gp.encode(spec).encode()}
    if audio["credits"]:
        payload["credits.txt"] = ("\n".join(audio["credits"])+"\n").encode()
    # Archivo reproducible, sin la copia instrumentada, registros, licencias privadas ni audio pendiente.
    target = out/"game.zip"
    with ZipFile(target, "x") as z:
        for f, sha in assets.items():
            raw = gp.local(folder, f).read_bytes()
            if tc.sha(raw) != sha:
                raise ValueError("Cambió un archivo del juego.")
            z.writestr(ZipInfo("world/"+f), raw, compress_type=ZIP_DEFLATED)
        for f, raw in payload.items():
            z.writestr(ZipInfo(f), raw, compress_type=ZIP_DEFLATED)
    with ZipFile(target) as z:
        if z.testzip() or tc.sha(z.read("world/game.rbxlx")) != game["sha256"]:
            raise ValueError("La entrega no contiene el lugar comprobado.")
    return dict(archive_sha256=tc.sha(target.read_bytes()), place_sha256=game["sha256"], audio_sha256=audio["sha256"])


def team(audio, args, base):
    if not args.herdr:
        return dict(mode="local", sent=False)
    opts = SimpleNamespace(id=audio["id"], take=audio["take"], session=args.session,
                           budget=args.budget, execute=args.execute_team)
    if not args.execute_team:
        preview = audioteam.run(opts)
        return dict(mode="preview", sent=False, slots=preview["slots"], budget=preview["budget"],
                    jobs=[{k:job[k] for k in ("agent","roles","estimate")} for job in preview["jobs"]])
    result = gp.local(base, "panels.json")
    job = gp.local(base, "requested.json")
    request = dict(audio=audio["sha256"], budget=args.budget)
    if job.exists():
        if not result.is_file() or gp.read(job) != request:
            raise ValueError("Revisa el envío anterior. Se evita consumir la cuota dos veces.")
        return gp.read(result)
    ap.save(job, request)
    outcome = dict(mode="herdr", **audioteam.run(opts))
    ap.save(result, outcome)
    return outcome


def run(args):
    if args.execute_team and not args.herdr:
        raise ValueError("--execute-team requiere --herdr.")
    if args.herdr and not 2000 <= args.budget <= 16000:
        raise ValueError("Usa de 2000 a 16000 tokens por panel.")
    plan = production.prepare(args)
    spec = plan["spec"]
    if "store" in spec:
        from . import commerceoffers
        commerceoffers.catalog(spec["store"])
    if args.groove:
        args.groove = args.groove.replace(chr(92), "/")
    groove = tc.sha(ap.local_file(args.groove, ".wav", 1100000).read_bytes()) if args.groove else None
    key = gp.digest([plan["identity"], args.quality, groove, ap.slug(args.run)])[:16]
    pro = args.quality == "professional"
    parallel = pro and args.autonomous and plan["slots"] >= 2 and perf14.workers() >= 2
    with jobqueue.exclusive("production.lock"):
        def design():
            # Reutilizar la comparación de UI incluso si después cambian los permisos de audio.
            if not pro:
                return dict(alternatives=0, installed=False)
            dest = gp.local(tc.ROOT, "build/production/"+spec["id"]+"/interface-"+key)
            path, result, cached = workflow.stage(dest, "ui", key, lambda out: alternatives(spec, key, out))
            return dict(result, archive=production.relative(path/"interfaces.zip"), cached=cached)

        if parallel:
            with ThreadPoolExecutor(max_workers=2) as pool:
                ui = pool.submit(design)
                audio = soundtrack(spec, key, args, groove)
                ui = ui.result()
        else:
            audio = soundtrack(spec, key, args, groove)
            ui = design()
        skin=worldart.skin(ui,spec.get("hud","auto"))
        ui.update(installed=bool(skin), selection=skin.get("selected"))
        audio["skin"]=skin
        params = dict(templates=plan["templates"], skin=skin, quality=args.quality, groove=groove, audio=audio["sha256"], export=audio["export_sha256"])
        plan["identity"] = gp.digest([spec, tc.VERSION, plan["warnings"], args.commercial, plan["repairs"], params])
        base = workflow.root(plan, args.run)
        game = production.build(plan, base, audio, pro)
        if game.get("prop"):
            names=game["prop"]["credits"]
            if not names:
                raise ValueError("Modelo sin atribuciones.")
        inputs = [plan["identity"], game["sha256"], audio["sha256"], audio["credits"]]
        path, info, cached = workflow.stage(base, "delivery", inputs, lambda out: package(base, out, game, audio, spec))
        archive = path/"game.zip"
        if tc.sha(archive.read_bytes()) != info["archive_sha256"]:
            raise ValueError("La entrega guardada ha cambiado.")
        blockers = list(game["warnings"]) + game["services"]["commercial_blockers"]
        if game["art"]["issues"]:
            blockers.append("Contraste insuficiente. Prueba --auto-repair.")
        if game["studio"] != "observed":
            blockers.append("Pendiente comprobar la copia en Studio.")
        if audio["silent"]:
            blockers.append("Mezclador sin IDs. Revisa composición, grabación y permisos.")
        if game["mechanics"]["available"]:
            blockers.append("Revisa individualmente los controles y la misión de cada sala.")
        blockers.append("Pendiente revisión humana de la entrega con production audit.")
        report = dict(game, identity=plan["identity"], parameters=params, audio=audio, ui=ui, parallel=parallel,
                      delivery_cached=cached, archive=production.relative(archive), archive_sha256=info["archive_sha256"],
                      base=production.relative(base), quality=args.quality, commercial_requested=args.commercial,
                      commercial_blockers=blockers, billing=False, team=dict(sent=False, mode="local"))
        ap.save(base/"full.json", report)
        report["team"] = team(audio, args, base)
        ap.save(base/"full.json", report)
        return report
