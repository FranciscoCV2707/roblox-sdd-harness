"""Genera un proyecto Rojo independiente sin copiar el estado de la partida ni del equipo."""
import json
from pathlib import Path, PurePosixPath
import shutil

from . import gameplan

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
        gameplan.PLAN: json_text(gameplan.blank(name)),
        "rbx.json": json_text({"name": name, "planning": "required", "tests": ["BASE-R1"],
                              "adapters": {"studio": "base", "bots": "base"}, "studio": {"play": play}}),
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

Para crear tu juego desde un documento sigue [Diseño libre con Herdr](docs/game30.md).
Para [buscar modelos 3D con permiso](docs/game32.md) prueba `python harness.py game models --query mesa` sin usar turnos.
Las [152 guías por tarea y rol](docs/game31.md) se activan automáticamente. Consulta su estado con `python harness.py game knowledge`.
Guarda la idea en `idea.md` y usa `python harness.py game create mi-juego --design idea.md --auto-coverage --auto-skills --auto-repair --no-extra-cost`.
Sin confirmación de cuota queda como inventario local. Revisa las preguntas y los supuestos antes de
aprobar una vez el plan. La carpeta de salida está en `build/games`. El torneo sirve para comparar prototipos.

Para un [kit](docs/kit33.md) con plan aplicado empieza con `python harness.py kit analyze` y `python harness.py kit work`.
Usa las [pruebas por nivel](docs/tests33.md) al editar y [sesiones cortas con Herdr](docs/game33.md) para un juego nuevo.

## Verificar la escena inicial del proyecto

Escena inicial con piso, punto de aparición y una prueba de geometría. Los scripts de servidor
crean la escena al iniciar la partida. El cliente limita la distancia de la cámara a 48 studs.

1. Ejecuta `python harness.py setup` para instalar las herramientas locales.
2. Ejecuta `python harness.py check` y revisa el resultado.
3. Ejecuta `python harness.py verify` para validar Luau y generar `build/game.rbxlx`.
4. Abre esa copia en Studio. {play}
5. Usa `python harness.py studio` para preparar la ficha y `python harness.py evidence FILE`
   para validar el archivo completado. Sustituye FILE por su ruta.

Define el juego en [game.plan.json](game.plan.json) y sigue la [guía del plan](docs/gameplan.md).
Comprueba el plan con `python harness.py plan check` y aplica las propuestas con `python harness.py plan apply`.
El responsable revisa y aprueba antes de delegar la implementación. Para preparar la primera
especificación usa `python harness.py brief RBX-001 --agent codex --role spec --offline`.
Abre el [panel local](docs/panel-visual.md) con `python harness.py panel --html` y visita `build/panel.html`.
Usa `python harness.py reference` para la referencia de este juego. Consulta la [guía de entrega](docs/factory.md) para instalar ejemplos o verificar mecánicas.
Para generar una campaña con salas jugables, consulta [las mecánicas](docs/gameplay.md).
Prueba `python harness.py create --design examples/production/litoral.json` y consulta [la guía](docs/create.md).
Para ensayar una ronda sin tocar el proyecto, abre `python harness.py lab desktop` o usa
`python harness.py lab build prueba --from-plan` con el plan descrito. Consulta [el laboratorio](docs/lab.md).

Para diagnosticar Claude Code, Antigravity, Codex y OpenCode Go ejecuta `python harness.py game doctor`.
Consulta [Torneos con Herdr](docs/herdr25.md) para configurar la sesión, validar el cupo y reanudar encargos.

Para generar y fusionar proyectos de una misma idea sigue [Torneos](docs/tournament24.md). Prueba `python harness.py tournament run ronda --design examples/venues/restaurant.json --count auto --autonomous --no-extra-cost` y abre `result.summary`. Si se interrumpe usa `python harness.py tournament resume ronda`. El modo de diversidad admite [encargos por MCP](docs/connect24.md) y [borradores de Studio](docs/studio24.md) bajo tu control.

Consulta [Variantes](docs/variantes23.md) para comparar de tres a seis propuestas. Usa `python harness.py variants auto ejemplo --design examples/venues/restaurant.json --count 6 --private --no-extra-cost` para generar seis juegos locales y la mezcla final. Usa `--count auto` para ajustar la cantidad a tu equipo. Para comparar copias del proyecto Rojo actual usa `python harness.py variants generate ensayo`. Para recibir juegos independientes sigue [Autores](docs/authors23.md).

Para editar un JSON de GuiForge con Claude Code o Codex usa [el puente MCP local](docs/guiforge22.md). Empieza con `python harness.py guiforge --help`.

Para probar el [HUD móvil](docs/ui26.md) ejecuta `python harness.py ui production taller --from-plan --autonomous --no-extra-cost` y abre `board`.

Para mantener un estilo propio usa [dirección artística](docs/style21.md). Consulta las 89 guías locales de las versiones [21](docs/guides21.md) y [26](docs/ui26.md) y prueba [modelos](docs/model21.md), [audio](docs/sound21.md) y [pulido](docs/polish21.md).
Para practicar el diseño de niveles usa [las arenas tácticas](docs/arena20.md). Prueba `python harness.py gamekit compare` y revisa [las guías especializadas](docs/guides20.md).
Para conectar agentes por MCP, usa `python harness.py mcp status` y consulta [la guía de conexión](docs/mcp.md).
Para importar imágenes y modelos sin cuenta, ejecuta `python harness.py forgegui status` y consulta [ForgeGUI opcional](docs/forgegui.md). La generación remota empieza desactivada.
Para trabajar en una copia local con el plugin de Studio lee [Rebirth opcional](docs/rebirth.md). Su presupuesto es independiente y el envío es manual.

Para generar y comparar alternativas usa `python harness.py ui production --from-plan --autonomous` y consulta [el taller 7](docs/ui-7.md).

Para generar menús, HUD e iconos usa `python harness.py ui demo --studio` y revisa [interfaces](docs/ui.md).
Para esculpir y comparar variantes usa `python harness.py art doctor` y el [taller 3D](docs/art.md). Para crear, refinar, animar y revisar propuestas, consulta [art production](docs/production.md).
Para repartir trabajo revisa [contratos](docs/blueprint.md), [Herdr](docs/crew.md) y [ciclos](docs/cycle.md).
Las ventas están desactivadas. Consulta [licencias](docs/rights.md) y [tienda](docs/shop.md) antes de monetizar.
""",
    }


def static_files(generated):
    blocked = {"art-references", ".git", ".rbx", ".agent-team", ".venv", "__pycache__", "node_modules",
               "build", ".harness-cache", ".harness-logs", ".ssh", ".aws", ".obsidian"}
    for line in (ROOT / MANIFEST).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        rel = PurePosixPath(line)
        if (not rel.parts or rel.is_absolute() or ".." in rel.parts or "\\" in line
                or ":" in line or rel.as_posix() != line or any(p.endswith((" ", ".")) for p in rel.parts)):
            raise ValueError(f"Ruta inválida en {MANIFEST}: {line}")
        if (line in generated or line in (MANIFEST, gameplan.PLAN, gameplan.LOCK, gameplan.APPROVAL)
                or rel.parts[:2] == ("examples", "sudo-tycoon") or rel.parts[0] in {"src", "progress"}
                or rel.parts[:2] == ("tests", "luau")
                or (rel.parts[0] == "specs" and rel.parts[:2] != ("specs", "_template"))):
            continue
        if (any(p.lower() in blocked or p.lower().startswith(".env") for p in rel.parts)
                or rel.suffix.lower() in {".pem", ".key", ".pfx", ".p12", ".log", ".pyc"}
                or rel.name.lower() in {"privacy.json", "art-direction.json", "settings.local.json", "id_rsa", "id_ed25519", "sourcemap.json"}):
            raise ValueError(f"Archivo privado o local en {MANIFEST}: {line}")
        source = ROOT
        for segment in rel.parts:
            source = source / segment
            if source.is_symlink():
                raise ValueError(f"Enlace no permitido en {MANIFEST}: {line}")
        if not source.is_file() or ROOT not in source.resolve().parents:
            raise ValueError(f"Archivo de plantilla ausente o externo: {line}")
        yield line, source


def demo_files():
    demo = ROOT / "examples/sudo-tycoon"
    manifest = gameplan.local(ROOT, "examples/sudo-tycoon/files.json")
    if not manifest.is_file():
        raise ValueError("La demo solo está disponible en el repositorio del harness.")
    files = {}
    for rel, checksum in gameplan.read(manifest).items():
        path = gameplan.local(demo, rel)
        if (demo not in path.parents or any(p.startswith(".") for p in PurePosixPath(rel).parts)
                or path.suffix not in (".json", ".md", ".luau", ".png") or not path.is_file()
                or tc_sha(path) != checksum):
            raise ValueError(f"Archivo de ejemplo inválido o modificado · {rel}")
        files[rel] = path
    return files


def tc_sha(path):
    return gameplan.tc.sha(path.read_bytes().replace(b"\r\n", b"\n") if path.suffix != ".png" else path.read_bytes())


def create(destination, name=None, *, plan=None, example=None):
    """Crea una carpeta nueva y devuelve su ruta. Nunca escribe sobre un proyecto existente."""
    if sum(v is not None for v in (name, plan, example)) != 1 or example not in (None, "sudo-tycoon"):
        raise ValueError("Elige una sola fuente para el proyecto.")
    if plan is not None:
        data = gameplan.validate(gameplan.read(Path(plan)))
        name = data["name"]
    if not example and not gameplan.valid_name(name):
        raise ValueError("Usa un nombre de 1 a 64 caracteres con letras, números, espacios, _ o -.")
    dest = Path(destination).expanduser().absolute()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"El destino ya existe: {dest}")
    generated = {} if example else initial_files(name)
    if plan is not None:
        generated.update(gameplan.generate(data, generated))
    static = dict(static_files(generated))
    generated[MANIFEST] = "".join(p + "\n" for p in sorted(static))
    if example:
        static.update(demo_files())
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
