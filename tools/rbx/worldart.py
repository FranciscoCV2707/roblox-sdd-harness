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
    if spec.get("detail")=="light":
        template = template.replace("Lighting.GlobalShadows = true", "Lighting.GlobalShadows = false")
        template = template.replace("for j = 1, 12 do", "for j = 1, 3 do").replace("for j = 0, 6 do","for j = 0, 2 do")
        result["detail"]="light"
    tc.write(out/"src/server/Art.luau", template.replace("__THEME__", spec["theme"]).encode())
    tc.write(out/"direction.html", board(spec, result).encode())
    ap.save(out/"direction.json", result)
    return result


def skin(ui, selected="auto"):
    """Read a bounded JSON member from the locally generated candidates, never import ZIP code."""
    import io
    import json
    from zipfile import ZipFile, BadZipFile
    from . import uispec
    if selected not in ("A", "B", "C", "none", "auto"):
        raise ValueError("Elige A, B, C, auto o none para el HUD.")
    if selected == "none" or (selected == "auto" and not ui.get("alternatives")):
        return {}
    eligible = [v for v in ui.get("candidates", [])
                if v["label"] in ("A","B","C") and v["eligible"] is True and not v["blockers"]
                and selected in ("auto",v["label"])]
    if not eligible:
        raise ValueError("No hay una propuesta de HUD elegible para esta selección.")
    key = min(eligible, key=lambda v: (-v["technical_score"],v["label"]))["label"]
    archive = gp.local(tc.ROOT, ui["archive"])
    if not archive.is_relative_to(tc.ROOT) or archive.stat().st_size > 50_000_000:
        raise ValueError("Usa el ZIP de interfaces del proyecto.")
    raw = archive.read_bytes()
    if tc.sha(raw) != ui["sha256"]:
        raise ValueError("El archivo de interfaces cambió antes de instalar el HUD.")
    try:
        with ZipFile(io.BytesIO(raw)) as package:
            name = key + "/design.json"
            if package.namelist().count(name) != 1 or package.getinfo(name).file_size > 262144:
                raise ValueError("Falta un único diseño de interfaz válido.")
            design = uispec.validate(json.loads(package.read(name)))
    except BadZipFile as error:
        raise ValueError("Archivo de interfaces inválido.") from error
    pages = {p["id"]:p for p in design["screens"]}
    if design["schema"] != 2 or "hud" not in pages:
        raise ValueError("El diseño no ofrece HUD de formato 2.")
    theme = {k:v[1:] for k,v in design["theme"].items()}
    layout = pages["hud"]["layout"]
    if layout not in ("hud","hotbar","rail"):
        raise ValueError("La distribución no se adapta al HUD.")
    return dict(selected=key, digest=gp.digest(design), layout=layout, style=design["style"], theme=theme)


def install_skin(out, selection):
    if selection:
        path = gp.local(out, "src/client/HUD.client.luau")
        template = path.read_text(encoding="utf8")
        marker = "local skin: any = nil"
        if template.count(marker) != 1:
            raise ValueError("Revisa la plantilla del HUD de juego.")
        tc.write(path, template.replace(marker, "local skin: any = "+worldkit._literal(selection)).encode())
