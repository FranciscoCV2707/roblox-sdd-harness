"""Comparación finita de mapas locales y compilación aislada. Nunca invoca a proveedores."""
from collections import Counter
import json
from pathlib import Path
import re
import statistics
import tempfile
import xml.etree.ElementTree as ET

from . import gamekit20 as kit, gameplan, quality, toolchain as tc, worldkit


def evaluate(board, max_parts):
    """La iniciativa depende de la paridad y los aciertos de la fase módulo cinco."""
    row = kit.report(board)
    runs = [kit.battle(dict(board, seed=phase)) for phase in range(10)]
    winners = Counter(run["winner"] for run in runs)
    metrics = row["metrics"]
    failed = []
    if metrics["parts_estimate"] > max_parts:
        failed.append("parts_budget")
    if metrics["reachable_pct"] != 100 or metrics["path_length"] < board["size"] - 1:
        failed.append("unreachable")
    if winners["draw"] == len(runs):
        failed.append("all_draws")
    row.update(outcomes={name: winners[name] for name in ("blue", "red", "draw")},
               median_ticks=statistics.median(r["ticks"] for r in runs),
               margin=abs(winners["blue"] - winners["red"]), blocked=failed)
    return row


def compare(config, *, four=True, max_parts=300):
    """Rechaza mapas fuera del presupuesto y ordena por empates y diferencia de victorias."""
    seed = worldkit.integer(config["seed"], 0, 2**31-1)
    worldkit.integer(max_parts, 1, 10000)
    rows = {}
    for offset, key in enumerate("ABCD" if four else "A"):
        board = kit.arena(**dict(config, seed=(seed+offset) % 2**31))
        rows[key] = evaluate(board, max_parts)

    def rank(key):
        row = rows[key]
        return (row["outcomes"]["draw"], row["margin"], row["metrics"]["parts_estimate"], key)
    selected = min((key for key, row in rows.items() if not row["blocked"]), key=rank, default=None)
    return dict(variants=rows, selected=selected, max_parts=max_parts, rules_version=tc.VERSION,
                sent=False, published=False, studio_verified=False, charges=0)


def _map(board):
    n = board["size"]
    # SVG construido exclusivamente con enteros y colores del catálogo local.
    cells = [f'<svg role="img" aria-label="Mapa de la semilla {board["seed"]}" viewBox="0 0 {n} {n}">']
    for i, wall in enumerate(board["cells"], 1):
        z, x = divmod(i-1, n)
        color = board["palette"][wall]
        cells.append(f'<rect x="{x}" y="{z}" width="1" height="1" fill="#{color}"/>')
    for unit, i in enumerate(board["starts"]):
        z, x = divmod(i-1, n)
        color = "#1887ee" if unit < board["units"] else "#ef4326"
        cells.append(f'<circle cx="{x+.5}" cy="{z+.5}" r=".36" fill="{color}" stroke="white" stroke-width=".09"/>')
    return "".join(cells) + "</svg>"


def _page(data, maps):
    html = ["""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Comparación de arenas</title>
<style>
body{margin:3vw auto;padding:0 4vw;max-width:1360px;background:#102027;color:#f7faf8;
font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
h1,h2{line-height:1.15;margin:.2em 0 .5em}main{display:grid;gap:16px}
article{background:#1a303a;border:2px solid transparent;border-radius:14px;padding:18px;min-width:0}
article:only-child{max-width:480px;grid-column:1/-1}
article.best{border-color:#9be6bc}.best strong,a{color:#9be6bc}
svg{display:block;width:100%;max-height:340px}
small,strong{color:#c6d6dc}p{max-width:86ch}dl{display:grid;grid-template-columns:1fr auto;gap:.5em}
@media(min-width:670px){main{grid-template-columns:repeat(2,1fr)}}
@media(min-width:1190px){main{grid-template-columns:repeat(4,1fr)}article{font-size:clamp(14px,1.12vw,16px)}}
dd{margin:0;text-align:right;font-weight:bold}</style>
<header><small>ROBLOX SDD · LABORATORIO LOCAL</small><h1>Comparación de arenas</h1>
<p>Cada mapa reúne diez combates de bots. Los círculos marcan la salida de cada equipo.
Se priorizan menos empates, menor diferencia de victorias y menos piezas.</p>"""]
    chosen = data["selected"]
    html.append(f'<p><a href="#{chosen}">Ver arena {chosen} recomendada</a> · Prueba los controles y el rendimiento en Studio.</p></header><main>')
    labels = dict(parts_budget="Excede el límite de piezas", unreachable="Hay zonas aisladas",
                  all_draws="Las diez rondas empataron")
    for key, row in data["variants"].items():
        m, w = row["metrics"], row["outcomes"]
        best = key == data["selected"]
        info = "Recomendada" if best else " · ".join(labels[k] for k in row["blocked"]) or "Candidata"
        html.append(f'<article id="{key}" class="{"best" if best else ""}"><strong>{info}</strong>'
                    f'<h2>{key} · Semilla {row["seed"]}</h2>{maps[key]}<dl>'
                    f'<dt>Victorias azul / rojo</dt><dd>{w["blue"]} / {w["red"]}</dd>'
                    f'<dt>Empates</dt><dd>{w["draw"]}</dd>'
                    f'<dt>Mediana de turnos</dt><dd>{row["median_ticks"]}</dd>'
                    f'<dt>Ruta más corta</dt><dd>{m["path_length"]} pasos</dd>'
                    f'<dt>Suelo con cobertura</dt><dd>{m["cover_pct"]} %</dd>'
                    f'<dt>Piezas / límite</dt><dd>{m["parts_estimate"]} / {data["max_parts"]}</dd></dl>')
        file = "game.rbxlx" if row["compiled"] else "default.project.json"
        html.append(f'<small>{key}/{file}</small></article>')
    return "".join(html) + "</main></html>\n"


def _compile(folder, project, tests):
    text = tc.run("lune", "run", str(folder/tests), capture=True, timeout=30)
    passed = quality.parse_tap(text, ["GAMEKIT-R1", "GAMEKIT-R2"])
    output = folder/"game.rbxlx"
    tc.run("rojo", "build", str(folder/project), "-o", str(output), capture=True, timeout=60)
    tree = ET.parse(output).getroot()
    if tree.tag != "roblox" or not {"Script", "LocalScript", "ModuleScript"} <= {
            item.get("class") for item in tree.iter("Item")}:
        raise ValueError("La arena compilada carece de scripts o módulos obligatorios.")
    return dict(compiled=True, tests_passed=passed, sha256=tc.file_sha(output))


def build(name, config, *, four=False, source_only=False, max_parts=300):
    if (not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", name)
            or re.fullmatch(r"con|prn|nul|aux|(?:lpt|com)[0-9]", name)):
        raise ValueError("Usa un ID de hasta 40 letras minúsculas, números y guiones. Empieza por una letra.")
    dest = gameplan.local(tc.ROOT, "build/gamekit/" + name)
    if dest.exists():
        raise FileExistsError("Usa otro ID para conservar esta generación.")
    data = compare(config, four=four, max_parts=max_parts)
    if not data["selected"]:
        raise ValueError("Sin candidatas válidas. Revisa gamekit compare, el límite de piezas y la semilla.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    relative = dest.relative_to(tc.ROOT).as_posix()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"run"
        maps = {}
        for key, row in data["variants"].items():
            opts = dict(config, seed=row["seed"])
            maps[key] = _map(kit.arena(**opts))
            folder = stage/key
            result = kit.export(folder, **opts)
            if result["metrics"] != row["metrics"]:
                raise ValueError("Las reglas de la copia cambiaron durante la comparación.")
            row.update(compiled=False, tests_passed=[])
            if not source_only and not row["blocked"]:
                row.update(_compile(folder, result["project"], result["tests"]))
        data.update(directory=relative, comparison=relative+"/comparison.html")
        if not source_only:
            data["place"] = f'{relative}/{data["selected"]}/game.rbxlx'
        (stage/"comparison.html").write_bytes(_page(data, maps).encode())
        (stage/"report.json").write_bytes(gameplan.encode(data).encode())
        if dest.exists() or dest.is_symlink():
            raise FileExistsError("El destino cambió durante la compilación.")
        stage.rename(dest)
    return data


def run(args):
    config = dict(seed=args.seed, units=args.units, size=args.size, style=args.style)
    if args.action == "simulate":
        result = kit.simulate(**config)
    elif args.action == "compare":
        result = compare(config, max_parts=args.max_parts)
    else:
        result = build(args.id, config, four=args.four, source_only=args.source_only, max_parts=args.max_parts)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def register(sub):
    group = sub.add_parser("gamekit", help="Simular y construir arenas de combate por equipos en local")
    group.set_defaults(handler=run)
    actions = group.add_subparsers(dest="action", required=True)
    for name in ("simulate", "compare", "build"):
        p = actions.add_parser(name, allow_abbrev=False)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--units", type=int, default=4)
        p.add_argument("--size", type=int, default=15)
        p.add_argument("--style", choices=kit.STYLES, default="forest")
        if name != "simulate":
            p.add_argument("--max-parts", type=int, default=300)
        if name == "build":
            p.add_argument("id")
            p.add_argument("--four", action="store_true")
            p.add_argument("--source-only", action="store_true", help="Exportar sin Lune ni Rojo")
