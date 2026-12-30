"""Componer la interfaz del plan en memoria, sin generar ejemplos ni abrir otros clientes."""
from types import SimpleNamespace

from . import (gameplan as gp, uiclient, uicompose, uidirection, uiicons, uipreview,
               uiproduction, uiqa, uispec, uiteam, visual28)


LEGACY_GUIDE = (
    'interface es null si no hay interfaz o {"family":"arcade","start":"hud","screens":[...]}. '
    'Elige family entre ' + ", ".join(sorted(uidirection.FAMILIES)) + '. '
    'Usa 1–12 pantallas personalizadas {id,title,subtitle,layout,items}. Título de 1–40 caracteres, '
    'subtítulo de 0–100. Layout ' + ", ".join(sorted(uispec.LAYOUTS)) + '. '
    'Usa hud o hotbar durante la partida y coloca primero la acción principal. '
    'Todas las pantallas deben ser accesibles desde start y tener camino de regreso. '
    'Cada pantalla tiene 1–24 items {id,kind,text} con texto propio de 1–48 caracteres. '
    'kind label no lleva extras, meter añade value de 0 a 1, toggle añade action y value booleano, '
    'button añade exactamente uno entre to (id de pantalla) y action (id de acción local) '
    'y admite primary booleano. Una sola acción destacada por pantalla. '
    'Todo item admite icon opcional entre ' + ", ".join(sorted(uiicons.NAMES)) + '. '
    'Identificadores de pantalla, item y acción según [a-z][a-z0-9-]{0,39}. '
    'No repitas etiquetas de controles ni uses texto de relleno. '
    'El harness genera GameUI.client.luau y ScreenGui HarnessUI_<key> en PlayerGui. '
    'Conecta en el cliente los BindableEvent Action.Event:Connect(function(screenId,itemId,actionId,value) ... end), '
    'Update:Fire(screenId,itemId,text,value) y Navigate:Fire(screenId). '
    'El servidor valida las acciones de juego.'
)
GUIDE = LEGACY_GUIDE + (
    ' En art vincula el HUD al mundo con materiales, símbolos y colores del encargo. '
    'Si se especifican colores usa panel #RRGGBB y acento #RRGGBB. El compositor adapta contraste, '
    'tipografía, formas y movimiento. Respeta el movimiento reducido. '
    'Limita el HUD al objetivo, una acción y el dato esencial. Usa otra pantalla para los detalles.'
)
QUALITY = 90


def _overlay(page):
    return page["layout"] in ("hud", "hotbar") or (page["layout"] == "rail" and page["id"] == "hud")


def compose(key: str, plan: dict, *, legacy=False):
    if not isinstance(plan, dict):
        raise ValueError("La interfaz requiere un plan de juego.")
    interface = plan.get("interface")
    if interface is None:
        return None
    if not isinstance(interface, dict) or set(interface) != {"family", "start", "screens"}:
        raise ValueError("La interfaz debe incluir solo family, start y screens.")
    family = interface["family"]
    if not isinstance(family, str) or family not in uidirection.FAMILIES:
        raise ValueError("Elige una familia de interfaz compatible.")
    key = uispec.identifier(key)
    title = plan.get("title", plan.get("name", key))
    if not isinstance(title, str) or not title.strip() or not title.isprintable():
        raise ValueError("Usa un título de juego visible.")
    direction = uidirection.direction(prompt=title[:2000], family=family)
    spec = uispec.validate(dict(schema=2, id=key, title=title[:40].strip(), start=interface["start"],
                                screens=interface["screens"], theme=uispec.THEMES[direction["theme"]].copy(),
                                style=direction["style"]))
    motif = None if legacy else visual28.apply(spec, plan.get("art", ""))
    contract = uicompose.contract(spec)
    variants = uiteam.distinct(spec, count=3)
    rows = uiproduction.evaluate(variants, SimpleNamespace(rounds=2, quality=QUALITY), {})
    for row, design in rows:
        if uicompose.contract(design) != contract:
            raise ValueError("La propuesta alteró la navegación o las acciones de juego.")
        # Una mejor puntuación no justifica convertir un HUD en un menú que intercepta toques.
        if any(_overlay(a) != _overlay(b) for a, b in zip(spec["screens"], design["screens"])):
            row["blockers"].append("Conserva la función de cada pantalla durante la partida.")
        for issue in row["mobile"]["findings"]:
            if issue["rule"] in ("placeholder", "duplicate", "competing"):
                row["blockers"].append(issue["screen"] + " · " + issue["detail"])
        if row["blockers"]:
            row.update(eligible=False, met=False)
    selected = uiproduction.rank(rows)
    if not selected or not selected["met"]:
        best = selected or rows[0][0]
        issues = best["blockers"] or best["concerns"] or ["Simplifica las pantallas y prioriza la acción principal."]
        raise ValueError("Revisa la interfaz del plan. " + " ".join(issues[:3]))
    chosen = next(design for row, design in rows if row is selected)
    audit = uiqa.audit(chosen)
    report = dict(id=key, family=family, contract=contract, digest=gp.digest(chosen),
                  selected=selected["label"], quality=QUALITY, technical_score=selected["technical_score"],
                  candidates=[{k: row[k] for k in ("label", "composition", "technical_score", "blockers", "met")}
                              for row, _ in rows],
                  layouts={p["id"]: p["layout"] for p in chosen["screens"]}, start=chosen["start"],
                  devices=list(uiqa.DEVICES), actions=audit["actions"], mobile=audit["mobile"],
                  warnings=audit["warnings"], contrast=audit["contrast"], measurement="estimated",
                  passed=audit["passed"], approved=False, studio="pending", visual="pending", published=False)
    mark = visual28.MARKS.get(motif)
    if not legacy:
        report.update(composer=28, art_direction=dict(motif=motif, theme=chosen["theme"], style=chosen["style"],
                                                       emblem=gp.digest(mark) if mark else None))
    return dict(source=uiclient.render(chosen, mark=mark), preview=uipreview.render(chosen, audit, mark=mark),
                report=report)
