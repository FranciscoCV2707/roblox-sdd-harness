"""Recetas de servidor. Solo se traducen constantes y operaciones acotadas."""
from . import design12
# Interacción, condición de coste, producción, espera posterior, caducidad (0 = libre).
RECIPES = {
    "farm": [("Sembrar",0,1,2,0), ("Regar",1,1,4,0), ("Cosechar",1,3,0,0)],
    "fish": [("Preparar cebo",0,1,0,0), ("Lanzar",1,1,2,0), ("Recoger al picar",1,2,0,8)],
    "mine": [("Extraer mena",0,2,1,0), ("Fundir",2,1,3,0), ("Forjar",1,3,0,0)],
    "survive": [("Buscar agua",0,2,0,0), ("Improvisar refugio",1,1,0,12), ("Encender fuego",2,1,0,10)],
    "talent": [("Practicar",0,2,1,0), ("Desbloquear técnica",2,1,1,0), ("Dominar técnica",1,3,0,0)],
    "faction": [("Reclutar aliados",0,1,0,0), ("Ganar confianza",1,2,0,0), ("Firmar pacto",2,4,0,0)],
    "pet": [("Adoptar",0,1,0,0), ("Alimentar",1,2,1,0), ("Entrenar",2,3,0,0)],
    "duel": [("Preparar arco",0,2,0,0), ("Disparar a distancia",1,0,0,9), ("Rematar de cerca",1,3,0,8)],
    "factory": [("Arrancar cinta",0,1,1,0), ("Procesar lote",1,3,3,0), ("Vender lote",3,6,0,0)],
    "sandbox": [("Colocar cimientos",0,1,0,0), ("Alzar muro",1,2,0,0), ("Cerrar tejado",2,3,0,0)],
}
NAMES = {"custom":"Especialidad", "defense":"Defensa", "farm":"Huerto", "fish":"Pesca", "mine":"Mina", "survive":"Campamento",
         "talent":"Academia", "faction":"Consejo", "pet":"Refugio", "duel":"Dojo","factory":"Fábrica",
         "sandbox":"Obra"}
MODES = ("race", "hunt", *NAMES)


def from_text(brief, keys):
    needs = design12.requests(brief)
    options = {}
    text = design12.clean(brief)
    if "race" in needs:
        options["laps"] = design12.quantity(text,"vueltas?|laps?",3,12)
    if "hunt" in needs:
        options["hunt"] = True
    if "factory" in needs:
        keys[:] = ["plot","inventory"] + [k for k in keys if k not in ("plot","inventory")]
        options["links"] = {"inventory":"plot","systems":"inventory"}
    if "defense" in needs:
        options["waves"] = design12.quantity(text,"oleadas?|waves?",3,12)
    modes = [m for m in needs if m in NAMES]
    if modes:
        if "systems" in keys:
            keys.remove("systems")
        keys.insert(0 if "defense" in modes and "factory" not in modes else len(keys),"systems")
        options["circuits"] = modes
    return options


def custom(data, number, line):
    if (not isinstance(data,dict) or set(data)!={"name","steps"} or not isinstance(data["steps"],list)
            or len(data["steps"])!=3):
        raise ValueError("Define custom con nombre y tres acciones.")
    steps=[]
    stock=0
    for i,raw in enumerate(data["steps"]):
        if (not isinstance(raw,dict) or "label" not in raw or
                set(raw)-{"label","cost","gain","wait","limit"}):
            raise ValueError("Acción personalizada desconocida.")
        op=dict(label=line(raw["label"],36),cost=number(raw.get("cost",0),0,1000),
                gain=number(raw.get("gain",0),0,1000),wait=number(raw.get("wait",0),0,10),
                limit=number(raw.get("limit",0),0,60))
        if (op["cost"]>stock or (i==0 and op["limit"]) or (i==2 and op["wait"])
                or 0<op["limit"]<3):
            raise ValueError("Revisa el saldo y los tiempos de la acción personalizada.")
        stock+=op["gain"]-op["cost"]
        steps.append(op)
    return dict(name=line(data["name"],28),steps=steps)


def apply(spec, raw, selected, number):
    for field, module in (("waves","systems"),("laps","drive"),("hunt","actors"),("circuits","systems")):
        if field in raw and module not in selected:
            raise ValueError(f"{field} exige activar {module}.")
    if "laps" in raw:
        spec["laps"] = number(raw["laps"],1,12)
    if "hunt" in raw:
        if type(raw["hunt"]) is not bool:
            raise ValueError("Usa hunt booleano.")
        spec["hunt"] = raw["hunt"]
    if "systems" in selected:
        modes = raw.get("circuits", ["defense"])
        if (not isinstance(modes,list) or not modes or any(not isinstance(m,str) or m not in NAMES for m in modes)
                or len(set(modes))!=len(modes)):
            raise ValueError("Elige circuitos distintos de "+", ".join(NAMES))
        if len(set(modes)-{"defense"})>10:
            raise ValueError("El espacio admite hasta diez recetas de estaciones y una defensa.")
        spec["circuits"] = modes
        if "defense" in modes:
            spec["waves"] = number(raw.get("waves",3),1,12)
        elif "waves" in raw:
            raise ValueError("Se necesitan defensas para definir oleadas.")
    if ("custom" in spec) != ("custom" in spec.get("circuits",[])):
        raise ValueError("El circuito custom y su receta deben aparecer juntos.")
    if "links" in raw:
        links = raw["links"]
        if not isinstance(links,dict):
            raise ValueError("Usa links como mapa de sala a requisito.")
        for k,v in links.items():
            if k not in selected or v not in selected or selected.index(k) <= selected.index(v):
                raise ValueError("La sala previa debe estar activa y antes del destino en mechanics.")
        spec["links"] = links


def configure(spec, config):
    for k in ("laps","waves","hunt","links","temper"):
        if k in spec:
            config[k] = spec[k]
    config["circuits"] = [dict(mode=m, **spec["custom"]) if m=="custom" else dict(mode=m, name=NAMES[m], steps=[
        dict(label=label,cost=cost,gain=gain,wait=wait,limit=limit)
        for label,cost,gain,wait,limit in RECIPES.get(m,[])]) for m in spec.get("circuits",[])]
