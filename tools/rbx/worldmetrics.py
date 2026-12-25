"""Analítica de juego opcional en servidor y análisis de cohortes agregadas sin credenciales."""
from . import audioplan as ap, gameplan as gp, toolchain as tc

FIELDS = {"players", "payers", "sessions", "minutes", "earned_robux", "d1", "d7", "funnel", "granted", "spent"}


def install(spec, out):
    if not spec["analytics"]:
        return dict(enabled=False)
    server = out/"src/server"
    source = gp.local(server, "Main.server.luau")
    text = source.read_text(encoding="utf-8")
    # Una sola escritura de materiales del equipo. Cada jugador ve el recorrido de su sesión.
    for needle, insert in [
            ("local Hooks = require(script.Parent.Hooks)", "\nlocal Metrics = require(script.Parent.Metrics)"),
            ("session.ready = true", "\n\tMetrics.join(player)"),
            ("local finished = s.index ~= index", "\n\tif finished then\n"
             "\t\tMetrics.items(player, index, goal.cost, goal.grant, s.inventory)\n\tend"),
            ("if finished then\n\t\t\t\tpark(peer)", "\n\t\t\t\tMetrics.goal(member, index, #config.goals)")]:
        if text.count(needle) != 1:
            raise ValueError("Revisa los puntos de instrumentación de Main.")
        text = text.replace(needle, needle+insert)
    tc.write(gp.local(server, "Metrics.luau"), gp.local(tc.ROOT, "tools/production/Metrics.luau").read_bytes())
    tc.write(source, text.encode())
    return dict(enabled=True, studio="counters", funnel_steps=min(len(spec["goals"]), 9)+1,
                currency="Materials", live_verified=False)


def count(n):
    if type(n) is not int or not 0 <= n <= 10**12:
        raise ValueError("Usa cantidades enteras agregadas entre 0 y un billón.")
    return n


def percent(a, b):
    if count(a) > count(b):
        raise ValueError("El subconjunto excede el grupo de referencia.")
    return round(100*a/b, 2) if b else None


def analyze(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("Se esperaban solo los agregados de examples/metrics/session.json.")
    active, sessions, minutes, robux = [count(data[k]) for k in ("players", "sessions", "minutes", "earned_robux")]
    if active > sessions or (not active and (sessions or minutes or robux)):
        raise ValueError("El número de sesiones, jugadores o ingresos no concuerda.")
    conversion = percent(data["payers"], active)
    cohorts = {}
    for key in ("d1", "d7"):
        c = data[key]
        if not isinstance(c, dict) or set(c) != {"eligible", "returned"}:
            raise ValueError("Cada cohorte usa eligible y returned.")
        cohorts[key] = percent(c["returned"], c["eligible"])
    funnel = data["funnel"]
    if not isinstance(funnel, list) or not 2 <= len(funnel) <= 10:
        raise ValueError("El embudo debe contener de 2 a 10 recuentos.")
    drops = [dict(step=i, lost=count(a)-count(b), continued_pct=percent(b, a))
             for i, (a,b) in enumerate(zip(funnel, funnel[1:]), 2)]
    gap = max(drops, key=lambda d:d["lost"])
    next_test = ("Revisa la transición al paso " + str(gap["step"]) +
                 " y compara dos variantes con el mismo objetivo.") if gap["lost"] else None
    return dict(players=active, payer_pct=conversion, retention_pct=cohorts, funnel=drops,
                minutes_per_session=round(minutes/sessions, 2) if sessions else None,
                completion_pct=percent(funnel[-1], funnel[0]), earned_robux=robux,
                robux_per_active=round(robux/active, 3) if active else None,
                materials_net=count(data["granted"])-count(data["spent"]), next_experiment=next_test,
                source="user_aggregates", sent=False, prices_changed=False)


def register(cmds):
    cmd = cmds.add_parser("metrics", help="Comparar retención, avance y economía de una cohorte agregada")
    cmd.add_argument("--report", required=True)


def run(args):
    return analyze(gp.read(ap.local_file(args.report)))
