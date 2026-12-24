"""Capturas en una copia local de prueba y enlace con la evaluación manual de Studio."""
from argparse import Namespace
import json
import math
from pathlib import Path
import re
import tempfile
import time
import xml.etree.ElementTree as ET

from . import art, artbridge, artgate, artstage, eyes, gameplan as gp, jobqueue, studio_mcp, toolchain as tc


def package(key):
    path, _ = artstage.current(key)
    build = artgate.build()
    original = art.local("build/game.rbxlx").read_bytes()
    if tc.sha(original) != build["place"]:
        raise ValueError("El lugar cambió durante la preparación. Repite verify.")
    marker = "ART_" + gp.digest([key, path.name, build])[:32]
    try:
        root = ET.fromstring(original)
    except ET.ParseError as exc:
        raise ValueError("El lugar de prueba debe ser un RBXLX válido.") from exc
    service = root.find("./Item[@class='ServerScriptService']")
    if service is None:
        raise ValueError("Falta ServerScriptService en el lugar verificado.")
    folder = ET.SubElement(service, "Item", {"class": "Folder", "referent": marker})
    props = ET.SubElement(folder, "Properties")
    ET.SubElement(props, "string", name="Name").text = marker
    data = ET.tostring(root, encoding="utf-8")
    file = gp.local(path, "capture-" + marker[4:16] + ".rbxlx")
    binding = dict(revision=path.name, build=build, copy_sha256=tc.sha(data), marker=marker)
    return file, data, binding


def prepare(args):
    file, data, binding = package(args.id)
    if file.exists():
        if file.read_bytes() != data:
            raise ValueError("La copia de prueba tiene cambios. Consérvala en otro archivo antes de repetir.")
    else:
        with file.open("xb") as out:
            out.write(data)
    return dict(**binding, open_local=file.relative_to(tc.ROOT).as_posix())


def checked(key):
    file, data, binding = package(key)
    if not file.is_file() or file.read_bytes() != data:
        raise ValueError("Ejecuta art capture-prepare y abre la copia local indicada.")
    return file, binding


def verify_window(client, session, marker):
    client.require_local_edit(session)
    # El nombre se obtiene de un digest interno. El usuario nunca aporta código ni nombres de instancias.
    result = client.execute(session, f'''local folder = game:GetService("ServerScriptService"):FindFirstChild("{marker}")
if folder and folder:IsA("Folder") then
    return "CHECKED_" .. folder.Name
end
return "WRONG_COPY"''')
    if not re.search(r"\bCHECKED_" + marker + r"\b", json.dumps(result)):
        raise ValueError("La ventana seleccionada no corresponde a la copia de esta revisión y compilación.")


def cameras(args):
    if (not args.studio_id or len(args.studio_id) > 200 or not args.studio_id.isprintable()
            or not args.studio_id.strip() or not 0 <= args.delay <= 30):
        raise ValueError("Usa un studio_id explícito y un tiempo de carga entre 0 y 30 segundos.")
    for vector in [args.detail, args.target] + ([] if args.play is None else [args.play]):
        if len(vector) != 3 or any(type(v) not in (int, float) or not -1000000 <= v <= 1000000 for v in vector):
            raise ValueError("Usa tres coordenadas finitas de hasta un millón de studs.")
    for position in (args.play, args.detail):
        if position is not None and math.dist(position, args.target) < 0.01:
            raise ValueError("Separa la cámara del objetivo.")
    if args.play is not None and math.dist(args.play, args.detail) < 0.01:
        raise ValueError("Usa dos puntos de vista distintos.")
    return dict(play=args.play, detail=args.detail, target=args.target)


def vector(values):
    return "Vector3.new(" + ", ".join(str(float(v)) for v in values) + ")"


def frame(client, session, position, target):
    props = client.properties("execute_luau")
    key = next((k for k in ("code", "luau", "source", "script") if k in props), None)
    if not key or "datamodel_type" not in props:
        raise ValueError("Falta acceso explícito al cliente de prueba.")
    # Se ajusta únicamente la cámara efímera del cliente local. Nunca se toca la de edición.
    source = '''local run = game:GetService("RunService")
if not (run:IsStudio() and run:IsClient() and run:IsRunning() and game.PlaceId == 0 and game.GameId == 0) then
    return "NOT_PLAYING"
end
local cam = workspace.CurrentCamera
if not cam then return "NO_CAMERA" end
'''
    if position is not None:
        source += f'''local pos, target = {vector(position)}, {vector(target)}
local up = math.abs((target-pos).Unit.Y) > 0.999 and Vector3.zAxis or Vector3.yAxis
cam.CameraType = Enum.CameraType.Scriptable
cam.CFrame = CFrame.lookAt(pos, target, up)
cam.Focus = CFrame.new(target)
run.RenderStepped:Wait()
run.RenderStepped:Wait()
if (cam.CFrame.Position - pos).Magnitude > 0.05 or cam.CFrame.LookVector:Dot((target-pos).Unit) < 0.999 then
    return "CAMERA_CHANGED"
end
'''
    source += 'return "ART_VIEW_" .. "READY"'
    result = client.call("execute_luau", session, datamodel_type="Client", **{key: source})
    if not re.search(r"\bART_VIEW_READY\b", json.dumps(result)):
        raise ValueError("No se pudo confirmar la cámara del cliente. Ajusta --delay o usa art studio.")
    extra = {"datamodel_type": "Client"} if "datamodel_type" in client.properties("screen_capture") else {}
    return client.call("screen_capture", session, **extra)


def take(args, views, marker, dest):
    session = args.studio_id
    shots = {}
    with studio_mcp.Studio() as client:
        client.properties("screen_capture")
        verify_window(client, session, marker)
        client.play(session, True)
        try:
            time.sleep(args.delay)
            for name in ("play", "detail"):
                blocks = frame(client, session, views[name], views["target"])
                shots[name] = artbridge.image(blocks, dest / (name + ".png"))
        finally:
            try:
                client.play(session, False)
            except (ValueError, OSError) as exc:
                raise ValueError("No se confirmó la parada del cliente. Revisa Studio y detén la prueba local.") from exc
    return shots


def capture(args):
    views = cameras(args)
    file, binding = checked(args.id)
    mobile = art.local(args.mobile)
    if mobile.suffix.lower() != ".png" or eyes.inspect_views({"mobile": mobile})["issues"]:
        raise ValueError("Adjunta una captura PNG válida del dispositivo móvil o emulador de Studio.")
    digest = art.fingerprint(mobile)
    if not args.execute:
        return dict(preview=True, **binding, views=views, mobile_sha256=digest, delay=args.delay)
    with jobqueue.exclusive("studio-capture.lock"):
        dest = Path(tempfile.mkdtemp(prefix="studio-", dir=file.parent))
        shots = take(args, views, binding["marker"], dest)
        images = {name: (dest / (name + ".png")).relative_to(tc.ROOT).as_posix() for name in shots}
        images["mobile"] = args.mobile
        expected = {"studio-" + k: shot["sha256"] for k, shot in shots.items()}
        expected["studio-mobile"] = digest
        if checked(args.id) != (file, binding):
            raise ValueError("Cambió la compilación o la revisión durante la captura.")
        evidence = dict(revision=binding["revision"], build=binding["build"], images=images, fingerprints=expected)
        review = artgate.capture(Namespace(id=args.id, vision=args.vision, **images), expected=evidence)
        audit = dest / "session.json"
        art.save(audit, dict(**binding, views=views, mobile="manual", evidence=evidence,
                             studio_id_sha256=tc.sha(args.studio_id.encode()), sheet=review["file"]))
        return dict(**review, source="studio-mcp", mobile="manual", audit=audit.relative_to(tc.ROOT).as_posix())


def options(command):
    command("capture-prepare", "Preparar copia local de Studio para las capturas", prepare)
    p = command("capture", "Capturar juego y detalle en Studio con prueba móvil aparte", capture)
    p.add_argument("--studio-id", required=True)
    p.add_argument("--play", nargs=3, type=float, metavar=("X", "Y", "Z"), help="Por defecto, cámara del jugador")
    for name in ("detail", "target"):
        p.add_argument("--" + name, nargs=3, type=float, required=True, metavar=("X", "Y", "Z"))
    p.add_argument("--mobile", required=True, help="PNG real de dispositivo o emulador, relativo al proyecto")
    p.add_argument("--delay", type=float, default=5.0, help="Segundos para cargar el cliente de prueba")
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
    p.add_argument("--execute", action="store_true", help="Iniciar la simulación local y detenerla tras capturar")
