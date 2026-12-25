"""Revisión de una toma íntegra y correcciones acotadas en otra toma."""
import shutil

from . import audioedit, audiofx, audioplan as ap, audioqa, audiotake as at, audiowave, gameplan as gp


def loop(doc, key):
    return key in ap.STEMS or doc["plan"]["effects"][key] in audiofx.AMBIENT


def audit(root, doc):
    plan = doc["plan"]
    issues, warnings, measurements = [], [], {}
    rhythms = {}
    if "score.json" in doc["files"]:
        score = audioedit.load(root / "score.json")
        audioedit.validate(plan, score)
        rhythms = audioqa.rhythms(score)
        warnings.extend(audioqa.review_score(score))
    expected = (round(plan["bars"]*240*audiowave.RATE/plan["bpm"])
                if "pulse" in doc["sources"] or "lead" in doc["sources"] else None)
    for key in doc["sources"]:
        result = audioqa.inspect(root / (key + ".wav"), loop(doc, key), expected if key in ap.STEMS else None)
        measurements[key] = result
        issues.extend(key + " · " + message for message in result["blockers"])
        warnings.extend(key + " · " + message for message in result["warnings"])
    for name, family in plan.get("banks", {}).items():
        for material, keys in family.items():
            if not all(key in measurements for key in keys):
                issues.append(name + " · Faltan variantes del banco " + material)
            elif doc["files"] and len({doc["files"][key+".wav"] for key in keys}) != len(keys):
                issues.append(name + " · Hay variantes idénticas en " + material)
    # Límite conservador de suma de picos. No presupone cancelación entre instrumentos.
    peaks = {}
    for state, gains in plan["states"].items():
        peak = sum(gains[key] * 10**(r["peak_dbfs"]/20) for key, r in measurements.items()
                   if key in ap.STEMS and r["peak_dbfs"] is not None)
        peaks[state] = round(peak, 4)
        if peak >= 1:
            issues.append(state + " · Baja las ganancias de las capas para evitar saturación en la mezcla.")
        elif peak >= .85:
            warnings.append(state + " · Escucha la mezcla junto con los efectos y diálogos.")
    return dict(passed=not issues, blockers=issues, warnings=warnings, tracks=measurements, peak_bounds=peaks, rhythms=rhythms,
                take_sha256=gp.digest(doc), listening="pending", studio="pending")


def check(name, take):
    root, doc = at.load(name, take)
    result = audit(root, doc)
    ap.save(root / "qa.json", result)
    return result


def repair(name, take, target):
    root, doc = at.load(name, take)
    before = audit(root, doc)
    source = dict(parent=gp.digest(doc), correction="dc-peak-seam-1")
    if not before["blockers"] and not any(r["warnings"] for r in before["tracks"].values()):
        return dict(changed=False, **before)

    def assemble(out):
        for key, measurement in before["tracks"].items():
            path = root / (key + ".wav")
            if measurement["passed"] and not measurement["warnings"]:
                shutil.copyfile(path, out / path.name)
            else:
                audioqa.correct(path, out / path.name, loop(doc, key))
        candidate = dict(doc, files={})
        after = audit(out, candidate)
        if after["blockers"]:
            raise ValueError("Requiere otra toma · " + " / ".join(after["blockers"]))
        return doc["sources"], ()

    result = at.produce(name, target, doc["plan"], source, assemble)
    return dict(changed=True, result=result, **check(name, target))
