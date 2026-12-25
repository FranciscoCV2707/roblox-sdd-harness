"""Dirección visual común para escenario, señales, interfaz y revisión de composición."""
from html import escape
from . import audioplan as ap, director, gameplan as gp, toolchain as tc, scenery, worldkit

THEMES = {"grove": "Bosque · luz de mañana", "harbor": "Puerto · luz rasante",
          "orbit": "Estación · noche orbital", "dusk": "Ruinas · atardecer"}


def luminance(color):
    channels = (int(color[i:i+2], 16)/255 for i in (0, 2, 4))
    return sum(c * (v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
               for c, v in zip((.2126, .7152, .0722), channels))


def contrast(a, b):
    dark, light = sorted([luminance(a), luminance(b)])
    return (light+.05)/(dark+.05)


def inspect(spec):
    palette = spec["palette"]
    ratios = {name: round(contrast(palette["ink"], color), 2)
              for name, color in (("caption", "FFFFFF"), ("accent", palette["accent"]),
                                  ("secondary", palette["secondary"]))}
    issues = [k for k, v in ratios.items() if v < (4.5 if k == "caption" else 3)]
    count = len(spec["goals"])
    land = scenery.generate(spec)
    return dict(theme=spec["theme"], lighting=THEMES[spec["theme"]], palette=palette,
                music=spec["music"], scenery=land, max_scenery_parts=29*12+count*5+len(land["sites"])*12+1,
                contrast=ratios, issues=issues, studio="pending",
                views=["spawn", "objective", "victory"], devices=["touch", "controller", "desktop"])


def correct(spec):
    from copy import deepcopy
    result = deepcopy(spec)
    before = inspect(spec)
    if before["issues"]:
        palette = result["palette"]
        palette["ink"] = "101825"
        for key in ("accent", "secondary"):
            if contrast(palette["ink"], palette[key]) < 3:
                palette[key] = director.PALETTES[spec["theme"]][2 if key == "accent" else 3]
    return result


def board(spec, report):
    land = report["scenery"]
    height = land["depth"]*3 + 110
    cells = [(int(355+(x-(land["left"]+land["right"])/2)*3), 52-z*3, goal)
             for (x,z),goal in zip(land["points"],spec["goals"])]
    origin = int(355-(land["left"]+land["right"])*1.5)
    sites = "".join(f'<rect x="{origin+site["x"]*3-21}" y="{52-site["z"]*3-21}" width="42" height="42" rx="8" fill="#3a505d"/>'
                    for site in land["sites"])
    points = " ".join(f"{x},{y}" for x, y, _ in cells)
    marks = "".join(f'<g transform="translate({x} {y})"><circle r="17" fill="var(--accent)"/>'
                    f'<text y="5" fill="var(--ink)">{n}</text><text y="36" fill="white">{g["kind"]}</text></g>'
                    for n, (x, y, g) in enumerate(cells, 1))
    palette = "".join(f'<div><span style="background:#{v}"></span>{k} · #{v}</div>' for k,v in spec["palette"].items())
    rows = "".join(f'<li>{escape(g["label"])} · ×{g["count"]} · {g["reward"]} pts</li>' for g in spec["goals"])
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{escape(spec["title"])}</title>
<style>:root{{--accent:#{spec["palette"]["accent"]};--ink:#{spec["palette"]["ink"]}}}
body{{margin:4% auto;width:90%;max-width:970px;background:#101921;color:#eff6f4;font:16px/1.55 system-ui}}
h1{{font-size:clamp(32px,5vw,54px);line-height:1.05}}small{{letter-spacing:2px;color:#a8d9c7}}
section{{display:flex;gap:14px;flex-wrap:wrap}}section div{{flex:auto;font:13px monospace}}span{{display:block;height:66px;border-radius:6px;margin-bottom:8px}}
svg{{width:100%;background:#1e2a37;border-radius:12px}}text{{font:600 14px system-ui;text-anchor:middle}}
li{{padding:4px 0;border-bottom:1px solid #334454}}p{{color:#bdd2d8}}</style>
<small>DISEÑO DE JUEGO · {len(cells)} OBJETIVOS</small><h1>{escape(spec["title"])}</h1>
<p>{report["lighting"]} · {escape(spec["genre"])} · {spec["music"]}</p><section>{palette}</section>
<h2>Ruta desde la salida · {land["layout"]}</h2>
<svg viewBox="0 0 710 {height}" role="img" aria-label="Orden de las estaciones">
{sites}<polyline points="{origin},52 {points}" stroke="#61798a" stroke-width="3" fill="none"/><circle cx="{origin}" cy="52" r="6" fill="#aed6d1"/>{marks}</svg>
<ol>{rows}</ol><p>Esquema del recorrido. Revisa la escala, el contraste y los controles en Studio.</p></html>"""


def install(spec, out):
    result = inspect(spec)
    template = gp.local(tc.ROOT, "tools/production/Visual.luau").read_text(encoding="utf8")
    if template.count("__THEME__") != 1 or template.count("__LAND__") != 1:
        raise ValueError("Revisa la plantilla de iluminación.")
    template = template.replace("__LAND__", worldkit._literal(result["scenery"]))
    tc.write(out/"src/server/Art.luau", template.replace("__THEME__", spec["theme"]).encode())
    tc.write(out/"direction.html", board(spec, result).encode())
    ap.save(out/"direction.json", result)
    return result
