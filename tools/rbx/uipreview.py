"""Mesa de trabajo autocontenida. El diseño se trata como datos incluso dentro del HTML."""
from pathlib import Path
import base64
import json

from . import uiicons, uiqa, uispec


def render(spec, report):
    template = Path(__file__).with_name("ui-preview.html").read_text(encoding="utf8")
    names = {i["icon"] for screen in spec["screens"] for i in screen["items"] if "icon" in i}
    icons = {k: base64.b64encode(uiicons.png(k, "#FFFFFF", 48)).decode() for k in sorted(names)}
    data = json.dumps(dict(spec=spec, devices=uiqa.DEVICES, themes=uispec.THEMES, icons=icons,
                           report={k: report[k] for k in ("contrast", "issues", "warnings")}),
                      ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return template.replace("@PAYLOAD@", data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))
