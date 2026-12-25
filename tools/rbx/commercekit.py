"""Extensiones opcionales para un kit aislado. No se conecta a Roblox."""
from pathlib import Path
import re

from . import gameplan as gp, toolchain as tc


def _folder(root, name):
    path = gp.local(root, name)
    if not path.is_dir():
        raise ValueError("Falta la estructura del juego · " + name)
    return path


def install(spec: dict, out: Path) -> dict:
    persistent = spec.get("persistence", False)
    slug = spec["id"]
    if type(persistent) is not bool or not isinstance(slug, str) or not re.fullmatch("[a-z][a-z0-9_-]{0,39}", slug):
        raise ValueError("Revisa el id del juego y la opción persistence.")
    if persistent:
        server = _folder(out, "src/server")
        template = _folder(tc.ROOT, "tools/commercekit")
        hooks = gp.local(server, "Hooks.luau")
        base = gp.local(tc.ROOT, "tools/worldkit/Hooks.luau")
        ledger = gp.local(server, "Profile.luau")
        if not hooks.is_file() or hooks.read_bytes() != base.read_bytes() or ledger.exists():
            raise ValueError("El kit de perfiles necesita un destino nuevo y los Hooks originales.")
        code = (template / "Hooks.luau").read_bytes().replace(b"Progress_GAMEKEY", b"Progress_" + slug.encode())
        route = [[goal.get(name) for name in ("id", "kind", "count", "grant", "cost", "reward", "requires")]
                 for goal in spec.get("goals", [])]
        # La ruta y sus requisitos tienen que coincidir para restaurar el índice y los hitos.
        route_settings = {k:spec.get(k) for k in ("cooperative","circuits","waves","laps","hunt","links")}
        if "custom" in spec:
            route_settings["custom"]=spec["custom"]
        code = code.replace(b"ROUTE_VERSION", gp.digest([route, route_settings]).encode())
        code = code.replace(b"STORY_VERSION", gp.digest(spec.get("story", "sample-1")).encode())
        tc.write(ledger, (template / "Profile.luau").read_bytes())
        tc.write(hooks, code)
    return dict(persistence=persistent, shop="absent", sales=False,
                commercial_blockers=[] if spec.get("monetization", "free") == "free" else ["Tienda pendiente."],
                simulation={})
