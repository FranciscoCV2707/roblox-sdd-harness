"""Genera mallas desde datos. No se ejecuta código de la receta."""
from tools.art import sculpt
from . import art, artgate, artreview, artstage, gameplan as gp, jobqueue, meshcheck, toolchain as tc


def compile_recipe(rel):
    source = art.local(rel)
    if source.suffix != ".json" or source.stat().st_size > 1024**2:
        raise ValueError("Usa una receta JSON de hasta 1 MiB.")
    try:
        recipe = gp.read(source)
        data, measurements = sculpt.generate(recipe)
    except (OverflowError, RecursionError, ZeroDivisionError) as exc:
        raise ValueError("Reduce el tamaño o complejidad de la receta.") from exc
    m = meshcheck.inspect(data)
    if m["triangles"] != measurements["triangles"]:
        raise ValueError("Se perdió geometría al exportar.")
    return recipe, data, measurements


def make(args):
    if args.render:
        artstage.blender()
    if args.vision and not args.render:
        raise ValueError("Usa --render junto con --vision.")
    with jobqueue.exclusive("sculpt.lock"):
        d = art.direction(args.id)
        b = d["brief"]
        output = b["source"]
        if not output.startswith("assets/"):
            raise ValueError("art make escribe solo en assets/. Puedes inspeccionar otros GLB con art inspect.")
        path = art.local(output)
        recipe, data, result = compile_recipe(args.recipe)
        if result["triangles"] > b["max_triangles"]:
            raise ValueError("La receta excede el límite del encargo. Se conserva la versión actual.")
        receipt = gp.local(art.folder(args.id), "generated.json")
        if path.exists() and art.fingerprint(path) != tc.sha(data):
            old = gp.read(receipt) if receipt.exists() else {}
            if not (args.replace and old.get("source") == output and old.get("sha256") == art.fingerprint(path)):
                raise ValueError("Destino ocupado. Usa otro activo o --replace para una exportación propia sin editar.")
        record = dict(source=output, sha256=tc.sha(data), recipe=recipe, tool=art.fingerprint(art.local("tools/art/sculpt.py")))
        # Guardar recetas por contenido permite reproducir incluso propuestas generadas en build/.
        art.save(gp.local(art.folder(args.id), f"history/{gp.digest(recipe)}.json"), recipe)
        tc.write(path, data)
        art.save(receipt, record)
        result.update(source=output, sha256=record["sha256"])
        if args.render:
            result.update(render=artstage.render(args), review=artreview.review(args), sheet=artgate.sheet(args))
        return result


def options(command):
    p = command("make", "Esculpir y exportar un GLB con texturas incrustadas", make)
    p.add_argument("recipe")
    p.add_argument("--render", action="store_true")
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
    p.add_argument("--size", type=int, default=384)
    p.add_argument("--ratio", type=float, default=.45)
    p.add_argument("--replace", action="store_true")


def simplified(recipe, ratio):
    """Conserva cada banda, material, unión y pieza. Solo reduce lados de los perfiles."""
    parts = []
    changed = False
    for row in recipe["parts"]:
        p = {**recipe.get("forms", {}).get(row.get("use"), {}), **row}
        p.pop("use", None)
        default, minimum = (16, 6) if "lathe" in p else (8, 5) if "sweep" in p else (2, 1)
        sides = p.get("segments", default)
        # Evitar que piezas hexagonales con intención gráfica cambien de orientación.
        new = min(sides, max(minimum, round(sides * ratio)))
        if new < sides and sides % 2 == 0 and new > 1:
            new += new % 2
        changed |= new != sides
        parts.append(dict(p, segments=new))
    if changed:
        try:
            raw, _ = sculpt.generate(dict(recipe, parts=parts, forms={}))
            meshcheck.inspect(raw)
            return raw
        except ValueError:
            # Un contorno estrecho puede colapsar. El importador comprobará el LOD de Blender.
            return None
