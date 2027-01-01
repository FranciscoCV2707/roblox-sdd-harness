"""Talleres opcionales. El plan solo contiene datos. Los controladores se generan localmente."""
import re

from . import gameplan as gp, intent, skill_router, toolchain as tc, variants16 as v

KEYS = ("environment", "artstage", "soundstage")
KIT = "kitstage"  # Solo se ofrece cuando el titular aporta modelos con --kit.
RESERVED = {"src/server/environment", "src/client/environment", "src/server/artstage",
            "src/server/artassets", "src/client/artstage", "src/client/soundstage", "src/server/kitstage",
            "src/shared/credits", "src/client/kitcredits"}
TRIGGERS = {
    "environment": (r"mapas?|niveles|mundo|world|biomas?|bosque|selva|terreno|paisaje|plaza|senderos?|"
                    r"iluminacion|atmosfera|atardecer|dia y noche|niebla|luz|luces|faroles|ambientacion|"
                    r"viento|wind|banderines|papel picado|lluvia|nieve|particulas?|vfx|fireflies|lighting|maps?|terrain"),
    "artstage": (r"blender|texturas?|textures?|materiales?|materials?|pbr|mallas?|mesh(?:es)?|"
                 r"animaciones|animacion|animar|animations?|rigging|avatar|personajes?|emotes?"),
    "soundstage": r"audio|musica|banda sonora|sonidos?|sonoro|musical|sfx|music|soundtrack|sounds?|soundfont",
}


def module(key):
    if key == "environment":
        from . import environment29
        return environment29
    if key == "artstage":
        from . import artstage29
        return artstage29
    if key == "soundstage":
        from . import soundstage29
        return soundstage29
    if key == KIT:
        from . import kit32
        return kit32
    raise ValueError("Taller desconocido.")


def choose(mode, refs, assets):
    if mode == "off":
        return []
    # Una sola pasada sobre los fragmentos. Solo se envían los esquemas pertinentes al primer bloque.
    kinds = {a["kind"] for a in assets.values()}
    kit = [KIT] if "model" in kinds else []
    if mode == "all":
        return [*KEYS, *kit]
    found = set()
    if "audio" in kinds:
        found.add("soundstage")
    if kinds.intersection({"animation", "mesh", "material"}):
        found.add("artstage")
    for value in refs.values():
        line = intent.scoped(skill_router.normalize(value))
        for k in KEYS:
            if k not in found and re.search(r"\b(?:" + TRIGGERS[k] + r")\b", line):
                found.add(k)
        if len(found) == len(KEYS):
            break
    return [k for k in KEYS if k in found] + kit


def instructions(keys, index):
    if not keys:
        return ""
    if index:
        return "\nLos talleres son comunes. No declares environment, artstage, soundstage ni kitstage en este bloque."
    return ("\nTalleres opcionales de primer nivel. Usa solo lo pedido y reserva sus archivos. "
            "Cuando haya mallas, animaciones o audio en juego incluye un criterio de escucha o inspección "
            "manual de Studio sin probe. Un archivo local no acredita reproducción en juego.\n"
            + "\n".join(module(k).GUIDE for k in keys))


def active(plan):
    return [k for k in (*KEYS, KIT) if plan.get(k) is not None]


def validate(plan, assets, *, off=False):
    keys = active(plan)
    v.require(not (off and keys), "Este proyecto tiene los talleres desactivados.")
    for k in keys:
        module(k).validate(plan, assets)
    if "model" in {x["kind"] for x in assets.values()}:
        stage = module(KIT)
        used = stage.aliases(stage.validate(plan, assets))
        manual = [skill_router.normalize(c.get("accept", "") + " " + c.get("test", ""))
                  for f in plan["features"] for c in f["criteria"] if c["mode"] == "studio" and not c.get("probe")]
        labels = {skill_router.normalize(name) for name in used}
        v.require(any(re.search(r"\b(?:modelos?|models?|mallas?|mesh(?:es)?|gamekit|kit|harnesskit)\b", line)
                      or any(" " + label + " " in " " + line + " " for label in labels) for line in manual),
                  "Incluye un criterio manual de Studio sobre los modelos del kit.")
        if any(assets[name]["license"] in stage.CREDIT for name in used):
            v.require(any(re.search(r"\b(?:creditos?|credits?|atribucion|attribution)\b", line) for line in manual),
                      "Incluye una prueba manual de Studio para los créditos de los modelos.")
    art = plan.get("artstage") or {}
    audio = plan.get("soundstage") or {}
    if art.get("animations") or art.get("meshes") or audio.get("events") or audio.get("layers") or plan.get(KIT):
        v.require(any(c["mode"] == "studio" and not c.get("probe")
                      for f in plan["features"] for c in f["criteria"]),
                  "Incluye un criterio manual de Studio para ver o escuchar los recursos autorizados.")


def contracts(plan):
    data = {}
    env, art, sound = (plan.get(k) or {} for k in KEYS)
    if env:
        data["environment"] = dict(root="Workspace.GameEnvironment", systems=list(sorted(env)),
                                   ground=env.get("world"), paths=len(env.get("paths", [])),
                                   lamps=len(env.get("lamps", [])), rows=len(env.get("banners", [])),
                                   wind=env.get("wind"), lighting=env.get("lighting"))
    if art:
        data["artstage"] = dict(root="Workspace.GameArt", meshes=[
            item["id"] for item in art.get("meshes", [])],
            motion="LocalPlayer.PlayerScripts:WaitForChild('GameArtMotion'):Fire(id,true) o false para detener",
            animations=[item["id"] for item in art.get("animations", [])],
            local_only=[item["id"] for item in art.get("surfaces", [])])
    if sound:
        data["soundstage"] = dict(events=sorted(sound.get("events", {})), layers=sorted(sound.get("layers", {})),
            bus="SoundService:WaitForChild('GameAudio') solo si hay events o layers. Fire('play',evento,parteOpcional), "
                "Fire('loop',evento), Fire('stop',evento), Fire('state',estado) menu/explore/tension/action/dialogue/pause",
            local_only=sorted(set(sound.get("previews", {}))-set(sound.get("events", {}))))
    if plan.get(KIT):
        data[KIT] = module(KIT).contract(plan)
    if data:
        data["rule"] = "Ya generados por el harness. No los dupliques. Usa WaitForChild y no inventes recursos."
    return data


def sources(s):
    plan = s["plan"]
    files = {}
    for k in active(plan):
        stage = module(k)
        generated = stage.sources(plan, s["assets"])
        v.require(not (files.keys() & generated.keys()), "Dos talleres generan la misma ruta.")
        files.update(generated)
    return files


def produce(root, s, cache=None):
    plan = s["plan"]
    result = {}
    for k in active(plan):
        if k == "environment":
            result[k] = dict(systems=sorted(plan[k]), runtime=True,
                             banners=sum(item["count"] for item in plan[k].get("banners", [])))
        else:
            if k == "soundstage" and cache is not None:
                cached = cache.restore("audio", root/"audio")
                if cached is not None:
                    result[k] = cached
                    continue
            options = {"blender": s["blender"], "cache": cache} if k == "artstage" else {}
            result[k] = module(k).produce(root, plan, s["assets"], **options)
    if result:
        tc.write(root/"workshops.json", gp.encode(result).encode())
    return result
