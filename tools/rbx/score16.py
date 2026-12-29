"""Comparar componentes con evidencia común y conservar la base si no hay una mejora medible."""
from pathlib import Path
import re
from statistics import median

from . import forgevision, toolchain as tc

WEIGHTS = {"quality": 50, "visual": 30, "metrics": 20, "technical": 25, "playtest": 45, "rubric": 40}
FIELDS = {"place_sha256", "device", "scenario", "seed", "samples"}
LIMITS = {"fps": 2000, "cpu_pct": 100, "ram_mib": 1_000_000, "load_ms": 3_600_000}
ORDER = ("a", "b", "c", "d", "e", "f", "final")


def _need(valid, explanation):
    if not valid:
        raise ValueError(explanation)


def _number(value, high=100):
    return type(value) in (float, int) and 0 <= value <= high


def _hash(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def _image(path):
    _need(path.is_file() and path.resolve() == path.absolute()
          and 0 < path.stat().st_size <= forgevision.MAX_BYTES, "Revisa la captura PNG local.")
    return tc.file_sha(path)


def _visual_score(report):
    if report["status"] == "reject":
        return 0
    # Penalizar solo las advertencias técnicas. Sin referencia no hay objetivo de similitud.
    points = 100 - 15 * len(report["findings"])
    comparison = report["reference"]
    if comparison is not None:
        points -= 15 * len(comparison["findings"])
    return max(0, points)


def visual(png: Path, reference: Path | None = None) -> dict:
    digest = _image(png)
    ref = _image(reference) if reference is not None else None
    report = forgevision.evaluate(png, reference)
    _need(_image(png) == digest and (reference is None or _image(reference) == ref),
          "Cambió una imagen durante la evaluación.")
    return dict(report, sha256=digest, reference_sha256=ref, score=_visual_score(report))


def metrics(data: dict, place_sha256: str) -> dict:
    """Cada muestra corresponde a una ejecución del mismo recorrido, con o sin CPU en todas."""
    _need(isinstance(data, dict) and set(data) == FIELDS, "Esquema de mediciones incorrecto.")
    _need(_hash(place_sha256) and data["place_sha256"] == place_sha256,
          "Las mediciones pertenecen a otro lugar o a otra compilación.")
    for key in ("device", "scenario"):
        value = data[key]
        _need(isinstance(value, str) and 1 <= len(value) <= 120 and value.strip() == value
              and value.isprintable(), "Se requiere un dispositivo y un escenario inequívocos.")
    _need(type(data["seed"]) is int and 0 <= data["seed"] <= 2**32 - 1, "Semilla inválida.")
    rows = data["samples"]
    _need(isinstance(rows, list) and 3 <= len(rows) <= 120 and isinstance(rows[0], dict),
          "Usa de 3 a 120 muestras completas por versión.")
    keys = set(rows[0])
    _need(keys == set(LIMITS) or keys == set(LIMITS) - {"cpu_pct"},
          "Se requieren fps, ram_mib y load_ms. cpu_pct es opcional.")
    for row in rows:
        _need(isinstance(row, dict) and set(row) == keys, "Cada muestra debe incluir las mismas métricas.")
        for key, value in row.items():
            _need(_number(value, LIMITS[key]) and (key == "cpu_pct" or value > 0),
                  f"Medición inválida para {key}.")
    values = {k: median(row[k] for row in rows) for k in LIMITS if k in keys}
    warnings = [] if "cpu_pct" in keys else ["CPU sin medir. No se infiere a partir de los FPS."]
    return dict(data, samples=[row.copy() for row in rows], median=values, count=len(rows),
                source="declared", warnings=warnings)


def _checked(record, expected=None):
    if record is None:
        return None
    _need(isinstance(record, dict) and FIELDS <= record.keys(), "Faltan datos de las muestras.")
    parsed = metrics({k: record[k] for k in FIELDS}, record["place_sha256"] if expected is None else expected)
    _need(set(record) == FIELDS or parsed == record, "Los cálculos no coinciden con las muestras.")
    return parsed


def _conditions(record):
    return tuple(record[k] for k in ("device", "scenario", "seed", "count"))


def regressions(before_metrics, after_metrics) -> list[str]:
    """Fallar ante cambios grandes en mediciones comparables. Nada medido no equivale a cero."""
    before, after = _checked(before_metrics), _checked(after_metrics)
    if before is None or after is None:
        return []
    if _conditions(before) != _conditions(after):
        return ["Mediciones incompatibles. Repite dispositivo, escenario, semilla y cantidad de muestras."]
    problems = []
    for key, old in before["median"].items():
        new = after["median"].get(key)
        if new is None:
            continue
        if key == "cpu_pct":
            worse = new > old + 10
        elif key == "fps":
            worse = new < old * 0.9
        else:
            worse = new > old * 1.1
        if worse:
            problems.append(f"Regresión en {key} ({old:g} → {new:g}).")
    return problems


def _perf(base, sample, cpu):
    # 50 equivale a la base. El delta porcentual se normaliza por el mayor valor de cada par.
    axes = {}
    for key, old in base["median"].items():
        if key == "cpu_pct" and not cpu:
            continue
        value = sample["median"][key]
        if key == "cpu_pct":
            gain = old - value
        else:
            gain = (value - old if key == "fps" else old - value) / max(old, value) * 100
        axes[key] = round(max(0, min(100, 50 + gain)), 4)
    return round(sum(axes.values()) / len(axes), 4), axes


def _visual_id(report):
    _need(isinstance(report, dict) and _hash(report.get("sha256"))
          and report.get("status") in ("pass", "review", "reject")
          and isinstance(report.get("metrics"), dict)
          and all(type(report["metrics"].get(k)) is int and 0 < report["metrics"][k] <= 4096
                  for k in ("width", "height"))
          and isinstance(report.get("findings"), list)
          and "reference" in report and "reference_sha256" in report,
          "Se requiere la evaluación de la captura PNG.")
    ref = report["reference"]
    sha = report["reference_sha256"]
    _need((ref is None and sha is None) or (_hash(sha) and isinstance(ref, dict)
                                           and isinstance(ref.get("findings"), list)),
          "La referencia visual no coincide con la evaluación.")
    _need(report.get("score") == _visual_score(report), "Puntuación visual alterada.")
    return report["metrics"]["width"], report["metrics"]["height"], sha


def rank(candidates: dict, *, threshold=3) -> dict:
    """Usar la misma base y los mismos ejes para todos. Nunca sumar puntos por evidencia ausente."""
    _need(_number(threshold), "El umbral debe estar entre 0 y 100 puntos.")
    _need(isinstance(candidates, dict) and "a" in candidates and set(candidates) <= set(ORDER),
          "Incluye la base a y, opcionalmente, B a F o Final.")
    keys = [k for k in ORDER if k in candidates]
    scores = dict.fromkeys(keys)
    warnings, reasons, details = [], [], {}
    base = candidates["a"]
    _need(isinstance(base, dict), "Base inválida.")
    active = [k for k in WEIGHTS if base.get(k) is not None]
    usable = {}
    for key in keys:
        row = candidates[key]
        _need(isinstance(row, dict) and type(row.get("eligible")) is bool and "sha256" in row
              and (row["sha256"] is None or _hash(row["sha256"])), "Candidato o huella de componente inválidos.")
        info = details[key] = dict(sha256=row["sha256"], excluded=[], points={})
        excluded = info["excluded"]
        if key != "a" and not row["eligible"]:
            excluded.append("No cumple el contrato o falta revisión.")
        if key != "a" and row["sha256"] is None:
            excluded.append("La variante no incluye el componente.")
        elif key != "a" and row["sha256"] == base["sha256"]:
            excluded.append("Componente idéntico a la base.")
        if excluded:
            continue
        estimate = row.get("technical")
        _need(estimate is None or _number(estimate), "Puntuación técnica fuera del intervalo.")
        _need(row.get("playtest") is None or _number(row["playtest"]), "Valoración de sesión fuera de rango.")
        _need(row.get("rubric") is None or _number(row["rubric"]), "Rúbrica fuera de rango.")
        quality = row.get("quality")
        _need(quality is None or _number(quality), "La valoración por componente debe estar entre 0 y 100.")
        image = row.get("visual")
        if image is not None:
            signature = _visual_id(image)
            if image["status"] == "reject":
                if key != "a":
                    excluded.append("Captura rechazada.")
                warnings.append(f"{key} · Captura rechazada.")
            if base.get("visual") and signature != _visual_id(base["visual"]):
                excluded.append("Distinta resolución o referencia visual.")
        run = _checked(row.get("metrics"), row.get("place_sha256"))
        if run:
            warnings.extend(f"{key} · {text}" for text in run["warnings"])
        if key != "a":
            excluded.extend(f"Falta evidencia de {field}." for field in active if row.get(field) is None)
            excluded.extend(regressions(base.get("metrics"), run))
        if excluded:
            warnings.extend(f"{key} · {text}" for text in excluded)
        else:
            usable[key] = run
    common = {k: k in active and len(usable) > 1 for k in WEIGHTS}
    cpu = "metrics" in active and all("cpu_pct" in run["median"] for run in usable.values())
    common["cpu_pct"] = cpu and common["metrics"]
    total = sum(WEIGHTS[k] for k in active)
    if total:
        for key, run in usable.items():
            row = candidates[key]
            info = details[key]
            points = info["points"]
            if "rubric" in active:
                points["rubric"] = row["rubric"]
            if "playtest" in active:
                points["playtest"] = row["playtest"]
            if "technical" in active:
                points["technical"] = row["technical"]
            if "quality" in active:
                points["quality"] = row["quality"]
            if "visual" in active:
                points["visual"] = row["visual"]["score"]
            if "metrics" in active:
                points["metrics"], info["performance"] = _perf(usable["a"], run, cpu)
            scores[key] = round(sum(points[k] * WEIGHTS[k] for k in active) / total, 4)
    best = "a"
    if not total:
        reasons.append("La base carece de evidencia puntuable. Se conserva a.")
    elif len(usable) == 1:
        reasons.append("Sin alternativas distintas, elegibles y comparables. Se conserva a.")
    else:
        highest = max(usable, key=scores.get)
        gap = round(scores[highest] - scores["a"], 4)
        if gap > 0 and gap >= threshold:
            best = highest
            reasons.append(f"{best} supera la base por {gap:g} puntos.")
        else:
            reasons.append("Empate, desventaja o mejora inferior al umbral. Se conserva a.")
    return dict(winner=best, scores=scores, threshold=threshold, reasons=reasons, warnings=warnings,
                comparable=common, breakdown=details, weights={k: WEIGHTS[k] for k in active})


def probe(place_sha256: str) -> str:
    """LocalScript de diagnóstico sin red. La etiqueta corresponde al archivo previo a instrumentar."""
    _need(_hash(place_sha256), "Se requiere la huella del lugar para la prueba de Studio.")
    return """--!strict
-- En una copia de prueba, crea un LocalScript en ReplicatedFirst. Repite el mismo recorrido.
local start = os.clock()
local run = game:GetService("RunService")
if not run:IsStudio() or not run:IsClient() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end
if not game:IsLoaded() then
	game.Loaded:Wait()
end
run.RenderStepped:Wait()
local loaded = (os.clock() - start) * 1000
task.wait(3)
local stats = game:GetService("Stats")
local elapsed, frames, peak = 0, 0, 0
local nextSample = 0
while elapsed < 15 do
	local dt = run.RenderStepped:Wait()
	elapsed += dt
	frames += 1
	if elapsed >= nextSample then
		peak = math.max(peak, stats:GetTotalMemoryUsageMb())
		nextSample = elapsed + 0.5
	end
end
assert(peak > 0 and loaded > 0, "Falta una medición de memoria o carga.")
-- Conversión aproximada de MB decimales del cliente a MiB. CPU se mide aparte.
local sample = { fps = frames / elapsed, ram_mib = peak * 1000000 / 1048576, load_ms = loaded }
print("BASE_SHA256", "__HASH__")
print("MUESTRA", game:GetService("HttpService"):JSONEncode(sample))
""".replace("__HASH__", place_sha256)
