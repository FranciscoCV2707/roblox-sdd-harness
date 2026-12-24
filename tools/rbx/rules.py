"""Ejecuta con Lune las reglas compartidas por las plantillas jugables."""
from . import gameplan as gp, quality, toolchain as tc

GAMES = ("cooperativo", "obby", "creativo")


def required(game):
    if game not in GAMES:
        raise ValueError("Juego no registrado.")
    plan = gp.validate(gp.read(gp.local(tc.ROOT, "examples/plans/" + game + ".json")))
    return [key for row, f in zip(gp.rows(plan), plan["features"])
            for _, key, case in gp.cases(row, f) if case["mode"] == "luau"]


def check(game):
    expected = required(game)
    path = gp.local(tc.ROOT, "tools/playable/" + game + "/Specs.luau")
    result = quality.parse_tap(tc.run("lune", "run", str(path), capture=True), expected)
    if sorted(expected) != result:
        raise ValueError("Los casos no corresponden al plan del ejemplo.")
    return result


def run(args):
    print(gp.encode({name: check(name) for name in (GAMES if not args.game else [args.game])}))


def parser(sub):
    p = sub.add_parser("rules", help="Verificar las mecánicas de las tres plantillas con Lune")
    p.add_argument("--game", choices=GAMES)
    p.set_defaults(handler=run)
