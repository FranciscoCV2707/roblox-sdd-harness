"""Malla de ejemplo sin dependencias. Las coordenadas fuente usan Z hacia arriba."""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "assets/pc-beige"
MODEL = FOLDER / "model.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def vector(values, n=3):
    require(isinstance(values, list) and len(values) == n, f"Se necesitan {n} números.")
    for value in values:
        require(type(value) in (int, float) and -100 <= value <= 100, "Número fuera de rango.")
    return values


def ring(x, y, z, width, height, corner=0):
    a, b = width / 2, height / 2
    require(0 <= corner < min(a, b), "Dimensión o bisel inválido.")
    points = [(-a, -b), (a, -b), (a, b), (-a, b)]
    if corner:
        c = corner
        points = [(-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
                  (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c)]
    # Convención OBJ con Y vertical. El frente mira a +Z.
    return [(round(x + u, 6), round(z + v, 6), round(-y, 6)) for u, v in points]


def loft(rings):
    """Cierra un sólido entre perfiles convexos, con caras orientadas hacia afuera."""
    require(2 <= len(rings) <= 32, "Se requieren de 2 a 32 perfiles.")
    n = len(rings[0])
    require(all(len(r) == n for r in rings), "Perfiles incompatibles.")
    vertices = [v for r in rings for v in r]
    triangles = []
    end = len(vertices) - n
    for i in range(1, n - 1):
        triangles.extend([(0, i, i+1), (end, end+i+1, end+i)])
    for start in range(0, end, n):
        require(vertices[start][2] > vertices[start+n][2], "Profundidad inválida.")
        for k in range(n):
            i, j = start+k, start+(k+1) % n
            triangles.extend([(i, i+n, j+n), (i, j+n, j)])
    return vertices, triangles


def validate(vertices, triangles):
    edges = Counter()
    volume6 = 0
    for face in triangles:
        require(len(face) == 3 and all(0 <= i < len(vertices) for i in face), "Índice inválido.")
        a, b, c = (vertices[i] for i in face)
        u, v = ([p[k] - a[k] for k in range(3)] for p in (b, c))
        normal = [u[i-2]*v[i-1] - u[i-1]*v[i-2] for i in range(3)]
        require(math.hypot(*normal) > 1e-10, "Triángulo degenerado.")
        volume6 += sum(x * y for x, y in zip(a, normal))
        edges.update(zip(face, face[1:] + face[:1]))
    require(volume6 > 0, "Volumen nulo o invertido.")
    require(all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items()), "Malla abierta.")


def parts(model):
    for p in model["profiles"]:
        yield p["material"], loft([ring(0, *vector(r, 5)) for r in p["rings"]])
    for p in model["blocks"]:
        origin, step = vector(p["origin"]), vector(p.get("step", [0, 0, 0]))
        w, d, h = vector(p["size"])
        slope, = vector([p.get("slope", 0)], 1)
        count = p.get("count", 1)
        require(type(count) is int and 1 <= count <= 128, "Repetición inválida.")
        require(count == 1 or any(step), "Repetición sin desplazamiento.")
        for i in range(count):
            x, y, z = (a + i*b for a, b in zip(origin, step))
            yield p["material"], loft([ring(x, y+r, z+r*slope, w, h) for r in (-d/2, d/2)])


def generate(model):
    require(model["version"] == 1, "Versión desconocida.")
    budget, palette = model["budget"], model["palette"]
    require(type(budget) is int and 1 <= budget <= 5000, "Presupuesto inválido.")
    require(re.fullmatch(r"[A-Za-z0-9_]+", model["name"]), "Nombre inválido.")
    obj = ["mtllib pc.mtl", "o " + model["name"]]
    mtl = []
    for name, color in palette.items():
        require(re.fullmatch(r"[A-Za-z0-9_]+", name), "Material inválido.")
        require(re.fullmatch(r"#[0-9a-fA-F]{6}", color), "Color inválido.")
        rgb = bytes.fromhex(color[1:])
        mtl.extend([f"newmtl {name}", "Kd " + " ".join(f"{v/255:.6f}" for v in rgb), ""])
    start, total = 1, 0
    for material, (vertices, faces) in parts(model):
        require(material in palette, f"Falta material {material}.")
        total += len(faces)
        require(total <= budget, f"Se excedieron los {budget} triángulos.")
        validate(vertices, faces)
        obj.extend(f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in vertices)
        obj.append("usemtl " + material)
        obj.extend(f"f {a+start} {b+start} {c+start}" for a, b, c in faces)
        start += len(vertices)
    require(total, "Escena vacía.")
    return {"pc.obj": "\n".join(obj) + "\n", "pc.mtl": "\n".join(mtl)}, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Comprobar malla y archivos sin escribir.")
    mode.add_argument("--blender", action="store_true", help="Exportar GLB y renderizar la vista previa.")
    args = parser.parse_args()
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    files, total = generate(model)
    for name, content in files.items():
        path = FOLDER / name
        if args.check:
            require(path.is_file() and path.read_text(encoding="utf-8") == content,
                    f"Regenera {name} con python tools/art/build.py")
        else:
            path.write_bytes(content.encode("utf-8"))
    print(f"PC Beige · {total}/{model['budget']} triángulos · OBJ + MTL OK", flush=True)
    if args.blender:
        executable = shutil.which("blender")
        require(executable, "Agrega Blender al PATH para generar GLB y PNG.")
        subprocess.run([executable, "-b", "--factory-startup", "--disable-autoexec", "-t", "4",
                        "--python-exit-code", "1", "-P", str(Path(__file__).with_name("preview.py"))],
                       check=True, timeout=240)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Error de arte: {exc}")
