"""Referencias fijadas. El catálogo no descarga ni ejecuta contenido de terceros."""
from pathlib import Path
import json

from . import gameplan as gp, intent, privacy19, skill_router as router, toolchain as tc, variants16 as v

DIGEST = "70adc600b03db220b04f63bc630ddafcd1e8af83530086db730c768bf5b1be3a"


def index():
    raw = Path(__file__).with_name("catalog29.json").read_bytes().replace(b"\r\n", b"\n")
    v.require(tc.sha(raw) == DIGEST, "El índice local de referencias cambió.")
    return {item["id"]: item for item in json.loads(raw)}


def matches(row, ref):
    return (row and row.get("source") == "https://github.com/" + ref["repo"]
            and row.get("revision") == ref["revision"])


def freeze(names, budget):
    """Solo se usan fichas de texto seleccionadas, registradas a mano con skill-add."""
    names = names or []
    v.require(300 <= budget <= 4000 and len(names) == len(set(names)), "Revisa el presupuesto y las guías duplicadas.")
    if not names:
        return {}
    refs, catalog = index(), router.catalog()
    approved = {}
    for name in names:
        ref = refs.get(name)
        slug = "c29-" + name
        entry = catalog.get(slug)
        v.require(ref and matches(entry, ref), "Falta la ficha revisada o su versión fijada · " + slug)
        text = router.load_block(slug, entry)
        privacy19.check(tc.ROOT, text, template=True)
        v.require(router.tokens(text) <= budget, "La ficha supera --guide-budget · " + name)
        approved[slug] = dict(sha256=entry["sha256"], strong=entry["strong"],
                              revision=ref["revision"], source=entry["source"])
    return approved


def resolve(catalog, approved, row):
    if not approved:
        return []
    text = intent.scoped(router.normalize(row["name"]+" "+row["description"]))
    found = []
    for name, pinned in sorted(approved.items()):
        entry = catalog.get(name)
        v.require(entry and all(entry.get(k) == x for k, x in pinned.items()),
                  "Cambió una ficha seleccionada · " + name)
        if router.matches(entry["strong"], text):
            found.append(name)
    return found


def listing(query=""):
    local = router.catalog()
    items = []
    words = router.normalize(query).split()
    for name, ref in index().items():
        search = router.normalize(" ".join([name, ref["area"], ref["repo"]]))
        if not all(word in search for word in words):
            continue
        key = "c29-" + name
        items.append(dict(**ref, name=key, registered=bool(matches(local.get(key), ref)),
                          url=f"https://github.com/{ref['repo']}/tree/{ref['revision']}/"
                              + ("" if ref["path"] == "." else ref["path"])))
    return dict(count=len(items), repositories=len({r["repo"] for r in items}), items=items)


def cli(args):
    result = listing(args.query)
    if args.json:
        print(gp.encode(result), end="")
        return
    print("Referencias propuestas ·", result["count"], "· Repositorios ·", result["repositories"])
    for item in result["items"]:
        print("*" if item["priority"] else "-", item["id"], "·", item["area"], "·",
              "ficha registrada" if item["registered"] else "por revisar", "·", item["url"])


def register(cmds):
    p = cmds.add_parser("catalog", help="Consultar las 58 referencias locales sin instalarlas.")
    p.add_argument("--query", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(handler=cli)
