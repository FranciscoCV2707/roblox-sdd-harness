"""Catálogo y evidencia de publicación. Trabaja con simuladores y declaraciones del titular."""
import json

from . import (audioplan as ap, commerceoffers, gameplan as gp, liveops, production,
               productionaudit, toolchain as tc)

TITLES={
    "restaurant":("Chef del barrio","Sazón de oro"),
    "tycoon":("Arquitecto de red","Operador nocturno"),
    "horror":("Faro de guardia","Explorador de sal"),
}


def catalog(spec):
    if spec["monetization"]=="free":
        return None
    if "store" in spec:
        return commerceoffers.catalog(spec["store"])
    titles=TITLES[spec["venue"]]
    return commerceoffers.catalog(dict(universe=0,products=[
        dict(key="spark",id=0,label="Aplauso",amount=5,version=1),
        dict(key="star",id=0,label="Ovación",amount=20,version=1)],
        passes=[dict(key="badge"+str(i),id=0,label=label) for i,label in enumerate(titles,1)]))


def economy(out,cfg):
    script=(tc.ROOT/"tools/venue/Balance.luau").read_text(encoding="utf8")
    tc.write(out/"balance.luau",script.replace('require("./Rules")','require("./src/server/Rules")').encode())
    response=json.loads(tc.run("lune","run",str(out/"balance.luau"),"1024",str(cfg["seed"]),cfg["venue"],
                               str(cfg["target"]),cfg["difficulty"],capture=True,timeout=30))
    row=response["results"][0]
    if (row["kind"]!=cfg["venue"] or row["sessions"]!=1024 or row["wins"]+row["losses"]!=1024
            or row["initial"]+row["earned"]-row["spent"]!=row["remaining"] or response["purchases"]):
        raise ValueError("El simulador no concilia las partidas.")
    ap.save(out/"balance.json",response)
    return response


def assess(out,plan,report,args):
    spec=plan["spec"]
    gaps=[]
    if plan["contract"]["tasks"] or spec["provisional"]:
        gaps.append("Resolver los requisitos pendientes y confirmar el diseño.")
    if not report["typechecked"]:
        gaps.append("Analizar tipos con --professional.")
    if report["studio"]!="observed":
        gaps.append("Completar la prueba de controles en Studio.")
    if report["audio"]["silent"]:
        gaps.append("Revisar la música y los efectos y asignar IDs autorizados en la experiencia.")
    if not report["balance"]["results"][0]["wins"]:
        gaps.append("Revisar la dificultad. Ninguna sesión de reglas obtuvo una victoria.")
    if not report["store"].get("universe"):
        gaps.append("Configurar un catálogo y un universo del titular antes de vender.")
    checks=["licencias","contenido","escucha","dispositivos","datos","controles","propiedad",
            "precios_regionales","recibos","reconexion","accesibilidad","audiencia"]
    if args.audience=="all":
        checks.append("cobertura_de_publicacion")
    if spec["players"]>2:
        checks.append("servidor_lleno")
    if spec.get("missions"):
        checks.append("misiones_secundarias")
    proof=gp.local(out.parent,"reviews/"+out.name+"-"+args.audience+".json")
    proof.parent.mkdir(parents=True,exist_ok=True)
    binding=dict(place=report["place_sha256"],design=plan["identity"],audio=report["audio"]["sha256"],
                 audience=args.audience,version=report["version"])
    productionaudit.review(proof,binding,checks,not proof.exists(),gaps)
    return dict(commercial_blockers=gaps,commercial_candidate=not gaps,
                evidence=production.relative(proof),reach=liveops.reach(args.audience))
