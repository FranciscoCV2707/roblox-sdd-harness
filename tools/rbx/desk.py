"""Informe interactivo autónomo, sin servidor ni comandos enviados al navegador."""
import base64
import datetime
from html import escape
from pathlib import Path
import re

from . import catalog, library, panel, quality, reuse, scene, skill_state, toolchain as tc

LABELS = {"pending": "Pendiente", "spec_ready": "Lista", "in_progress": "En curso", "done": "Terminada",
          "unknown": "Sin dato", "exhausted": "Agotada", "included": "Disponible", "unavailable": "No disponible",
          "blocked": "Bloqueada", "codex": "Codex", "claude": "Claude Code", "opencode": "OpenCode",
          "antigravity": "Antigravity", "model": "Modelo", "sound": "Sonido", "music": "Música",
          "icon": "Iconos", "font": "Tipografía", "low": "Básico", "mobile": "Móvil", "desktop": "Escritorio"}


def h(value):
    return escape(str(value), quote=True)


def label(value):
    return h(LABELS.get(value, value))


def report(name, warnings):
    path = tc.ROOT / "build" / name
    if not path.exists():
        return {}
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError
        data = quality.read(path)
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (ValueError, OSError, RecursionError):
        warnings.append("Revisar " + name)
        return {}


def check_outputs(warnings, folder):
    verification = report("verification.json", warnings)
    bots = report("bots.json", warnings)
    perf = report("performance.json", warnings)
    current = quality.fingerprint()
    if verification and (verification.get("code") != current or not quality.PLACE.is_file()
                         or verification.get("place") != tc.sha(quality.PLACE.read_bytes())):
        warnings.append("La compilación cambió. Repite verify.")
        verification = {}
    if bots and bots.get("code") != current:
        warnings.append("La simulación es de otra revisión. Repite bots.")
        bots = {}
    if perf and (not folder or perf.get("scene_sha256") != tc.sha((folder / "scene.json").read_bytes())):
        warnings.append("El informe de rendimiento corresponde a otra escena.")
        perf = {}
    return verification, bots, perf


def checks(verification, bots, perf):
    def line(title, state, msg):
        return f'<li><i class="{state}"></i><span>{h(title)}</span><b>{h(msg)}</b></li>'
    ids = verification.get("lune", [])
    complete = isinstance(ids, list) and ids == sorted(quality.plan()["tests"])
    valid_bots = bots.get("engine") == "Lune" and type(bots.get("completed")) is int
    return "".join((
        line("Compilación local", "yes" if verification else "", "Verificada" if verification else "Pendiente"),
        line("Reglas Luau", "yes" if complete else "", f"{len(ids)} casos" if complete else "Sin informe"),
        line("Jugadores simulados", "yes" if valid_bots else "",
             f'{bots["completed"]} recorridos' if valid_bots else "Sin informe"),
        line("Presupuesto estimado", "yes" if perf.get("passed") is True else "warn" if perf else "",
             LABELS.get(perf.get("target"), "Perfil") + (" · OK" if perf.get("passed") is True else " · Revisar") if perf else "Sin informe"),
        line("Roblox Studio", "warn", "Revisar evidencia"),
    ))


def tasks(info):
    return "".join(f'<li><code>{h(row["id"])}</code><span>{h(row["task"])}</span>'
                   f'<b>{label(row["state"])}</b></li>' for row in info["tasks"]) or "<li>Aún sin tareas.</li>"


def assets(index, shared):
    blocks = []
    for key, item in sorted({**index, **shared}.items(), key=lambda pair: (pair[0] not in shared, pair[0])):
        if not catalog.ID.fullmatch(key) or item["license"] != catalog.CC0:
            continue
        href = item["source"]
        if not href.startswith("https://"):
            continue
        status = "En biblioteca" if key in shared else "Poly Haven · API" if item["method"] == "api" else "Revisar ficha"
        blocks.append(f'<a href="{h(href)}" target="_blank" rel="noreferrer" data-kind="{h(item["kind"])}" '
                      f'data-search="{h(key + " " + item["tags"])}"><small>{label(item["kind"])} · CC0</small>'
                      f'<strong>{h(item["name"])} <em>↗</em></strong><span>{h(item["author"])}</span>'
                      f'<code>{h(key)}</code><span>{status}</span></a>')
    return "".join(blocks)


def render(folder=None):
    data = panel.snapshot()
    warnings = data["warnings"]
    if folder:
        room = scene.verified_scene(folder)
        origin = "Escena verificada"
    else:
        room = scene.generate("Ciber de ejemplo")
        origin = "Vista de ejemplo"
    verification, bots, perf = check_outputs(warnings, folder)
    index, notes = catalog.index()
    warnings.extend(notes)
    shared = library.records(library.home())
    agents = "".join(f'<li><span>{label(a["agent"])}</span><b>{label(a["state"])}'
                     f'{"" if a["left"] is None else " · " + h(a["left"]) + "%"}</b></li>' for a in data["agents"])
    memory = sum(reuse.stats(skill_state.directory(), row)["current"] for row in quality.backlog())
    r = data["resources"]
    tokens = data.get("billing") or {}
    values = {"name": h(quality.plan()["name"]), "version": h(tc.VERSION),
              "now": datetime.datetime.now().astimezone().strftime("%d/%m/%Y · %H:%M"),
              "completed": data["completed"], "total": data["total"], "memory": memory,
              "available": len(set(index) | set(shared)), "stored": len(shared),
              "tokenCount": h(tokens.get("confirmed_tokens", "—")), "checks": checks(verification, bots, perf),
              "origin": origin, "scene": h(room["name"]), "stations": room["stations"], "parts": len(room["parts"]),
              "preview": base64.b64encode(scene.preview(room).replace(b'fill="#F0F3F8"', b'fill="none"')).decode("ascii"),
              "palette": "".join(f'<i style="background:{color}" title="{h(color)}"></i>'
                                 for color in room["palette"].values()),
              "cpu": h(r["cpu_pct"] if r["cpu_pct"] is not None else "—"),
              "ram": h(r["available_mib"] if r["available_mib"] is not None else "—"),
              "disk": h(r["free_gib"]), "agents": agents, "tasks": tasks(data),
              "alerts": "".join(f'<p class="alert">{h(w)}</p>' for w in warnings), "assets": assets(index, shared)}
    template = Path(__file__).with_name("desk.html").read_text(encoding="utf-8")
    return re.sub(r"@@(\w+)@@", lambda m: str(values[m[1]]), template)


def export(folder):
    if folder is None and (tc.ROOT / "build/scene").exists():
        folder = tc.ROOT / "build/scene"
    dest = tc.ROOT / "build/panel.html"
    tc.write(dest, render(folder).encode("utf-8"))
    print(dest)
