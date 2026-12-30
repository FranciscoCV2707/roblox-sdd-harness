"""Compara índices sin confiar en ellos y prepara fichas portátiles de la distribución."""
import json
from pathlib import Path
import re
import shutil

from . import discovery, gameplan, guides20, guides21, guides26, skill_router as router, toolchain as tc

DIRECTORIES = {
    "skills.sh": "https://skills.sh/",
    "skillselion": "https://skillselion.com/game-dev/roblox",
    "tessl": "https://tessl.io/registry",
    "skillsmp": "https://skillsmp.com/",
    "claudeskills": "https://claudeskills.info/",
    "mcpmarket": "https://mcpmarket.com/tools/skills",
    "claudemarketplaces": "https://claudemarketplaces.com/",
    "claudepluginhub": "https://www.claudepluginhub.com/",
    "skillsdirectory": "https://www.skillsdirectory.com/",
    "open-design": "https://open-design.ai/skills/",
    "github": "https://github.com/",
}
BASE_SHA = "11d6e1c9a9aab6b2db47cfc03dcfb2ba7e984b16ccd8b04c70f495ff175290d7"
LICENSES = {"Apache-2.0", "MIT", "MPL-2.0", "GPL-3.0-only", "BSD-3-Clause", "CC0-1.0", "ISC",
            "AGPL-3.0-only", "AGPL-3.0-or-later", "GPL-3.0-or-later", "BSD-2-Clause",
            "LGPL-3.0-only", "LGPL-3.0-or-later", "CC-BY-4.0", "CC-BY-SA-4.0"}


def _metadata(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 262144:
        raise ValueError("Usa un índice JSON local de hasta 256 KiB.")
    doc = gameplan.read(path)
    rows = doc.get("skills")
    origin = doc.get("directory")
    if origin not in DIRECTORIES or not isinstance(rows, list) or len(rows) > 512:
        raise ValueError("Comprueba el directorio y la lista de hasta 512 fichas.")
    for item in rows:
        if not isinstance(item, dict):
            raise ValueError("Se esperaba una ficha de metadatos.")
        repo, name = item.get("source"), item.get("skillId")
        if (not isinstance(repo, str) or not discovery._REPO.fullmatch(repo)
                or not isinstance(name, str) or not re.fullmatch(router.SLUG, name)):
            raise ValueError("Identificador de origen o skill no válido.")
        yield repo, name, origin, item.get("license"), item.get("revision")


def find(query, catalogs=(), public=(), root=tc.ROOT):
    """Un resultado por repo/skill. Nunca eleva una declaración al estado de guía local."""
    terms = set(router.normalize(query).split())
    if not terms or len(query) > 240 or len(catalogs) > 12:
        raise ValueError("Usa una consulta breve y hasta doce índices locales.")
    rows = {}
    for key, entry in router.catalog(root).items():
        if "upstream" not in entry:
            continue
        repo = entry["source"].removeprefix("https://github.com/")
        name = Path(entry["upstream"]).parent.name
        words = [key, repo, name, entry["description"], entry["topic"], *entry["strong"]]
        rows[repo.lower(), name] = dict(source=repo, skillId=name, local=key, via=["github"],
            license=entry["license"], revision=entry["revision"], url=entry["reference"],
            words=router.normalize(" ".join(words)), declared=[], revisions=[])

    def add(repo, name, origin, license_id=None, revision=None):
        item = rows.setdefault((repo.lower(), name), dict(
            source=repo, skillId=name, url="https://github.com/" + repo, local=None, via=[],
            license=None, revision=None, words=router.normalize(repo + " " + name), declared=[], revisions=[]))
        if origin not in item["via"]:
            item["via"].append(origin)
        if license_id is not None:
            if not isinstance(license_id, str) or license_id not in LICENSES:
                item["unrecognized_license"] = True
            elif license_id not in item["declared"]:
                item["declared"].append(license_id)
        if (isinstance(revision, str) and re.fullmatch("[a-f0-9]{40}", revision)
                and revision not in item["revisions"]):
            item["revisions"].append(revision)

    for path in catalogs:
        for data in _metadata(path):
            add(*data)
    for area in public:
        for candidate in area["candidates"]:
            add(candidate["source"], candidate["name"], "skills.sh")
    matches = []
    for row in rows.values():
        score = len(terms.intersection(row.pop("words").split()))
        if not score:
            continue
        reported = set(row["declared"])
        if row["license"]:
            reported.add(row["license"])
        if len(reported) > 1 or (reported and row.get("unrecognized_license")):
            state = "conflict"
        elif row["local"]:
            state = "pinned"
        else:
            state = "review" if reported else "unknown"
        row.update(score=score, license_status=state, auto_install=False,
                   other_revision=any(ref != row["revision"] for ref in row["revisions"]))
        matches.append(row)
    matches.sort(key=lambda r: (-r["score"], not r["local"], r["source"], r["skillId"]))
    return dict(matches=matches, directories=DIRECTORIES, installed=False,
                public_status={row["topic"]: row["status"] for row in public})


def pack(project, names, root=tc.ROOT):
    """Exporta solo textos de fábrica. No lee notas, referencias privadas ni tareas."""
    if (not re.fullmatch("[a-z][a-z0-9-]{0,22}[a-z0-9]", project) or "--" in project
            or not 1 <= len(names) <= router.MAX_SKILLS or len(set(names)) != len(names)):
        raise ValueError("Usa un alias de proyecto de 2 a 24 caracteres y de una a tres guías distintas.")
    rows = router.catalog(root)
    if tc.file_sha(root / "skills/catalog.json") != BASE_SHA:
        raise ValueError("Comprueba la integridad del catálogo de fábrica.")
    files, manifest = {}, []
    for name in names:
        entry = rows.get(name, {})
        if name not in router.TOPICS and "upstream" not in entry:
            raise ValueError("Solo se exportan guías de fábrica con procedencia conocida.")
        if entry.get("collection") == "guides21":
            files["MIT.md"] = guides21.checked(root, "NOTICE.md")
        elif entry.get("collection") == "guides26":
            files["UI-MIT.md"] = guides26.checked(root, "NOTICE.md")
        elif "upstream" in entry:
            for doc in ("NOTICE.md", "LICENSE.md"):
                files[doc] = guides20.checked(root, doc)
        slug = f"sdd-{project}-{name}"
        description = json.dumps(entry["description"], ensure_ascii=False)
        body = router.load_block(name, entry, root).split("\n", 1)[1]
        text = (f"---\nname: {slug}\ndescription: {description}\nenabled: false\n---\n\n"
                f"Objetivo del proyecto {project}. Usa solo las herramientas disponibles y autorizadas. "
                "Si una prueba requiere el harness local, indícala como pendiente hasta recibir el resultado.\n\n"
                f"{body}\n")
        path = slug + "/SKILL.md"
        files[path] = text.encode()
        manifest.append(dict(name=slug, file=path, sha256=tc.sha(files[path]), source=entry.get("reference"),
                             license=entry.get("license", "project"), enabled=False))
    report = dict(folder=f"build/assistant/sdd-{project}", skills=manifest, sent=False, installed=False,
                  notices={k: tc.sha(v) for k, v in files.items() if "/" not in k})
    dest = gameplan.local(root, report["folder"])
    dest.mkdir(parents=True)
    try:
        for path, raw in files.items():
            tc.write(dest / path, raw)
        tc.write(dest / "manifest.json", gameplan.encode(report).encode())
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return report


def run(args):
    if args.cmd == "skill-pack":
        result = pack(args.project, args.names)
    else:
        public = []
        if args.refresh:
            from . import skill_cli, skill_state
            public = skill_cli.search(router.TOPICS, args, skill_state.directory())
        result = find(args.query, args.catalog, public)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def register(sub):
    parser = sub.add_parser("skill-find", help="Comparar referencias y licencias por repositorio y nombre")
    parser.add_argument("query")
    parser.add_argument("--catalog", type=Path, action="append", default=[])
    network = parser.add_mutually_exclusive_group()
    network.add_argument("--refresh", action="store_true", help="Consultar metadatos de skills.sh")
    network.add_argument("--offline", action="store_true", help="Solo referencias locales (predeterminado)")
    parser.set_defaults(handler=run)
    parser = sub.add_parser("skill-pack", help="Preparar Markdown para Assistant sin modificar Studio")
    parser.add_argument("names", nargs="+")
    parser.add_argument("--project", required=True, help="Alias sin datos privados para las fichas")
    parser.set_defaults(handler=run)
