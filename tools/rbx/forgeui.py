"""Iconos PNG enlazados explícitamente. Solo se leen datos y nunca se ejecuta el módulo."""
import re

from . import forgeassets, gameplan as gp, toolchain as tc, uiicons

MODULE = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,47}')
BINDING = re.compile(r'--!strict\n-- (ForgeGUI|Rebirth) · ([a-z][a-z0-9-]{0,47}) · ([0-9a-f]{64})\n'
                     r'return "(rbxassetid://[1-9][0-9]{0,18})"\n')


def _module(name, provider="forgegui"):
    if not isinstance(provider, str) or provider not in forgeassets.PROVIDERS:
        raise ValueError("Proveedor de iconos desconocido.")
    label, folder = forgeassets.PROVIDERS[provider]
    if not isinstance(name, str) or not MODULE.fullmatch(name) or name.lower() == "init" or gp.RESERVED.match(name):
        raise ValueError("Nombre de módulo de icono inválido.")
    path = gp.local(tc.ROOT, f"src/shared/{folder}/" + name + ".luau")
    if not path.is_file() or path.stat().st_size > 512:
        raise ValueError(f"Falta el enlace creado con {provider} bind.")
    match = BINDING.fullmatch(path.read_text(encoding="utf8"))
    if not match or match[1] != label:
        raise ValueError(f"Usa el módulo original generado por {provider} bind.")
    batch, sha, uri = match.groups()[1:]
    item = dict(module=name, batch=batch, sha256=sha, uri=uri)
    if provider != "forgegui":
        item["provider"] = provider
    return item


def attach(spec, pairs, provider="forgegui"):
    icons = dict(spec.get("forgeIcons", {}))
    for pair in pairs:
        key, _, name = pair.partition("=")
        if key in icons or key not in uiicons.NAMES:
            raise ValueError("Indica un icono válido una sola vez. Ejemplo: coin=Moneda")
        icons[key] = _module(name, provider)
    result = dict(spec, forgeIcons=icons)
    resolve(result)
    return result


def validate(spec):
    icons = spec["forgeIcons"]
    used = {item.get("icon") for page in spec["screens"] for item in page["items"]}
    if not isinstance(icons, dict) or not 1 <= len(icons) <= 12 or not icons.keys() <= used:
        raise ValueError("Selecciona entre 1 y 12 iconos usados en la interfaz.")
    for item in icons.values():
        if not isinstance(item, dict) or _module(item.get("module"), item.get("provider", "forgegui")) != item:
            raise ValueError("El enlace del diseño no coincide con el proyecto.")


def resolve(spec):
    """Verificar una vez por lote y operación, incluso al reabrir un diseño importado."""
    validate(spec)
    paths, batches = {}, {}
    for key, item in spec["forgeIcons"].items():
        batch = item["batch"]
        provider = item.get("provider", "forgegui")
        source = (provider, batch)
        if source not in batches:
            batches[source] = forgeassets.verify(tc.ROOT, batch, provider=provider)
        png = next((r for r in batches[source]["files"] if r["sha256"] == item["sha256"]
                    and r["kind"] == "png" and r["visual"]["status"] != "reject"), None)
        if not png:
            raise ValueError("El módulo no corresponde a un PNG utilizable del lote.")
        paths[key] = forgeassets.folder_for(tc.ROOT, batch, provider=provider) / png["name"]
    return paths
