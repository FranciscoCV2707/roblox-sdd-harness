"""Síntesis local a partir de observaciones acotadas. El XML de terceros nunca entra en compose."""
from collections import Counter, defaultdict
import math
from statistics import median
from types import SimpleNamespace

from . import (compare16, evaluation23, evaluation25, fusion16, gameplan as gp, jobqueue, layers23, parts16,
               rebirthxml, scope27, toolchain as tc, triple17, variants16 as v, worldart)


ROOTS = ("Workspace", "Lighting", "StarterGui", "SoundService", "StarterPlayer",
         "ReplicatedStorage", "ServerScriptService")
RULES, TARGETS = evaluation25.RULES, evaluation25.TARGETS
# Servicio, clase, propiedad, límites de una observación útil para la biblioteca local.
FIELDS = {
    "camara": ("Workspace", "Camera", "FieldOfView", 50, 95),
    "interaccion": ("Workspace", "Highlight", "FillTransparency", 0, 1),
    "iluminacion": ("Lighting", "ColorCorrectionEffect", "Contrast", -0.25, 0.25),
    "botones": ("StarterGui", "UIStroke", "Thickness", 1, 6),
    "audio": ("SoundService", "EqualizerSoundEffect", "HighGain", -12, 0),
}


def _contract(folder, slot, digest, directory="behaviors"):
    path = gp.local(folder, directory + "/" + slot + ".json")
    if not path.exists():
        return {}
    try:
        doc = v.read_json(path, 2048)
    except (ValueError, RecursionError) as exc:
        raise ValueError("JSON de comportamiento inválido en " + slot) from exc
    v.require(isinstance(doc, dict) and set(doc) == {"schema", "place_sha256", "targets"}
              and type(doc["schema"]) is int and doc["schema"] == 1 and doc["place_sha256"] == digest
              and evaluation25.valid(doc["targets"]),
              "Objetivo desconocido o contrato ajeno al XML de " + slot)
    return dict(sha256=gp.digest(doc), targets=doc["targets"])


def _embedded(place):
    """Preferencias de un generador dinámico. Nunca interpretar instrucciones ni analizar Luau."""
    root = place.named.get("ReplicatedStorage")
    folder = place.named.get("ReplicatedStorage/SDD24Behavior")
    if root is None or folder is None or root.get("class") != "ReplicatedStorage" or folder.get("class") != "Folder":
        return {}
    targets = {}
    for child in folder.findall("Item"):
        kind, key, props = rebirthxml._item(child)
        value = props.get("Value")
        if (kind != "StringValue" or key not in TARGETS or key in targets or child.find("Item") is not None
                or value is None or value.tag != "string" or len(value) or value.text not in TARGETS[key]):
            return dict(valid=False)
        targets[key] = value.text
    return dict(valid=True, targets=targets) if targets else dict(valid=False)


def _number(node, low, high):
    if node is None or len(node) or not node.text or len(node.text) > 32:
        return None
    try:
        value = float(node.text)
    except ValueError:
        return None
    return value if math.isfinite(value) and low <= value <= high else None


def _vector(node, tag, axes, low, high):
    if node is not None and node.tag == tag and all(len(node.findall(c)) == 1 for c in axes):
        values = [_number(node.find(c), low, high) for c in axes]
        if None not in values:
            return values


def _observations(place):
    samples, anchors, contrast = defaultdict(list), set(), []
    hidden = set()
    for path, node in place.named.items():
        kind, _, props = rebirthxml._item(node)
        root, parent = path.split("/")[0], path.rpartition("/")[0]
        if parent in hidden or any(p in props and props[p].text != "true" for p in ("Enabled", "Visible")):
            hidden.add(path)
            continue
        if root not in ROOTS or place.rows[root]["class"] != root:
            continue
        for key, (service, cls, field, low, high) in FIELDS.items():
            if root != service or kind != cls or field not in props or props[field].tag not in ("float", "double"):
                continue
            if key == "botones" and place.rows[parent]["class"] not in ("TextButton", "ImageButton"):
                continue
            value = _number(props[field], low, high)
            if value is not None:
                samples[key].append(value)
        if root == "StarterGui" and kind in ("TextLabel", "TextButton", "TextBox"):
            if any(p in props and _number(props[p], 0, 0) != 0 for p in ("TextTransparency", "BackgroundTransparency")):
                continue
            colors = [_vector(props.get(k), "Color3", "RGB", 0, 1) for k in ("TextColor3", "BackgroundColor3")]
            if all(colors):
                contrast.append(worldart.contrast(*("".join(f"{round(n*255):02x}" for n in c) for c in colors)))
        if root == "Workspace" and kind in ("Part", "MeshPart", "SpawnLocation"):
            if kind == "SpawnLocation" or any(c.get("class") == "ProximityPrompt"
                    and c.findtext("Properties/*[@name='Enabled']", "true") == "true" for c in node.findall("Item")):
                coords = _vector(props.get("CFrame"), "CoordinateFrame", "XZ", -100000, 100000)
                if coords:
                    anchors.add(tuple(coords))
        if root == "Workspace" and kind == "Frame" and place.rows[parent]["class"] == "SurfaceGui":
            size = _vector(props.get("Size"), "UDim2", ("XS", "XO"), -1, 1)
            if size and size[1] == 0 and 0.1 <= size[0] <= 0.8:
                samples["senales"].append(size[0])
    result = {k: dict(target=round(median(vals), 4), samples=len(vals)) for k, vals in samples.items()}
    if contrast:
        result["interfaz"] = dict(samples=len(contrast), min_contrast=round(min(contrast), 2),
                                  target="contrast" if min(contrast) >= 4.5 else None)
    if len(anchors) >= 3:
        span = max(max(axis)-min(axis) for axis in zip(*anchors))
        result["mapa"] = dict(samples=len(anchors), span_studs=round(span, 2),
                              target="compact" if span <= 48 else "spacious")
    return result


def readings(place):
    signals = _observations(place)
    structure = evaluation25.structure(place)
    targets = {k: r["target"] for k, r in signals.items() if r["target"] is not None}
    if signals.get("interfaz", {}).get("min_contrast", 21) < 4.5:
        targets["interfaz"] = "contrast"
    elif structure["small_fixed_buttons"]:
        targets["interfaz"] = "touch"
    legacy, embedded = _embedded(place), evaluation25.embedded(place)
    targets.update(legacy.get("targets", {}))
    targets.update(embedded.get("targets", {}))
    return dict(observations=signals, structure=structure, targets=targets,
                embedded=legacy, embedded25=embedded)


def _compare(folder, donors):
    records, raw, idx, known = {}, {}, {}, {}
    for slot in sorted(donors):
        path = donors[slot]
        v.require(v.file(folder, path.stem) == path, "El donante debe estar en la cuarentena del torneo.")
        blob = raw[slot] = v.content(folder, path.stem)
        place = parts16._Place(blob)
        index = idx[slot] = place.rows
        shape = gp.digest(index)
        contract = _contract(folder, slot, path.stem)
        review = _contract(folder, slot, path.stem, "reviews")
        data = readings(place)
        data["targets"].update(review.get("targets", {}))
        data["targets"].update(contract.get("targets", {}))
        records[slot] = dict(place_sha256=path.stem, tree_sha256=shape, instances=len(place.keys),
                             scripts=sum(n.get("class") in rebirthxml.SCRIPTS for n in place.keys),
                             duplicate_of=known.get(shape), contract=contract, review=review,
                             **data, executed=False, rights="pending", approved=False)
        known.setdefault(shape, slot)
    diversity = evaluation23.diversity(raw, idx, {"components": {k: {"path": k} for k in ROOTS}})
    diversity["visual"] = evaluation25.compare_donors(folder, records)
    return records, diversity


def _objective(key, value, slot, profile):
    """Devolver una pérdida a minimizar y la lectura local. None significa incompatibilidad."""
    m = profile["metrics"]
    if key == "mapa":
        if m.get("connected") and m.get("stations", 0) > 0 and m.get("route_studs", 0) > 0:
            length = m["route_studs"]
            return (length if value == "compact" else -length), length
    elif key == "interfaz":
        if m.get("screens", 0) >= 6 and m.get("tap_px", 0) >= 44 and m.get("min_contrast", 0) >= 4.5:
            reading = m[dict(contrast="min_contrast", compact="peak_coverage_pct", touch="tap_px")[value]]
            return (reading if value == "compact" else -reading), reading
    elif key == "mecanicas":
        if RULES[slot] == value and m.get("simulated") and m.get("sessions", 0) and m.get("activations", 0):
            return 0, m["activations"]
    else:
        p = layers23.PROFILES[slot]
        reading = dict(camara=70+p[4], iluminacion=p[2], interaccion=p[7],
                       botones=p[8], senales=p[10], audio=p[11][2])[key]
        if m.get("checks") == 3:
            return round(abs(value-reading), 5), reading


def _criterion(key, target):
    if key == "mapa":
        return "Menor ruta conectada en studs." if target == "compact" else "Mayor ruta conectada en studs."
    if key == "mecanicas":
        return "Variante solicitada con activaciones en la simulación de reglas."
    if key == "interfaz":
        return {"contrast": "Mayor contraste mínimo.", "compact": "Menor cobertura máxima en porcentaje.",
                "touch": "Mayor lado táctil mínimo en píxeles."}[target]
    field = FIELDS[key][2] if key in FIELDS else "Size.X.Scale"
    return "Valor local más cercano a la mediana de " + field + "."


def _proposal(row, key, winner, votes):
    if key in TARGETS:
        counts = Counter(votes.values())
        ranking = counts.most_common()
        if len(ranking) > 1 and ranking[0][1] == ranking[1][1]:
            return dict(status="conflict", votes=votes)
        target = ranking[0][0]
    else:
        target = median(votes.values())
    result = dict(votes=votes, target=target, readings={}, status="unavailable",
                  criterion=_criterion(key, target), scores=row["scores"],
                  blocked=[s for s in row["blocked"] if row["blocked"][s]])
    if set(row["weights"]) != {"technical"}:
        return dict(result, status="preserved_evidence")
    scores = row["scores"]
    if scores[winner] is None or scores["a"] is None:
        return result
    floor = result["minimum_score"] = max(scores["a"], scores[winner]-3)
    choices = []
    for slot, profile in row["profiles"].items():
        if row["blocked"][slot] or scores[slot] is None or scores[slot] < floor:
            continue
        measured = _objective(key, target, slot, profile)
        if measured is not None:
            loss, reading = measured
            result["readings"][slot] = reading
            choices.append((loss, -scores[slot], slot != winner, slot))
    if choices:
        candidate = min(choices)[-1]
        result.update(candidate=candidate, status="matched" if candidate == winner else "proposed")
    return result


def _trial(folder, state, raw, idx, selection):
    output, checks = fusion16.compose(raw, idx, state["contract"], selection)
    project = triple17.validate_final(folder, state, selection, output)
    v.require(project["typechecked"] and project["tree_verified"] and not checks["executed"],
              "La propuesta no superó la reconstrucción local.")
    return dict(place_sha256=checks["place_sha256"], compiled=checks["compiled"],
                typechecked=True, tree_verified=True)


def _round(folder, state, records, auto_fix):
    report, _, raw, idx = compare16.evaluate(folder, state)
    baseline = report["selection"]
    selection, decisions = dict(baseline), {}
    for key, winner in baseline.items():
        votes = {s: r["targets"][key] for s, r in records.items() if not r["duplicate_of"] and key in r["targets"]}
        if not votes:
            continue
        decision = decisions[key] = _proposal(report["components"][key], key, winner, votes)
        if decision["status"] != "proposed":
            continue
        candidate = dict(selection, **{key: decision["candidate"]})
        try:
            decision["test"] = _trial(folder, state, raw, idx, candidate)
        except ValueError:
            if not auto_fix:
                raise
            decision["status"] = "failed_validation"
        else:
            decision["status"] = "accepted"
            selection = candidate
    picks = [k + "=" + s for k, s in selection.items() if baseline[k] != s]
    return dict(baseline=baseline, decisions=decisions, picks=picks, auto_fix=auto_fix)


def integrate(folder, experiment, donors, *, auto_fix=True):
    """Comparar en cuarentena y entregar únicamente módulos de variantes completas propias."""
    project = v.home(experiment)
    with jobqueue.exclusive("variants-" + experiment + ".lock"):
        state = v.load(project)
        v.require(triple17.can_validate(state) and triple17.local_projects(state) and state["complete"].get("expanded"),
                  "Se necesitan variantes locales completas de variants generate --count.")
        v.require(isinstance(donors, dict) and set(donors) <= set(v.keys(state)), "Donante fuera del torneo.")
        if "final" in state["slots"]:
            prior = fusion16.audit(project, state)
            v.require(prior["passed"] and not state["evidence"].get("final"),
                      "Final ya tiene evaluaciones o regresiones. Conserva esa revisión e inicia otro experimento.")
        entries, comparison = _compare(folder, donors)
        second = (_round(project, state, entries, auto_fix) if entries else
                  dict(baseline={}, decisions={}, picks=[], auto_fix=auto_fix))
        args = SimpleNamespace(variant_action="merge", threshold=None, pick=second["picks"],
                               auto_fix=auto_fix, require_licenses=False)
        merged = fusion16.run(project, state, args)
        audit = fusion16.audit(project, state)
        v.require(audit["reproducible"] and audit["place_sha256"] == merged["sha256"],
                  "La auditoría y la mezcla difieren.")
        selection = merged["selection"]
        for key, row in second["decisions"].items():
            row["selected"] = selection[key]
            row["source_sha256"] = state["complete"]["candidates"][selection[key]]["parts"][key]["source_sha256"]
            if row.get("candidate") != selection[key] and row["status"] in ("accepted", "matched"):
                row["status"] = "repaired"
        result = dict(schema=1, experiment=experiment, donors=entries, comparison=comparison,
                      selection=selection, second_round=second, merge=merged, audit=audit,
                      external_material=False, approved=False, published=False, sent=False)
        result["readiness"] = scope27.readiness((state["complete"].get("scope") or {}).get("readiness"))
        result["comparison_done"] = True
        result["hud"] = {
            slot: {k: part[k] for k in ("name", "metrics", "viewports") if k in part}
            for slot, candidate in state["complete"]["candidates"].items()
            for part in [candidate["parts"]["interfaz"]]
        }
        data = gp.encode(result).encode()
        path = gp.local(folder, "synthesis/" + tc.sha(data) + ".json")
        if path.exists():
            v.require(tc.file_sha(path) == path.stem, "Se alteró el informe de síntesis.")
        else:
            tc.write(path, data)
        return dict(result, report=v.location(path), report_sha256=path.stem)
