"""Exporta variables editables, paleta y un atlas de los iconos que realmente se usan."""
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from . import art, gameplan as gp, toolchain as tc, uiicons, uispec


def attributes(spec):
    if uispec.validate(spec)["schema"] != 2:
        raise ValueError("Crea una copia versión 2 mediante ui compose NUEVO --source ORIGINAL.")
    colors = {"UI_"+k: {"Color3":[v/255 for v in uiicons.rgb(c)]} for k,c in spec["theme"].items()}
    colors.update({"UI_"+k:v for k,v in spec["style"].items()})
    return colors


def sheet(spec, target, studio):
    tokens = attributes(spec)
    project = target/"theme.project.json"
    art.save(project, {"name":"UI_"+spec["id"], "tree":{"$className":"StyleSheet","$attributes":tokens}})
    if studio:
        output = target/"theme.rbxmx"
        tc.run("rojo","build",str(project),"-o",str(output),capture=True)
        contents = ET.parse(output).getroot()
        item = contents.find("Item")
        if (item is None or item.get("class")!="StyleSheet" or len(list(contents.iter("Item"))) != 1
                or not item.findtext("Properties/BinaryString[@name='AttributesSerialize']")):
            raise ValueError("Rojo no conservó los atributos de StyleSheet.")
    return len(tokens)


def export(spec, studio=False):
    from . import ui
    attributes(spec)
    base = art.local("build/ui/icons")
    base.mkdir(parents=True,exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base,prefix="kit-"))
    count = sheet(spec,dest,studio)
    theme = spec["theme"]
    pressed = bytes((x+y)//2 for x,y in zip(uiicons.rgb(theme["accent"]),uiicons.rgb(theme["panel"])))
    palette = dict(normal=theme["accent"],hover=theme["text"],pressed="#"+pressed.hex(),disabled=theme["muted"])
    icons = sorted({row["icon"] for page in spec["screens"] for row in page["items"] if "icon" in row})
    report = dict(output=ui.relative(dest),digest=gp.digest(spec),tokens=count,icons=icons,
                  style=spec["style"],theme=theme,states=palette,rights="pending",
                  source="harness/uiicons",approved=False,published=False)
    if studio:
        report["sheet"] = ui.relative(dest/"theme.rbxmx")
    if icons:
        atlas,files = uiicons.compile_atlas(icons,64,spec["style"]["family"]=="arcade",palette,{})
        for name,data in files.items():
            tc.write(dest/name,data)
        art.save(dest/"atlas.json",atlas)
        report.update(entries=len(atlas["entries"]),atlas=ui.relative(dest/"atlas.png"))
        uiicons.verify(ui.relative(dest))
    report["sha256"] = {p.name:art.fingerprint(p) for p in sorted(dest.iterdir())}
    art.save(dest/"kit.json",report)
    return report
