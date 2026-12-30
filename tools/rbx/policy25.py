"""Reglas del coordinador de torneos. Una plaza nunca autoriza un cargo."""
import os
import re
import shutil
import tempfile
import time
from types import SimpleNamespace

from . import (authors23, budget13, gameplan as gp, govern15, native_client, perf14,
               privacy19, team, toolchain as tc, variants16 as v)

AGENTS = ("claude", "codex", "antigravity", "opencode")
SERVICES = ("promptblox", "ropilot")
OVERRIDES = (*native_client.OVERRIDES, "GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
             "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_CLOUD_PROJECT", "ANTIGRAVITY_API_KEY",
             "OPENCODE_API_KEY", "OPENCODE_GO_API_KEY", "OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT",
             "OPENCODE_CONFIG_DIR", "OPENCODE_PROVIDER", "GEMINI_BASE_URL", "ANTIGRAVITY_BASE_URL")


def env_safe():
    return (os.getenv("HARNESS_SPEND_POLICY", "subscription") == "subscription"
            and not any(os.getenv(k) for k in OVERRIDES))


def declared(agent):
    """Ni la presencia del ejecutable ni el saldo observado autorizan un turno."""
    if agent not in AGENTS:
        return False
    try:
        now = int(time.time())
        root = gp.local(tc.ROOT, ".agent-team")
        path = gp.local(root, f"availability-{agent}.json")
        data = team.read(path)
        return (data["state"] == "included" and type(data["until"]) is int
                and now < data["until"] <= now + 86400
                and team.availability(root, agent, now)["state"] == "included")
    except native_client.ERRORS:
        return False


def capacity(workers=4):
    """Reevaluar entre tandas. Nunca interrumpir un autor si baja la capacidad."""
    info = budget13._resources()
    disk = min(info["free_disk_mib"], shutil.disk_usage(tempfile.gettempdir()).free // 2**20)
    ram = info["free_ram_mib"]
    ceiling = perf14.PROFILES[govern15.automatic(info)]["workers"]
    if (info["cpu_percent"] or 0) >= 95:
        return 0
    return max(0, min(ceiling, workers, perf14.workers(), disk // 1024,
                      1 if ram is None else ram // 1536, info["cores"] or 1))


def options(args):
    enabled = args.orchestrator == "herdr"
    requested = (args.agents, args.auto_rotate, args.cross_review, args.session, args.workers,
                 args.opencode_model, args.share_design, args.promptblox_allowance)
    if not enabled:
        v.require(not any(requested), "Usa --orchestrator herdr para las opciones de agentes.")
        return None
    v.require(not args.native, "Elige Herdr o los turnos nativos directos.")
    agents = args.agents.split(",") if args.agents is not None else list(AGENTS)
    v.require(agents and len(agents) == len(set(agents)) and set(agents) <= set(AGENTS),
              "Indica agentes únicos separados por coma: claude,codex,antigravity,opencode.")
    session = args.session if args.session is not None else "roblox"
    v.require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", session), "Nombre de sesión inválido.")
    model = args.opencode_model
    if model is not None:
        v.require("opencode" in agents and re.fullmatch(r"opencode-go/[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}", model),
                  "Usa un modelo incluido de opencode-go/ con --opencode-model.")
    v.require(not args.share_design or (args.design and args.brief and not args.private),
              "Para --share-design se requiere un diseño público, --brief y modo no privado.")
    v.require(not args.promptblox_allowance or args.mode == "diversity",
              "PromptBlox solo está disponible con --diversity.")
    return dict(agents=agents, session=session, model=model, rotate=args.auto_rotate,
                review=args.cross_review, share=args.share_design, workers=args.workers or 4,
                promptblox=args.promptblox_allowance, blocked=[])


def roster(args, cfg):
    slots, _ = v.active_slots(args)
    agents = cfg["agents"]
    order = list(agents)
    if args.mode == "diversity":
        order += list(SERVICES)
    defaults = {key: order[i] if i < len(order) else agents[(i-len(order)) % len(agents)]
                for i, key in enumerate(slots)}
    overrides = {}
    allowed = set(agents) | {"local"}
    if args.mode == "diversity":
        allowed.update((*SERVICES, "rebirth"))
    for assignment in args.author:
        key, _, author = assignment.partition("=")
        v.require(key in slots and key not in overrides and author in allowed,
                  "Usa un agente habilitado o un servicio del modo de diversidad por plaza.")
        overrides[key] = author
    defaults.update(overrides)
    for service in (*SERVICES, "rebirth"):
        v.require(list(defaults.values()).count(service) <= 1, "Solo un encargo por servicio externo.")
    return defaults


def candidates(cfg, author, *, exclude=None):
    """La revisión jamás se devuelve al autor. Un servicio usa solo su cliente compatible."""
    pool = cfg["agents"]
    if exclude is not None:
        # Un revisor distinto por autor siempre que la cuota y la carga lo permitan.
        pivot = pool.index(exclude) + 1 if exclude in pool else 0
        ordered = [a for a in pool[pivot:] + pool[:pivot] if a != exclude]
    elif author in SERVICES:
        ordered = [a for a in pool if a == "codex" or (a == "claude" and author == "promptblox")]
    else:
        i = pool.index(author)
        ordered = pool[i:] + pool[:i]
    if not cfg["rotate"] and exclude is None:
        ordered = ordered[:1]
    return [a for a in ordered if a not in cfg["blocked"] and (a != "opencode" or cfg["model"])]


def allow(plan, job, agent, *, review=False):
    """Revalidar los límites locales antes de abrir un espacio y antes de entregar la orden."""
    v.require(env_safe() and declared(agent), "Cuota o entorno de suscripción sin verificar.")
    gp.require(tc.ROOT)
    privacy19.agent(tc.ROOT, "", workspace=True)
    opts = SimpleNamespace(included=True, client=agent, allowance=plan["herdr"]["promptblox"])
    authors23._authorize(plan, dict(author=agent), opts)
    if not review and job["author"] in SERVICES:
        authors23._authorize(plan, job, opts)
    if agent in ("claude", "codex"):
        native_client.check(agent)
    else:
        native_client.executable("agy" if agent == "antigravity" else "opencode")
