"""Oficios por encargo. Los repositorios opcionales aportan texto, nunca instrucciones ejecutables."""
import os
import re

from . import art, artsource

KIND = {"prop": "hardsurface-modeling", "character": "sculpting", "creature": "sculpting",
        "environment": "environment-kits", "vehicle": "hardsurface-modeling", "other": "core"}
TASK = {
    "direction": ("core", "camera-framing", "lighting-lookdev"),
    "model": ("@kind", "camera-framing", "asset-qa"),
    "materials": ("pbr-materials", "retopology-uv", "texture-baking"),
    "motion": ("character-rigging", "animation", "asset-qa"),
    "review": ("asset-qa", "camera-framing", "game-optimization"),
    "delivery": ("game-optimization", "export-pipelines", "asset-qa"),
}
ADVICE = {
    "prop": "Explica el ensamble y el agarre. Varía los biseles por fabricación, escala y material.",
    "vehicle": "Comprueba ejes, apoyo, recorrido de piezas móviles y visibilidad desde el asiento.",
    "character": "Separa cabeza, tronco y extremidades en la silueta. Deja holgura en las articulaciones.",
    "creature": "Reparte el peso en los apoyos previstos. Separa apéndices y cabeza incluso en escorzo.",
    "environment": "Varía módulos y alturas según el recorrido. Conserva hitos y espacio para el avatar.",
    "other": "Propón una silueta que comunique la función desde la cámara principal.",
}


def select(brief, task):
    names = [KIND[brief["kind"]] if k == "@kind" else k for k in TASK[task]]
    if task == "motion" and brief["kind"] not in ("character", "creature"):
        names[0] = KIND[brief["kind"]]
    if task == "materials" and re.search(r"toon|cel.shad|estiliz|cartoon|anime", brief["style"], re.I):
        names[-1] = "stylized-npr"
    return names


def excerpt(text, limit):
    body = text.decode("utf8").split("\n---\n", 1)[-1]
    intro = body.partition("\n## ")[0].split("```")[0]
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", intro)
    return " ".join(line.strip() for line in cleaned.splitlines()
                    if line and not line.startswith(("#", "<", "|")))[:limit]


def load(index, directory, names, limit):
    source = artsource.pin(index)
    artsource.checked(source, directory, "LICENSE")
    rows = []
    for name in names:
        file = f"skills/{name}/SKILL.md" if name else "SKILL.md"
        data = artsource.checked(source, directory, file)
        rows.append(dict(name=name or "blender-modeler", excerpt=excerpt(data, limit), path=file))
    return dict(repo=source["repo"], ref=source["ref"], guides=rows)


def packet(brief, task, directory=None):
    selected = select(brief, task)
    context = dict(specialists=selected, criterion=ADVICE[brief["kind"]])
    root = directory or os.getenv("RBX_BLENDER_GUIDES")
    if root:
        context["optional"] = load(2, root, ["blender-"+k for k in selected], 320)
    return context


def guides(args):
    brief = art.direction(args.id)["brief"]
    result = packet(brief, args.task, args.agent_skills)
    if args.modeler:
        result["modeler"] = load(0, args.modeler, [""], 550)
    if args.game_skills:
        result["game"] = load(1, args.game_skills, ["blender-image-to-3d"], 550)
    if args.specialist:
        if not args.agent_skills:
            raise ValueError("Indica --agent-skills junto con --specialist.")
        source = artsource.pin(2)
        path = "skills/blender-" + args.specialist + "/SKILL.md"
        if path not in [e["path"] for e in source["entries"]]:
            raise ValueError("Especialista desconocido. Comprueba tools/art/sources.json.")
        result["requested"] = load(2, args.agent_skills, ["blender-"+args.specialist], 1000)
    return result


def options(command):
    p = command("guides", "Seleccionar tres especialidades por oficio sin descargas", guides)
    p.add_argument("--task", choices=TASK, default="model")
    p.add_argument("--agent-skills", metavar="CLON")
    p.add_argument("--specialist", help="Consultar otra guía de Blender por nombre sin el prefijo blender-")
    p.add_argument("--modeler", metavar="CLON")
    p.add_argument("--game-skills", metavar="CLON")
