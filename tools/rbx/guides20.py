"""Procedencia de las fichas propias de Roblox. Ninguna operación de red."""
from __future__ import annotations

import json

from . import toolchain as tc

SOURCE = "https://github.com/gamedev-skills/awesome-gamedev-agent-skills"
REVISION = "07bce98d05ba2a91b191a1e5fc543d9ea53dc6d1"
PINS = {
    "index.json": "215c260949aeea6b450c79ac2354a719fb0996a8a134665feb827b99260459ec",
    "LICENSE.md": "6f82dcfeb95a1c0a0452180a3b16f21bf82111780018fed59d95a052b5b75f6c",
    "NOTICE.md": "2dcb65b1c5be24e5ba11e937f3996100f4e980d8cf8ac5b30ba1d70dae6c40f8",
}


def file(root, filename):
    path = root / "skills" / "guides20" / filename
    if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Ruta de ficha ausente o no permitida: {filename}")
    return path


def checked(root, filename):
    with file(root, filename).open("rb") as handle:
        data = handle.read(65537)
    if len(data) > 65536 or tc.sha(data) != PINS[filename]:
        raise ValueError(f"Integridad de guías especializadas incorrecta: {filename}")
    return data


def index(root=tc.ROOT):
    rows = json.loads(checked(root, "index.json"))
    for item in rows.values():
        item.update(license="Apache-2.0", source=SOURCE, revision=REVISION,
                    reference=f"{SOURCE}/blob/{REVISION}/{item['upstream']}")
    return rows


def audit(root, names):
    for document in ("LICENSE.md", "NOTICE.md"):
        checked(root, document)
    folder = root / "skills" / "guides20"
    if {p.name for p in folder.iterdir()} != set(PINS) | {n + ".md" for n in names}:
        raise ValueError("Hay fichas especializadas ausentes o sin registrar.")
