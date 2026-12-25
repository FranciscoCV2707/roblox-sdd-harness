"""Verificación local de la copia final y sus evidencias. No activa servicios ni ventas."""
from datetime import date
import re
from zipfile import BadZipFile, ZipFile
import xml.etree.ElementTree as ET

from . import (audioplan as ap, audioreview, audiorights, audiostudio, audiotake, commerceoffers,
               director, gameplan as gp, quality, stream15, toolchain as tc, workflow, worldart, worldqa)


def register(cmds):
    cmd = cmds.add_parser("audit", help="Revalidar el juego, ZIP, derechos y pruebas de la entrega completa")
    cmd.add_argument("base", help="Carpeta de la ejecución en build/production")
    cmd.add_argument("--init", action="store_true", help="Crear la ficha de revisión sin marcar aprobaciones")
    cmd.add_argument("--commercial", action="store_true", help="Exigir todas las evidencias también para aprobar")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checkpoint(base, stage, inputs):
    root = gp.local(base, stage)
    meta = gp.read(gp.local(root, "checkpoint.json"))
    files = workflow.inventory(root)
    binding = gp.digest(inputs)
    require(files and meta["files"] == files and meta["binding"] == binding
            and meta["seal"] == gp.digest([binding, files, meta["result"]]),
            "Cambió la fase " + stage + ". Compila en otra ejecución.")
    return files, meta["result"]


def package(base, report, files):
    path = gp.local(base, "delivery/game.zip")
    archive = report["archive_sha256"]
    place = report["sha256"]
    audio = report["audio"]
    inputs = [report["identity"], place, audio["sha256"], audio["credits"]]
    manifest, result = checkpoint(base, "delivery", inputs)
    require(manifest["game.zip"] == archive == result["archive_sha256"]
            and result["place_sha256"] == place and result["audio_sha256"] == audio["sha256"]
            and report["archive"] == path.relative_to(tc.ROOT).as_posix(),
            "El ZIP o su ruta no corresponden a la entrega.")
    expected = {"world/" + key: value for key, value in files.items()}
    expected["design.json"] = tc.file_sha(gp.local(base, "design.json"))
    with ZipFile(path) as zipped:
        names = zipped.namelist()
        allowed = set(expected) | {"LEEME.md"}
        if audio["credits"]:
            allowed.add("credits.txt")
        require(len(names) == len(set(names)) and set(names) == allowed, "Inventario inesperado en el ZIP.")
        for name, sha in expected.items():
            with zipped.open(name) as source:
                require(zipped.getinfo(name).file_size == gp.local(base, name).stat().st_size
                        and stream15.transfer(source) == sha, "Contenido incorrecto en el ZIP · " + name)
        if audio["credits"]:
            require(zipped.read("credits.txt").decode().splitlines() == audio["credits"],
                    "Faltan atribuciones en la entrega.")


def audio_checks(audio, source, issues, gaps):
    name, take = audio["id"], audio["take"]
    root, doc = audiotake.load(name, take)
    require(audio["sha256"] == gp.digest(doc), "Cambió la toma de audio.")
    markers = [text for text in source if "-- HarnessAudio/" in text]
    require(len(markers) == 1, "Falta un único mezclador de audio identificado en el lugar.")
    if audio["silent"] is True:
        issues.extend(audioreview.audit(root, doc)["blockers"])
        expected = audiostudio.tagged(root, doc, None, "preview").decode()
        require(audio["export_sha256"] is None and markers[0].strip() == expected.strip(),
                "Revisa el mezclador de ensayo.")
        gaps.append("Audio de ensayo silencioso. Revisa derechos, permisos e IDs y genera una copia con audio.")
        return
    require(audio["silent"] is False, "Estado de audio inválido.")
    try:
        _, _, rights = audiorights.examine(name, take, live=True)
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
        gaps.append("Revisa la ficha de derechos del audio · " + str(exc))
        return
    gaps.extend(rights["blockers"])
    if rights["export_sha256"] != audio["export_sha256"] or rights["credits"] != audio["credits"]:
        gaps.append("Cambió la autorización de audio. Repite la exportación con sus créditos.")
    elif rights["passed"]:
        expected = audiostudio.tagged(root, doc, rights["ids"], f"{name}/{take}/{audio['export_sha256']}")
        require(markers[0].strip() == expected.decode().strip(), "El lugar no contiene el audio autorizado.")


def review(path, binding, checks, init, gaps):
    if init and not path.exists():
        template = dict(schema=1, **binding, reviewer="", reviewed_on="", evidence="", observations="",
                        checks=dict.fromkeys(checks, False))
        with path.open("x", encoding="utf-8") as stream:
            stream.write(gp.encode(template))
    if not path.is_file():
        gaps.append("Prepara la ficha comercial con --init y registra la revisión del titular.")
        return
    data = gp.read(path)
    if data.get("schema") != 1 or any(data.get(k) != v for k, v in binding.items()):
        gaps.append("La ficha comercial pertenece a otra entrega.")
        return
    if not gp.meaningful(data.get("reviewer"), 2) or not all(
            gp.meaningful(data.get(k)) for k in ("evidence", "observations")):
        gaps.append("Identifica al revisor y documenta las evidencias y observaciones.")
    try:
        valid = date.fromisoformat(data["reviewed_on"]) <= date.today()
    except (TypeError, KeyError, ValueError):
        valid = False
    if not valid:
        gaps.append("Falta fecha de revisión válida.")
    for k in checks:
        if data.get("checks", {}).get(k) is not True:
            gaps.append("Confirmación pendiente · " + k)


def audit(base, init=False, commercial=False):
    spec = gp.read(gp.local(base, "design.json"))
    require(director.normalize(spec) == spec and base.parent.name == spec["id"], "Diseño no normalizado.")
    report = gp.read(gp.local(base, "full.json"))
    identity = report["identity"]
    require(re.fullmatch("[0-9a-f]{64}", identity) and base.name.endswith("-" + identity[:12])
            and report["id"] == spec["id"] and report["quality"] in ("standard", "professional")
            and isinstance(report["warnings"], list) and type(report["commercial_requested"]) is bool,
            "La ejecución no corresponde al informe completo.")
    params = report["parameters"]
    require(report["version"] == tc.VERSION and params["quality"] == report["quality"]
            and params["audio"] == report["audio"]["sha256"]
            and params["export"] == report["audio"]["export_sha256"]
            and identity == gp.digest([spec, tc.VERSION, report["warnings"], report["commercial_requested"],
                                       report["repairs"], params]), "La identidad del diseño o sus avisos cambiaron.")
    ap.slug(base.name[:-13])
    files, result = checkpoint(base, "world", identity)
    place = gp.local(base, "world/game.rbxlx")
    sha = files["game.rbxlx"]
    require(report["place"] == place.relative_to(tc.ROOT).as_posix() and sha == report["sha256"] == result["sha256"]
            and report["services"] == result["services"] and report["sales"] is False
            and report["published"] is False, "El informe y el lugar difieren.")
    for name, tests in (("tests.tap", ["WORLD-R" + str(i) for i in range(1, 6)]), ("bots.tap", ["PLAY-R1"])):
        quality.parse_tap(gp.local(base, "world/" + name).read_text(encoding="utf-8"), tests)
    checkpoint(base, "qa", [identity, sha])
    studio = worldqa.evidence(gp.local(base, "qa"))
    require(studio["place_sha256"] == sha, "QA pertenece a otra compilación.")
    package(base, report, files)
    if report["quality"] == "professional":
        ui = report["ui"]
        key = report["audio"]["id"].removeprefix("ost-")
        require(re.fullmatch("[a-f0-9]{16}", key), "Identificador de producción inválido.")
        directory = gp.local(base.parent, "interface-" + key)
        ui_files, options = checkpoint(directory, "ui", key)
        require(ui_files["interfaces.zip"] == ui["sha256"] == options["sha256"]
                and ui["archive"] == (directory/"ui/interfaces.zip").relative_to(tc.ROOT).as_posix()
                and all(ui[key] == value for key, value in options.items())
                and options["alternatives"] == 3 and options["devices"] == 6,
                "Revisa la comparación de interfaces.")
        skin=worldart.skin(ui,spec.get("hud","auto"))
        require(skin==params["skin"]==result["hud"]==report["hud"] and ui["installed"] is bool(skin)
                and ui["selection"]==skin.get("selected"), "La interfaz instalada cambió.")
    if spec.get("prop"):
        from . import props
        require(report["prop"]==result["prop"]==props.read(spec)[1] and
                report["prop"]["sha256"]==files["models/Exhibit.rbxmx"],"Cambió la licencia o la utilería.")
    source = [(p.text or "").replace("\r\n", "\n")
              for p in ET.parse(place).findall(".//Properties/*[@name='Source']")]
    issues, gaps = [], []
    issues.extend("Contraste insuficiente · " + k for k in worldart.inspect(spec)["issues"])
    audio_checks(report["audio"], source, issues, gaps)
    gaps.extend(report["warnings"])
    if not studio["passed"]:
        gaps.extend(studio["errors"] or ["Falta observar la ronda y el reinicio en Studio para esta copia."])
    checks = ["design", "commercial_rights", "third_party_assets", "platform_permissions", "credits",
              "visual_review", "listening", "device_tests", "privacy", "policy_review"]
    rooms = result.get("mechanics",{}).get("available",[])
    if rooms:
        require(result["mechanics"] == report.get("mechanics") == gp.read(base/"world/mechanics.json")
                and rooms == studio.get("rooms"), "Mecánicas en desacuerdo con la copia de pruebas.")
        tap = (base/"world/mechanics.tap").read_text(encoding="utf-8")
        quality.parse_tap(tap, ["PACK-"+key.upper()+"-R1" for key in rooms])
        checks.extend("play_"+key for key in rooms)
    if spec["persistence"]:
        checks.append("save_rejoin")
    services = report["services"]
    require(services["sales"] is False, "Las ventas deben permanecer desactivadas en el paquete.")
    if spec["monetization"] != "free":
        checks += ["ownership", "regional_prices", "receipts", "entitlements"]
        catalog = commerceoffers.catalog(spec.get("store", commerceoffers.BASE))
        expected = commerceoffers.content(catalog).decode().strip()
        require(services["catalog_sha256"] == gp.digest(catalog) and expected in [s.strip() for s in source],
                "El catálogo compilado no coincide con el diseño.")
        if services["shop"] != "configured" or not catalog["universe"]:
            gaps.append("Catálogo de simulación. Configura los IDs del titular y vuelve a compilar.")
    elif commercial or report["commercial_requested"]:
        gaps.append("Se pidió monetización y el diseño no declara productos ni pases.")
    binding = dict(identity=identity, design_sha256=gp.digest(spec), place_sha256=sha,
                   archive_sha256=report["archive_sha256"], audio_sha256=report["audio"]["sha256"],
                   export_sha256=report["audio"]["export_sha256"])
    path = gp.local(base, "commercial.json")
    review(path, binding, checks, init, gaps)
    gaps = list(dict.fromkeys(issues + gaps))
    return dict(**binding, passed=not (gaps if commercial else issues), technical=not issues,
                commercial_candidate=not gaps, commercial_blockers=gaps, blockers=gaps if commercial else issues,
                studio=studio["studio"], origin=studio["origin"], shop=services["shop"],
                evidence=path.relative_to(tc.ROOT).as_posix(), sales=False, published=False, approved=False,
                notice="Ventas desactivadas. El titular decide la activación y publicación.")


def run(args):
    name = args.base.replace("\\", "/").rstrip("/")
    require(re.fullmatch(r"build/production/[a-z][a-z0-9_-]{0,39}/[a-z][a-z0-9_-]{0,39}-[a-f0-9]{12}", name),
            "Usa la carpeta relativa de una entrega en build/production.")
    try:
        return audit(gp.local(tc.ROOT, name), args.init, args.commercial)
    except (OSError, ValueError, BadZipFile, ET.ParseError, TypeError, KeyError, AttributeError) as exc:
        message = "Revisa la integridad de la entrega · " + str(exc)
        return dict(passed=False, technical=False, commercial_candidate=False, blockers=[message],
                    commercial_blockers=[message], sales=False, published=False, approved=False)
