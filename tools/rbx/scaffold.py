"""Genera un proyecto Rojo independiente sin copiar el estado de la partida ni del equipo."""
import json
from pathlib import Path, PurePosixPath
import shutil

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "template-files.txt"

SHARED = """--!strict
local Spawn = {}

function Spawn.centerY(floorTop: number, thickness: number): number
	assert(thickness > 0, "El grosor debe ser positivo")
	return floorTop + thickness / 2
end

return Spawn
"""

SERVER = """--!strict
local Spawn = require(game:GetService("ReplicatedStorage").Shared.Spawn)

local floor = Instance.new("Part")
floor.Name = "Floor"
floor.Size = Vector3.new(80, 1, 80)
floor.Anchored = true
floor.Position = Vector3.new(0, -0.5, 0)
floor.Color = Color3.fromRGB(48, 68, 83)
floor.Parent = workspace

local pad = Instance.new("SpawnLocation")
pad.Name = "Start"
pad.Size = Vector3.new(8, 1, 8)
pad.Anchored = true
pad.Neutral = true
pad.Color = Color3.fromRGB(45, 200, 166)
local top = floor.Position.Y + floor.Size.Y / 2
pad.Position = Vector3.new(0, Spawn.centerY(top, pad.Size.Y), 0)
pad.Parent = workspace
"""

CLIENT = """--!strict
local player = game:GetService("Players").LocalPlayer
player.CameraMaxZoomDistance = 48
"""

TESTS = """--!strict
local Spawn = require("../../src/shared/Spawn")

assert(Spawn.centerY(0, 1) == 0.5, "Altura inicial incorrecta")
assert(Spawn.centerY(3, 2) == 4, "Plataforma elevada incorrecta")
assert(not pcall(Spawn.centerY, 0, 0), "Se aceptó grosor cero")
print("ok 1 - BASE-R1 La base del punto de aparición toca el suelo")
print("1..1")
"""


def json_text(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def initial_files(name):
    play = "Prueba Play y reinicia el personaje. Debe reaparecer sobre la plataforma verde."
    tree = {
        "$className": "DataModel",
        "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
        "ServerScriptService": {"Server": {"$path": "src/server"}},
        "StarterPlayer": {"StarterPlayerScripts": {
            "$className": "StarterPlayerScripts", "Client": {"$path": "src/client"},
        }},
    }
    return {
        "default.project.json": json_text({"name": name, "tree": tree}),
        "rbx.json": json_text({"name": name, "tests": ["BASE-R1"], "studio": {"play": play}}),
        "feature_list.json": "[]\n",
        "src/shared/Spawn.luau": SHARED,
        "src/server/Game.server.luau": SERVER,
        "src/client/Camera.client.luau": CLIENT,
        "tests/luau/run.luau": TESTS,
        "STATUS.md": f"# {name}\n\n**Features completadas**: 0/0\n\nProyecto base. Falta probar la escena en Studio.\n",
        "progress/current.md": "# Sesión actual\n\nSin tareas activas.\n",
        "progress/history.md": "# Historial\n",
        "docs/product.md": f"""---
harness: product
status: proposed
---
# {name} · Producto

Estado propuesto. La escena base ofrece un espacio donde probar el movimiento y la reaparición.
Antes de abrir la primera tarea, define qué hará el jugador durante su primer minuto,
qué resultado podrá observar y qué dispositivos probarás. Registra los criterios en una
especificación y añade sus casos a `rbx.json`.

- [ ] Aprobado por humano (fecha: ____-__-__)
""",
        "docs/visual-direction.md": f"""---
harness: visual-direction
status: proposed
---
# {name} · Dirección visual

El piso azul oscuro y la plataforma verde sirven para probar el contraste y la orientación.
Sustituye esta paleta al definir el estilo. Comprueba las siluetas desde la cámara del jugador,
la lectura en móvil y el costo en escena al repetir modelos. Registra la fuente y el permiso
de uso de cada recurso externo.

- [ ] Aprobado por humano (fecha: ____-__-__)
""",
        "README.md": f"""# {name}

Escena inicial con piso, punto de aparición y una prueba de geometría. Los scripts de servidor
crean la escena al iniciar la partida. El cliente limita la distancia de la cámara a 48 studs.

1. Ejecuta `python harness.py setup` para instalar las herramientas locales.
2. Ejecuta `python harness.py check` y revisa el resultado.
3. Ejecuta `python harness.py verify` para validar Luau y generar `build/game.rbxlx`.
4. Abre esa copia en Studio. {play}
5. Usa `python harness.py studio` para preparar la ficha y `python harness.py evidence FILE`
   para validar el archivo completado. Sustituye FILE por su ruta.

Usa `python harness.py task primera-meta --goal "Llegar" --accept "La victoria se registra una sola vez."` para crear el borrador y actualizar el tablero. La carpeta de arte contiene un ejemplo independiente de la escena.
Después de registrar la tarea usa `python harness.py brief RBX-001 --agent codex`. El encargo incluirá las guías que coincidan con sus requisitos. Para trabajar sin red añade `--offline`. Consulta [selección de skills](docs/skills.md).
Abre el [panel local](docs/panel-visual.md) con `python harness.py panel --html` y visita `build/panel.html`.
Usa `python harness.py reference` para la referencia de este juego. Consulta la [guía del harness](docs/distribucion.md) para los controles de entrega. La documentación de la demo original describe otro proyecto.
""",
    }


def static_files(generated):
    blocked = {".git", ".rbx", ".agent-team", ".venv", "__pycache__", "node_modules",
               "build", ".harness-cache", ".harness-logs", ".ssh", ".aws", ".obsidian"}
    for line in (ROOT / MANIFEST).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        rel = PurePosixPath(line)
        if (not rel.parts or rel.is_absolute() or ".." in rel.parts or "\\" in line
                or ":" in line or rel.as_posix() != line or any(p.endswith((" ", ".")) for p in rel.parts)):
            raise ValueError(f"Ruta inválida en {MANIFEST}: {line}")
        if (line in generated or line == MANIFEST or rel.parts[0] in {"src", "progress"}
                or rel.parts[:2] == ("tests", "luau")
                or (rel.parts[0] == "specs" and rel.parts[:2] != ("specs", "_template"))):
            continue
        if (any(p.lower() in blocked or p.lower().startswith(".env") for p in rel.parts)
                or rel.suffix.lower() in {".pem", ".key", ".pfx", ".p12", ".log", ".pyc"}
                or rel.name.lower() in {"settings.local.json", "id_rsa", "id_ed25519", "sourcemap.json"}):
            raise ValueError(f"Archivo privado o local en {MANIFEST}: {line}")
        source = ROOT
        for segment in rel.parts:
            source = source / segment
            if source.is_symlink():
                raise ValueError(f"Enlace no permitido en {MANIFEST}: {line}")
        if not source.is_file() or ROOT not in source.resolve().parents:
            raise ValueError(f"Archivo de plantilla ausente o externo: {line}")
        yield line, source


def create(destination, name):
    """Crea una carpeta nueva y devuelve su ruta. Nunca escribe sobre un proyecto existente."""
    if (not isinstance(name, str) or not 1 <= len(name) <= 64 or name.strip() != name
            or not name[0].isalnum() or any(not (c.isalnum() or c in " _-") for c in name)):
        raise ValueError("Usa un nombre de 1 a 64 caracteres con letras, números, espacios, _ o -.")
    dest = Path(destination).expanduser().absolute()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"El destino ya existe: {dest}")
    generated = initial_files(name)
    static = dict(static_files(generated))
    generated[MANIFEST] = "".join(p + "\n" for p in sorted(static))
    dest.mkdir(parents=True, exist_ok=False)
    try:
        for relative, source in static.items():
            path = dest / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, path)
        for relative, content in generated.items():
            path = dest / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return dest
