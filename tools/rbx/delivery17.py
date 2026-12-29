"""Entrega reproducible con los proyectos locales y la fusión. Sin sesiones, cuentas ni historial."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile

from . import (build17, gameplan as gp, source17, stream15, toolchain as tc, triple17, variants16 as v)

GUIDE = """# Versiones jugables

Abre Comparacion.html para consultar qué ganó y por qué. Extrae el archivo completo.
Las carpetas de las variantes incluidas y de Final contienen game.rbxlx y sus fuentes editables de Rojo.
Abre uno de los lugares en una copia local de Roblox Studio. Pulsa Jugar para que el servidor monte el mapa.
Para editar, trabaja en una copia de la carpeta elegida. Compila con
`rojo build default.project.json -o Editado.rbxlx` desde esa carpeta.

Revisa requisitos pendientes, controles, rendimiento, multijugador y guardado de prueba antes de publicar.
Las simulaciones no miden la experiencia real de los jugadores. Los recursos con identificadores de Roblox
necesitan permisos. Conserva las atribuciones del proyecto original. Esta entrega no autoriza ventas.
"""


def _projects(state):
    local, omitted = [], []
    for key in v.keys(state):
        if triple17.local_projects(state, dict.fromkeys(triple17.component_names(state), key)):
            local.append(key)
        else:
            omitted.append(key)
    final = state["slots"]["final"]
    mixed = sorted(set(omitted).intersection(final["selection"].values()))
    v.require("a" in local and (triple17.can_validate(state) if mixed else
                               triple17.local_projects(state, final["selection"])),
              "El contrato o el proyecto de fuentes no corresponde al diseño local.")
    return (*local, "final"), omitted, mixed


def _mixed(folder, state, raw, mixed, receipt, comparison):
    """Vincular las fuentes a la comprobación estática de la fusión y a su informe exacto."""
    final = state["slots"]["final"]
    proof = comparison.get("project", {})
    v.require(gp.digest(receipt) == final.get("stamp") and receipt["comparison"] == gp.digest(comparison)
              and comparison.get("selection") == final["selection"] == receipt["selection"]
              and proof.get("tree_verified") is True and proof.get("typechecked") is True
              and proof.get("executed") is False and proof.get("simulation") is None
              and proof.get("external_slots") == mixed and proof.get("place_sha256") == tc.sha(raw),
              "Falta el análisis estático de la fusión mixta.")
    files = triple17.mixed_files(folder, state, final["selection"], raw)
    v.require(triple17.sources_digest(files) == proof.get("source_sha256"),
              "Las fuentes de la mezcla no coinciden con el análisis estático.")
    return files


def package(folder, state, result):
    final = state["slots"]["final"]
    receipt = gp.local(tc.ROOT, final["receipt"])
    dest = gp.local(receipt.parent, "Versiones.zip")
    manifest = {}
    multiplayer = None
    projects, omitted, mixed = _projects(state)
    reports = {name: gp.local(tc.ROOT, result[key]).read_bytes()
               for key,name in (("board","Comparacion.html"),("report","Comparacion.json"),("receipt","Resultado.json"))}
    record = json.loads(reports["Resultado.json"])
    clients = state["complete"].get("test_clients")
    if clients and not omitted:
        from . import multiplayer18
        multiplayer = multiplayer18.check(folder, state, clients)
    def put(name, raw):
        manifest[name] = stream15.add(z, name, BytesIO(raw), len(raw))
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        path = Path(temp) / "Versiones.zip"
        with ZipFile(path, "x") as z:
            for k in projects:
                plan = final["selection"] if k == "final" else dict.fromkeys(triple17.component_names(state), k)
                raw = v.content(folder, state["slots"][k]["sha256"])
                if k == "final" and mixed:
                    files = _mixed(folder, state, raw, mixed, record, json.loads(reports["Comparacion.json"]))
                else:
                    files = triple17.files_for(folder, state, plan)
                build17.inspect_sources(raw, files)
                prefix = k.capitalize() + "/"
                put(prefix+"game.rbxlx", raw)
                for name, data in sorted(files.items()):
                    v.require(name in (source17.PROJECT, *source17.MODELS) or source17.SOURCE.fullmatch(name),
                              "Ruta ajena a las plantillas.")
                    put(prefix+name, data)
            for name, payload in reports.items():
                put(name, payload)
            if "licenses" in record:
                put("Licencias.json", gp.encode(record["licenses"]).encode())
            if multiplayer:
                put("Multijugador.json", gp.encode(multiplayer).encode())
            guide = GUIDE
            if mixed:
                guide = ("# Final con fuentes externas\n\nSe validaron tipos, sintaxis y estructura sin ejecutar "
                         "las piezas de " + ", ".join(k.upper() for k in mixed) + ". Revisa el código y los permisos "
                         "antes de probar el resultado en una copia aislada de Studio.\n\n" + GUIDE)
            if omitted:
                guide += ("\nSe excluyeron los proyectos completos de las variantes externas " +
                          ", ".join(k.upper() for k in omitted) +
                          ". Revisa sus XML por separado. Queda pendiente el ensayo multijugador.\n")
            put("LEEME.md", guide.encode())
            put("Requisitos.json", gp.encode({k:val for k,val in state["complete"].items()
                                              if k not in ("candidates","original")}).encode())
            put("Archivos.json", gp.encode(manifest).encode())
        digest = stream15.verify(path,manifest)
        if dest.exists():
            v.require(tc.file_sha(dest) == digest, "Se modificó Versiones.zip. Conserva tus cambios en otra ruta.")
        else:
            path.rename(dest)
    entry = dict(bundle=v.location(dest), bundle_sha256=digest)
    if omitted:
        entry["omitted_external"] = omitted
    final.update(entry)
    v.save(folder, state)
    return dict(entry, multiplayer=multiplayer) if multiplayer else entry


def validate(folder, state):
    final = state["slots"]["final"]
    path = gp.local(tc.ROOT, final["bundle"])
    v.require(tc.file_sha(path) == final["bundle_sha256"], "Cambió el paquete.")
    projects, omitted, mixed = _projects(state)
    with ZipFile(path) as archive:
        excluded = tuple(k.upper()+"/" for k in omitted)
        v.require(final.get("omitted_external", []) == omitted and
                  not any(name.startswith(excluded) for name in archive.namelist()),
                  "La entrega no coincide con las variantes locales verificadas.")
        record = json.loads(archive.read("Resultado.json"))
        if mixed:
            raw = v.content(folder, final["sha256"])
            files = _mixed(folder, state, raw, mixed, record, json.loads(archive.read("Comparacion.json")))
            v.require(all(archive.read("Final/" + k) == data for k,data in files.items()),
                      "Las fuentes empaquetadas difieren del proyecto mixto.")
        if "licenses" in record:
            v.require("Licencias.json" in archive.namelist() and
                      archive.read("Licencias.json") == gp.encode(record["licenses"]).encode(),
                      "El inventario de licencias no corresponde a la fusión.")
        for key in projects:
            name = key.capitalize() + "/game.rbxlx"
            v.require(archive.read(name) == v.content(folder, state["slots"][key]["sha256"]),
                      "El lugar empaquetado no coincide con el elegido.")
