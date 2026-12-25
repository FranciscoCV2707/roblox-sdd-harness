"""Biblioteca local de fuentes fijadas. Las propuestas se aíslan del código ejecutable."""
from pathlib import Path
import re
from . import audioplan as ap, gameplan as gp, toolchain as tc, workflow
from ..oss import selector

ROOT = Path(__file__).resolve().parents[1]/"oss"


def catalog():
    data = gp.read(gp.local(ROOT, "catalogo.json"))
    lock = gp.read(gp.local(ROOT, "sources.lock.json"))
    seen = set()
    for row in data["herramientas"]:
        repo = row["repo"].removeprefix("https://github.com/")
        if not re.fullmatch(r"[\w-]+/[\w.-]+", repo) or repo not in lock or repo in seen:
            raise ValueError("Origen duplicado o desconocido.")
        seen.add(repo)
        rec = lock[repo]
        file = repo.replace("/", "--")+".txt"
        prefix = f"https://github.com/{repo}/blob/{row['commit']}/"
        if (not re.fullmatch("[a-f0-9]{40}", row["commit"]) or row["commit"] != rec["commit"]
                or row["licencia"] != rec["license"] or rec["license"] not in ("MIT", "MPL-2.0")
                or rec["notice"] != file or row["licencia_url"] != prefix+rec["path"]
                or not row["fuente"].startswith(prefix)
                or tc.sha(gp.local(ROOT,"notices/"+file).read_bytes()) != rec["sha256"]):
            raise ValueError("Revisión o licencia alterada · "+repo)
        w = rec.get("wally")
        if w and (not re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+", w["name"]) or w["realm"] != "shared"
                  or not re.fullmatch(r"\d+\.\d+\.\d+", w["version"])):
            raise ValueError("Metadatos Wally inválidos.")
        row["origen"] = rec
    if seen != set(lock) or not seen:
        raise ValueError("Los catálogos de origen y de selección difieren.")
    return data


def select(text, kind=None, mit=False, limit=3):
    return selector.seleccionar(catalog(), text, kind, mit, limit)


def packet(rows):
    if not rows:
        raise ValueError("Sin coincidencias. No se creó un paquete vacío.")
    entries = [{k:r[k] for k in ("nombre", "repo", "origen", "tipo", "integracion", "prueba")} for r in rows]
    name = "proposal-"+gp.digest(entries)[:16]

    def write(out):
        packages = {}
        for r in entries:
            source = r["origen"]
            rel = "notices/"+source["notice"]
            body = gp.local(ROOT, rel).read_bytes()
            if tc.sha(body) != source["sha256"]:
                raise ValueError("El aviso cambió.")
            tc.write(out/rel, body)
            w = source.get("wally")
            if w and r["tipo"] == "juego":
                alias = re.sub("[^a-zA-Z0-9]", "", r["nombre"])
                if not re.fullmatch("[A-Za-z][A-Za-z0-9]*", alias) or alias in packages:
                    raise ValueError("Revisa los nombres de paquetes.")
                packages[alias] = w["name"] + "@=" + w["version"]
        ap.save(out/"candidates.json", dict(candidates=entries, transitive="pending", installed=False,
                                             third_party_assets="pending", commercial_approved=False))
        if packages:
            lines = ['[package]', 'name = "local/review"', 'version = "0.0.1"', 'realm = "shared"',
                     'registry = "https://github.com/UpliftGames/wally-index"', '', '[dependencies]']
            lines += [f'{key} = "{v}"' for key, v in sorted(packages.items())]
            tc.write(out/"wally.toml", ("\n".join(lines)+"\n").encode())
        return dict(packages=packages, count=len(rows), installed=False, commercial_approved=False)

    path, result, cached = workflow.stage(gp.local(tc.ROOT, "build/oss"), name, entries, write)
    return dict(result, directory=path.relative_to(tc.ROOT).as_posix(), cached=cached)


def register(sub):
    cmd = sub.add_parser("oss", help="Buscar bibliotecas y preparar un informe local de dependencias")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--query")
    mode.add_argument("--design")
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--audit", action="store_true")
    cmd.add_argument("--tipo", choices=("juego","desarrollo","guía","referencia"))
    cmd.add_argument("--solo-mit", action="store_true")
    cmd.add_argument("--limit", type=int, choices=range(1,21))
    cmd.add_argument("--bundle", action="store_true", help="Preparar licencias y propuestas para Wally")
    output = cmd.add_mutually_exclusive_group()
    output.add_argument("--brief", action="store_true")
    output.add_argument("--json", action="store_true")
    cmd.set_defaults(handler=run)


def run(args):
    if args.audit:
        rows = catalog()["herramientas"]
        print(gp.encode(dict(verified=len(rows), wally=sum("wally" in r["origen"] for r in rows),
                             installed=False, commercial_approved=False)))
        return
    text = args.query or ""
    if args.design:
        name = args.design.replace(chr(92), "/")
        ext = Path(name).suffix.lower()
        if ext not in (".md", ".json", ".markdown"):
            raise ValueError("Elige un diseño JSON o Markdown.")
        text = selector.leer_diseno(ap.local_file(name, ext, 1048576))
    if not args.list and not selector.normalizar(text):
        raise ValueError("Consulta sin palabras.")
    limit = args.limit or (20 if args.list else 3)
    rows = select(text, args.tipo, args.solo_mit, min(3,limit) if args.brief else limit)
    bundle = packet(rows) if args.bundle else None
    if args.json:
        print(gp.encode(dict(resultados=rows, paquete=bundle, installed=False)))
        return
    for row in rows:
        print(f"{row['nombre']} · {row['licencia']} · {row['area']} · {row['commit'][:12]}")
        if not args.brief:
            print(row["integracion"], row["prueba"], row["repo"]+"/tree/"+row["commit"], sep="\n")
    if not rows:
        print("Sin coincidencias.")
    if bundle:
        print(bundle["directory"])
