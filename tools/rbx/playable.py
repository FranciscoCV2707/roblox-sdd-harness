"""Materializa tres ejemplos locales sin conceder aprobaciones ni cerrar tareas."""
import json
from pathlib import Path

from . import gameplan as gp, scaffold, toolchain as tc

# El nombre o los slugs no identifican una versión concreta de las reglas.
PLANS = {
    "4364a41cb6585f5ef70b0c0fccf0751f01ec7077a2321c837fb3c5ce00e6147e": "creativo",
    "f15963621577a8ba2a5019c0832ce1537502d10797177b11c64b30dd7f35b1d1": "cooperativo",
    "d956afdf01ef65977d59468b58eb89baee4099c320ba9bf06b70e91887b5f0ce": "obby",
}


def _source(root, name):
    return gp.local(root, "tools/playable/" + name).read_text(encoding="utf-8")


def _proposal(root):
    state = gp.dashboard(root)
    if not state["applied"] or state["gaps"] or state["digest"] not in PLANS:
        raise ValueError("Se requiere un plan original de examples/plans aplicado sin cambios.")
    game = PLANS[state["digest"]]
    data = gp.read(gp.local(root, gp.PLAN))
    if gp.digest(data) != state["digest"]:
        raise ValueError("El plan cambió, vuelve a revisar su huella.")
    before = scaffold.initial_files(data["name"])
    before.update(gp.generate(data, before))
    after = {file: _source(root, game + "/" + Path(file).name)
             for f in data["features"] for file in f["files"]}
    after["src/shared/UI.luau"] = _source(root, "UI.luau")
    after["src/server/World.luau"] = _source(root, "World.luau")
    after["src/server/Game.server.luau"] = (_source(root, "creativo/Game.server.luau")
                                            if game == "creativo" else "--!strict\n-- Ver el controlador del escenario.\n")
    tests = _source(root, game + "/Specs.luau").replace('require("./', 'require("../../src/server/')
    ids = [key for row, f in zip(gp.rows(data), data["features"])
           for _, key, c in gp.cases(row, f) if c["mode"] == "luau"]
    n = len(ids) + 1
    tail = scaffold.TESTS.removeprefix("--!strict\n").replace("ok 1 - BASE", f"ok {n} - BASE")
    after["tests/luau/run.luau"] = (tests.removesuffix(f'print("1..{n-1}")\n') + "\n"
                                    + tail.replace("1..1", f"1..{n}"))
    config = json.loads(before["rbx.json"])
    config["tests"].extend(ids)
    config["playable"] = game
    config["adapters"]["studio"] = "game"
    config["studio"]["play"] = data["completion"]
    after["rbx.json"] = gp.encode(config)
    report = dict(game=game, digest=state["digest"], files=sorted(after), approved=state["approved"],
                  studio="pending", tests=ids)
    return report, before, after


def prepare(root):
    return _proposal(Path(root).resolve())[0]


def install(root, digest):
    root = Path(root).resolve()
    with gp.exclusive(root):
        report, before, after = _proposal(root)
        if not report["approved"] or report["digest"] != digest:
            raise ValueError("Revisa y aprueba el plan antes de instalar la versión indicada.")
        # Solo la base intacta, sin sustituir trabajo, módulos adicionales ni pruebas locales.
        for folder in ("src", "tests/luau"):
            for path in gp.local(root, folder).rglob("*"):
                if path.is_symlink() or (path.is_file() and path.relative_to(root).as_posix() not in before):
                    raise ValueError(f"Usa un proyecto nuevo sin archivos adicionales · {path.name}")
        backups = {}
        for name in set(after) | {"src/client/Camera.client.luau", "src/shared/Spawn.luau",
                                  "default.project.json", "feature_list.json"}:
            path = gp.local(root, name)
            old = path.read_bytes() if path.exists() else None
            if (old.decode("utf-8").replace("\r\n", "\n") if old is not None else None) != before.get(name):
                raise ValueError(f"El archivo ya existe o cambió · {name}")
            backups[name] = old
        written = []
        try:
            for name, value in after.items():
                path = gp.local(root, name)
                if (path.read_bytes() if path.exists() else None) != backups[name]:
                    raise ValueError(f"El archivo cambió durante la instalación · {name}")
                tc.write(path, value.encode())
                written.append(name)
        except Exception:
            for name in reversed(written):
                path = gp.local(root, name)
                if path.read_bytes() == after[name].encode():
                    if backups[name] is None:
                        path.unlink()
                    else:
                        tc.write(path, backups[name])
            raise
    return report


def parser(sub):
    cmd = sub.add_parser("playable", help="Previsualizar o instalar las mecánicas de un plan de ejemplo")
    cmd.set_defaults(handler=run)
    cmd.add_argument("--apply", action="store_true")
    cmd.add_argument("--digest")
    cmd.add_argument("--json", action="store_true")


commands = parser


def run(args):
    if args.apply != bool(args.digest):
        raise ValueError("Para instalar combina --apply con --digest HUELLA.")
    report = install(tc.ROOT, args.digest) if args.apply else prepare(tc.ROOT)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(report["game"], "·", report["digest"])
        print(*report["files"], sep="\n")
        print("Instalado. Ejecuta verify y prueba el lugar en Studio." if args.apply else
              "Vista previa. El plan y su instalación requieren revisión del titular.")
