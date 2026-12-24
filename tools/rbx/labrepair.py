"""Rectificación acotada en una copia local de Studio. Nunca guarda ni publica."""
import json
import math
from pathlib import Path
import re
import tempfile

from . import art, artcapture, gameplan as gp, jobqueue, labstudio, metrics, studio_mcp, toolchain as tc


# El orden es parte del contrato con readState y apply. La salida ocupa la primera fila.
COMMON = ("Position.X", "Position.Y", "Position.Z", "Size.X", "Size.Y", "Size.Z",
          "Anchored", "CanCollide", "CanTouch")
START = COMMON + ("Enabled", "Neutral", "AllowTeamChangeOnTouch", "Duration")
TARGET = COMMON + ("Index",)
TOLERANCE = 0.0001

# La comprobación de scripts también se ejecuta en la misma llamada que escribe, sin ceder el hilo.
_READ = '''local run = game:GetService("RunService")
if not (run:IsStudio() and run:IsEdit() and not run:IsRunning() and game.PlaceId == 0 and game.GameId == 0) then
    return "NOT_LOCAL"
end
local http = game:GetService("HttpService")
local function scripts()
@INSPECT@
    return result
end
local hashes = scripts()
local expected = http:JSONDecode([=[@SOURCES@]=])
assert(type(hashes) == "table", "UNSAFE_SCRIPT")
for k, v in expected do assert(hashes[k] == v, "WRONG_SCRIPT") end
local ids = {}
local function unique(parent, name, class)
    local found = nil
    for _, obj in parent:GetChildren() do
        if obj.Name == name then
            assert(not found and obj.ClassName == class, "AMBIGUOUS_OBJECT")
            found = obj
        end
    end
    assert(found, "MISSING_OBJECT")
    table.insert(ids, found:GetDebugId(16))
    return found
end
unique(game:GetService("ServerScriptService"), "@MARKER@", "Folder")
local world = unique(workspace, "LabWorld", "Folder")
local targets = unique(world, "Targets", "Folder")
local objects = {unique(world, "Start", "SpawnLocation")}
assert(#targets:GetChildren() == @COUNT@, "WRONG_COUNT")
for i = 1, @COUNT@ do
    table.insert(objects, unique(targets, string.format("N%02d", i), "Part"))
end
local binding = game:GetService("EncodingService"):ComputeStringHash(table.concat(ids,"/"), Enum.HashAlgorithm.Sha256)
if #binding == 32 then
    binding = string.gsub(binding, ".", function(c) return string.format("%02x", string.byte(c)) end)
end
local function readState()
    local rows = {}
    for i, part in objects do
        assert(not part.Locked and part.Shape == Enum.PartType.Block and #part:GetJoints() == 0
            and not part:FindFirstChildOfClass("TouchTransmitter")
            and part.CFrame.Rotation == CFrame.identity, "UNSUPPORTED_PART")
        local p, s = part.Position, part.Size
        local row = {p.X, p.Y, p.Z, s.X, s.Y, s.Z, part.Anchored, part.CanCollide, part.CanTouch}
        if i == 1 then
            row[10], row[11], row[12], row[13] = part.Enabled, part.Neutral, part.AllowTeamChangeOnTouch, part.Duration
        else
            local idx = part:GetAttribute("Index")
            assert(idx == nil or type(idx) == "number", "UNSUPPORTED_INDEX")
            row[10] = if idx == nil then false else idx
        end
        table.insert(rows, row)
    end
    return rows
end
local result = {binding=string.lower(binding), rows=readState()}
'''

_WRITE = '''
local old = http:JSONDecode([=[@FROM@]=])
local new = http:JSONDecode([=[@TO@]=])
local function same(a,b,n)
    return if n <= 6 then math.abs(a - b) <= 0.0001 else a == b
end
local function check(a,b)
    for i, row in a do
        for n, v in row do
            assert(same(v, b[i][n], n), "STALE_OR_INCOMPLETE")
        end
    end
end
local function apply(rows)
    local current = readState()
    for i, part in objects do
        local row = rows[i]
        local function different(n)
            return not same(current[i][n], row[n], n)
        end
        if different(7) then part.Anchored = row[7] end
        if different(8) then part.CanCollide = row[8] end
        if different(9) then part.CanTouch = row[9] end
        if different(4) or different(5) or different(6) then
            part.Size = Vector3.new(row[4], row[5], row[6])
        end
        if different(1) or different(2) or different(3) then
            part.Position = Vector3.new(row[1], row[2], row[3])
        end
        if i == 1 then
            if different(10) then part.Enabled = row[10] end
            if different(11) then part.Neutral = row[11] end
            if different(12) then part.AllowTeamChangeOnTouch = row[12] end
            if different(13) then part.Duration = row[13] end
        elseif different(10) then
            part:SetAttribute("Index", if row[10] == false then nil else row[10])
        end
    end
    check(readState(),rows)
end
assert(result.binding == "@BINDING@", "REPLACED_OBJECT")
check(result.rows, old)
if not pcall(apply, new) then
    assert(pcall(apply, result.rows), "RESTORE_FAILED")
    return "WRITE_CANCELLED"
end
result.rows = readState()
'''


def validate(rows, count):
    def number(v):
        return type(v) in (float, int) and -65536 <= v <= 65536 and math.isfinite(v)

    if type(count) is not int or not 3 <= count <= 16 or not isinstance(rows, list) or len(rows) != count + 1:
        raise ValueError("Número de placas no verificable.")
    for i, row in enumerate(rows):
        if (not isinstance(row, list) or len(row) != len(TARGET if i else START)
                or not all(map(number, row[:6])) or not all(0 < v <= 2048 for v in row[3:6])
                or not all(type(v) is bool for v in row[6:9])):
            raise ValueError("Geometría inválida en una placa o en la salida.")
        if i:
            if row[9] is not False and not number(row[9]):
                raise ValueError("La placa tiene un Index no numérico.")
        elif (not all(type(v) is bool for v in row[9:12]) or type(row[12]) is not int or not 0 <= row[12] <= 65536):
            raise ValueError("Configuración de salida no verificable.")
    return rows


def desired(record):
    path = gp.local(art.local(record["report"]).parent, "world.json")
    raw = path.read_bytes()
    if tc.sha(raw) != record["hashes"]["world.json"]:
        raise ValueError("El mapa ha cambiado desde la verificación.")
    world = json.loads(raw, object_pairs_hook=metrics.unique)
    start = world["start"]
    rows = [[start["x"], .5, start["z"], 12, 1, 12, True, True, True, True, True, False, 0]]
    for i, pad in enumerate(world["targets"], 1):
        if type(pad["index"]) is not int or pad["index"] != i:
            raise ValueError("El mapa no corresponde al orden de sus placas.")
        rows.append([pad["x"], .3, pad["z"], 6, .6, 6, True, True, True, i])
    return validate(rows, record["recipe"]["count"])


def changes(rows, target):
    edits = []
    for i, row in enumerate(rows):
        for j, (a, b) in enumerate(zip(row, target[i])):
            if (abs(a-b) > TOLERANCE if j < 6 else (a != b or (a is False) != (b is False))):
                edits.append(dict(object=f"N{i:02}" if i else "Start", field=(TARGET if i else START)[j],
                                  before=a, after=b))
    return edits


def probe(client, session, result, *, original=None, replacement=None):
    count, sources, marker = result["count"], result["sources"], result["marker"]
    if (type(count) is not int or not 3 <= count <= 16 or not re.fullmatch(r"Lab_[0-9a-f]{32}", marker)
            or set(sources) != {"Game","HUD","Rules","LabConfig"}
            or not all(re.fullmatch("[0-9a-f]{64}", v) for v in sources.values())):
        raise ValueError("La revisión requiere la marca y las huellas del laboratorio.")
    inspect = labstudio._INSPECT.removesuffix(labstudio._ENCODE)
    code = (_READ.replace("@INSPECT@", inspect).replace("@SOURCES@", json.dumps(sources))
            .replace("@MARKER@", marker).replace("@COUNT@", str(count)))
    if original is not None:
        if not re.fullmatch("[0-9a-f]{64}", original["binding"]):
            raise ValueError("No se puede identificar la instancia original.")
        code += (_WRITE.replace("@FROM@", json.dumps(validate(original["rows"], count)))
                 .replace("@TO@", json.dumps(validate(replacement, count)))
                 .replace("@BINDING@", original["binding"]))
    artcapture.verify_window(client, session, marker)
    state = labstudio.decode(client.execute(session, code + labstudio._ENCODE), result["stage"])
    if (state.keys() != {"binding","rows"} or not isinstance(state["binding"], str)
            or not re.fullmatch("[0-9a-f]{64}", state["binding"])):
        raise ValueError("No se identificaron las instancias de la copia local.")
    validate(state["rows"], count)
    return state


def confirm(snapshot, binding, target):
    if snapshot["binding"] != binding or changes(snapshot["rows"], target):
        raise ValueError("Las instancias o sus propiedades cambiaron durante la operación.")


def revert(client, session, result, initial, target):
    """No sobrescribir cambios de terceros ni repetir una operación sin respuesta."""
    result["rollback"] = "manual-review"
    result["state"] = "unknown"
    try:
        current = probe(client, session, result)
        if not changes(current["rows"], initial["rows"]):
            confirm(current, initial["binding"], initial["rows"])
            result.update(state="unchanged", rollback="already-restored")
            return
        confirm(current, initial["binding"], target)
        restored = probe(client, session, result, original=current, replacement=initial["rows"])
        confirm(restored, initial["binding"], initial["rows"])
        confirm(probe(client, session, result), initial["binding"], initial["rows"])
        result.update(state="reverted", rollback="verified")
    except (ValueError, TypeError, KeyError, OSError):
        result["issues"].append("Reversión sin confirmar. Revisa la copia local antes de guardarla.")


def cycle(client, args, record, result, dest, target):
    session = args.studio_id
    result["stage"] = "diagnóstico"
    initial = probe(client, session, result)
    result["changes"] = changes(initial["rows"], target)
    art.save(dest/"before.json", initial)
    result["diagnosed"] = True
    if args.inspect_only:
        result["stage"] = "solo diagnóstico"
        return
    result["passed"] = False
    try:
        if result["changes"]:
            result.update(stage="ajuste", attempts=1, state="unknown")
            art.save(dest/"result.json", result)
            fixed = probe(client, session, result, original=initial, replacement=target)
            confirm(fixed, initial["binding"], target)
            confirm(probe(client, session, result), initial["binding"], target)
            result["state"] = "adjusted"
        labstudio.play(client, args, result, dest)
        result["stage"] = "verificación final"
        if not result["stopped"] or labstudio.checked(args.report) != record:
            raise ValueError("No se confirmó la parada o cambió la compilación del prototipo.")
        confirm(probe(client, session, result), initial["binding"], target)
        if not result["issues"]:
            result["state"] = "verified" if result["changes"] else "unchanged"
            result["passed"] = True
        if result["transport"] == "studio-mcp":
            result["studio"] = "demo-tested" if result["passed"] else "demo-failed"
        result["stage"] = "fin"
    finally:
        if not result["passed"] and result["attempts"]:
            revert(client, session, result, initial, target)


def repair(args):
    record, result = labstudio.prepare(args)
    target = desired(record)
    result.update(inspect_only=args.inspect_only, attempts=0, state="unchanged", rollback="not-required",
                  diagnosed=False, changes=[], scope=["Start","Targets"], saved=False)
    if not args.execute:
        return result
    session = args.studio_id
    if not session or not session.strip() or not session.isprintable() or len(session) > 200:
        raise ValueError("Selecciona la ventana local con --studio-id.")
    with jobqueue.exclusive("studio-capture.lock"):
        dest = Path(tempfile.mkdtemp(prefix="repair-", dir=art.local(record["report"]).parent))
        path = dest/"result.json"
        result.update(stopped=False, steps=[], frames=[], issues=[], console={}, stage="conexión",
                      report=path.relative_to(tc.ROOT).as_posix())
        try:
            with studio_mcp.Studio() as client:
                result["transport"] = "simulated" if client.argv is not None else "studio-mcp"
                cycle(client, args, record, result, dest, target)
        except (ValueError, OSError) as exc:
            raise ValueError(f'{exc} Revisa {result["report"]} y el estado de la copia.') from exc
        finally:
            art.save(path, result)
    return result


def run(args):
    result = repair(args)
    print(json.dumps({k:v for k,v in result.items() if k not in ("steps","sources")}, ensure_ascii=False, indent=2))
    if result.get("passed") is False:
        raise SystemExit(1)


def options(cmds):
    p = cmds.add_parser("repair", help="Revisar, ajustar y volver a probar una copia local del laboratorio")
    p.add_argument("report", help="Ruta al informe de compilación")
    p.add_argument("--studio-id")
    p.add_argument("--delay", type=float, default=4)
    p.add_argument("--min-fps", type=int, default=0)
    p.add_argument("--inspect-only", action="store_true", help="Diagnosticar sin escribir ni iniciar Play")
    p.add_argument("--execute", action="store_true", help="Operar sobre la ventana local seleccionada")
    p.set_defaults(handler=run)
