"""Declaraciones humanas ligadas a la obra, la grabación y su uso en una experiencia concreta."""
from datetime import date
import re
from urllib.parse import unquote

from . import audioplan as ap, audioreview, audiostudio, audiotake as at, gameplan as gp, rights, toolchain as tc

LICENSES = ("own", "CC0-1.0", "CC-BY-4.0", "AI", "contract")
CHECKS = ("composition", "recording", "performers", "commercial", "roblox", "promotion",
          "platform_grant", "third_party_checked", "similarity_reviewed", "listened")
NONCOMMERCIAL = re.compile(r"(?i)\bNC\b|non[- ]?commercial|no comercial|\bmusicgen\b")
MARKER = re.compile(r"-- HarnessAudio/([a-z0-9_-]+)/([a-z0-9_-]+)/([a-f0-9]{64})\b")


def path(name, take):
    return gp.local(tc.ROOT, f"compliance/audio/{ap.slug(name)}/{ap.slug(take)}.json")


def draft(doc):
    groups, tracks = {}, {}
    for key, src in doc["sources"].items():
        origin = src["origin"]
        group = "internal" if origin == "synth" else "input-" + key
        groups[group] = dict(author="", source="", license="", proof="", modifications="", credit="",
                             inputs=[], no_external_inputs=False)
        if src.get("declaration_sha256"):
            groups[group]["license"] = src["license"]
        if src.get("performance_sha256"):
            groups[group].update(performance_sha256=src["performance_sha256"], performance_proof="")
        if origin in ("ai", "ace-step"):
            groups[group].update(model=src.get("model", ""), plan="", terms="", references="",
                                 weights="", weights_license="", weights_proof="")
        tracks[key] = dict(sha256=doc["files"][key + ".wav"], origin=origin, group=group,
                           asset_id="", revision="", permission=False)
    return dict(schema=1, take_sha256=gp.digest(doc), experience="", reviewer="", reviewed_on="",
                checks={k: False for k in CHECKS}, evidence="", groups=groups, tracks=tracks,
                studio=dict(checked=False, observations="", tested_export=""))


def _license(row, origin):
    # Las licencias del software y las fuentes tipográficas no autorizan por sí mismas una pista.
    links = " ".join(unquote(str(row.get(k, ""))) for k in ("proof", "source", "terms", "weights_proof"))
    if NONCOMMERCIAL.search(links.replace("_", "-")) or re.search(r"(?i)creativecommons[.]org/licenses/by-(?:nd|sa)", links):
        return "las condiciones de la evidencia requieren revisión adicional"
    if row.get("license") == "CC-BY-4.0" and "creativecommons.org/" in links and "/by/4.0" not in links:
        return "la evidencia no coincide con CC BY 4.0"
    if row.get("license") == "CC0-1.0" and "creativecommons.org/" in links and "/zero/1.0" not in links:
        return "la evidencia no coincide con CC0"
    if row.get("license") not in LICENSES:
        return "licencia desconocida o no aplicable al audio"
    if origin in ("ace-step", "ai") and row["license"] != "AI":
        return "identifica el modelo y sus condiciones de generación"
    if origin == "licensed" and row["license"] == "own":
        return "falta la licencia de la grabación externa"
    if row["license"] == "AI":
        if (not rights.link(row.get("terms")) or not rights.link(row.get("weights_proof"))
                or not rights.text(row.get("weights")) or row.get("weights_license") not in
                ("MIT", "Apache-2.0", "CC0-1.0", "CC-BY-4.0", "contract", "own")
                or NONCOMMERCIAL.search(" ".join(str(row.get(k)).replace("_", "-") for k in ("model", "terms", "weights", "weights_proof")))):
            return "faltan permisos verificables del modelo, pesos o resultados"
        if row["weights_license"] == "CC-BY-4.0" and not rights.text(row.get("credit")):
            return "falta la atribución del modelo"
        if origin == "ace-step" and row.get("model") != "acestep-v15-turbo":
            return "el modelo no coincide con el recibo"
    # La licencia se contrasta con el mismo comprobador que usa el resto del proyecto.
    return rights.check_row("track", dict(row, dependencies=[], sha256="bound", commercial=True,
                                         roblox=True, third_party_checked=True), {"sha256": "bound"}, {})


def verify(doc, record, remote=True, live=False):
    errors, ids, credits = [], {}, []
    if (record.get("schema") != 1 or record.get("take_sha256") != gp.digest(doc)
            or set(record.get("tracks", {})) != set(doc["sources"])):
        raise ValueError("La declaración de derechos no corresponde a esta toma.")
    try:
        reviewed = date.fromisoformat(record["reviewed_on"])
        if reviewed > date.today():
            raise ValueError
    except (TypeError, KeyError, ValueError):
        errors.append("Falta fecha de revisión válida.")
    if not all(rights.text(record.get(k)) for k in ("experience", "reviewer", "evidence")):
        errors.append("Identifica experiencia, revisor y evidencia.")
    for key in CHECKS:
        if record["checks"].get(key) is not True:
            errors.append("Pendiente · " + key)
    for key, src in doc["sources"].items():
        item = record["tracks"][key]
        if item.get("sha256") != doc["files"][key+".wav"] or item.get("origin") != src["origin"]:
            errors.append("Cambió el origen o audio · " + key)
        if remote:
            uri = item.get("asset_id")
            if (not isinstance(uri, str) or not re.fullmatch(r"rbxassetid://[1-9][0-9]{0,19}", uri)
                    or uri in ids.values() or not rights.text(item.get("revision")) or item.get("permission") is not True):
                errors.append("Falta ID único, revisión o permiso de experiencia · " + key)
            else:
                ids[key] = uri
        basis = record["groups"][item["group"]]
        if src.get("declaration_sha256") and basis.get("license") != src["license"]:
            errors.append("La licencia no coincide con la declaración de la grabación · " + key)
        if src.get("performance_sha256") and (basis.get("performance_sha256") != src["performance_sha256"]
                or not rights.text(basis.get("performance_proof"))):
            errors.append("Falta la evidencia de la interpretación rítmica · " + key)
        error = _license(basis, src["origin"])
        if error:
            errors.append(key + " · " + error)
        inputs = basis.get("inputs")
        if (not isinstance(inputs, list) or len(inputs) > 128
                or basis.get("no_external_inputs") is not (not inputs)):
            errors.append("Declara muestras, bancos, grabaciones y demás entradas · " + key)
            continue
        for dep in inputs:
            error = _license(dep, "licensed")
            if error or not all(dep.get(k) is True for k in ("commercial", "roblox", "promotion", "third_party_checked", "platform_grant")):
                errors.append(key + " · insumo externo sin permisos completos · " + (error or "revisa permisos"))
        for row in [basis, *inputs]:
            if rights.text(row.get("credit")):
                credits.append(f"{row.get('author')} · {row.get('license')} · {row['credit']}")
    export = gp.digest({k: v for k, v in record.items() if k != "studio"})
    if live:
        studio = record["studio"]
        if (studio.get("checked") is not True or studio.get("tested_export") != export
                or not rights.text(studio.get("observations"))):
            errors.append("Falta la prueba real en Studio para esta exportación.")
    return dict(passed=not errors, blockers=errors, ids=ids, export_sha256=export, credits=sorted(set(credits)))


def examine(name, take, *, remote=True, live=False):
    root, doc = at.load(name, take)
    audit = audioreview.audit(root, doc)
    receipt = path(name, take)
    if not receipt.exists():
        raise ValueError("Usa audio rights " + name + " --take " + take + " --init y revisa la ficha.")
    data = gp.read(receipt)
    result = verify(doc, data, remote, live)
    result["blockers"].extend(audit["blockers"])
    result.update(passed=not result["blockers"], technical=audit["passed"], studio_checked=live and
                  not result["blockers"], published=False, warnings=audit["warnings"])
    return root, doc, result


def register(cmds):
    cmd = cmds.add_parser("rights", help="Revisar composición, grabación, insumos y licencia de plataforma")
    cmd.add_argument("id")
    cmd.add_argument("--take", default="main")
    group = cmd.add_mutually_exclusive_group()
    group.add_argument("--init", action="store_true")
    group.add_argument("--before-upload", action="store_true")
    group.add_argument("--live", action="store_true", help="Exigir evidencia del ensayo en Studio")
    export = cmds.add_parser("export", help="Compilar el modelo con IDs de audio revisados para probar en Studio")
    export.add_argument("id")
    export.add_argument("--take", default="main")


def run(args):
    name, take = args.id, args.take
    if args.audio_cmd == "rights" and args.init:
        _, doc = at.load(name, take)
        receipt = path(name, take)
        receipt.parent.mkdir(parents=True, exist_ok=True)
        with receipt.open("x", encoding="utf-8") as stream:
            stream.write(gp.encode(draft(doc)))
        return dict(receipt=receipt.relative_to(tc.ROOT).as_posix(), reviewed=False, published=False)
    root, doc, result = examine(name, take, remote=not getattr(args, "before_upload", False),
                                live=getattr(args, "live", False))
    if args.audio_cmd == "export" and result["passed"]:
        tag = f"{name}/{take}/{result['export_sha256']}"
        result.update(audiostudio.build(root, doc, result["ids"], tag))
    return result


def project_check(text, blockers, checked):
    """Solo afecta a proyectos que incluyan una configuración de audio del harness."""
    if "-- HarnessAudio/" not in text:
        return
    matches = list(MARKER.finditer(text))
    if len(matches) != text.count("-- HarnessAudio/"):
        blockers.append("Mezclador de prueba o etiqueta sin autorización de audio.")
    for match in matches:
        name, take, sha = match.groups()
        if sha not in checked:
            root, doc, result = examine(name, take, live=True)
            blockers.extend(result["blockers"])
            if result["export_sha256"] != sha:
                blockers.append("Los derechos de audio han cambiado. Repite audio export.")
            tag = f"{name}/{take}/{sha}"
            expected = audiostudio.tagged(root, doc, result["ids"], tag).decode() if result["passed"] else ""
            checked[sha] = (name, take, expected, result["credits"])
        n, t, expected, _ = checked[sha]
        if (name, take) != (n, t) or not expected or expected.strip() != text.strip().replace("\r\n", "\n"):
            blockers.append("La configuración del juego no coincide con los IDs revisados.")
