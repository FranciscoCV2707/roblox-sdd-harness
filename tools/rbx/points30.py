"""Lista maestra local. Cada caso propone una prueba, nunca certifica su resultado."""
import json
from pathlib import Path

from . import catalog29, toolchain as tc, variants16 as v

DIGEST = "dae6aedcc998c2c2ece0c70cd80d91c05675ba3b8499ca5d6e331765e254d7e2"
# Las citas cubren alcance, munición y daño. Faltan visión, energía y recuperación.
REVISAR = {"34.12", "34.21", "34.23"}


def index():
    """Expandir las 108 familias de requisitos sin descargar las fuentes."""
    raw = Path(__file__).with_name("points30.json").read_bytes().replace(b"\r\n", b"\n")
    v.require(tc.sha(raw) == DIGEST, "Cambió la lista maestra de requisitos.")
    refs = catalog29.index()
    rows = {}
    for group in json.loads(raw):
        for key, item in group.pop("puntos").items():
            ref = refs.get(item["skill"])
            reviewed = "parcial" if key in REVISAR else item["cobertura"]
            url = ""
            if ref:
                folder = "" if ref["path"] == "." else ref["path"] + "/"
                anchor = "#" + item["ancla"] if "ancla" in item else ""
                repo = ref.get("repo_actual", ref["repo"])
                url = f"https://github.com/{repo}/blob/{ref['revision']}/{folder}{item['archivo']}{anchor}"
                if not catalog29.allowed(ref):
                    reviewed = "sin skill"
            rows[key] = {**group, **item, "id": key, "cobertura_revisada": reviewed,
                         "url": url, "licencia": ref["licencia"] if ref else None,
                         "tema_sugerido": ref["tema_sugerido"] if ref else None}
    return rows
