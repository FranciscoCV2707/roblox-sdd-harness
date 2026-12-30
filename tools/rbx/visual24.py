"""Comparación visual opcional de las reconstrucciones locales del torneo y su Final."""
import argparse
from html import escape
import os
from pathlib import Path
import re
import secrets

from . import (evaluation25, gameplan as gp, jobqueue, live26, local24, playtest, rehearsal, studio23, studio_mcp,
               studio_test, toolchain as tc, variants16 as v)


DESKTOP = """
assert(not run:IsRunning())
local current = game:GetService("StudioDeviceSimulatorService"):GetDeviceAsync()
return result({desktop=not current or current == ""})
"""


def _desktop(targets):
    # Una simulación previa podría convertir la primera tanda en una segunda toma móvil.
    with jobqueue.exclusive("studio-capture.lock"), studio_mcp.Studio() as client:
        for slot, info in targets.items():
            sid = info["studio_id"]
            with rehearsal.control(sid):
                studio23.check_window(client, sid, info)
                ticket = "SDD23_" + info["marker"]
                source = 'local ticket = "' + ticket + '"\n' + playtest.GUARD + DESKTOP
                reply = studio_test.extract(client.execute(sid, source, model="Edit"))
                v.require(reply.get("ticket") == ticket and reply.get("desktop") is True,
                          f"Desactiva la emulación previa en la copia de {slot} antes de comparar.")


def _sheet(path, report):
    rows = []
    for slot in report["slots"]:
        cells = []
        for screen in ("desktop", "mobile"):
            row = report["captures"][slot][screen]
            file = row["image"]
            v.require(re.fullmatch(r"build/viewport-[0-9]+\.(png|jpg)", file), "Ruta de captura inválida.")
            image = gp.local(tc.ROOT, file)
            v.require(tc.file_sha(image) == row["image_sha256"], "Una captura cambió durante la ronda.")
            url = escape(Path(os.path.relpath(image, path.parent)).as_posix())
            note = "Revisar consola" if row["error_signals"] else "Sin alertas de consola"
            view = report["visual"]["slots"][slot]
            state = view[screen]["status"]
            note += " · " + {"pass": "PNG sin alertas", "review": "Revisar imagen",
                              "reject": "Toma vacía o uniforme", "unsupported": "JPEG sin análisis",
                              "invalid": "PNG sin validar"}[state]
            if view["same_image"]:
                note += " · Misma captura en ambos dispositivos"
            details = live26.render(row["layout"])
            cells.append(f'<td><a href="{url}"><img src="{url}" alt="{slot} {screen}"></a>{note}{details}</td>')
        rows.append(f'<tr><th scope="row">{slot.upper()}</th>{"".join(cells)}</tr>')
    heading = "Torneo " + escape(report["id"])
    html = f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{heading}</title><style>
body{{background:#14232c;color:#e3f0ed;font:1rem system-ui;margin:3vw}}
table{{border-collapse:collapse;width:100%}}th,td{{padding:1vw;border-bottom:1px solid #52716e}}
th{{color:#86dec4}}td{{width:45%;font-size:.9rem}}img{{display:block;width:100%;margin-bottom:.6rem}}
</style><h1>{heading}</h1><p>Comparación local · {report["seconds"]} s por toma · Revisión humana pendiente</p>
<h2>Interfaz durante Play</h2>
<p>Se midieron los controles y textos de PlayerGui en un instante de la partida.
La cobertura estima la unión de rectángulos en una cuadrícula de 32 × 18.
Comprueba los solapamientos intencionales, las rotaciones y los menús al jugar.</p>
<table><thead><tr><th>Plaza</th><th>Escritorio</th><th>Teléfono simulado</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></html>"""
    tc.write(path, html.encode())


def run(folder, plan, args):
    v.require(plan["phase"] == "done", "Termina la síntesis del torneo antes de comparar las vistas.")
    state = local24.checked(folder, plan)
    project = v.home(plan["id"])
    final = state["slots"].get("final", {})
    v.require(final.get("origin") == "merged" and final.get("sha256") == plan["result"]["sha256"]
              and studio23.playable(state, "final"), "La Final cambió desde la síntesis del torneo.")
    v.content(project, final["sha256"])
    slots = list(studio23.selected(state, args.slots))
    v.require(all(studio23.playable(state, s) for s in slots),
              "Solo se pueden probar las variantes locales del torneo.")
    camera = args.camera
    v.require(all(abs(n) <= 100000 for n in camera)
              and sum((x-y)**2 for x, y in zip(camera, camera[3:])) > 0.01,
              "Usa una posición y un objetivo de cámara distintos dentro de 100000 studs.")
    bound = studio23.bindings(project)
    missing = [s for s in slots if s not in bound]
    result = dict(schema=1, id=plan["id"], run_id=plan["run_id"], slots=slots, camera=camera,
                  place_sha256={s: state["slots"][s]["sha256"] for s in slots}, seconds=args.seconds,
                  needs_open=missing, executed=False, published=False, billing=False, approved=False,
                  human_playtest="pending", captures={s: {} for s in slots}, batches={})
    if not args.execute:
        return result
    v.require(not missing or args.open, "Faltan ventanas. Usa --open o vincula cada copia con studio-batch bind.")
    if missing:
        studio23.open_copies(project, state, argparse.Namespace(slots=missing, execute=True))
    options = argparse.Namespace(slots=slots, play=True, capture=True, camera=camera, seconds=args.seconds,
                                 mobile=False, execute=False, live_ui=True)
    targets = studio23.batch(project, state, options)["windows"]
    _desktop(targets)
    options.execute = True
    path = gp.local(folder, "visual/" + secrets.token_hex(12) + ".json")
    result.update(executed=True, report=v.location(path), completed=False)
    for screen in ("desktop", "mobile"):
        options.mobile = screen == "mobile"
        report = studio23.batch(project, state, options)
        result["batches"][screen] = report["report"]
        for row in report["observations"]:
            result["captures"][row["slot"]][screen] = row
        tc.write(path, gp.encode(result).encode())
    sheet = gp.local(path.parent, path.stem + ".html")
    result["visual"] = evaluation25.compare_studio(result)
    result["layout"] = live26.summary(result)
    _sheet(sheet, result)
    result.update(completed=True, sheet=v.location(sheet), sheet_sha256=tc.file_sha(sheet))
    tc.write(path, gp.encode(result).encode())
    return result


def cli(args):
    from . import tournament24 as tour
    folder = tour.home(args.id)
    with jobqueue.exclusive("tournament-" + folder.name + ".lock"), jobqueue.exclusive("variants-" + folder.name + ".lock"):
        result = run(folder, tour.load(folder), args)
    print(gp.encode(result), end="")


def register(sub):
    p = sub.add_parser("visual", allow_abbrev=False, help="Comparar escritorio y teléfono en las copias locales")
    p.add_argument("id")
    p.add_argument("--slots", nargs="+", choices=(*v.ALL_SLOTS, "final"))
    p.add_argument("--open", action="store_true", help="Abrir las copias sin ventana vinculada")
    p.add_argument("--seconds", type=int, choices=range(1, 31), default=4, metavar="N")
    p.add_argument("--camera", nargs=6, type=float, default=[30, 40, 30, 0, 0, 0], metavar="N",
                   help="Posición X Y Z y objetivo X Y Z comunes en studs")
    p.add_argument("--execute", action="store_true", help="Iniciar dos rondas de Play en las copias locales")
    p.set_defaults(handler=cli)
