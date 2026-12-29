"""Tratamientos locales de luz y bienvenida. No dependen de servicios externos."""
import xml.etree.ElementTree as ET

from . import rebirthxml, toolchain as tc

PANEL = "EntradaVariantes"
WELCOME = """--!strict
local TweenService = game:GetService("TweenService")
local gui = script.Parent
local panel = gui:WaitForChild("Tarjeta") :: CanvasGroup
panel.GroupTransparency = 1
TweenService:Create(panel, TweenInfo.new(0.35), { GroupTransparency = 0 }):Play()
task.wait(3)
local finish = TweenService:Create(panel, TweenInfo.new(0.35), { GroupTransparency = 1 })
finish:Play()
finish.Completed:Wait()
gui:Destroy()
"""


def prop(item, kind, name, value):
    props = item.find("Properties")
    if props is None:
        props = ET.SubElement(item, "Properties")
    for old in list(props):
        if old.get("name") == name:
            props.remove(old)
    row = ET.SubElement(props, kind, name=name)
    if isinstance(value, dict):
        for key, part in value.items():
            ET.SubElement(row, key).text = str(part)
    else:
        row.text = str(value)


def color(rgb):
    return {k: v / 255 for k, v in zip("RGB", rgb)}


def rect(xs, xo, ys, yo):
    return dict(XS=xs, XO=xo, YS=ys, YO=yo)


def path_item(root, path):
    item = root
    for name in path.split("/"):
        found = [child for child in item.findall("Item") if rebirthxml._item(child)[1] == name]
        if len(found) != 1:
            raise ValueError("Ruta ausente o ambigua en el lugar.")
        item = found[0]
    return item


def image(raw, path, uri):
    root, _ = rebirthxml._tree(raw)
    item = path_item(root, path)
    if item.get("class") not in ("ImageLabel", "ImageButton"):
        raise ValueError("El destino debe ser un ImageLabel o ImageButton del XML.")
    props = item.find("Properties")
    for old in list(props):
        if old.get("name") == "ImageContent":
            props.remove(old)
    prop(item, "Content", "Image", {"url": uri})
    prop(item, "float", "ImageTransparency", 0)
    return ET.tostring(root, encoding="utf-8").replace(b"\r", b"&#13;")


def render(raw, variant, title):
    root, _ = rebirthxml._tree(raw)
    ids = {row.get("referent") for row in root.iter("Item")}

    def add(parent, kind, name):
        ref = "RBX" + tc.sha((kind + ":" + name).encode())[:32].upper()
        if ref in ids:
            raise ValueError("Ya existe un objeto del tratamiento. Usa la base original.")
        ids.add(ref)
        item = ET.SubElement(parent, "Item", {"class": kind, "referent": ref})
        prop(item, "string", "Name", name)
        return item

    def service(kind):
        rows = [it for it in root.findall("Item") if it.get("class") == kind or rebirthxml._item(it)[1] == kind]
        if not rows:
            return add(root, kind, kind)
        if len(rows) != 1 or rebirthxml._item(rows[0])[:2] != (kind, kind):
            raise ValueError("Servicio sin nombre estándar o duplicado · " + kind)
        return rows[0]

    brightness, sky, shade, position, panel, accent = {
        "b": (2.2, (155,133,114), (86,68,73), (.06,0), (45,25,22), (255,184,112)),
        "c": (2.8, (141,160,188), (59,77,96), (.78,0), (14,31,48), (106,236,203)),
        "d": (1.8, (179,148,203), (69,53,100), (.48,-28), (37,25,59), (216,188,255)),
        "e": (2.1, (154,185,171), (55,89,79), (.18,0), (18,47,42), (201,243,149)),
        "f": (2.6, (241,184,163), (108,83,88), (.66,0), (63,34,47), (255,200,176)),
    }[variant]
    light = service("Lighting")
    prop(light, "float", "Brightness", brightness)
    prop(light, "Color3", "OutdoorAmbient", color(sky))
    prop(light, "Color3", "Ambient", color(shade))
    gui = service("StarterGui")
    if any(rebirthxml._item(it)[1].casefold() == PANEL.casefold() for it in gui.findall("Item")):
        raise ValueError("StarterGui ya contiene la bienvenida de variantes.")
    overlay = add(gui, "ScreenGui", PANEL)
    prop(overlay, "bool", "ResetOnSpawn", "false")
    card = add(overlay, "CanvasGroup", "Tarjeta")
    prop(card, "UDim2", "Position", rect(.5, -142, *position))
    prop(card, "UDim2", "Size", rect(0, 284, 0, 56))
    prop(card, "Color3", "BackgroundColor3", color(panel))
    prop(card, "int", "BorderSizePixel", 0)
    prop(add(card, "UICorner", "Esquinas"), "UDim", "CornerRadius", dict(S=0, O=12))
    tag = add(card, "TextLabel", "Marca")
    prop(tag, "UDim2", "Position", rect(0, 10, 0, 10))
    prop(tag, "UDim2", "Size", rect(0, 36, 0, 36))
    prop(tag, "Color3", "BackgroundColor3", color(accent))
    prop(tag, "Color3", "TextColor3", color((17, 25, 36)))
    prop(tag, "string", "Text", title[:1].upper())
    prop(tag, "float", "TextSize", 24)
    icon = add(tag, "ImageLabel", "Icono")
    prop(icon, "UDim2", "Size", rect(1, 0, 1, 0))
    prop(icon, "float", "BackgroundTransparency", 1)
    prop(icon, "float", "ImageTransparency", 1)
    prop(icon, "int", "ZIndex", 2)
    name = add(card, "TextLabel", "Titulo")
    prop(name, "UDim2", "Position", rect(0, 57, 0, 11))
    prop(name, "UDim2", "Size", rect(1, -69, 0, 34))
    prop(name, "Color3", "TextColor3", color((255, 249, 240)))
    prop(name, "float", "BackgroundTransparency", 1)
    prop(name, "bool", "TextScaled", "true")
    prop(name, "string", "Text", title)
    prop(add(name, "UITextSizeConstraint", "Limite"), "int", "MaxTextSize", 21)
    prop(add(overlay, "LocalScript", "Mostrar"), "string", "Source", WELCOME)
    return ET.tostring(root, encoding="utf-8").replace(b"\r", b"&#13;")
