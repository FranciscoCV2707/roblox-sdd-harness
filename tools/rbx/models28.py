"""Producción de modelos estáticos desde el contrato aprobado, sin URLs ni subidas."""
import math
from pathlib import Path
import re
import subprocess
import tempfile

from tools.art import pixels, sculpt
from . import eyes, gameplan as gp, meshcheck, meter14, model21, perf14, toolchain as tc
from .variants16 import require

SCRIPT = "src/server/Models.server.luau"
PROFILES = {"mobile": (12, 32, 128), "standard": (24, 48, 512), "full": (40, 64, 1200)}


def guide(profile):
    count, parts, total = PROFILES[profile]
    return (GUIDE.replace("12 modelos", f"{count} modelos").replace("32 piezas", f"{parts} piezas")
            .replace("128 en total", f"{total} en total").replace("block, ball", "block, wedge (alto en +Z), ball")
            .replace("Wood o Slate", ", ".join(list(FINISH)[3:])))


GUIDE = """Para elementos 3D originales del escenario incluye models (lista opcional, hasta 12 modelos
estáticos, 32 piezas por modelo y 128 en total). Sigue art, combina siluetas y acentos propios y
evita repetir bloques. Ejemplo de estructura de un modelo:
{"id":"Farol","at":[5,0,4],"parts":[{"id":"Luz","shape":"ball","at":[0,2,0],
"size":[1,1,1],"color":"#FFE68D","material":"Neon","rotate":[0,0,0],"collide":false}]}.
Usa id ASCII único de 1 a 40 caracteres, empieza por letra, continúa con letras, números, _ o -.
Cada at es XYZ en studs (pivote global del modelo, centro local de la pieza). size XYZ de 0.1 a 512.
shape es block, ball (tres medidas iguales) o cylinder vertical (X=Z). Opcionales: rotate en grados
XYZ, collide booleano (por defecto false), material SmoothPlastic, Metal, Neon, Wood o Slate.
El harness genera src/server/Models.server.luau y Workspace/GameModels/<id>/<pieza>. Reserva esas
rutas. Los controladores deben esperar la carga con WaitForChild. Añade sondas de existencia y
comportamiento a las tareas de integración. Los archivos de Blender se conservan localmente."""
FINISH = {"SmoothPlastic": (.46, 0, 0), "Metal": (.31, .8, 0), "Neon": (.25, 0, .8),
          "Wood": (.78, 0, 0), "Slate": (.91, 0, 0)}
FINISH.update(Plastic=(.38, 0, 0), Brick=(.86, 0, 0), Concrete=(.88, 0, 0),
              WoodPlanks=(.76, 0, 0), Rock=(.92, 0, 0), Sand=(.98, 0, 0), Marble=(.28, 0, 0),
              Cobblestone=(.87, 0, 0), Asphalt=(.88, 0, 0), Fabric=(.93, 0, 0),
              Granite=(.62, 0, 0), Ice=(.18, 0, 0), Grass=(.85, 0, 0), CorrodedMetal=(.82, .62, 0),
              DiamondPlate=(.48, .8, 0), Foil=(.3, .85, 0), Pebble=(.9, 0, 0),
              Pavement=(.82, 0, 0), Salt=(.7, 0, 0), Sandstone=(.85, 0, 0), Basalt=(.88, 0, 0),
              Limestone=(.85, 0, 0), Mud=(.8, 0, 0), Snow=(.94, 0, 0), Glacier=(.53, 0, 0),
              Ground=(.89, 0, 0), LeafyGrass=(.88, 0, 0), CrackedLava=(.83, 0, .22))
SHAPES = ("block", "ball", "cylinder", "wedge")
ZERO = [0, 0, 0]


def _id(row, names):
    key = row.get("id")
    require(isinstance(key, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,39}", key)
            and not gp.RESERVED.match(key) and key.lower() not in names,
            "Usa identificadores 3D únicos, sin rutas ni nombres reservados.")
    names.add(key.lower())


def _vector(v, start, end):
    return (isinstance(v, list) and len(v) == 3
            and all(type(x) in (float, int) and start <= x <= end for x in v))


def validate(plan):
    """Las dos representaciones comparten la misma geometría paramétrica en studs."""
    require(isinstance(plan, dict), "Se requiere un plan para los modelos.")
    profile = plan.get("model_profile", "mobile")
    require(isinstance(profile, str) and profile in PROFILES, "Perfil 3D desconocido.")
    count, parts_limit, limit = PROFILES[profile]
    models = plan.get("models")
    if models is None:
        return []
    require(isinstance(models, list) and len(models) <= count, f"Usa una lista de hasta {count} modelos en models.")
    names, total = set(), 0
    for model in models:
        require(isinstance(model, dict) and set(model) == {"id", "at", "parts"}
                and _vector(model["at"], -10000, 10000) and isinstance(model["parts"], list)
                and 1 <= len(model["parts"]) <= parts_limit, "Revisa id, at y parts del modelo 3D.")
        _id(model, names)
        total += len(model["parts"])
        require(total <= limit, f"Divide la escena en un máximo de {limit} piezas estáticas.")
        parts = set()
        for part in model["parts"]:
            require(isinstance(part, dict) and set(part) <= {
                "id", "shape", "at", "size", "color", "material", "rotate", "collide"}
                and _vector(part.get("at"), -1024, 1024)
                and _vector(part.get("size"), .1, 512)
                and _vector(part.get("rotate", ZERO), -360, 360)
                and part.get("shape") in SHAPES
                and type(part.get("collide", False)) is bool
                and isinstance(part.get("material", ""), str)
                and part.get("material", "SmoothPlastic") in FINISH
                and isinstance(part.get("color"), str) and re.fullmatch("#[A-Fa-f0-9]{6}", part["color"]),
                "Forma, color, dimensiones o atributos 3D inválidos en " + model["id"])
            _id(part, parts)
            x, y, z = part["size"]
            require(part["shape"] in ("block", "wedge") or (x == z and (part["shape"] == "cylinder" or x == y)),
                    "Para ball usa X=Y=Z. Para cylinder vertical usa X=Z.")
    return models


def _recipe(model):
    palette, parts = {}, []
    for p in model["parts"]:
        x, y, z = p["size"]
        name = p["id"]
        palette[name] = [p["color"], *FINISH[p.get("material", "SmoothPlastic")]]
        shape = dict(name=name, material=name, at=p["at"], rotate=p.get("rotate", ZERO))
        if p["shape"] == "block":
            # El bisel es un detalle de la exportación. La colisión en Roblox es una caja.
            shape.update(block=[x, y, z, min(x, y, z) * .06])
        elif p["shape"] == "wedge":
            shape.update(wedge=[x, y, z])
        elif p["shape"] == "ball":
            # Un radio positivo en los polos evita crear triángulos de área cero.
            r = x / 2
            profile = [[r * math.sin(i*math.pi/12), r * math.cos(i*math.pi/12)] for i in range(-5, 6)]
            shape.update(lathe=[[-r, .03*r], *profile, [r, .03*r]], segments=12 if len(model["parts"]) > 40 else 16)
        else:
            shape.update(lathe=[[-y/2, x/2], [y/2, x/2]], segments=20)
        parts.append(shape)
    return dict(name=model["id"], budget=20000 if len(parts) > 32 else 16000, parts=parts, palette=palette)


HEADER = """--!strict
local folder = Instance.new("Folder")
folder.Name = "GameModels"
local function piece(parent: Model, name: string, shape: Enum.PartType, frame: CFrame,
    size: Vector3, color: Color3, material: Enum.Material, collide: boolean)
    local part = Instance.new("Part")
    part.Name = name
    part.Shape = shape
    part.Size = size
    part.CFrame = frame
    part.Material = material
    part.Color = color
    part.Anchored = true
    part.CanCollide = collide
    part.Parent = parent
end
"""


def sources(plan):
    models = validate(plan)
    if not models:
        return {}

    def xyz(vector):
        return ", ".join(str(value) for value in vector)

    lines = [HEADER]
    for model in models:
        lines.extend(['do', '    local model = Instance.new("Model")', f'    model.Name = "{model["id"]}"',
                      f'    local pivot = CFrame.new({xyz(model["at"])})'])
        for part in model["parts"]:
            frame = f'pivot * CFrame.new({xyz(part["at"])})'
            # sculpt aplica primero X, después Y y al final Z en los ejes del modelo.
            for axis in (2, 1, 0):
                degrees = part.get("rotate", ZERO)[axis]
                if degrees:
                    frame += " * CFrame.Angles(" + xyz(math.radians(degrees) if axis == i else 0 for i in range(3)) + ")"
            size = part["size"]
            if part["shape"] == "cylinder":
                # El eje longitudinal de un Part de Roblox es X.
                size = [size[1], size[0], size[2]]
                frame += " * CFrame.Angles(0, 0, math.pi/2)"
            lines.append(f'    piece(model, "{part["id"]}", Enum.PartType.{part["shape"].title()}, {frame}, '
                         f'Vector3.new({xyz(size)}), Color3.fromRGB({xyz(bytes.fromhex(part["color"][1:]))}), '
                         f'Enum.Material.{part.get("material", "SmoothPlastic")}, {str(part.get("collide", False)).lower()})')
        lines.extend(["    model.WorldPivot = pivot", "    model.Parent = folder", "end"])
    lines.append("folder.Parent = workspace\n")
    return {SCRIPT: "\n".join(lines)}


def _preview(recipe, size=192):
    """Proyecta la misma malla a tres cuartos con profundidad por píxel, sin instalar un motor."""
    view = sculpt.unit((.68, .54, 1))
    right = sculpt.unit(sculpt.cross((0, 1, 0), view))
    up = sculpt.cross(view, right)
    light = sculpt.unit((-.42, .79, .49))
    faces = []
    points = []
    for part in recipe["parts"]:
        vertices, triangles = next(sculpt.solid(part, ZERO))
        start = len(points)
        points.extend([(sculpt.dot(p, right), -sculpt.dot(p, up), sculpt.dot(p, view)) for p in vertices])
        for (i, j, k), material in triangles:
            a, b, c = vertices[i], vertices[j], vertices[k]
            normal = sculpt.unit(sculpt.cross(sculpt.difference(b, a), sculpt.difference(c, a)))
            if sculpt.dot(normal, view) > 0:
                color, _, _, glow = recipe["palette"][material]
                intensity = min(1.1, .54 + glow + .56 * max(0, sculpt.dot(normal, light)))
                rgb = bytes(min(255, round(f*intensity)) for f in bytes.fromhex(color[1:]))
                faces.append((start+i, start+j, start+k, rgb+b"\xff"))
    xx, yy, _ = zip(*points)
    cx, cy = (min(xx)+max(xx))/2, (min(yy)+max(yy))/2
    scale = size * .85 / max(max(xx)-min(xx), max(yy)-min(yy))
    screen = [(size/2+(x-cx)*scale, size/2+(y-cy)*scale, z) for x, y, z in points]
    buffer, depth = bytearray(size*size*4), [-math.inf]*size*size
    for i, j, k, color in faces:
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = screen[i], screen[j], screen[k]
        det = (y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(det) < 1e-9:
            continue
        for y in range(int(min(y0, y1, y2)), int(max(y0, y1, y2))+1):
            for x in range(int(min(x0, x1, x2)), int(max(x0, x1, x2))+1):
                a = ((y1-y2)*(x+.5-x2)+(x2-x1)*(y+.5-y2))/det
                b = ((y2-y0)*(x+.5-x2)+(x0-x2)*(y+.5-y2))/det
                c = 1-a-b
                if min(a, b, c) < -1e-7:
                    continue
                z, index = a*z0+b*z1+c*z2, x+size*y
                if z > depth[index]:
                    depth[index] = z
                    buffer[index*4:index*4+4] = color
    return pixels.png(size, size, buffer)


def _finish(payload, mesh, width, output, budget=16000):
    """Blender solo abre el GLB comprobado. El trabajador es el del taller local."""
    binary = model21.engine()
    require(not Path(binary).resolve().is_relative_to(tc.ROOT), "Usa Blender instalado fuera del proyecto.")
    worker = Path(__file__).resolve().parents[1] / "art" / "finish21.py"
    require(worker.resolve() == worker and worker.is_file(), "Falta el trabajador local de Blender.")
    options = dict(width=width, resolution=128, density=None, quads=True, ratio=None, atlas=None,
                   family=False, animated=False)
    with tempfile.TemporaryDirectory(prefix="models28-") as tmp:
        stage = Path(tmp).resolve()
        tc.write(stage/"source.glb", payload)
        tc.write(stage/"settings.json", gp.encode(options).encode())
        out = stage/"output"
        out.mkdir()
        command = [binary, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode",
                   "-t", str(perf14.workers()), "--python-exit-code", "1", "-P", str(worker), "--", str(stage)]
        run = meter14.run(command, cwd=stage, env=model21.isolated_env(stage),
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=240)
        require(run.returncode == 0, "Comprueba Blender 4.3+, glTF y Cycles locales o continúa sin Blender.")
        report = gp.read(gp.local(out, "report.json"))
        issues, warnings = model21.assess(out, mesh, budget, options, report)
        require(not issues, "Control de geometría de Blender · " + " ".join(issues[:3]))
        for filename in ("candidate.blend", "candidate.glb", "source-front.png", "source-side.png",
                         "result-front.png", "result-side.png", "shape-front-diff.png", "shape-side-diff.png"):
            src = gp.local(out, filename)
            require(0 < src.stat().st_size <= 64*1024**2, "Archivo de Blender incompleto o excesivo.")
            tc.write(output/filename, src.read_bytes())
        report.update(warnings=warnings, issues=issues, passed=True, studio="pending", approved=False)
        tc.write(output/"report.json", gp.encode(report).encode())
        return dict(version=report["blender"], triangles=report["after"]["triangles"],
                    shape_iou={k: v["iou"] for k, v in report["preservation"].items()}, warnings=warnings,
                    candidate_sha256=tc.file_sha(output/"candidate.glb"))


def produce(root: Path, plan: dict, *, blender: bool, cache=None):
    models = validate(plan)
    require(type(blender) is bool, "Indica si se solicitó Blender.")
    result = dict(count=len(models), parts=0, triangles=0, items=[], blender=False,
                  published=False, approved=False, studio="pending")
    if not models:
        return result
    result["source_sha256"] = tc.sha(sources(plan)[SCRIPT].encode())
    folder = gp.local(root.absolute(), "models")
    require(not folder.exists(), "La carpeta de producción 3D ya existe.")
    try:
        folder.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder.parent, prefix="parts-") as tmp:
            stage = Path(tmp)
            for model in models:
                key = model["id"]
                out = stage/key
                item = cache.restore("models/" + key, out) if cache else None
                if item is None:
                    recipe = _recipe(model)
                    payload, stats = sculpt.generate(recipe)
                    mesh = meshcheck.inspect(payload)
                    require(stats["triangles"] == mesh["triangles"], "La malla cambió durante la exportación.")
                    tc.write(out/"recipe.json", gp.encode(recipe).encode())
                    tc.write(out/"model.glb", payload)
                    tc.write(out/"preview.png", _preview(recipe))
                    preview = eyes.inspect_views({"preview": out/"preview.png"})
                    require(not preview["issues"], "Revisa las proporciones y visibilidad de " + key)
                    item = dict(id=key, at=model["at"], path="models/"+key, parts=len(model["parts"]),
                                triangles=mesh["triangles"], mesh_sha256=mesh["sha256"], bounds=stats["bounds"],
                                preview=preview, warnings=mesh["warnings"])
                    if blender:
                        width = stats["bounds"][1][0] - stats["bounds"][0][0]
                        item["blender"] = _finish(payload, mesh, width, out/"blender", recipe["budget"])
                result["blender"] = blender
                result["items"].append(item)
                result["parts"] += item["parts"]
                result["triangles"] += item["triangles"]
            result["warnings"] = []
            if result["parts"] > 1000:
                result["warnings"].append("Más de 1,000 piezas. Comprueba física y memoria en celular.")
            if result["triangles"] > 100000:
                result["warnings"].append("Más de 100,000 triángulos en exportaciones locales. Reduce detalle lejano.")
            result["passed"] = True
            tc.write(stage/"report.json", gp.encode(result).encode())
            stage.rename(folder)
    except (subprocess.SubprocessError, OSError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Producción 3D local incompleta. Revisa el espacio, Blender y las herramientas.") from exc
    return result
