"""Catálogo optativo de apoyo. Las ventas siempre nacen deshabilitadas."""
from pathlib import Path
import json
import re

from . import commercekit, gameplan as gp, toolchain as tc, worldkit

BASE = {
    "universe": 0,
    "products": [
        dict(key="spark", label="Destello", id=0, amount=5, version=1),
        dict(key="light", label="Estela", id=0, amount=20, version=1),
    ],
    "passes": [dict(key="pioneer", label="Pionero", id=0), dict(key="navigator", label="Navegante", id=0)],
}
TEMPLATES = Path(__file__).resolve().parents[1] / "commercekit"


def catalog(raw):
    if not isinstance(raw, dict) or set(raw) != {"products", "passes", "universe"}:
        raise ValueError("Usa universe, products y passes en el catálogo.")
    universe = worldkit.integer(raw["universe"], 0, 2**53-1)
    result = dict(universe=universe, products=[], passes=[])
    ids, names = set(), set()
    for kind in ("products", "passes"):
        if not isinstance(raw[kind], list) or len(raw[kind]) > 12:
            raise ValueError("Máximo doce artículos de cada tipo.")
        fields = {"key", "id", "label"}
        if kind == "products":
            fields.update(("amount", "version"))
        for item in raw[kind]:
            if not isinstance(item, dict) or set(item) != fields:
                raise ValueError("Revisa los campos de la oferta.")
            key = worldkit.label(item["key"], 32)
            number = worldkit.integer(item["id"], 0, 2**53-1)
            if (not re.fullmatch("[a-z][a-z0-9_]*", key) or key in names or number in ids
                    or (number == 0) != (universe == 0)):
                raise ValueError("Claves e IDs únicos. Usa ceros en todos los IDs para simulación.")
            names.add(key)
            if number:
                ids.add(number)
            row = dict(key=key, label=worldkit.label(item["label"], 36), id=number)
            if kind == "products":
                row.update(version=worldkit.integer(item["version"], 1, 10000),
                           amount=worldkit.integer(item["amount"], 1, 100000))
            result[kind].append(row)
    if not names:
        raise ValueError("Declara al menos un artículo.")
    return result


def cohort(spec, offers):
    """Ensayo de reglas puras por parejas. Las salidas parciales son deliberadas."""
    if not tc.resolve("lune") or not spec.get("goals"):
        return dict(available=False, real_players=False)
    selected = spec.get("mechanics", [])
    if selected == "auto" or "mechanics" not in spec:
        if {"genre","brief","title"}.issubset(spec):
            from . import gameplay
            selected = gameplay.recommended(spec)[0]
        else:
            selected = []
    # Solo campos numéricos y tipos de objetivo del diseño ya normalizado. No se envían IDs.
    data = dict(goals=[[g["kind"], g["count"], g.get("cost",0), g.get("grant",0), g["reward"]]
                       for g in spec["goals"]],
                products=[[p["amount"], p["version"]] for p in offers["products"]],
                plot="plot" in selected, inventory="inventory" in selected)
    result = json.loads(tc.run("lune", "run", str(TEMPLATES/"simulate.luau"),
                              json.dumps(data, separators=(",", ":")), capture=True, timeout=25))
    if (result["players"] != 2048 or result["granted"]-result["spent"] != result["unused"]
            or result["duplicate_receipts_rejected"] != (1024 if data["products"] else 0)):
        raise ValueError("El ensayo de saldos o recibos no se pudo verificar.")
    alerts = []
    if sum(g[3]-g[2] for g in data["goals"]) > 0:
        alerts.append("Quedan materiales al ganar. Verifica si deben caducar en la siguiente ronda.")
    if result["workshop_income"] > result["workshop_spent"]:
        alerts.append("El taller acumula fichas en este recorrido. Revisa usos o límites de saldo.")
    if result["plot_production"] > result["plot_invested"]:
        alerts.append("Los generadores recuperan la inversión en el ensayo. Revisa su ritmo a largo plazo.")
    return dict(result, available=True, real_players=False, alerts=alerts)


def simulate(spec, offers):
    """Seis recorridos deterministas. El gasto cosmético no interviene en el progreso."""
    goals = spec.get("goals", [])
    total = sum(goal["reward"] for goal in goals)
    profiles = []
    for name, rounds, buys, passes in (
        ("free", 1, 0, 0), ("casual", 2, 0, 0), ("competitive", 12, 0, 0),
        ("supporter", 1, 1, 1), ("advanced", 12, 6, 1), ("returning", 3, 2, 0),
    ):
        inventory, stars, earned = 0, 0, 0
        for _ in range(rounds):
            inventory = 0
            for goal in goals:
                inventory -= goal.get("cost", 0)
                if inventory < 0:
                    raise ValueError("El avance exige una compra o materiales ausentes.")
                inventory += goal.get("grant", 0)
                earned += goal["reward"]
        products = offers["products"]
        if products:
            stars = sum(products[i % len(products)]["amount"] for i in range(buys))
        profiles.append(dict(profile=name, rounds=rounds, earned=earned, inventory=inventory,
                             stars=stars, purchases=buys if products else 0,
                             titles=min(passes, len(offers["passes"])), score_per_round=earned // rounds))
    return dict(base_score=total, profiles=profiles, cohort=cohort(spec, offers), no_paid_advantage=all(
        entry["score_per_round"] == total for entry in profiles), real_revenue=False)


def content(offers):
    script = gp.local(TEMPLATES, "Offers.luau").read_text(encoding="utf-8")
    for name, value in offers.items():
        needle = name + " = " + ("0" if name == "universe" else "{}") + ","
        if script.count(needle) != 1:
            raise ValueError("Plantilla de tienda incompatible.")
        script = script.replace(needle, name + " = " + worldkit._literal(value, 1) + ",", 1)
    return script.encode()


def install(spec, out):
    mode = spec.get("monetization", "free")
    if mode == "free" and "store" not in spec:
        report = commercekit.install(spec, out)
        report["simulation"] = dict(cohort=cohort(spec, {"products": []}))
        return report
    if mode not in ("cosmetics", "support"):
        raise ValueError("Modo comercial incompatible con el catálogo.")
    offers = catalog(spec.get("store", BASE))
    model = simulate(spec, offers)
    bundle = {"src/shared/Offers.luau": content(offers)}
    for role, name in (("server", "Commerce.server"), ("server", "Receipt"), ("client", "Commerce.client")):
        rel = f"src/{role}/{name}.luau"
        bundle[rel] = gp.local(TEMPLATES, name+".luau").read_bytes()
    for rel in bundle:
        dest = gp.local(out, rel)
        if dest.exists() or not dest.parent.is_dir():
            raise ValueError("Destino de tienda ocupado o ausente · " + rel)
    for file in (out/"src").rglob("*.luau"):
        if re.search(rb"\b(?:ProcessReceipt|BindReceiptHandler)\b",
                     gp.local(out, file.relative_to(out)).read_bytes()):
            raise ValueError("Otro controlador de compras requiere revisión.")
    report = commercekit.install(spec, out)
    for rel, raw in bundle.items():
        tc.write(gp.local(out, rel), raw)
    pending = ["Ventas desactivadas. Verifica productos, pases, precios y recibos en tu experiencia."]
    if not offers["universe"]:
        pending.append("Sustituye los IDs de simulación por los del titular antes de vender.")
    report.update(shop="configured" if offers["universe"] else "sandbox", commercial_blockers=pending,
                  simulation=model, catalog_sha256=gp.digest(offers), products=len(offers["products"]),
                  passes=len(offers["passes"]))
    return report
