"""Materiales locales, mallas de un manifiesto autorizado y animación del personaje."""
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from tools.art import pixels, sculpt
from . import gameplan as gp, meshcheck, meter14, model21, models28, perf14, toolchain as tc
from .variants16 import require

SERVER = "src/server/ArtStage.server.luau"
CLIENT = "src/client/ArtStage.client.luau"
MODELS = "src/server/ArtAssets.model.json"
MAPS = dict(color="ColorMap", normal="NormalMap", roughness="RoughnessMap", metalness="MetalnessMap")
GUIDE = """artstage opcional. Omite listas no usadas. Ejemplos de entradas con id alfanumérico único.
surfaces (hasta 6) [{"id":"Papel","style":"paper","color":"#FDCC77"}] produce PNG PBR locales.
style paper, cloth, wood o stone. Opcionales seed 0..65535, roughness y metallic 0..1 y model de
models para acabado local con Blender. Los PNG locales no se suben ni se instalan en Roblox.
meshes (hasta 32) [{"id":"Puente","mesh":"Malla","at":[0,3,5],"size":[8,3,2]}] crea decoración
sin colisión en Workspace/GameArt/Puente. Opcionales rotate XYZ grados y maps con claves color,
normal, roughness y metalness. Usa solo alias disponibles de tipo mesh y mapas de tipo material o image.
animations (hasta 12) [{"id":"Saludo","clip":"MiAnimacion","loop":false,"speed":1}], clip de tipo
animation, speed 0.25..3. El cliente debe enviar al BindableEvent PlayerScripts.GameArtMotion el id
y true para iniciar o false para parar. Reserva ArtAssets y ArtStage. No inventes alias ni IDs."""


def _alias(name, kinds, assets):
    require(isinstance(name, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,47}", name),
            "Usa un alias del manifiesto de recursos.")
    if assets is not None:
        row = assets.get(name)
        require(isinstance(row, dict) and row.get("kind") in kinds and gp.meaningful(row.get("permission"), 8, 512)
                and type(row.get("id")) is int and 1 <= row["id"] < 2**53,
                "Falta un alias autorizado de tipo " + " o ".join(kinds) + " · " + name)


def _number(value, low=0, high=1):
    return type(value) in (int, float) and low <= value <= high


def validate(plan, assets=None):
    """Comprobar primero la sintaxis y, al disponer del manifiesto, también permisos y categorías."""
    require(isinstance(plan, dict) and (assets is None or isinstance(assets, dict)), "Revisa artstage y los recursos.")
    data = plan.get("artstage")
    if data is None:
        return {}
    limits = dict(surfaces=6, meshes=32, animations=12)
    require(isinstance(data, dict) and set(data) <= limits.keys() and any(data.values()),
            "Incluye al menos una lista no vacía de materiales, mallas o animaciones.")
    names = set()
    for key, limit in limits.items():
        rows = data.get(key, [])
        require(isinstance(rows, list) and len(rows) <= limit, f"Se admiten hasta {limit} entradas en {key}.")
        for item in rows:
            require(isinstance(item, dict), "Se requiere un objeto por recurso.")
            models28._id(item, names)
    for row in data.get("surfaces", []):
        require(set(row) <= {"id", "style", "color", "roughness", "metallic", "seed", "model"}
                and row.get("style") in ("paper", "cloth", "wood", "stone")
                and isinstance(row.get("color"), str) and re.fullmatch("#[0-9A-Fa-f]{6}", row["color"])
                and _number(row.get("metallic", 0)) and _number(row.get("roughness", .8))
                and type(row.get("seed", 0)) is int and 0 <= row.get("seed", 0) <= 65535,
                "Revisa estilo, color, semilla y acabado PBR de " + row["id"])
        if "model" in row:
            require(any(m["id"] == row["model"] for m in models28.validate(plan)),
                    "La superficie necesita un modelo estático del mismo plan.")
    for row in data.get("meshes", []):
        maps = row.get("maps", {})
        require(set(row) <= {"id", "at", "size", "mesh", "rotate", "maps"}
                and models28._vector(row.get("at"), -10000, 10000)
                and models28._vector(row.get("size"), .1, 512)
                and models28._vector(row.get("rotate", models28.ZERO), -360, 360)
                and isinstance(maps, dict) and set(maps) <= MAPS.keys(),
                "Revisa malla, mapas y dimensiones de " + row["id"])
        _alias(row.get("mesh"), ("mesh",), assets)
        for alias in maps.values():
            _alias(alias, ("image", "material"), assets)
    for row in data.get("animations", []):
        require(set(row) <= {"id", "clip", "speed", "loop"} and _number(row.get("speed", 1), .25, 3)
                and type(row.get("loop", False)) is bool, "Revisa la animación " + row["id"])
        _alias(row.get("clip"), ("animation",), assets)
    return data


MOTION = """--!strict
local player = game:GetService("Players").LocalPlayer
local assets = require(game:GetService("ReplicatedStorage").Shared.Assets)
local clips: {[string]: {uri: string, speed: number, loop: boolean}} = {
%s
}
local motion = Instance.new("BindableEvent")
motion.Name = "GameArtMotion"
local tracks: {[string]: AnimationTrack} = {}
local pending: {[string]: Animation} = {}

local function clear()
    for _, track in tracks do
        track:Stop(0)
        track:Destroy()
    end
    table.clear(tracks)
    table.clear(pending)
end
player.CharacterRemoving:Connect(clear)

motion.Event:Connect(function(id: string, start: boolean)
    if type(id) ~= "string" or type(start) ~= "boolean" then return end
    local clip = clips[id]
    if not clip then return end
    local track = tracks[id]
    if not start then
        pending[id] = nil
        if track then track:Stop(0.15) end
        return
    end
    if track then
        track:Play(0.15, 1, clip.speed)
        return
    end
    local avatar = player.Character
    if not avatar or pending[id] then return end
    local anim = Instance.new("Animation")
    anim.AnimationId = clip.uri
    pending[id] = anim
    local ok, result = pcall(function(): AnimationTrack
        local human = avatar:WaitForChild("Humanoid", 5)
        assert(human and human:IsA("Humanoid"))
        local animator = human:WaitForChild("Animator", 5)
        assert(animator and animator:IsA("Animator"))
        return animator:LoadAnimation(anim)
    end)
    local active = pending[id] == anim and player.Character == avatar
    if pending[id] == anim then pending[id] = nil end
    anim:Destroy()
    if not ok then
        if active then warn("GameArtMotion: revisa el avatar y los permisos de " .. id) end
        return
    end
    if not active then
        result:Destroy()
        return
    end
    result.Looped = clip.loop
    result.Priority = Enum.AnimationPriority.Action
    tracks[id] = result
    result:Play(0.15, 1, clip.speed)
end)
motion.Parent = player:WaitForChild("PlayerScripts")
"""


def sources(plan, assets=None):
    """Rojo serializa los canales de superficie durante la compilación, sin permisos de inserción."""
    manifest = {} if assets is None else assets
    data = validate(plan, manifest)
    files = {}

    def uri(alias):
        return "rbxassetid://" + str(manifest[alias]["id"])

    def vector(values):
        return ", ".join(str(x) for x in values)

    if data.get("meshes"):
        children = []
        code = ["--!strict", 'local art = script.Parent:WaitForChild("ArtAssets")']
        for row in data["meshes"]:
            props = dict(MeshId=uri(row["mesh"]), Anchored=True, CanCollide=False, CanTouch=False, CanQuery=False)
            model = dict(Name=row["id"], ClassName="MeshPart", Properties=props)
            if row.get("maps"):
                maps = {MAPS[k]: uri(v) for k, v in row["maps"].items()}
                model["Children"] = [dict(Name="Finish", ClassName="SurfaceAppearance", Properties=maps)]
            children.append(model)
            angles = vector(math.radians(n) for n in row.get("rotate", models28.ZERO))
            code.extend(["do", f'    local mesh = art:WaitForChild("{row["id"]}") :: MeshPart',
                         f'    mesh.Size = Vector3.new({vector(row["size"])})',
                         f'    mesh.CFrame = CFrame.new({vector(row["at"])}) * CFrame.Angles({angles})', "end"])
        code.extend(['art.Name = "GameArt"', "art.Parent = workspace", ""])
        files[MODELS] = gp.encode(dict(ClassName="Folder", Children=children))
        files[SERVER] = "\n".join(code)
    if data.get("animations"):
        rows = [f'    ["{c["id"]}"] = {{uri = assets["{c["clip"]}"], speed = {c.get("speed", 1)}, '
                f'loop = {str(c.get("loop", False)).lower()}}},' for c in data["animations"]]
        files[CLIENT] = MOTION % "\n".join(rows)
    return files


def _textures(row):
    """Relieve periódico original. Los canales de Roblox van separados y Blender recibe también MR."""
    size, style = 256, row["style"]
    color = bytes.fromhex(row["color"][1:])
    rough = row.get("roughness", .8)
    metal = round(255 * row.get("metallic", 0))
    shift = row.get("seed", 0) * 2.399963229728653
    angle = math.tau / size
    relief = []
    for y in range(size):
        v = angle * y
        for x in range(size):
            u = angle * x
            grain = math.sin(47*u + 69*v + shift) * math.cos(34*u - 27*v - shift)
            drift = math.sin(3*u + 4*v + shift) + .6 * math.sin(6*u - 2*v)
            if style == "paper":
                a = abs(math.sin(2*u + v + .13 * drift + shift))
                b = abs(math.cos(3*v - u + .15 * drift))
                h = .18 * grain + .13 * drift + .62 * math.exp(-14*a) - .55 * math.exp(-16*b)
            elif style == "wood":
                rings = 14*u + 3 * math.sin(v + shift) + drift
                h = .48 * math.sin(rings) + .31 * math.sin(3*rings + drift) + .11 * grain
            elif style == "cloth":
                warp, weft = math.cos(24*u + shift), math.cos(24*v)
                h = .8 * (warp**2 - weft**2) * warp * weft + .35 * (warp**2 + weft**2 - 1) + .12 * grain
            else:
                vein = abs(math.sin(3*v + u + shift + drift + .18 * math.cos(5*u + 12*v)))
                h = .22 * drift + .28 * grain - .58 * math.exp(-9 * vein)
            relief.append(h)

    channels = {name: bytearray() for name in (*MAPS, "mr")}

    def byte(val):
        return max(0, min(255, round(val)))

    for i, h in enumerate(relief):
        y, x = divmod(i, size)
        dx = relief[y*size + (x-1) % size] - relief[y*size + (x+1) % size]
        dy = relief[((y+1) % size)*size + x] - relief[((y-1) % size)*size + x]
        gain = 127.5 / math.sqrt(dx*dx + dy*dy + 4)
        channels["normal"].extend((byte(127.5+dx*gain), byte(127.5+dy*gain), byte(127.5+2*gain), 255))
        r = byte(255 * (rough - h * .12))
        channels["roughness"].extend((r, r, r, 255))
        channels["metalness"].extend((metal, metal, metal, 255))
        channels["mr"].extend((255, r, metal, 255))
        channels["color"].extend([byte(c + (c*.20 + 6)*h) for c in color] + [255])
    return {name: pixels.png(size, size, rgba) for name, rgba in channels.items()}


def _geometry(model):
    # El GLB generado por sculpt usa una coordenada por color de paleta. Eliminar esa referencia
    # permite que surface proyecte UV reales para el nuevo material sobre una copia de la malla.
    glb, stats = sculpt.generate(models28._recipe(model))
    end = 20 + struct.unpack_from("<I", glb, 12)[0]
    header = json.loads(glb[20:end])
    del header["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_0"]
    header["materials"] = [{"name": "Surface", "pbrMetallicRoughness": {"metallicFactor": 0}}]
    for key in ("images", "samplers", "textures"):
        del header[key]
    doc = gp.encode(header).encode()
    doc += b" " * (-len(doc) % 4)
    data = struct.pack("<I4s", len(doc), b"JSON") + doc + glb[end:]
    return struct.pack("<4sII", b"glTF", 2, len(data) + 12) + data, stats["triangles"]


def _finish(model, maps, destination):
    # No abrir archivos del usuario ni rutas elegidas por los agentes.
    binary = model21.engine()
    require(not Path(binary).resolve().is_relative_to(tc.ROOT), "Usa Blender instalado fuera del proyecto.")
    worker = Path(__file__).resolve().parents[1]/"art"/"surface.py"
    require(worker.is_file() and worker.resolve() == worker, "Falta el trabajador local de superficies.")
    raw, triangles = _geometry(model)
    recipe = dict(color_map="color.png", normal_map="normal.png", mr_map="mr.png")
    with tempfile.TemporaryDirectory(prefix="surface29-") as tmp:
        stage = Path(tmp).resolve()
        out = stage/"output"
        out.mkdir()
        tc.write(stage/"source.glb", raw)
        for name in ("color", "normal", "mr"):
            tc.write(stage/(name+".png"), maps[name])
        tc.write(stage/"settings.json", gp.encode(dict(materials={"Surface": recipe}, quads=True)).encode())
        cmd = [binary, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode",
               "-t", str(perf14.workers()), "--python-exit-code", "1", "-P", str(worker), "--", str(stage)]
        run = meter14.run(cmd, cwd=stage, env=model21.isolated_env(stage), stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=240)
        require(run.returncode == 0, "Comprueba Blender 4.3+, glTF y el taller de materiales.")
        report = gp.read(gp.local(out, "report.json"))
        for name in ("surface.glb", "surface.blend"):
            path = gp.local(out, name)
            require(0 < path.stat().st_size <= 64*1024**2, "Acabado de Blender incompleto o excesivo.")
            tc.write(destination/name, path.read_bytes())
        mesh = meshcheck.inspect((destination/"surface.glb").read_bytes())
        require(report["edited"] == ["Surface"] and report["generated_uv"] and mesh["textures"] >= 3
                and mesh["triangles"] == triangles and not report["after"]["degenerate"]
                and not report["after"]["reversed"], "Revisa geometría y materiales del acabado.")
        tc.write(destination/"surface.json", gp.encode(report).encode())
        return dict(version=report["blender"], triangles=triangles, sha256=mesh["sha256"])


def produce(root, plan, assets=None, *, blender=False, cache=None):
    """Preparar solo las propuestas solicitadas. Se conserva el modelo original de la compilación."""
    data = validate(plan, {} if assets is None else assets)
    require(type(blender) is bool, "Indica si se solicitó Blender.")
    result = dict(meshes=len(data.get("meshes", [])), animations=len(data.get("animations", [])),
                  surfaces=[], blender=False, studio="pending", published=False)
    if not data:
        return result
    folder = gp.local(Path(root).absolute(), "art")
    require(not folder.exists(), "La carpeta del taller de arte ya existe.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix="art29-") as temp:
        stage = Path(temp)/"art"
        for row in data.get("surfaces", []):
            target = stage/row["id"]
            cached = cache.restore("art/" + row["id"], target) if cache else None
            if cached is not None:
                result["surfaces"].append(cached)
                result["blender"] |= blender and "model" in row
                continue
            maps = _textures(row)
            for name, raw in maps.items():
                tc.write(target/(name+".png"), raw)
            tc.write(target/"recipe.json", gp.encode(row).encode())
            item = dict(id=row["id"], path="art/"+row["id"], style=row["style"], size=256,
                        hashes={k: tc.sha(v) for k, v in maps.items()}, installed=False)
            if "model" in row:
                item["model"] = row["model"]
                if blender:
                    model = next(m for m in plan["models"] if m["id"] == row["model"])
                    item["blender"] = _finish(model, maps, target)
                    result["blender"] = True
                else:
                    item["blender"] = "disabled"
            result["surfaces"].append(item)
        tc.write(stage/"report.json", gp.encode(result).encode())
        stage.rename(folder)
    return result
