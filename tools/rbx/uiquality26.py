"""Señales de composición reproducibles. Ninguna identifica autoría ni aprueba el estilo."""
import re
from statistics import median

GENERIC = re.compile(r"(?:lorem ipsum|button|bot[oó]n|item|texto|placeholder|todo|label|opci[oó]n|t[ií]tulo)(?:[ _-]?\d+)?", re.I)


def inspect(spec, profiles):
    """No puntuar rectángulos ni color por sí solos. Exigir síntomas concretos."""
    findings, hud = [], []
    screens = spec["screens"]

    def flag(code, cost, reason, items=()):
        findings.append(dict(screen=key, rule=code, penalty=cost, detail=reason, items=list(items)))

    for page in screens:
        key, items = page["id"], page["items"]
        controls = [i for i in items if i["kind"] in ("button", "toggle")]
        primary = [i["id"] for i in controls if i.get("primary")]
        placeholders = [i["id"] for i in items if GENERIC.fullmatch(i["text"].strip())]
        if placeholders:
            flag("placeholder", 16, "Sustituye las etiquetas de relleno por verbos o datos del juego.", placeholders)
        labels = [" ".join(i["text"].casefold().split()) for i in controls]
        if len(set(labels)) < len(labels):
            flag("duplicate", 7, "Distingue las acciones con el mismo nombre.",
                 [i["id"] for i, label in zip(controls, labels) if labels.count(label) > 1])
        if len(primary) > 1:
            flag("competing", 6, "Mantén una sola acción destacada.", primary)
        if (len(controls) >= 5 and not primary and page["layout"] in ("panel", "rail", "grid")
                and len({i.get("icon") for i in controls}) <= 1 and key != "settings"):
            flag("flat", 8, "Hay cinco o más acciones sin diferencia visual. Agrupa o destaca una decisión.")
        data = profiles[key]
        if key == "hud" or page["layout"] in ("hud", "hotbar"):
            phone = [r for r in data.values() if r["touch"] and r["compact"]]
            ratios = [r["fraction"] for r in phone]
            peak = max(max(r["fraction"], r["fraction_long"]) for r in phone)
            hud.append(dict(screen=key, median_pct=round(median(ratios)*100, 2), peak_pct=round(peak*100, 2),
                            scroll_profiles=sum(r["overflow"] > 0 for r in phone)))
            if peak > .20:
                flag("occlusion", 20, "El HUD tapa más del 20 % del área útil. Usa una distribución de partida.")
            if len(controls) > 3:
                flag("crowded", 8, "Pasa acciones secundarias a un menú contextual sin perder sus destinos.")
            if any(r["first_action_visible"] is False for r in phone):
                flag("hud_action", 12, "La acción inicial no cabe en la zona visible del HUD.")
        if any(r["first_action_visible"] and r["action_long"] is False for r in data.values()):
            flag("long_action", 2, "Prueba la acción inicial con etiquetas más largas.")
    return dict(measurement="estimated", devices=len(next(iter(profiles.values()))),
                text_scales=[1, 1.35], family=spec["style"]["family"], hud=hud,
                findings=findings, artistic_review="pending", studio="pending")
