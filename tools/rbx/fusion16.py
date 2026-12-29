"""Componer un lugar nuevo con referencias resueltas. Nunca ejecutar scripts del juego."""
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from . import (compare16, contract16, evaluation23, evidence16, gameplan as gp, meter14, parts16,
               rebirthxml, score16, toolchain as tc, variants16 as v)


# El programa es fijo. El contenido del lugar entra como datos binarios en un proceso aparte.
CHECK = """local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local luau = require("@lune/luau")
local place = roblox.deserializePlace(fs.readFile("Juego.rbxlx"))
local instances = place:GetDescendants()
local n = 0
for _, item in instances do
    if item:IsA("LuaSourceContainer") then
        luau.compile(item.Source)
        n += 1
    end
end
print("VALIDADO", #instances, n)
"""


def check(raw):
    info = rebirthxml.inspect(raw)
    parts16.index(raw)
    with tempfile.TemporaryDirectory(prefix="rbx-variant-") as tmp:
        root = Path(tmp).resolve()
        (root / "Juego.rbxlx").write_bytes(raw)
        (root / "Comprobar.luau").write_bytes(CHECK.encode())
        result = meter14.run([tc.need("lune"), "run", "Comprobar.luau"], cwd=root, capture_output=True,
                             timeout=60, stdin=subprocess.DEVNULL)
        expected = [b"VALIDADO", str(info["instances"]).encode(), str(info["scripts"]).encode()]
        v.require(result.returncode == 0 and result.stdout.split()[-3:] == expected,
                  "Lune no pudo leer todas las instancias y compilar los scripts. Revisa el XML y la sintaxis.")
    return dict(place_sha256=info["sha256"], instances=info["instances"], compiled=info["scripts"],
                deserialized=True, executed=False, studio="pending", rights="pending", published=False)


def compose(raw, idx, doc, selection):
    chosen = {}
    for name, source in selection.items():
        path = doc["components"][name]["path"]
        if source != "a":
            chosen[path] = (raw[source], idx[source][path]["sha256"])
    combined = parts16.merge(raw["a"], chosen)
    contract16.require_shape(doc, selection, parts16.index(combined))
    return combined, check(combined)


def attempt(raw, idx, doc, report, args, verify=None):
    def assemble(choices):
        out, checked = compose(raw, idx, doc, choices)
        if verify:
            report["project"] = verify(choices, out)
        return out, checked

    selected = report["selection"]
    try:
        output, checked = assemble(selected)
        return output, checked, []
    except ValueError as exc:
        if not args.auto_fix or all(source == "a" for source in selected.values()):
            raise
        issue = str(exc)
    from . import selection19
    fixed = {s.partition("=")[0] for s in args.pick}
    groups = compare16._groups(doc["components"]).values()
    for attempt_no, corrected in enumerate(selection19.alternatives(report, groups, fixed), 1):
        try:
            output, checked = assemble(corrected)
        except ValueError:
            continue
        report["selection"] = corrected
        changes = {k: source for k, source in corrected.items() if selected[k] != source}
        for key, source in changes.items():
            report["components"][key]["warnings"].append("Tras el conflicto se eligió " + source.upper() + ".")
        return output, checked, [dict(reason=issue, attempts=attempt_no, replacements=changes,
                                      restored=[k for k, source in changes.items() if source == "a"])]
    raise ValueError("No hay una combinación válida respetando las selecciones. " + issue)


def export(folder, state, raw, checks, selection, repairs, comparison, origin):
    from . import licenses19
    v.check_export(raw)
    licenses = licenses19.report(folder, state, licenses19.inventory(state, raw, selection))
    receipt = dict(licenses=licenses, schema=1, version=tc.VERSION, experiment=state["id"], origin=origin, base=state["base"],
                   selection=selection, checks=checks, repairs=repairs, comparison=comparison,
                   contract_sha256=gp.digest(state["contract"]),
                   inputs={s: state["slots"][s]["sha256"] for s in v.keys(state)})
    stamp = gp.digest(receipt)
    parent = gp.local(tc.ROOT, "build/variants/" + state["id"])
    dest = gp.local(parent, stamp[:20])
    parent.mkdir(parents=True, exist_ok=True)
    code = gp.encode(receipt).encode()
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            stage = Path(tmp)
            (stage / "Juego.rbxlx").write_bytes(raw)
            (stage / "Resultado.json").write_bytes(code)
            with ZipFile(stage / "Juego.zip", "w", ZIP_DEFLATED) as archive:
                for name in ("Juego.rbxlx", "Resultado.json"):
                    archive.write(stage / name, name)
            stage.rename(dest)
    v.require(tc.file_sha(gp.local(dest,"Juego.rbxlx")) == checks["place_sha256"]
              and tc.file_sha(gp.local(dest,"Resultado.json")) == tc.sha(code),
              "La entrega fue modificada. Conserva tus ediciones fuera del directorio de salida.")
    archive = gp.local(dest, "Juego.zip")
    with ZipFile(archive) as z:
        v.require(sorted(z.namelist()) == ["Juego.rbxlx", "Resultado.json"] and
                  z.getinfo("Juego.rbxlx").file_size == len(raw) and z.getinfo("Resultado.json").file_size == len(code)
                  and z.read("Juego.rbxlx") == raw and z.read("Resultado.json") == code, "ZIP alterado.")
    row = dict(v.snapshot(folder, raw, origin), stamp=stamp, selection=selection,
               receipt=v.location(dest / "Resultado.json"), checks=checks,
               export=v.location(dest / "Juego.rbxlx"), archive=v.location(archive),
               archive_sha256=tc.file_sha(archive))
    prior = state["slots"].get("final", {})
    if prior.get("stamp") == stamp and "bundle" in prior:
        v.require(tc.file_sha(gp.local(tc.ROOT,prior["bundle"])) == prior["bundle_sha256"],
                  "Se modificó Versiones.zip. Conserva tus ediciones en otra ruta.")
        row.update(bundle=prior["bundle"], bundle_sha256=prior["bundle_sha256"])
    if prior.get("sha256") != row["sha256"]:
        state["evidence"].pop("final", None)
    state["slots"]["final"] = row
    state["revisions"] = list(dict.fromkeys([*state["revisions"], stamp]))[-256:]
    if state.get("git"):
        v.checkpoint(folder, state)
    v.save(folder, state)
    return dict(row, licenses=licenses, repairs=repairs, git=state.get("git"), approved=False, published=False,
                changed=row["sha256"] != state["base"])


def rollback(folder, state, reasons):
    raw = v.content(folder, state["base"])
    selection = dict.fromkeys(state["contract"]["components"], "a")
    return export(folder, state, raw, check(raw), selection, reasons, None, "rollback")


def audit(folder, state, auto_fix=False):
    v.require("final" in state["slots"], "No hay una fusión vigente. Ejecuta variants merge.")
    final = state["slots"]["final"]
    doc = v.read_json(gp.local(tc.ROOT, final["receipt"]))
    v.require(gp.digest(doc) == final["stamp"] and doc["contract_sha256"] == gp.digest(state["contract"])
              and doc["inputs"] == {s: state["slots"][s]["sha256"] for s in v.keys(state)}
              and final["sha256"] == tc.file_sha(gp.local(tc.ROOT, final["export"]))
              and final["archive_sha256"] == tc.file_sha(gp.local(tc.ROOT, final["archive"])),
              "Cambiaron los insumos o archivos de la entrega.")
    if "bundle" in final:
        v.require(tc.file_sha(gp.local(tc.ROOT, final["bundle"])) == final["bundle_sha256"],
                  "Se modificó la entrega de proyectos Rojo.")
        if "licenses" in doc:
            from . import delivery17
            delivery17.validate(folder, state)
    raw = v.content(folder, final["sha256"])
    if doc["origin"] == "merged":
        originals, idx, contract = contract16.matrices(folder, state)
        rebuilt, checks = compose(originals, idx, contract, doc["selection"])
        v.require(raw == rebuilt and checks == doc["checks"], "La fusión dejó de ser reproducible.")
    else:
        v.require(tc.sha(raw) == state["base"], "La reversión no coincide con A.")
        check(raw)
    base, measured = (evidence16.latest(state, k) for k in ("a", "final"))
    regressions = score16.regressions(base.get("metrics"), measured.get("metrics"))
    from . import licenses19, playtest19
    licenses = licenses19.report(folder, state, licenses19.inventory(state, raw, doc["selection"]))
    pending = []
    if licenses["status"] != "declared":
        pending.append("Revisa procedencia y permisos con variants licenses para la entrega final.")
    elif doc.get("licenses") != licenses:
        pending.append("Repite la fusión para incluir la declaración vigente en la entrega.")
    if not base.get("playtest") or not measured.get("playtest"):
        pending.append("Faltan pruebas de juego comparables de A y final.")
    if measured.get("playtest"):
        regressions.extend(playtest19.regressions(base.get("playtest"), measured["playtest"]))
    if not (base.get("metrics") and measured.get("metrics")):
        pending.append("Faltan mediciones comparables de rendimiento de A y final.")
    for key in doc["selection"]:
        before = base.get("components", {}).get(key, {})
        after = measured.get("components", {}).get(key, {})
        for row in (before, after):
            if row.get("visual"):
                for field in ("sha256", "reference_sha256"):
                    if row["visual"][field]:
                        evidence16.verified_png(folder, row["visual"][field])
        if not after.get("visual"):
            pending.append("Falta captura final · " + key)
        elif after["visual"]["status"] == "reject":
            regressions.append("Captura final rechazada · " + key)
        elif not before.get("visual"):
            pending.append("Falta captura base · " + key)
        else:
            a, b = before["visual"], after["visual"]
            if score16._visual_id(a) != score16._visual_id(b):
                pending.append("Las capturas no son comparables · " + key)
            elif a["score"] - b["score"] > 10:
                regressions.append("Bajó la puntuación visual · " + key)
        if "quality" in before and "quality" in after and before["quality"] - after["quality"] > 10:
            regressions.append("Bajó la valoración humana · " + key)
    rubric = evaluation23.audit(state, doc["selection"], pending, regressions)
    report = dict(licenses=licenses, rubric=rubric, reproducible=True, place_sha256=final["sha256"], regressions=regressions,
                  pending=pending, studio="pending", approved=False, passed=not regressions)
    if regressions and auto_fix and state["base"] != final["sha256"] and not evaluation23.blockers(rubric, "a"):
        report["recovery"] = rollback(folder, state, regressions)
    return report


def run(folder, state, args):
    if args.variant_action == "rollback":
        return rollback(folder, state, ["Reversión explícita a la base."])
    if args.variant_action == "audit":
        result = audit(folder, state, args.auto_fix)
        if getattr(args, "integrations", False) and result["passed"]:
            from . import equip18
            result["integrations"] = equip18.audit(state)
        return result
    report, images, raw, idx = compare16.evaluate(folder, state, args.threshold, args.pick)
    v.require(not evaluation23.blockers(report["rubric"], "a"),
              "A tiene incidencias críticas pendientes. Corrige la base antes de fusionar.")
    from . import triple17
    def verify(selection, output):
        if triple17.local_projects(state, selection):
            return triple17.validate_final(folder, state, selection, output)
        return triple17.validate_mixed(folder, state, selection, output)
    if triple17.can_validate(state):
        for key, blob in raw.items():
            if state["slots"][key]["origin"] == "complete":
                v.check_export(blob)
    merged, checks, repairs = attempt(raw, idx, state["contract"], report, args,
                                      verify if triple17.can_validate(state) else None)
    report["next_round"] = evaluation23.next_round(report, state["contract"])
    if getattr(args, "require_licenses", False):
        from . import licenses19
        summary = licenses19.report(folder, state, licenses19.inventory(state, merged, report["selection"]))
        v.require(summary["status"] == "declared", "Esta combinación carece de una declaración de licencias vigente.")
    summary = compare16.write(folder, report, images)
    result = export(folder, state, merged, checks, report["selection"], repairs,
                    summary["comparison_sha256"], "merged")
    if "project" in report:
        from . import delivery17
        result["project"] = report["project"]
        result.update(delivery17.package(folder, state, {**summary, **result}))
    return {**summary, **result}


def register(add):
    p = add("merge", "Seleccionar piezas, resolver referencias y validar un lugar nuevo con Lune")
    compare16.options(p)
    p.add_argument("--require-licenses", action="store_true", help="Exigir revisión registrada para esta combinación")
    p.add_argument("--auto-fix", action="store_true", help="Probar alternativas compatibles si la composición falla")
    p = add("audit", "Recomponer la entrega y revisar regresiones con evidencia final")
    p.add_argument("--auto-fix", action="store_true", help="Volver a A ante regresiones medidas")
    p.add_argument("--strict", action="store_true", help="Fallar también cuando falten mediciones")
    p.add_argument("--integrations", action="store_true", help="Comprobar el último ZIP equipado y sus proyectos")
    add("rollback", "Recuperar A como entrega nueva sin borrar las anteriores")
