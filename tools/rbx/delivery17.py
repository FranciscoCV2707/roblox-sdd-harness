"""Entrega reproducible con cuatro lugares y cuatro proyectos Rojo. Sin sesiones, cuentas ni historial."""
from io import BytesIO
from pathlib import Path
import tempfile
from zipfile import ZipFile

from . import (build17, gameplan as gp, source17, stream15, toolchain as tc, triple17, variants16 as v)

GUIDE = """# Versiones jugables

Abre Comparacion.html para consultar qué ganó y por qué. Extrae el archivo completo.
Cada carpeta A, B, C y Final contiene game.rbxlx y sus fuentes editables de Rojo.
Abre uno de los lugares en una copia local de Roblox Studio. Pulsa Jugar para que el servidor monte el mapa.
Para editar, trabaja en una copia de la carpeta elegida. Compila con
`rojo build default.project.json -o Editado.rbxlx` desde esa carpeta.

Revisa requisitos pendientes, controles, rendimiento, multijugador y guardado de prueba antes de publicar.
Las simulaciones no miden la experiencia real de los jugadores. Los recursos con identificadores de Roblox
necesitan permisos. Conserva las atribuciones del proyecto original. Esta entrega no autoriza ventas.
"""


def package(folder, state, result):
    final = state["slots"]["final"]
    receipt = gp.local(tc.ROOT, final["receipt"])
    dest = gp.local(receipt.parent, "Versiones.zip")
    manifest = {}
    multiplayer = None
    clients = state["complete"].get("test_clients")
    if clients:
        from . import multiplayer18
        multiplayer = multiplayer18.check(folder, state, clients)
    def put(name, raw):
        manifest[name] = stream15.add(z, name, BytesIO(raw), len(raw))
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        path = Path(temp) / "Versiones.zip"
        with ZipFile(path, "x") as z:
            for k in (*v.SLOTS, "final"):
                plan = final["selection"] if k == "final" else dict.fromkeys(triple17.MODULES, k)
                files = triple17.files_for(folder, state, plan)
                raw = v.content(folder, state["slots"][k]["sha256"])
                build17.inspect_sources(raw, files)
                prefix = k.capitalize() + "/"
                put(prefix+"game.rbxlx", raw)
                for name, data in sorted(files.items()):
                    v.require(name in (source17.PROJECT, *source17.MODELS) or source17.SOURCE.fullmatch(name),
                              "Ruta ajena a las plantillas.")
                    put(prefix+name, data)
            for key, name in (("board","Comparacion.html"),("report","Comparacion.json"),("receipt","Resultado.json")):
                put(name, gp.local(tc.ROOT,result[key]).read_bytes())
            if multiplayer:
                put("Multijugador.json", gp.encode(multiplayer).encode())
            put("LEEME.md", GUIDE.encode())
            put("Requisitos.json", gp.encode({k:val for k,val in state["complete"].items()
                                              if k not in ("candidates","original")}).encode())
            put("Archivos.json", gp.encode(manifest).encode())
        digest = stream15.verify(path,manifest)
        if dest.exists():
            v.require(tc.file_sha(dest) == digest, "Se modificó Versiones.zip. Conserva tus cambios en otra ruta.")
        else:
            path.rename(dest)
    entry = dict(bundle=v.location(dest), bundle_sha256=digest)
    final.update(entry)
    v.save(folder, state)
    return dict(entry, multiplayer=multiplayer) if multiplayer else entry


def validate(folder, state):
    final = state["slots"]["final"]
    path = gp.local(tc.ROOT, final["bundle"])
    v.require(tc.file_sha(path) == final["bundle_sha256"], "Cambió el paquete.")
    with ZipFile(path) as archive:
        for key in (*v.SLOTS, "final"):
            name = key.capitalize() + "/game.rbxlx"
            v.require(archive.read(name) == v.content(folder, state["slots"][key]["sha256"]),
                      "El lugar empaquetado no coincide con el elegido.")
