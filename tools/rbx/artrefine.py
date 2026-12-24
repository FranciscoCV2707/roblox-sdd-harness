"""Iteraciones locales sobre copias. El crítico solo ve el encargo, las vistas y medidas."""
from copy import deepcopy
from pathlib import Path
import tempfile

from . import art, artboard, artmake, artreview, artstage, eyes, gameplan as gp, meshcheck, routes, toolchain as tc


def _change(recipe, change):
    result = deepcopy(recipe)
    if change == "contrast":
        # Conserva la respuesta de cada material. Separa valores respecto a la propia paleta.
        palette = result["palette"]
        colors = {k: bytes.fromhex((v if isinstance(v, str) else v[0])[1:]) for k, v in palette.items()}
        levels = {k: (54*r + 183*g + 19*b)/256 for k, (r, g, b) in colors.items()}
        pivot = sum(levels.values())/len(levels)
        for k, rgb in colors.items():
            if abs(levels[k] - pivot) < 1:
                continue
            delta = 12 if levels[k] > pivot else -12
            color = "#" + bytes(max(0, min(255, n + delta)) for n in rgb).hex()
            if isinstance(palette[k], str):
                palette[k] = color
            else:
                palette[k][0] = color
    elif change == "matte":
        for value in result["palette"].values():
            # Solo superficies brillantes no emisivas y no metálicas.
            if isinstance(value, list) and len(value) == 4:
                _, roughness, metal, glow = value
                if roughness < .5 and metal < .5 and glow == 0:
                    value[1] = round(min(.5, roughness + .1), 4)
    elif change in ("simplify", "smooth"):
        for part in result["parts"]:
            p = {**recipe.get("forms", {}).get(part.get("use"), {}), **part}
            if "lathe" not in p and "sweep" not in p:
                continue
            if change == "smooth":
                # Conserva las aristas solicitadas expresamente.
                if "crease" not in p:
                    part["crease"] = 54
            else:
                n = p.get("segments", 16 if "lathe" in p else 8)
                if n >= 8:
                    part["segments"] = max(6, n - 2 * max(1, round(n/10)))
    else:
        raise ValueError("Corrección desconocida.")
    return result


def _contrast(row):
    # Se detiene al recuperar separación tonal. Más contraste no siempre es mejor.
    return min([22] + [m["thumbnail_span"] for view, m in row["review"]["metrics"].items()
                       if view in artstage.VIEWS])


def _next(recipe, row, tried, brief):
    notes = " ".join((row["vision"] or {}).get("fixes", [])).casefold()
    choices = []
    if row["info"]["mesh"]["triangles"] > brief["max_triangles"] or any(
            s in notes for s in ("reducir triángulos", "simplificar", "reduce triangles")):
        choices.append("simplify")
    if not brief["palette"] and (_contrast(row) < 22 or any(
            s in notes for s in ("más contraste", "aumentar contraste", "aumentar el contraste", "increase contrast"))):
        choices.append("contrast")
    if any(s in notes for s in ("suaviz", "smooth", "facetado")):
        choices.append("smooth")
    if any(s in notes for s in ("reducir brillo", "más mate", "reduce gloss")):
        choices.append("matte")
    for change in choices:
        candidate = _change(recipe, change)
        if gp.digest(candidate) not in tried:
            return candidate, change
    return None


def _decide(best, new, iou):
    previous, current = best["review"], new["review"]
    if iou < .95:
        return False, "Cambió el contorno en más del 5 %."
    if set(current["issues"]) - set(previous["issues"]) or len(current["warnings"]) > len(previous["warnings"]):
        return False, "Aparecieron problemas técnicos o aumentaron los avisos."
    if previous.get("target") and current["target"]["iou"] < previous["target"]["iou"]:
        return False, "La forma se aleja de la referencia alineada."
    if _contrast(new) < _contrast(best):
        return False, "Empeoró la separación tonal de la miniatura."
    gains = False
    if best["vision"]:
        a, b = best["vision"], new["vision"]
        if not b or b["blockers"] or any(b["scores"][k] < v for k, v in a["scores"].items()):
            return False, "Crítica incompleta, bloqueos o retroceso en la rúbrica."
        gains = bool(a["blockers"]) or sum(b["scores"].values()) > sum(a["scores"].values())
    if (gains or len(current["issues"]) < len(previous["issues"]) or _contrast(new) > _contrast(best)
            or new["info"]["mesh"]["triangles"] < best["info"]["mesh"]["triangles"]):
        return True, "Mejora comprobada en al menos un criterio."
    return False, "Sin mejora comprobable."


def _blind(folder, info, model):
    # Sin autor, receta, nombre de archivo, historial, ronda ni opiniones anteriores.
    d = info["direction"]
    brief = {k: v for k, v in d["brief"].items() if k not in ("source", "references", "id", "target")}
    checks = d["checks"] + ["Si procede, concreta la corrección en fixes con 'simplificar', "
                            "'suavizar', 'más contraste' o 'reducir brillo'. Indica qué vista lo justifica."]
    anonymous = dict(info, direction=dict(brief=brief, checks=checks))
    views = artreview.paths(folder)
    for i, ref in enumerate(d["refs"]):
        views[f"reference-{i+1}"] = art.local(ref)
    return eyes.critique(views, artreview.prompt(anonymous), model)


def refine(args, *, include_best=False):
    if not 1 <= args.rounds <= 3:
        raise ValueError("Elige entre una y tres rondas.")
    model = routes.pin(args.vision, "direct") if args.vision else None
    d = art.direction(args.id)
    b = d["brief"]
    recipe, raw, _ = artmake.compile_recipe(args.recipe)
    base = gp.local(art.folder(args.id, True), "refinements")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=base, prefix="run-"))
    rel = out.relative_to(tc.ROOT).as_posix()
    rows, steps, tried, notices = [], [], set(), []
    best, change, reason = None, "baseline", "Límite de rondas."
    for i in range(args.rounds + 1):
        name = f"v{i:02d}"
        folder = out/name
        art.save(out/(name+".json"), recipe)
        tried.add(gp.digest(recipe))
        if i:
            try:
                recipe, raw, _ = artmake.compile_recipe(f"{rel}/{name}.json")
            except ValueError as exc:
                reason = f"Se descarta una alternativa inválida. {exc}"
                break
        if any(step["sha256"] == tc.sha(raw) for step in steps):
            reason = "La variación no cambia la malla exportada."
            break
        mesh = meshcheck.inspect(raw)
        mesh.update(issues=["Excede el presupuesto."] if mesh["triangles"] > b["max_triangles"] else [],
                    total_visible=mesh["triangles"] * b["copies"])
        try:
            info = artstage.process(args, d, raw, mesh, folder, recipe)
            review = artreview.inspect(folder, info)
        except ValueError as exc:
            if not i:
                raise
            reason = f"Se conserva la propuesta anterior. No se pudo revisar {name}. {exc}"
            break
        vision = None
        if model:
            try:
                vision = _blind(folder, info, model)
            except (ValueError, OSError) as exc:
                notices.append(f"{name} sin crítica local. {exc}")
                model = None
        row = dict(folder=name, model=name+".glb", title=f"Variante {i}", kind=change,
                   signature=b["signature"], info=info, review=review, vision=vision)
        rows.append(row)
        # Compara siempre contra la base para impedir deriva por pequeñas diferencias acumuladas.
        iou = min(artreview.silhouette(out/"v00"/(v+".png"), folder/(v+".png"))
                  for v in ("front", "side", "three", "mobile")) if i else 1
        keep, why = _decide(best, row, iou) if best else (True, "Punto de partida.")
        if keep:
            best, selected = row, recipe
        step = dict(name=name, change=change, keep=keep, reason=why, triangles=mesh["triangles"],
                    sha256=mesh["sha256"], min_iou=iou, issues=review["issues"], warnings=review["warnings"],
                    score=sum(vision["scores"].values()) if vision else None, best=best["folder"])
        steps.append(step)
        art.save(folder/"inspection.json", dict(step=step, review=review, vision=vision))
        if best["vision"] and not vision:
            reason = "No se pueden comparar críticas. Se conserva la última variante válida."
            break
        if i == args.rounds:
            break
        proposal = _next(selected, best, tried, b)
        if not proposal:
            reason = "Sin otra corrección acotada aplicable."
            break
        recipe, change = proposal
    best["title"] += " · propuesta"
    art.save(out/"best.json", selected)
    tc.write(out/"best.glb", (out/best["model"]).read_bytes())
    result = dict(output=rel, recipe=rel+"/best.json", glb=rel+"/best.glb", best=best["folder"],
                  board=artboard.page(out, "Revisión de " + args.id, rows), rounds=steps,
                  critic=args.vision if best["vision"] else None, notices=notices, stop=reason,
                  approval="pending", installed=False, studio="pending")
    art.save(out/"report.json", result)
    return (result, best) if include_best else result


def options(command):
    p = command("refine", "Probar mejoras de una receta sin sustituir los originales", refine)
    p.add_argument("recipe")
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
    p.add_argument("--rounds", type=int, choices=(1, 2, 3), default=2)
    p.add_argument("--size", type=int, default=256)
    p.set_defaults(ratio=0)
