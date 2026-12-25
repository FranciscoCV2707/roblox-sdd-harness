"""Planes de partidas continuas. El texto nunca se ejecuta como código."""
import json
import re

from . import audioplan as ap, design12, director, gameplan as gp, skill_router, toolchain as tc

PROFILES = {
    "restaurant": ("Restaurante", r"restaurante?s?|restaurant|meseros?|camareros?|diner|cafeteria",
        "organic", "harbor", "FFAA5C", "61D5B5", 6, (1, 30),
        {"seat": "Asignar un grupo desde arriba sin ocupar una mesa reservada",
         "serve": "Tomar la orden, cocinar y servir el pedido de la mesa correcta",
         "bill": "Dos clientes intentan cobrar una cuenta y el saldo aumenta una sola vez"}),
    "tycoon": ("Tycoon", r"tycoon|centro de datos|data cent(?:er|re)|racks?",
        "electronic", "orbit", "51DBF4", "FFC251", 5, (3, 6),
        {"build": "Construir en una parcela libre sin duplicar el gasto",
         "tech": "Comprobar la producción y la asistencia técnica",
         "expand": "Expandir el centro hasta alcanzar la meta"}),
    "horror": ("Terror", r"terror|horror|survival horror|monstruo",
        "cinematic", "dusk", "FA925E", "89D6CE", 5, (5, 5),
        {"fuses": "Recoger tres fusibles evitando la amenaza",
         "power": "Validar el panel antes y después de recoger las piezas",
         "escape": "Salir por la puerta solo tras restablecer la energía"}),
}


def source(design=None, query=None):
    if design:
        name = design.replace(chr(92), "/")
        markdown = name.lower().endswith(".md")
        text = ap.local_file(name, ".md" if markdown else ".json").read_text(encoding="utf-8-sig")
        if markdown and "```roblox" not in text:
            query = text
        else:
            if markdown:
                blocks = re.findall(r"^```roblox[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S)
                if len(blocks) != 1:
                    raise ValueError("Falta un bloque roblox único.")
                text = blocks[0]
            def unique(entries):
                if len(dict(entries)) != len(entries):
                    raise ValueError("Hay campos de diseño repetidos.")
                return dict(entries)
            content = json.loads(text, object_pairs_hook=unique)
            return content if isinstance(content,dict) and "venue" in content else None
    if not query:
        return None
    clean = design12.clean(query)
    kinds = [k for k,p in PROFILES.items() if design12.match(clean,p[1])]
    if not kinds:
        return None
    brief = director.line(" ".join(query.split())[:2400], 2400)
    # Los encargos en texto siguen pendientes de confirmar aunque encajen en un perfil.
    name = "idea-"+gp.digest(query if len(query)>2400 else brief)[:10]
    needs = [x.strip("-* ") for x in query.splitlines() if x.startswith(("- ", "* "))]
    if len(kinds) > 1:
        needs.append("Combinar modos · "+", ".join(kinds))
    if len(needs)>128 or any(len(x)>320 for x in needs):
        needs = [x[:320] for x in needs[:127]] + ["Completar las instrucciones extensas del diseño original."]
    return dict(venue=kinds[0], id=name, title=brief[:55], brief=brief,
                players=design12.outline(brief)["players"], requirements=needs, provisional=True)


def plan(raw, commercial=False):
    kind = raw.get("venue")
    if not isinstance(kind,str) or kind not in PROFILES:
        raise ValueError("Elige restaurant, tycoon o horror.")
    genre, _, music, theme, accent, secondary, target, bounds, cases = PROFILES[kind]
    text, integer = director.line, director.integer
    players = integer(raw.get("players",1),1,8)
    title = text(raw.get("title",genre),64)
    palette = dict(zip(("sky","ground","accent","secondary","ink"),director.PALETTES[theme]))
    palette.update(accent=accent,secondary=secondary)
    spec = dict(id=ap.slug(raw.get("id",kind)), title=title, venue=kind, players=players,
                cooperative=players>1, target=integer(raw.get("target",target),*bounds),
                specialty=text(raw.get("specialty",genre),36), lang=raw.get("lang","es"),
                difficulty=raw.get("difficulty","normal"), seed=integer(raw.get("seed",42),0,2**31-1),
                brief=text(raw.get("brief",title),2400), palette=raw.get("palette",palette),
                genre=genre,theme=theme,music=music, provisional=raw.get("provisional",False),
                persistence=raw.get("persistence",True), monetization=raw.get("monetization","cosmetics" if commercial else "free"))
    colors = spec["palette"]
    if (not isinstance(colors,dict) or set(colors)!=set(palette) or
            not all(isinstance(x,str) and re.fullmatch("[a-fA-F0-9]{6}",x) for x in colors.values())):
        raise ValueError("Paleta inválida. Usa cinco colores hexadecimales.")
    if (spec["lang"] not in ("es","en") or spec["difficulty"] not in ("easy","normal","hard")
            or spec["monetization"] not in ("cosmetics","support","free")
            or any(type(spec[k]) is not bool for k in ("persistence","provisional"))):
        raise ValueError("Revisa idioma, dificultad, persistencia y ventas.")
    for attr, default, minimum, maximum, size in (
            ("menu",["Sopa","Pasta","Tacos","Pastel"],1,4,28), ("requirements",[],0,128,320)):
        items=raw.get(attr,default)
        if not isinstance(items,list) or not minimum<=len(items)<=maximum:
            raise ValueError("Cantidad inválida · "+attr)
        spec[attr]=[text(x,size) for x in items]
    if "store" in raw:
        from . import commerceoffers
        if spec["monetization"]=="free":
            raise ValueError("El modo free no acepta un catálogo.")
        spec["store"]=commerceoffers.catalog(raw["store"])
    if "missions" in raw:
        from . import recipe13
        steps=recipe13.normalize(raw["missions"])
        spec["missions"]=raw["missions"]
        cases=dict(cases)
        for row in steps:
            cases["mission."+row["id"]]=row["label"]+" × "+str(row["count"])
    if any(spec.get(k)!=raw[k] for k in ("genre","theme","music","cooperative") if k in raw) or set(raw)-set(spec):
        raise ValueError("Hay campos desconocidos o incompatibles con el modo.")
    tests = [dict(id=k,test=v,status="pending") for k,v in cases.items()]
    tasks = [dict(id="REQ-"+gp.digest(r)[:10], requirement=r, status="unmapped",
                  tests=["Definir resultado y verificarlo en el servidor","Probar con controles en Studio"])
             for r in dict.fromkeys(spec["requirements"]) if r not in cases]
    notes = (["Idea provisional. Contrasta el texto íntegro con los casos de aceptación."] if spec["provisional"] else [])
    if tasks:
        notes.append("Requisitos sin implementar. No cerrar la entrega.")
    if commercial and spec["monetization"]=="free":
        notes.append("El diseño ha excluido ofertas.")
    contract = dict(genre=genre,acceptance=tests,tasks=tasks,review=True,players=players,
                    cooperative=players>1,devices=["desktop","touch","gamepad"],progression=spec["target"],
                    economy=spec["monetization"],save=spec["persistence"],art=colors,brief=spec["brief"])
    return dict(version=tc.VERSION,spec=spec,contract=contract,mechanics=dict(selected=list(cases)),
                warnings=notes, identity=gp.digest(spec),agents_sent=False,published=False,
                approved=False,billing=False,studio="pending")
