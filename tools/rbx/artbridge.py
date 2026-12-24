"""Inspección opcional del visor local de Blender mediante MCP por stdio."""
import base64
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from tools.art import pixels
from . import art, studio_mcp, toolchain as tc

BINARIES = {"community": "mcp-for-blender", "lab": "blender-mcp"}
# La selección depende tanto del proveedor como del esquema que anuncie el servidor.
ACTIONS = {
    "community": {
        "scene": [("get_scene_info", {})],
        "capture": [("look", {"mode": "viewport"}), ("get_viewport_screenshot", {})],
    },
    "lab": {
        "scene": [("get_objects_summary", {})],
        "capture": [("get_screenshot_of_area_as_image", {"area_ui_type": "VIEW_3D"})],
        "focus": [("jump_to_view3d_object_by_name", {"name": ""}),
                  ("jump_to_view3d_object_by_name", {"object_name": ""})],
    },
}


def executable(provider):
    name = BINARIES[provider]
    key = "RBX_BLENDER_" + provider.upper()
    value = os.environ.get(key) or shutil.which(name)
    if not value or not Path(value).is_absolute():
        raise ValueError(f"Falta {name} local. Configura {key} con la ruta absoluta a una instalación de confianza.")
    path = Path(value).resolve(strict=True)
    expected = name + (".exe" if os.name == "nt" else "")
    if (not path.is_file() or path.name.lower() != expected or not os.access(path, os.X_OK)
            or path.is_relative_to(tc.ROOT.resolve()) or path.is_relative_to(Path.cwd().resolve())):
        raise ValueError(f"Usa {expected} ya instalado fuera del proyecto y del directorio actual.")
    return [str(path)]


def environment():
    keys = ("PATH", "HOME", "USERPROFILE", "SystemRoot", "LOCALAPPDATA", "APPDATA",
            "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    return dict({k: os.environ[k] for k in keys if k in os.environ},
                BLENDER_HOST="127.0.0.1", BLENDER_MCP_HOST="127.0.0.1", DISABLE_TELEMETRY="true",
                UV_OFFLINE="1", PYTHONNOUSERSITE="1", PYTHONUTF8="1")


def compatible(schema, arguments):
    if not isinstance(schema, dict) or schema.get("type", "object") != "object":
        return False
    props = schema.get("properties", {})
    required = schema.get("required", [])
    if not isinstance(props, dict) or not isinstance(required, list) or any(k not in arguments for k in required):
        return False
    for key, value in arguments.items():
        field = props.get(key)
        if not isinstance(field, dict):
            return False
        choices = field.get("anyOf", [field])
        if not any(item.get("type") == "string" and value in item.get("enum", [value])
                   and item.get("const", value) == value for item in choices if isinstance(item, dict)):
            return False
    return True


class Blender(studio_mcp.Studio):
    def __init__(self, provider, cwd):
        self.provider = provider
        self.allowed = {name for choices in ACTIONS[provider].values() for name, _ in choices}
        super().__init__(executable(provider), cwd=cwd, env=environment())

    def select(self, operation, obj):
        for name, params in ACTIONS[self.provider].get(operation, ()):
            values = {k: v or obj for k, v in params.items()}
            if compatible(self.tools.get(name), values):
                return name, values
        raise ValueError(f"{self.provider} no anuncia una firma compatible para {operation}. Revisa bridge tools.")

    def inspect(self, operation, obj):
        name, values = self.select(operation, obj)
        result = self.request("tools/call", {"name": name, "arguments": values})
        if result.get("isError"):
            raise ValueError(f"Falló {name}. Comprueba la extensión y la escena local abierta en Blender.")
        return name, result


def image(blocks, dest):
    """Guarda exclusivamente los píxeles de una imagen MCP y descarta metadatos."""
    images = [b for b in blocks if isinstance(b, dict) and b.get("type") == "image"]
    if len(images) != 1 or not isinstance(images[0].get("data"), str):
        raise ValueError("Se espera una única imagen MCP en línea.")
    data = base64.b64decode(images[0]["data"], validate=True)
    if data.startswith(pixels.SIGNATURE):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "shot.png"
            src.write_bytes(data)
            w, h, rgba = pixels.load(src)
    elif data.startswith(b"\xff\xd8\xff"):
        try:
            from PIL import Image
        except ImportError as exc:
            raise ValueError("El servidor devolvió JPEG. Usa PNG o un entorno local que ya tenga Pillow.") from exc
        with Image.open(io.BytesIO(data), formats=["JPEG"]) as im:
            w, h = im.size
            pixels.check(0 < w * h <= pixels.MAX_PIXELS)
            rgba = im.convert("RGBA").tobytes()
    else:
        raise ValueError("Se requiere PNG o JPEG.")
    tc.write(dest, pixels.png(w, h, rgba))
    return dict(width=w, height=h, sha256=art.fingerprint(dest))


def bridge(args):
    direction = art.direction(args.id)
    operation = args.operation
    obj = args.object
    if operation == "focus":
        if not obj or not obj.strip() or not re.fullmatch(r"[\w .-]{1,128}", obj):
            raise ValueError("Indica el nombre de un objeto local mediante --object.")
    elif obj is not None:
        raise ValueError("--object solo se usa con focus.")
    actions = ACTIONS[args.provider]
    if operation != "tools" and operation not in actions:
        raise ValueError("Operación no admitida por el proveedor.")
    record = dict(id=args.id, direction=direction["digest"], provider=args.provider, operation=operation)
    if not args.execute:
        return dict(**record, executable=BINARIES[args.provider], preview=True, operations=list(actions))
    with tempfile.TemporaryDirectory() as tmp, Blender(args.provider, tmp) as client:
        if operation == "tools":
            return dict(**record, schemas=client.tools)
        tool, result = client.inspect(operation, obj)
    if art.direction(args.id)["digest"] != direction["digest"]:
        raise ValueError("Cambió el encargo durante la consulta. Repite la inspección.")
    base = art.folder(args.id, True) / "bridge"
    base = art.local(base.relative_to(tc.ROOT).as_posix())
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="run-", dir=base))
    record["tool"] = tool
    if operation == "capture":
        record["image"] = image(result.get("content", []), folder / "viewport.png")
    else:
        content = result.get("structuredContent")
        if content is None:
            content = [x.get("text") for x in result.get("content", []) if x.get("type") == "text"]
        if not content or len(json.dumps(content)) > 131072:
            raise ValueError("Respuesta de Blender vacía o demasiado extensa.")
        art.save(folder / "response.json", {"untrusted": content})
        record["response_sha256"] = art.fingerprint(folder / "response.json")
    art.save(folder / "record.json", record)
    return dict(**record, folder=folder.relative_to(tc.ROOT).as_posix(), approved=False)


def options(command):
    p = command("bridge", "Inspeccionar Blender local por MCP", bridge)
    p.add_argument("operation", choices=("tools", "scene", "focus", "capture"))
    p.add_argument("--provider", choices=BINARIES, required=True)
    p.add_argument("--object", help="Objeto para enfocar en el visor de Lab")
    p.add_argument("--execute", action="store_true", help="Usar la sesión local de Blender")
