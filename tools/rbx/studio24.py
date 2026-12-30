"""Borradores exclusivos de torneo. Solo Studio abre y guarda su copia local sin publicar."""
from contextlib import nullcontext
from pathlib import Path
import json
import os
import re
import secrets
import tempfile
import xml.etree.ElementTree as ET

from . import (fusion16, gameplan as gp, govern15, jobqueue, privacy19, rebirthwork,
               rebirthxml, rehearsal, studio_mcp, toolchain as tc, variants16 as v)

PREFIX = "SDD24_"
CHECK = """local run = game:GetService("RunService")
if not run:IsStudio() or run:IsRunning() or game.PlaceId ~= 0 or game.GameId ~= 0 then return "WRONG" end
local found = 0
for _, item in game:GetService("ReplicatedStorage"):GetChildren() do
    if string.sub(item.Name, 1, 6) == "SDD24_" then
        if item.Name ~= "SDD24_@ID@" or not item:IsA("Folder") or #item:GetChildren() > 0 then return "OTHER" end
        found += 1
    end
end
if found ~= 1 then return "MISSING" end
return "DRAFT_OK_" .. "@ID@"
"""


class DraftStudio(studio_mcp.Studio):
    # Nunca ampliar el catálogo general ni ofrecer Play, close_place o publicación.
    allowed = {"list_roblox_studios", "get_studio_state", "execute_luau", "open_place", "save_place"}

    def properties(self, name):
        v.require(name in self.allowed and name in self.tools,
                  "Studio no ofrece " + name + ". Usa un guardado local y --recover.")
        return self.tools[name].get("properties", {})


def _turn(folder, slot):
    from . import tournament24 as tour
    v.require(slot in v.ALL_SLOTS and folder == tour.home(folder.name), "Torneo o plaza inválidos.")
    privacy19.allow(tc.ROOT)
    state = tour.load(folder)
    job = state["jobs"].get(slot, {})
    v.require(state.get("id") == folder.name and state.get("mode") == "diversity" and state.get("private") is False
              and "turn" not in job and job.get("status") == "waiting" and job.get("author") in ("rebirth", "ropilot")
              and re.fullmatch("[a-f0-9]{32}", job.get("request", "")),
              "No hay un turno de Studio disponible para esta plaza.")
    return dict(id=folder.name, slot=slot, request=job["request"], author=job["author"])


def _blank(token):
    return ('<roblox version="4"><Item class="Workspace" referent="RBX1"><Properties>'
            '<string name="Name">Workspace</string></Properties></Item>'
            '<Item class="ReplicatedStorage" referent="RBX2"><Properties>'
            '<string name="Name">ReplicatedStorage</string></Properties>'
            '<Item class="Folder" referent="RBX3"><Properties>'
            f'<string name="Name">{PREFIX}{token}</string></Properties></Item></Item></roblox>').encode()


def _source(folder, slot, token):
    return gp.local(folder, f"studio/{slot}-{token[:16]}.rbxlx")


def _record(folder, info, **changes):
    info.update(changes)
    data = dict(info, seal=gp.digest(info))
    tc.write(gp.local(folder, f"studio/{info['slot']}.json"), gp.encode(data).encode())


def binding(folder, slot):
    """Consultar sin modificar la vinculación ni abrir el transporte."""
    turn = _turn(folder, slot)
    info = v.read_json(gp.local(folder, f"studio/{slot}.json"), 8192)
    v.require(isinstance(info, dict), "Registro de Studio inválido.")
    seal = info.pop("seal", None)
    token = info.get("marker")
    v.require(gp.digest(info) == seal and all(info.get(k) == val for k, val in turn.items())
              and isinstance(token, str) and re.fullmatch("[a-f0-9]{32}", token)
              and info.get("original_sha256") == tc.sha(_blank(token))
              and info.get("file") == v.location(_source(folder, slot, token)),
              "Registro de Studio modificado o de otro turno.")
    return info


def _write_once(path, raw):
    """Crear sin reemplazo. El nombre de destino aparece después de cerrar el XML completo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(raw)
    try:
        os.link(tmp.name, path)
    except FileExistsError:
        v.require(_read(path) == raw, "Hay otro archivo en el destino. Conserva ambas versiones.")
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _read(path):
    v.require(path.is_file() and path.stat().st_nlink == 1, "Se requiere una copia local exclusiva.")
    return rebirthwork._place(path)


def prepare(folder, slot):
    turn = _turn(folder, slot)
    if gp.local(folder, f"studio/{slot}.json").exists():
        return binding(folder, slot)
    token = secrets.token_hex(16)
    path = _source(folder, slot, token)
    raw = _blank(token)
    _write_once(path, raw)
    info = dict(turn, marker=token, file=v.location(path), original_sha256=tc.sha(raw),
                studio_id=None, phase="prepared")
    _record(folder, info)
    return info


def _window(client, sid, path=None):
    listing = client.call("list_roblox_studios")
    if isinstance(listing, dict):
        listing = listing.get("studios", listing.get("instances"))
    v.require(isinstance(listing, list), "Studio no devolvió su lista de ventanas.")
    matches = [r for r in listing if isinstance(r, dict)
               and r.get("studio_id", r.get("id", r.get("studioId"))) == sid]
    v.require(len(matches) == 1, "La ventana no existe o su ID es ambiguo.")
    row = matches[0]
    filename = row.get("file") or row.get("file_path") or row.get("filename") or row.get("filePath")
    name = row.get("name") or row.get("studio_name") or row.get("place_name")
    v.require(not row.get("headless") and row.get("place_id", row.get("placeId")) in (None, 0, "0", ""),
              "Usa una ventana de Studio local.")
    if path is None:
        # open_place exige una pantalla de inicio y falla si ya se está editando un lugar.
        start = ("start", "startpage", "start page", "home", "place is not open", "inicio", "página de inicio")
        mode = str(row.get("mode") or row.get("state") or "").strip().casefold()
        title = str(name or "").strip().casefold()
        v.require(not filename and mode in (*start, "") and title in (*start, "", "roblox studio"),
                  "Elige una ventana en la pantalla de inicio de Studio.")
    else:
        v.require(Path(filename) in (path, Path(path.name)) if filename else name in (path.name, path.stem),
                  "El archivo de la ventana no corresponde al borrador.")


def _confirm(client, sid, path, marker):
    _window(client, sid, path)
    client.require_local_edit(sid)
    reply = client.execute(sid, CHECK.replace("@ID@", marker), model="Edit")
    v.require(re.search(r"\bDRAFT_OK_" + marker + r"\b", json.dumps(reply)),
              "Studio no confirmó el marcador local del borrador.")


def _fresh(folder, info, studio_id):
    v.require(isinstance(studio_id, str) and 1 <= len(studio_id) <= 200 and studio_id.isprintable()
              and studio_id.strip() == studio_id, "Elige un --studio-id de studio-mcp list.")
    v.require(not gp.local(folder, f"inbox/{info['slot']}.rbxlx").exists(), "Ya hay una entrega para esta plaza.")
    path = gp.local(tc.ROOT, info["file"])
    v.require(tc.sha(_read(path)) == info["original_sha256"],
              "La copia ya cambió en disco. Usa --recover si terminaste de guardarla.")
    return path


def open_draft(folder, slot, studio_id):
    info = binding(folder, slot)
    v.require(info["phase"] == "prepared", "No se repite una apertura iniciada. Revisa el borrador en Studio.")
    path = _fresh(folder, info, studio_id)
    govern15.ready("studio", attempts=1)
    with jobqueue.exclusive("studio-capture.lock"), rehearsal.control(studio_id), DraftStudio() as client:
        _window(client, studio_id)
        props = client.properties("open_place")
        key = next((k for k in ("file_path", "local_file_path", "local_path", "place_path", "path")
                    if props.get(k, {}).get("type") == "string"), None)
        v.require(key, "El servidor no ofrece apertura por ruta local. Abre el borrador y usa --recover.")
        _record(folder, info, phase="opening", studio_id=studio_id)
        reply = client.call("open_place", studio_id, **{key: str(path)}, timeout=90)
        # Algunas versiones cambian el ID de la ventana al pasar de Inicio a Edición.
        sid = reply.get("studio_id", reply.get("new_studio_id", studio_id)) if isinstance(reply, dict) else studio_id
        _fresh(folder, info, sid)
        with rehearsal.control(sid) if sid != studio_id else nullcontext():
            _confirm(client, sid, path, info["marker"])
            _record(folder, info, phase="open", studio_id=sid)
    return info


def _clean(raw, token):
    root, _ = rebirthxml._tree(raw)
    stores = root.findall("./Item[@class='ReplicatedStorage']")
    marks = [x for x in root.iter("Item") if rebirthxml._item(x)[1].startswith(PREFIX)]
    v.require(len(stores) == len(marks) == 1 and marks[0] in stores[0].findall("Item")
              and rebirthxml._item(marks[0])[:2] == ("Folder", PREFIX + token)
              and not marks[0].findall("Item"), "Marcador ausente, duplicado, modificado o de otro turno.")
    ref = marks[0].get("referent")
    v.require(not ref or all(r.text != ref for r in root.iter("Ref")),
              "Una instancia todavía depende del marcador. Desvincúlala antes de entregar.")
    stores[0].remove(marks[0])
    data = ET.tostring(root, encoding="utf-8")
    stats = rebirthxml.inspect(data)
    v.require(token.encode() not in data and stats["scripts"] and stats["scripts"] == stats["exportable"],
              "Entrega incompleta, referencias al marcador o scripts sin fuente local inequívoca.")
    v.check_export(data)
    fusion16.check(data)
    return data


def _deliver(folder, info):
    v.require(binding(folder, info["slot"]) == info and info["phase"] != "delivered",
              "La entrega ya se completó o el registro cambió.")
    path = gp.local(tc.ROOT, info["file"])
    raw = _read(path)
    v.require(tc.sha(raw) != info["original_sha256"], "El borrador sigue vacío.")
    data = _clean(raw, info["marker"])
    v.require(_read(path) == raw, "El archivo sigue cambiando. Espera al final del guardado.")
    target = gp.local(folder, f"inbox/{info['slot']}.rbxlx")
    _write_once(target, data)
    _record(folder, info, phase="delivered", studio_sha256=tc.sha(raw), delivered_sha256=tc.sha(data))
    return data


def save_draft(folder, slot, studio_id):
    """El llamador ya recibió una señal de finalización y tiene el bloqueo del torneo."""
    info = binding(folder, slot)
    v.require(info["phase"] == "open" and info["studio_id"] == studio_id,
              "La ventana no está vinculada, ya se intentó guardar o se completó la entrega.")
    path = _fresh(folder, info, studio_id)
    with jobqueue.exclusive("studio-capture.lock"), rehearsal.control(studio_id), DraftStudio() as client:
        client.properties("save_place")
        _confirm(client, studio_id, path, info["marker"])
        _fresh(folder, info, studio_id)
        _record(folder, info, phase="saving")
        client.call("save_place", studio_id, timeout=90)
        _confirm(client, studio_id, path, info["marker"])
    return _deliver(folder, info)


def cli(args):
    from . import tournament24 as tour
    folder = tour.home(args.experiment)
    with jobqueue.exclusive("tournament-" + folder.name + ".lock"):
        v.require(args.finished == (args.save or args.recover), "Confirma --finished al guardar o recuperar.")
        v.require(bool(args.studio_id) == (args.open or args.save), "Usa --studio-id solo para abrir o guardar.")
        if args.execute:
            v.require(args.open or args.save or args.recover, "Elige --open, --save o --recover.")
            if args.open:
                prepare(folder, args.slot)
                open_draft(folder, args.slot, args.studio_id)
            elif args.save:
                save_draft(folder, args.slot, args.studio_id)
            else:
                _deliver(folder, binding(folder, args.slot))
        info = prepare(folder, args.slot)
        print(gp.encode(dict(info, executed=args.execute, sent=False, published=False, billing=False,
                             scripts_executed=False, approved=False)), end="")


def register(actions):
    p = actions.add_parser("draft", allow_abbrev=False, help="Preparar o guardar el borrador aislado de un torneo")
    p.add_argument("experiment")
    p.add_argument("slot", choices=v.ALL_SLOTS)
    group = p.add_mutually_exclusive_group()
    for name in ("open", "save", "recover"):
        group.add_argument("--" + name, action="store_true")
    p.add_argument("--finished", action="store_true", help="El autor terminó de editar esta copia.")
    p.add_argument("--studio-id")
    p.add_argument("--execute", action="store_true")
    p.set_defaults(handler=cli)
