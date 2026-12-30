"""Mesa de trabajo autocontenida. El diseño se trata como datos incluso dentro del HTML."""
from pathlib import Path
import base64
import json

from . import uiicons, uiqa, uispec


def render(spec, report, *, mark=None):
    name = "ui-workbench.html" if spec["schema"] == 2 else "ui-preview.html"
    template = Path(__file__).with_name(name).read_text(encoding="utf8")
    names = {i["icon"] for screen in spec["screens"] for i in screen["items"] if "icon" in i}
    icons = {k: base64.b64encode(uiicons.png(k, "#FFFFFF", 48)).decode() for k in sorted(names)}
    if "forgeIcons" in spec:
        from . import forgeui, forgevision
        for key, path in forgeui.resolve(spec).items():
            icons[key] = base64.b64encode(forgevision.preview(path)).decode()
    payload = dict(spec=spec, devices=uiqa.DEVICES, themes=uispec.THEMES, icons=icons,
                   report={k: report[k] for k in ("contrast", "issues", "warnings")})
    if spec["schema"] == 2:
        from . import look26, uidirection
        payload["presets"] = {k: dict(style=uidirection.tokens(k), theme=v[0], mark=look26.MARKS[k])
                              for k, v in uidirection.FAMILIES.items()}
        if mark is not None:
            payload["presets"][spec["style"]["family"]]["mark"] = mark
    data = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return template.replace("@PAYLOAD@", data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))
