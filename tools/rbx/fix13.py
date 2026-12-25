"""Recuperación limitada. No aceptar un reemplazo de rendimiento sin volver a jugarlo."""
import re
import subprocess

from tools.art import pixels
from . import gameplan as gp, pilot13, production, toolchain as tc, workflow, worldart


def palette(spec, enabled):
    bad=[k for k in ("accent","secondary") if worldart.contrast(spec["palette"][k],spec["palette"]["ink"])<3]
    if not bad or not enabled:
        return spec,[]
    colors=dict(spec["palette"])
    colors["ink"]="102031"
    for k,base in (("accent","FFBF65"),("secondary","73D7D2")):
        if worldart.contrast(colors[k],colors["ink"])<3:
            colors[k]=base
    return dict(spec,palette=colors),[dict(action="contrast",fields=bad,previous=spec["palette"],result=colors)]


def stage(root,inputs,build,auto):
    key="p-"+gp.digest(inputs)[:20]
    current=gp.local(root,key)
    if not current.exists():
        return (*workflow.stage(root,key,inputs,build),[])
    try:
        return (*workflow.stage(root,key,inputs,build),[])
    except (ValueError, FileNotFoundError, KeyError, TypeError):
        if not auto:
            raise
        # Otra carpeta, sin manipular ni ejecutar los archivos alterados.
        rescue="r-"+gp.digest([inputs,workflow.inventory(current)])[:20]
        return (*workflow.stage(root,rescue,inputs,build),[dict(action="rebuild",preserved=key)])


def exercise(out,cfg,execute,mobile=False):
    place=out/"game.rbxlx"
    result={}
    for profile,n in [("desktop",cfg["players"]),("mobile",1)]:
        if profile=="mobile" and not mobile:
            continue
        kw=dict(players=n,mobile=profile=="mobile")
        if execute:
            trial=pilot13.run(place,cfg["venue"],True,**kw)
            if not trial["passed"]:
                result[profile]=trial
                break
        result[profile]=pilot13.evidence(place,cfg["venue"],**kw)
    return result


def status(profiles):
    if not profiles:
        return "pending"
    if any(x["studio"]=="failed" for x in profiles.values()):
        return "failed"
    if all(x["studio"]=="observed" and x["passed"] is True for x in profiles.values()):
        return "observed"
    return "pending"


def _thumbnail(trial):
    image = trial["image"]
    if not re.fullmatch(r"build/viewport-\d+\.png", image["path"]):
        raise ValueError("Se necesitan las dos capturas de Studio en PNG para comparar.")
    path = gp.local(tc.ROOT, image["path"])
    if tc.file_sha(path) != image["sha256"]:
        raise ValueError("La imagen cambió desde la prueba.")
    width, height, rgba = pixels.load(path)
    if min(width, height) < 100:
        raise ValueError("Captura demasiado pequeña.")
    # Guardamos sólo la cuadrícula entre decodificaciones, no dos fotogramas completos.
    samples = []
    for y in range(72):
        row = (2*y + 1) * height // 144
        for x in range(96):
            index = 4 * (row * width + (2*x + 1) * width // 192)
            if rgba[index+3] < 200:
                raise ValueError("Captura de Studio transparente.")
            samples.append(bytes(rgba[index:index+3]))
    if len(set(samples)) < 4:
        raise ValueError("Captura de Studio sin detalle suficiente.")
    return (width, height), samples


def visual_guard(before, after):
    """Los píxeles detectan diferencias grandes. El criterio artístico sigue siendo humano."""
    size, a = _thumbnail(before)
    other, b = _thumbnail(after)
    if size != other or before.get("device") != after.get("device"):
        raise ValueError("Las capturas no usan la misma resolución o dispositivo.")
    # Seis columnas por cuatro filas para detectar cambios locales del HUD.
    cells = [0] * 24
    for i, (x, y) in enumerate(zip(a, b)):
        if max(abs(x[k] - y[k]) for k in range(3)) > 32:
            cells[(i // 96 // 18) * 6 + (i % 96 // 16)] += 1
    change = sum(cells) / len(a)
    peak = max(cells) / (16 * 18)
    return dict(passed=change <= .20 and peak <= .55, change=round(change, 4),
                peak_change=round(peak, 4), resolution=list(size))


def _compare(trials, repeat):
    checks = {}
    for profile, first in trials.items():
        next_trial = repeat[profile]
        checks[profile] = visual_guard(first, next_trial)
        for session in ("solo", "coop"):
            if not first.get(session):
                continue
            old = first[session]["clients"]
            new = next_trial[session]["clients"]
            if len(old) != len(new):
                raise ValueError("Número de clientes distinto al repetir la sesión.")
            for a, b in zip(old, new):
                if b["peak_mb"] > max(a["peak_mb"] * 1.15, a["peak_mb"] + 24):
                    raise ValueError("La alternativa incrementa el pico de memoria.")
                if b["p95_ms"] > max(a["p95_ms"] * 1.15, a["p95_ms"] + 5):
                    raise ValueError("La alternativa empeora el percentil 95 de cuadro.")
    return checks


def attempt(build, cfg, execute, mobile, repair):
    out, report, cached, changes = build(cfg)
    trials = exercise(out, cfg, execute, mobile)
    failed = [x for x in trials.values() if x["studio"] == "failed"]
    timing = failed and all(x.get("quality_issue") == "timing" for x in failed)
    if execute and repair and timing and not cfg.get("lite"):
        # Un único intento adicional en otra carpeta. Nunca reemplazar la base sin evidencia.
        action = dict(action="reduce_decoration", before=report["place_sha256"], accepted=False)
        try:
            candidate = dict(cfg, lite=True)
            path, next_report, reused, extra = build(candidate)
            if path == out:
                raise ValueError("La alternativa requiere una compilación separada.")
            changes.extend(extra)
            repeat = exercise(path, candidate, True, mobile)
            action.update(candidate=production.relative(path), studio=status(repeat))
            if action["studio"] != "observed":
                raise ValueError("No se confirmó el nuevo recorrido en Studio.")
            action["visual"] = _compare(trials, repeat)
            if not all(v["passed"] for v in action["visual"].values()):
                raise ValueError("La comparación visual detectó un cambio excesivo.")
            action["accepted"] = True
            out, report, cached, trials = path, next_report, reused, repeat
        except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
            action["rollback"] = str(exc)[:220]
        changes.append(action)
    return out, report, cached, changes, trials
