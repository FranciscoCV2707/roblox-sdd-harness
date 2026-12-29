"""Fichas españolas con repositorio, revisión y licencia fijados en el índice."""
import json

from . import toolchain as tc

PINS = {
    "index.json": "fe4a7f4b9d8286d56416abebfc60ad009a3020f85b66f17982d8612a2e5b3fe4",
    "NOTICE.md": "2a08fb1fb3e2b45977992576c7cb5b03aedd07be624cffa203645e2029d1b59c",
}


def file(root, filename):
    folder = root / "skills/guides21"
    path = folder / filename
    if path.parent != folder or path.resolve() != path or not path.is_file():
        raise ValueError(f"Ruta de ficha no permitida o ausente: {filename}")
    return path


def checked(root, filename):
    with file(root, filename).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or tc.sha(raw) != PINS[filename]:
        raise ValueError("Integridad de guías o licencias incorrecta en guides21/" + filename)
    return raw


def index(root=tc.ROOT):
    rows = json.loads(checked(root, "index.json"))
    for item in rows.values():
        item.update(license="MIT", collection="guides21",
                    reference="{source}/blob/{revision}/{upstream}".format(**item))
    return rows


def audit(root, names):
    checked(root, "NOTICE.md")
    if {p.name for p in (root / "skills/guides21").iterdir()} != set(PINS) | {n + ".md" for n in names}:
        raise ValueError("Revisa los archivos ausentes o sin registrar de guides21.")
