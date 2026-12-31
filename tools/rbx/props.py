"""Importación estricta de utilería estática de la biblioteca del proyecto."""
import re
import xml.etree.ElementTree as ET
from . import audioplan as ap, gameplan as gp, rights, toolchain as tc

CLASSES={"Model","Folder","Part","MeshPart","SurfaceAppearance","Texture","Decal"}


def inventory(raw, name):
    try:
        body=raw.decode("utf-8-sig")
        if "<!" in body or "<?" in body:
            raise ValueError("Exporta XML simple sin instrucciones ni entidades.")
        root=ET.fromstring(body)
    except (UnicodeDecodeError,ET.ParseError) as e:
        raise ValueError("Modelo XML inválido.") from e
    nodes=list(root.iter("Item"))
    if (root.tag!="roblox" or len(root.findall("Item"))!=1 or not nodes or len(nodes)>256
            or nodes[0].get("class")!="Model" or any(n.get("class") not in CLASSES for n in nodes)
            or not any(n.get("class") in ("Part","MeshPart") for n in nodes)):
        raise ValueError("Elige un solo modelo estático de hasta 256 instancias, sin scripts.")
    data={name:{"sha256":tc.sha(raw)}}
    for n in root.iter():
        # Studio guarda siempre la colisión de un MeshPart como SharedString.
        if (n.tag=="ProtectedString" or n.get("name") in ("Source","LinkedSource")
                or n.tag=="SharedString" and n.get("name") not in (None,"PhysicalConfigData")):
            raise ValueError("Propiedad no admitida en utilería.")
        if n.tag in ("url","uri") or n.get("name") in ("MeshId","TextureID","Texture","MeshContent","TextureContent"):
            value=(n.text or "").strip()
            if value:
                if not re.fullmatch("rbxassetid://[1-9][0-9]{0,19}",value):
                    raise ValueError("Usa referencias de activos Roblox explícitas.")
                data[value]=dict(sha256=tc.sha(value.encode()))
    return data


def read(spec):
    name=spec["prop"]
    if not re.fullmatch(r"assets/[a-z][a-z0-9_-]{0,39}\.rbxmx",name):
        raise ValueError("Usa assets/nombre.rbxmx con un modelo revisado.")
    raw=ap.local_file(name,".rbxmx",2_000_000).read_bytes()
    found=inventory(raw,name)
    registry=gp.read(ap.local_file(rights.REGISTRY))
    if not rights.text(registry.get("reviewed_by")):
        raise ValueError("Falta responsable de la revisión del modelo.")
    credits=[]
    for key,row in found.items():
        card=registry["assets"].get(key)
        reason=rights.check_row(key,card,row,found)
        if reason or (card.get("license")=="CreatorStore" and card.get("experience")!=spec["id"]):
            raise ValueError("Revisa "+key+" · "+(reason or "experiencia distinta"))
        credits.append(" · ".join([key,card["author"],card["license"],card.get("credit") or card["source"]]))
    return raw,dict(sha256=tc.sha(raw),credits=credits,assets=sorted(found),registry=gp.digest(registry))


def install(spec,out):
    raw,record=read(spec)
    tc.write(out/"src/server/ArtMount.luau", gp.local(tc.ROOT,"tools/studio/ArtMount.luau").read_bytes())
    tc.write(out/"models/Exhibit.rbxmx",raw)
    path=out/"default.project.json"
    project=gp.read(path)
    project["tree"]["ServerStorage"]={"$className":"ServerStorage","Exhibit":{"$path":"models/Exhibit.rbxmx"}}
    ap.save(path,project)
    script=out/"src/server/Art.luau"
    marker='world:SetAttribute("SceneryParts", #group:GetChildren())'
    text=script.read_text(encoding="utf8")
    if text.count(marker)!=1:
        raise ValueError("Revisa el montaje de la escenografía.")
    code="""local mount = require(script.Parent.ArtMount)
    local prop = game:GetService("ServerStorage"):WaitForChild("Exhibit") :: Model
    local base = Instance.new("Part")
    base.Name = "Showcase"
    base.Size, base.Position = Vector3.new(6, 1, 6), Vector3.new(-8, 0.5, 9)
    base.Anchored, base.CanCollide, base.Color = true, false, shade
    base.Parent = group
    mount.mount(base, prop, 5)
    """
    tc.write(script, text.replace(marker,code+marker).encode())
    return record
