"""Economía sintética reproducible. Separada del estado persistente y de la tienda real."""
import csv
import json
import math
from pathlib import Path
import random
import re

from . import toolchain as tc

DEFAULT = tc.ROOT / "tools/economy/example.json"


def integer(n, low=0, high=10**9):
    if type(n) is not int or not low <= n <= high:
        raise ValueError(f"Valor entero fuera de [{low}, {high}]")
    return n


def interval(pair):
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("Indica un intervalo [mínimo, máximo]")
    lo = integer(pair[0])
    return lo, integer(pair[1], lo)


def validate(cfg):
    if not isinstance(cfg, dict):
        raise ValueError("El escenario debe ser un objeto JSON.")
    integer(cfg["payment"], 1)
    integer(cfg["processing_seconds"], 1)
    interval(cfg["travel_seconds"])
    interval(cfg["target_seconds"])
    integer(cfg["rounds"], 1, 25)
    if not isinstance(cfg["upgrades"], list) or len(cfg["upgrades"]) > 30:
        raise ValueError("Usa una lista de hasta treinta mejoras")
    names = set()
    for upgrade in cfg["upgrades"]:
        name = upgrade["name"]
        if not re.fullmatch(r"[A-Za-z0-9ÁÉÍÓÚÑáéíóúñ][\w -]{0,50}", name) or name in names:
            raise ValueError("Revisa los nombres únicos de las mejoras.")
        names.add(name)
        integer(upgrade["cost"], 1)
        integer(upgrade["bonus_pct"], 0, 10000)
    rb = cfg["rebirth"]
    integer(rb["cost"], 1)
    integer(rb["bonus_pct"], 0, 10000)
    integer(rb["cost_growth_pct"], 0, 1000)


def simulate(cfg, players=100, seed=42, price_pct=100):
    validate(cfg)
    integer(players, 1, 5000)
    integer(price_pct, 1, 10000)
    rng = random.Random(seed)
    travel = interval(cfg["travel_seconds"])
    goal = interval(cfg["target_seconds"])
    rb = cfg["rebirth"]
    rb_cost = rb["cost"]
    total = [0] * players
    timeline = []
    warnings = []
    draws = 0
    for round_id in range(cfg["rounds"]):
        payout = cfg["payment"] * (100 + rb["bonus_pct"] * round_id) // 100
        elapsed = [0] * players
        wallet = 0
        sales = 0
        upgrades = []
        for stage in [*cfg["upgrades"], None]:
            price = stage["cost"] if stage else rb_cost
            price = (price * price_pct + 99) // 100
            count = max(0, (price - wallet + payout - 1) // payout)
            draws += count * players
            if draws > 2_000_000 or price > 2**53-1 or payout > 2**53-1:
                raise ValueError("Simulación fuera de escala. Reduce la muestra o revisa costes e ingresos.")
            wallet += count * payout - price
            sales += count
            for i in range(players):
                elapsed[i] += count * cfg["processing_seconds"] + sum(
                    rng.randint(*travel) for _ in range(count))
            if stage:
                improved = payout * (100 + stage["bonus_pct"]) // 100
                gain = improved - payout
                remaining = max(0, (rb_cost * price_pct + 99) // 100 - wallet)
                if not gain or price * improved > remaining * gain:
                    warnings.append(f"Vuelta {round_id + 1} · revisar retorno de {stage['name']} antes del reinicio")
                upgrades.append(dict(name=stage["name"], cost=price, orders=count,
                                     payback_orders=(price + gain - 1) // gain if gain else None))
                payout = improved
        total = [a + b for a, b in zip(total, elapsed)]
        elapsed.sort()
        median = elapsed[(players - 1) // 2]
        p90 = elapsed[math.ceil(players * .9) - 1]
        if not goal[0] <= median <= goal[1]:
            warnings.append(f"Vuelta {round_id + 1} · mediana fuera del objetivo")
        timeline.append(dict(round=round_id + 1, orders=sales, payout=payout, rebirth_cost=price,
                             discarded=wallet, p50_seconds=median, p90_seconds=p90, upgrades=upgrades))
        rb_cost = (rb_cost * (100 + rb["cost_growth_pct"]) + 99) // 100
    return dict(players=players, seed=seed, price_pct=price_pct, rounds=timeline,
                total_p50_seconds=sorted(total)[(players - 1) // 2], warnings=warnings)


def pacing(cfg, compare=False):
    """Una sola ejecución de Lune para todas las curvas. Solo viajan números acotados."""
    def validate_group(values, limits):
        if not isinstance(values, dict) or values.keys() != limits.keys():
            raise ValueError("Campos de ritmo incorrectos. Consulta tools/economy/pacing.json.")
        for key, rule in limits.items():
            val = values[key]
            if isinstance(rule, dict):
                validate_group(val, rule)
                continue
            lo, hi = rule
            if type(val) not in (int, float) or not lo <= val <= hi:
                raise ValueError(f"Revisa {key}, intervalo [{lo}, {hi}]")
            if key in ("levels", "count") and type(val) is not int:
                raise ValueError(f"{key} requiere un entero")

    validate_group(cfg, dict(
        baseIncome=(0.001, 10**9),
        upgrade=dict(baseCost=(1, 10**9), costGrowth=(1, 100), incomePerLevel=(0, 10**9), levels=(1, 1000)),
        rebirth=dict(baseRequirement=(1, 10**12), requirementGrowth=(1, 100),
                     multiplierPerRebirth=(0, 100), count=(1, 100)),
        offline=dict(maxHours=(0, 8760), efficiency=(0, 1))))
    data = dict(cfg, scenarios=[80, 100, 120] if compare else [100])
    rows = json.loads(tc.run("lune", "run", "tools/pacing20/pacing.luau",
                             json.dumps(data, allow_nan=False), capture=True, timeout=25))
    if not isinstance(rows, list) or [row["price_pct"] for row in rows] != data["scenarios"]:
        raise ValueError("Curva fuera del intervalo numérico exacto de Luau.")
    for row in rows:
        if row["spikes"] == {}:  # Lune serializa las tablas vacías como objetos.
            row["spikes"] = []
    return rows


def run(args):
    if getattr(args, "pacing", False):
        if args.demo or args.csv or args.players != 100 or args.seed != 42:
            raise ValueError("El modo --pacing admite --config y --compare.")
        path = args.config or DEFAULT.with_name("pacing.json")
        if not path.is_file() or path.stat().st_size > 16384:
            raise ValueError("Se necesita un archivo de configuración de hasta 16 KiB.")
        print(json.dumps(pacing(json.loads(path.read_bytes()), args.compare), indent=2))
        return
    if args.demo:
        if args.config or args.compare or args.csv:
            raise ValueError("Usa --demo por separado.")
        if not all((tc.ROOT / path).is_file() for path in
                   ("tools/economy/demo.luau", "src/server/Orders.luau", "src/shared/Config.luau")):
            raise ValueError("Esta plantilla no incluye el juego de ejemplo. Ejecuta economy sin --demo.")
        print(tc.run("lune", "run", "tools/economy/demo.luau", capture=True), end="")
        return
    cfg = json.loads((args.config or DEFAULT).read_bytes())
    reports = [simulate(cfg, args.players, args.seed, pct) for pct in ([80, 100, 120] if args.compare else [100])]
    if args.csv:
        output = tc.ROOT / "build/economy.csv"
        output.parent.mkdir(exist_ok=True)
        keys = ["price_pct", "round", "orders", "payout", "rebirth_cost", "discarded", "p50_seconds", "p90_seconds"]
        with output.open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            for group in reports:
                for row in group["rounds"]:
                    writer.writerow(dict(row, price_pct=group["price_pct"]))
    print(json.dumps(reports, ensure_ascii=False, indent=2))


def commands(sub):
    parser = sub.add_parser("economy", help="Simular progresión, mejoras y reinicios")
    parser.set_defaults(handler=run)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--players", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--pacing", action="store_true", help="Medir precios por nivel, reinicios e ingresos offline en Lune")
    parser.add_argument("--csv", action="store_true", help="Guardar build/economy.csv")
    parser.add_argument("--demo", action="store_true", help="Ejecutar el primer turno con Orders en Lune")
