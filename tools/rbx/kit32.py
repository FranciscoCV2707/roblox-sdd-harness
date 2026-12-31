"""Modelos que el titular importó en Studio, con su permiso a la vista. No busca, no sube ni concede licencias."""
from datetime import datetime
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

from . import design27, fetch31, gameplan as gp, models28, privacy19, toolchain as tc
from .variants16 import require

SCRIPT = "src/server/KitStage.server.luau"
PANEL = "src/client/KitCredits.client.luau"
CREDITS = "src/shared/Credits.luau"
XML = "kit.rbxmx"
FOLDER = "HarnessKit"
FREE = {"own", "CC0-1.0"}
CREDIT = {"CC-BY-3.0", "CC-BY-4.0", "MIT"}
REVIEWED = CREDIT | {"contract", "AI"}
CLASSES = {"Folder", "Model", "MeshPart", "Part", "SurfaceAppearance", "Decal", "Texture", "Attachment",
           "WeldConstraint"}
PLACES = 256
# Objetivos locales de diagnóstico para la escena estática. Se miden en el dispositivo.
BUDGET = {"mobile": (50000, 500), "standard": (100000, 1000), "full": (250000, 2000)}
CC_URL = {"CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
          "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
          "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/"}
GUIDE = """kitstage es obligatorio si recibes alias de tipo model. Ejemplo de objeto
{"places":[{"id":"Farola1","model":"Farola","at":[12,0,-8],"turn":90,"scale":1,"collide":false}],"dynamic":[]}.
Usa hasta 256 colocaciones, at en studs sobre el suelo bajo el centro del modelo. Opcionales turn en grados
sobre Y, scale de 0.25 a 4 uniforme y collide booleano. Usa el tamaño real size [ancho, alto, fondo] para
dejar pasillos. Workspace.GameKit contiene las colocaciones. Para clonar en ejecución declara los alias
en dynamic y usa ReplicatedStorage.HarnessKit. Se omiten los alias sin uso. No dupliques el kit en models.
Incluye un criterio manual de Studio sin probe que mencione los modelos y pruebe su posición en móvil.
Si algún alias usado trae credit, prueba también los créditos en un criterio manual. Ya existe la pantalla."""

HEADER = """--!strict
local source = game:GetService("ReplicatedStorage"):WaitForChild("HarnessKit")
local group = Instance.new("Folder")
group.Name = "GameKit"

-- La misma medida que hizo el kit. Cada malla aporta su caja ya girada.
local function bounds(model: Model): (Vector3, Vector3)
    local low = Vector3.new(math.huge, math.huge, math.huge)
    local high = -low
    for _, part in model:GetDescendants() do
        if part:IsA("BasePart") then
            local frame, half = part.CFrame, part.Size / 2
            local x, y, z = frame.XVector * half.X, frame.YVector * half.Y, frame.ZVector * half.Z
            local reach = Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X),
                math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
            low = low:Min(frame.Position - reach)
            high = high:Max(frame.Position + reach)
        end
    end
    return low, high
end

local function place(id: string, name: string, at: Vector3, turn: number, extent: number, gap: number, collide: boolean)
    local original = source:WaitForChild(name)
    assert(original:IsA("Model"), "Falta el modelo " .. name)
    local copy = original:Clone()
    copy.Name = id
    for _, part in copy:GetDescendants() do
        if part:IsA("BasePart") then
            part.Anchored = true
            part.CanCollide = collide
            part.CanTouch = false
        end
    end
    local low, high = bounds(copy)
    local size = high - low
    copy:ScaleTo(copy:GetScale() * extent / math.max(size.X, size.Y, size.Z))
    low, high = bounds(copy)
    local feet = CFrame.new((low.X + high.X) / 2, low.Y + gap, (low.Z + high.Z) / 2)
    local goal = CFrame.new(at) * CFrame.Angles(0, math.rad(turn), 0)
    copy:PivotTo(goal * feet:Inverse() * copy:GetPivot())
    copy.Parent = group
end
"""


# La interfaz nace en el jugador, fuera de los archivos que generan los agentes.
VIEW = """--!strict
local player = game:GetService("Players").LocalPlayer
local lines = require(game.ReplicatedStorage.Shared.Credits)
local screen = Instance.new("ScreenGui")
screen.Name = "KitCredits"
screen.DisplayOrder = 60
screen.ResetOnSpawn = false
screen.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
screen.Parent = player:WaitForChild("PlayerGui")
local function style(item: GuiObject, color: Color3)
    item.BackgroundColor3 = color
    item.BorderSizePixel = 0
    local round = Instance.new("UICorner")
    round.CornerRadius = UDim.new(0, 12)
    round.Parent = item
end
local opener = Instance.new("TextButton")
opener.AnchorPoint = Vector2.new(1, 0)
opener.Position = UDim2.new(1, -8, 0, 6)
opener.Size = UDim2.fromOffset(88, 44)
opener.Font = Enum.Font.GothamBold
opener.TextSize = 14
opener.Text = "Créditos"
opener.TextColor3 = Color3.fromRGB(28, 42, 60)
style(opener, Color3.fromRGB(164, 233, 215))
opener.Parent = screen
local panel = Instance.new("Frame")
panel.AnchorPoint = Vector2.new(0.5, 0.5)
panel.Position = UDim2.fromScale(0.5, 0.5)
panel.Size = UDim2.new(0.92, 0, 1, -24)
local limits = Instance.new("UISizeConstraint")
limits.MaxSize = Vector2.new(580, 560)
limits.Parent = panel
style(panel, Color3.fromRGB(20, 31, 48))
panel.Visible = false
panel.Parent = screen
local title = Instance.new("TextLabel")
title.BackgroundTransparency = 1
title.Position = UDim2.fromOffset(18, 6)
title.Size = UDim2.new(1, -84, 0, 44)
title.Text = "Créditos 3D"
title.TextXAlignment = Enum.TextXAlignment.Left
title.Font = Enum.Font.GothamBold
title.TextSize = 20
title.TextColor3 = Color3.fromRGB(164, 233, 215)
title.Parent = panel
local close = opener:Clone()
close.Text = "×"
close.TextSize = 25
close.Size = UDim2.fromOffset(44, 44)
close.Parent = panel
local list = Instance.new("ScrollingFrame")
list.Position = UDim2.fromOffset(18, 58)
list.Size = UDim2.new(1, -36, 1, -72)
list.BackgroundTransparency = 1
list.BorderSizePixel = 0
list.ScrollingDirection = Enum.ScrollingDirection.Y
list.ScrollBarThickness = 5
list.AutomaticCanvasSize = Enum.AutomaticSize.Y
list.CanvasSize = UDim2.fromOffset(0, 0)
list.Parent = panel
local flow = Instance.new("UIListLayout")
flow.SortOrder = Enum.SortOrder.LayoutOrder
flow.Padding = UDim.new(0, 14)
flow.Parent = list
for index, value in lines do
    local text = Instance.new("TextLabel")
    text.BackgroundTransparency = 1
    text.TextColor3 = Color3.fromRGB(239, 244, 251)
    text.RichText = false
    text.Text = value
    text.Font = Enum.Font.Gotham
    text.TextSize = 16
    text.TextXAlignment = Enum.TextXAlignment.Left
    text.TextWrapped = true
    text.Size = UDim2.new(1, -14, 0, 0)
    text.AutomaticSize = Enum.AutomaticSize.Y
    text.LayoutOrder = index
    text.Parent = list
end
opener.Activated:Connect(function()
    opener.Visible = false
    panel.Visible = true
end)
close.Activated:Connect(function()
    panel.Visible = false
    opener.Visible = true
end)
"""


def _text(value, low=1, high=600):
    return isinstance(value, str) and value.isprintable() and low <= len(value.strip()) and len(value) <= high


def _link(value):
    if not _text(value) or not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^<>\s\\]*", value):
        return False
    try:
        url = urlsplit(value)
        return bool(url.hostname and "." in url.hostname and url.path)
    except ValueError:
        return False


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)


def _permission(name, row):
    kind = row.get("license")
    require(isinstance(kind, str) and kind in FREE | REVIEWED, name + " · licencia no admitida.")
    require(all(_text(row.get(k)) for k in ("title", "author", "evidence", "change")) and _text(row.get("credit"), 1, 4096),
            name + " · faltan título, autor, evidencia, cambios o crédito.")
    source = row.get("source")
    require(kind == "own" and source in ("", None) or _link(source), name + " · falta el enlace HTTPS de origen.")
    evidence = row["evidence"]
    if kind in CC_URL:
        require(evidence.rstrip("/") == CC_URL[kind].rstrip("/"), name + " · revisa el enlace a la licencia declarada.")
    elif kind == "own":
        require(re.fullmatch("sha256 [a-f0-9]{64}", evidence), name + " · falta la huella del trabajo original.")
    else:
        require(_hash(row.get("provenance_sha256")) and evidence == "sha256 " + row["provenance_sha256"],
                name + " · falta evidencia del permiso.")
    if kind == "MIT":
        notice = row.get("notice")
        try:
            valid = (isinstance(notice, str) and len(notice.encode()) <= 16384 and
                     fetch31.license_id(notice.encode()) == "MIT" and
                     row["provenance_sha256"] in (tc.sha(notice.encode()), tc.sha(notice.encode("utf-8-sig"))))
        except ValueError:
            valid = False
        require(valid,
                name + " · falta el aviso completo de licencia MIT.")
    if row.get("provenance_sha256"):
        require(_hash(row["provenance_sha256"]), name + " · huella inválida del comprobante.")
    mint = (kind == "CC0-1.0" and _hash(row.get("provenance_sha256")) and
            re.fullmatch(r"mint:[a-zA-Z0-9_-]+", str(row.get("id", ""))) and
            row.get("download") == "https://mint.gg/paper-files/dec3512/" + row["id"][5:] + ".glb")
    require(kind == "own" or mint or _text(row.get("reviewed_by"), 2, 80),
            name + " · falta la persona que confirmó el permiso.")
    require(_hash(row.get("glb_sha256")), name + " · falta la huella del archivo original.")
    try:
        datetime.fromisoformat(str(row.get("retrieved")).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(name + " · falta la fecha de adquisición en ISO 8601.") from None


def _name(item):
    return next((p.text or "" for p in item.findall("Properties/string") if p.get("name") == "Name"), "")


def _box(part):
    """Límites de la caja de cada pieza orientada por su CFrame, igual que en el servidor."""
    nodes = {p.get("name"): p for p in part.findall("Properties/*")}
    size, frame = nodes.get("size", nodes.get("Size")), nodes.get("CFrame")
    require(size is not None and frame is not None and not {"size", "Size"} <= nodes.keys(),
            "Falta tamaño o transformación de una pieza del kit.")
    try:
        dims = [float(size.findtext(axis)) for axis in "XYZ"]
        at = [float(frame.findtext(axis)) for axis in "XYZ"]
        r = [[float(frame.findtext(f"R{i}{j}")) for j in range(3)] for i in range(3)]
    except (TypeError, ValueError):
        raise ValueError("Medidas inválidas en el XML del kit.") from None
    require(all(0 < d <= 2048 for d in dims) and all(math.isfinite(v) and abs(v) <= 1e6 for v in at)
            and all(abs(sum(x*y for x, y in zip(r[i], r[j])) - int(i == j)) < .002
                    for i in range(3) for j in range(3)), "Revisa tamaño y rotación del kit.")
    half = [sum(abs(x)*d for x, d in zip(axis, dims))/2 for axis in r]
    return [(p-h, p+h) for p, h in zip(at, half)]


def _model(name, model, row):
    meshes, textures, boxes = set(), set(), []
    parts = 0
    for item in model.iter("Item"):
        is_mesh = item.get("class") == "MeshPart"
        if is_mesh or item.get("class") == "Part":
            boxes.append(_box(item))
        assigned = False
        for prop in item.findall("Properties/*"):
            key = prop.get("name", "")
            if prop.tag not in ("Content", "ContentId"):
                require(key not in ("MeshId", "MeshContent", "TextureID", "TextureId", "TextureContent")
                        and prop.find(".//uri") is None and prop.find(".//url") is None, name + " · formato de recurso inválido.")
                continue
            value = "".join(prop.itertext()).strip()
            if not value:
                continue
            match = re.fullmatch(r"(?:rbxassetid://|https?://www\.roblox\.com/asset/?\?id=)([1-9][0-9]{0,19})", value)
            require(match and int(match[1]) < 2**63, name + " · usa solo recursos de Roblox con ID.")
            if key in ("MeshId", "MeshContent"):
                require(is_mesh, name + " · referencia de malla fuera de MeshPart.")
                assigned = True
                meshes.add(int(match[1]))
            else:
                textures.add(int(match[1]))
        if is_mesh:
            require(assigned, name + " · falta el ID de una malla.")
            parts += 1
    require(meshes and sorted(meshes) == row["meshes"], name + " · las mallas cambiaron después de revisarse.")
    require(sorted(textures) == row["textures"], name + " · las texturas cambiaron después de revisarse.")
    require(parts == row["parts"], name + " · cambió el número de mallas.")
    dims = [max(x[1] for x in axis) - min(x[0] for x in axis) for axis in zip(*boxes)]
    require(all(abs(d * row["extent"]/max(dims) - target) <= .002 for d, target in zip(dims, row["size"])),
            name + " · tamaño incompatible con las cajas orientadas de Studio.")
    return len(boxes)


def _scene(raw, rows):
    require(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw and b"\0" not in raw, "El kit no admite entidades XML.")
    try:
        root = ET.fromstring(raw.decode("utf-8-sig"))
    except (ET.ParseError, UnicodeDecodeError) as exc:
        raise ValueError("El kit no es un modelo .rbxmx válido.") from exc
    tops = root.findall("Item")
    require(root.tag == "roblox" and len(tops) == 1 and tops[0].get("class") == "Folder" and _name(tops[0]) == FOLDER,
            "El kit necesita una sola carpeta HarnessKit.")
    models = {_name(m): m for m in tops[0].findall("Item") if m.get("class") == "Model"}
    require(models.keys() == rows.keys() and len(models) == len(tops[0].findall("Item")),
            "Los modelos del kit no coinciden con sus fichas.")
    items = list(root.iter("Item"))
    require(len(items) <= 4096 and {x.get("class") for x in items} <= CLASSES,
            "El kit solo admite piezas estáticas, sin scripts ni otras clases.")
    for prop in root.iter():
        require(prop.tag != "ProtectedString" and prop.get("name") not in ("Source", "LinkedSource"),
                "El kit no admite código.")
        require(prop.tag != "SharedString" or prop.get("name") in (None, "PhysicalConfigData"),
                "Propiedad compartida no admitida en el kit.")
    for item in items:
        keys = [prop.get("name") for prop in item.findall("Properties/*")]
        require(len(item.findall("Properties")) <= 1 and len(keys) == len(set(keys)), "Propiedades repetidas en el kit.")
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        require(depth <= 64, "Reduce los niveles de anidación del XML del kit.")
        for child in node:
            require(child.tag != "Item" or node.tag in ("roblox", "Item"), "Instancia fuera de la jerarquía del kit.")
            stack.append((child, depth + 1))
    require(len(items) == 1 + sum(1 for m in models.values() for _ in m.iter("Item")),
            "El archivo contiene instancias no declaradas.")
    return {name: _model(name, model, rows[name]) for name, model in models.items()}


def load(folder, media):
    """Validar todo antes de modificar el inventario y conservar la procedencia bajo la aprobación."""
    base = str(folder).replace("\\", "/").rstrip("/")
    record = design27.parse(design27.raw_file(base + "/kit.json").decode("utf-8-sig"))
    require(isinstance(record, dict) and type(record.get("schema")) is int and record["schema"] == 1
            and record.get("file") == XML and isinstance(record.get("models"), dict) and 1 <= len(record["models"]) <= 64,
            "Se requiere un kit.json con 1 a 64 modelos.")
    raw = design27.raw_file(base + "/" + XML)
    require(tc.sha(raw) == record.get("sha256"), "El kit cambió después de armarse. Vuelve a generarlo.")
    rows = record["models"]
    seen = {name.casefold().replace("_", "") for name in media}
    for name, row in rows.items():
        identity = name.casefold().replace("_", "")
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", name) and identity not in seen
                and not gp.RESERVED.match(name) and isinstance(row, dict),
                "Nombre de modelo inválido o repetido · " + name[:48])
        seen.add(identity)
        _permission(name, row)
        require(models28._vector(row.get("size"), .01, 2048) and max(row["size"]) >= .1
                and all(type(row.get(k)) in (int, float) for k in ("extent", "gap"))
                and abs(max(row["size"]) - row["extent"]) <= .002 and 0 <= row["gap"] < row["size"][1]
                and type(row.get("parts")) is int and 1 <= row["parts"] <= 4096
                and type(row.get("triangles")) is int and 0 < row["triangles"] <= row["parts"] * 20000
                and all(isinstance(row.get(k), list) and all(type(x) is int and x > 0 for x in row[k])
                        for k in ("meshes", "textures"))
                and _text(row.get("about"), 1, 80) and re.fullmatch(r"[\w ,.()&'+-]+", row["about"]),
                "Revisa tamaño, triángulos, mallas, texturas y descripción corta de " + name)
        for value in (name, row["about"]):
            fetch31._audit(value)
            privacy19.check(tc.ROOT, value, template=True)
    counts = _scene(raw, rows)
    fields = ("about", "size", "extent", "gap", "triangles", "title", "author", "license", "source", "evidence",
              "change", "credit", "reviewed_by", "glb_sha256", "provenance_sha256", "download",
              "retrieved", "parts", "meshes", "textures", "notice", "id")
    for name, row in rows.items():
        media[name] = dict(kind="model", kit=record["sha256"], base_parts=counts[name],
                           **{k: row.get(k, "") for k in fields})
    return raw.decode("utf-8")


def public(row):
    data = dict(kind="model", size=row["size"], about=row["about"], triangles=row["triangles"])
    return dict(data, credit=True) if row["license"] in CREDIT else data


def models(media):
    return {k: x for k, x in media.items() if x["kind"] == "model"}


def keep(folder, text):
    tc.write(gp.local(folder, f"kit-{tc.sha(text.encode())[:16]}.rbxmx"), text.encode())


def aliases(data):
    return {x["model"] for x in data["places"]} | set(data.get("dynamic", []))


def checked_xml(state):
    """Verificar la copia privada antes de reservar cuota y al empaquetar."""
    rows = models(state["assets"])
    if not rows:
        return None
    kit = {x["kit"] for x in rows.values()}
    require(len(kit) == 1, "Los modelos vienen de kits distintos.")
    text = state.get("kit_text")
    if text is None:
        path = gp.local(tc.ROOT, f".agent-team/games/{state['id']}/kit-{min(kit)[:16]}.rbxmx")
        require(path.is_file() and path.stat().st_size <= design27.LIMIT, "Falta el kit guardado con el juego.")
        text = path.read_bytes().decode("utf-8")
    require({tc.sha(text.encode())} == kit, "Cambió el kit aprobado. Vuelve a presentar el kit con game revise.")
    return text


def files(state):
    """Una sola copia por versión. Solo se distribuyen modelos declarados en el contrato."""
    text = checked_xml(state)
    if text is None:
        return {}
    rows = models(state["assets"])
    data = validate(state["plan"], state["assets"])
    used = aliases(data)
    if used != rows.keys():
        root = ET.fromstring(text)
        folder = root.find("Item")
        for item in folder.findall("Item"):
            if _name(item) not in used:
                folder.remove(item)
        required = {p.text for p in folder.iter("SharedString")}
        for shared in root.findall("SharedStrings"):
            for entry in list(shared):
                if entry.get("md5") not in required:
                    shared.remove(entry)
        text = ET.tostring(root, encoding="unicode")
    return {XML: text}


def validate(plan, assets=None):
    data = plan.get("kitstage")
    available = None if assets is None else models(assets)
    if data is None:
        require(not available, "Declara las colocaciones o modelos dinámicos en kitstage para usar el kit.")
        return {}
    require(isinstance(data, dict) and set(data) <= {"places", "dynamic"} and isinstance(data.get("places"), list)
            and len(data["places"]) <= PLACES, f"kitstage necesita places con hasta {PLACES} colocaciones.")
    dynamic = data.get("dynamic", [])
    require(isinstance(dynamic, list) and len(dynamic) <= 64 and (data["places"] or dynamic)
            and all(isinstance(x, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}", x) for x in dynamic)
            and len(set(dynamic)) == len(dynamic) and (available is None or set(dynamic) <= available.keys()),
            "Revisa los alias de kitstage.dynamic y las colocaciones del kit.")
    names = set()
    for row in data["places"]:
        require(isinstance(row, dict) and set(row) <= {"id", "model", "at", "turn", "scale", "collide"},
                "Cada colocación usa id, model, at, turn, scale y collide.")
        models28._id(row, names)
        scale, turn = row.get("scale", 1), row.get("turn", 0)
        require(models28._vector(row.get("at"), -10000, 10000) and type(scale) in (int, float) and .25 <= scale <= 4
                and type(turn) in (int, float) and -360 <= turn <= 360 and type(row.get("collide", False)) is bool,
                "Revisa posición, giro, escala o colisión de " + row["id"])
        require(isinstance(row.get("model"), str) and (available is None or row["model"] in available),
                f"{row['id']} · el modelo {row.get('model')} no está en el kit autorizado.")
    if available:
        require(sum(available[p["model"]]["base_parts"] for p in data["places"]) <= 8192,
                "La escena superaría 8192 piezas estáticas. Reduce las copias antes de abrirla.")
    return data


def contract(plan):
    data = plan["kitstage"]
    return dict(root="Workspace.GameKit", placed=[x["id"] for x in data["places"]],
                dynamic=data.get("dynamic", []), source="ReplicatedStorage.HarnessKit/<model> para clonar durante la partida")


def _attribution(row):
    text = f'{row["title"]} de {row["author"]}. Licencia {row["license"].replace("CC-BY-", "CC BY ")}.'
    if row["change"] != "ninguno":
        text += f' Cambios: {row["change"]}.'
    if row["license"] == "MIT":
        text += "\n" + row["notice"]
    return text


def sources(plan, assets):
    data = validate(plan, assets)
    lines = [HEADER if data["places"] else
             '--!strict\nlocal group = Instance.new("Folder")\ngroup.Name = "GameKit"']
    for row in data["places"]:
        extent, gap = (round(assets[row["model"]][k] * row.get("scale", 1), 4) for k in ("extent", "gap"))
        at = ", ".join(str(x) for x in row["at"])
        lines.append(f'place("{row["id"]}", "{row["model"]}", Vector3.new({at}), {row.get("turn", 0)}, {extent}, {gap}, '
                     f'{str(row.get("collide", False)).lower()})')
    files = {SCRIPT: "\n".join([*lines, "group.Parent = workspace", ""])}
    owed = [_attribution(assets[k]) for k in sorted(aliases(data)) if assets[k]["license"] in CREDIT]
    if owed:
        files[CREDITS] = "--!strict\nreturn {\n" + "".join(f"    {json.dumps(x, ensure_ascii=False)},\n" for x in owed) + "}\n"
        files[PANEL] = VIEW
    return files


def credits(media):
    lines = ["# Créditos de los modelos 3D", ""]
    for key, row in models(media).items():
        # Texto literal fuera de cualquier marcado que pudiese introducir el proveedor.
        lines.extend(["## " + key + (" (crédito obligatorio)" if row["license"] in CREDIT else ""), ""])
        text = _attribution(row)
        if row["source"]:
            text += "\nOrigen · " + row["source"]
        if row["license"] in CC_URL:
            text += "\nLicencia · " + CC_URL[row["license"]]
        lines.extend("    " + line for line in text.splitlines())
        lines.append("")
    return "\n".join(lines) + "\n"


def summary(plan, assets):
    rows = models(assets)
    data = validate(plan, assets)
    if not data:
        return {}
    used, places, dynamic = aliases(data), data["places"], data.get("dynamic", [])
    total = sum(rows[x["model"]]["triangles"] for x in places)
    parts = sum(rows[x["model"]]["base_parts"] for x in places)
    profile = plan.get("model_profile", "standard")
    require(isinstance(profile, str) and profile in BUDGET, "Perfil de modelos inválido.")
    triangles_max, parts_max = BUDGET[profile]
    warnings = []
    if total > triangles_max or parts > parts_max:
        warnings.append(f"{total} triángulos y {parts} piezas colocadas. Revisa el perfil {profile} en un teléfono.")
    if dynamic:
        warnings.append("Las copias en ejecución dependen de la partida. Mide el máximo de clones simultáneos.")
    return dict(placed=len(places), triangles=total, parts=parts, unused=sorted(rows.keys() - used), dynamic=dynamic,
                triangles_per_clone={k: rows[k]["triangles"] for k in dynamic}, model_profile=profile,
                budget=dict(triangles=triangles_max, parts=parts_max),
                licenses={k: rows[k]["license"] for k in sorted(used)}, warnings=warnings,
                published=False, studio="pending")


def produce(root: Path, plan, assets):
    report = summary(plan, assets)
    tc.write(root/"CREDITOS.md", credits({k: assets[k] for k in report["licenses"]}).encode())
    return report
