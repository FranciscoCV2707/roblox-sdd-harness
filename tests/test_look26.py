"""Dirección local con PNG sintéticos y ejecución del cliente exportado en Lune sin Studio."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import (look26, toolchain as tc, ui, uiclient, uicompose, uidirection,
                       uipreview, uiproduction, uiqa, uispec)


def command(*args):
    parser = argparse.ArgumentParser()
    ui.parser(parser.add_subparsers())
    return parser.parse_args(["ui", *args])


def bundle(source):
    return json.loads(source.split('[=[', 1)[1].split(']=]', 1)[0])


class Look(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)

    def image(self, name, kind):
        dark, bright = b"\x14\x1a\x2a\xff", b"\xff\xc0\x38\xff"
        data = b"".join(bright if kind(x,y) else dark for y in range(48) for x in range(64))
        (tc.ROOT / name).write_bytes(pixels.png(64, 48, data))
        return name

    def test_reference_drives_design_preview_and_runtime_without_embedding_the_source(self):
        path = self.image("private-ref.png", lambda x,y: x < 13)
        args = command("compose", "cafe", "--family", "kitchen", "--reference", path)
        design, direction = uicompose.make(args, "cafe")
        info = direction["references"][0]["analysis"]
        self.assertEqual(info["dominant"], "#141A2A")
        self.assertEqual(info["highlight"], "#FFC038")
        self.assertEqual(info["regions"]["left"], 1)
        self.assertEqual(info["samples"], 64*48)
        self.assertEqual(design["style"]["density"], "roomy")
        self.assertEqual(design["screens"][0]["layout"], "rail")
        self.assertEqual(design["theme"], direction["referenceTheme"])
        self.assertEqual(design["theme"]["accent"], info["highlight"])
        audit = uiqa.audit(design)
        self.assertTrue(audit["passed"])
        preview, client = uipreview.render(design, audit), uiclient.render(design)
        for source in (preview, client):
            self.assertNotIn(path, source)
            self.assertIn("#FFC038", source)
        self.assertEqual(bundle(client)["spec"], design)
        self.assertFalse(direction["approved"] or direction["sent"])
        self.assertEqual(direction["references"][0]["rights"], "pending")

    def test_explicit_choices_win_and_existing_ids_recompose_without_editing_source(self):
        path = self.image("menu.png", lambda x,y: y > 36)
        args = command("compose", "base", "--family", "sport", "--reference", path,
                       "--theme", "laguna", "--layout", "menu=panel")
        direction = uicompose.create(args)["direction"]
        self.assertEqual(direction["preferredLayout"], "dialogue")
        original = ui.read("base")
        self.assertEqual(original["theme"], uispec.THEMES["laguna"])
        self.assertEqual(original["screens"][0]["layout"], "panel")
        updated, _ = uiproduction.source(command("production", "base", "--reference", path))
        self.assertEqual(updated["screens"][0]["layout"], "dialogue")
        self.assertEqual(updated["style"]["family"], "sport")
        self.assertEqual(uicompose.contract(original), uicompose.contract(updated))
        self.assertEqual(original, ui.read("base"))

    def test_density_multi_image_weight_and_transparency(self):
        edge = self.image("edge.png", lambda x,y: (x+y) % 2)
        d = uidirection.direction(references=[edge])
        self.assertEqual(d["style"]["density"], "compact")
        self.assertEqual(d["references"][0]["analysis"]["edges"], 1)
        self.assertEqual(d["preferredLayout"], "grid")
        opaque = b"\xfb\xf1\xde\xff"
        blank = b"\xff\x00\x00\x00"
        path = tc.ROOT/"light.png"
        path.write_bytes(pixels.png(10, 8, (opaque*3 + blank*7)*8))
        a = look26.analyze(path)
        self.assertEqual(a["dominant"], "#FBF1DE")
        self.assertEqual(a["coverage"], .3)
        other = uidirection.direction(references=[edge, "light.png"])
        self.assertNotEqual(d["referenceTheme"], other["referenceTheme"])
        path.write_bytes(pixels.png(3, 3, blank*9))
        with self.assertRaises(ValueError):
            look26.analyze(path)
        path.write_bytes(path.read_bytes()[:-6])
        with self.assertRaises(ValueError):
            look26.analyze(path)

    def test_every_family_has_a_distinct_mark_and_safe_palette(self):
        prompts = ("Linux", "Tycoon", "Restaurante", "Fantasía", "Naves", "Terror", "Carreras", "Retro", "Puzzle")
        families, marks, themes = set(), set(), set()
        for prompt in prompts:
            args = command("compose", "vista", "--prompt", prompt)
            spec, direction = uicompose.make(args, "vista")
            self.assertTrue(uiqa.audit(spec)["passed"])
            html = uipreview.render(spec, uiqa.audit(spec))
            payload = json.loads(html.split('type="application/json">')[1].split('</script>')[0])
            family = direction["family"]
            mark = payload["presets"][family]["mark"]
            self.assertEqual(mark, bundle(uiclient.render(spec))["mark"])
            families.add(family)
            marks.add(json.dumps(mark))
            themes.add(direction["theme"])
        self.assertEqual(families, set(uidirection.FAMILIES))
        self.assertEqual(len(marks), len(families))
        self.assertEqual(len(themes), len(families))


@unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
class Fit(unittest.TestCase):
    def test_luau_hud_budget_action_first_and_touch_reflow(self):
        try:
            from test_uiclient2 import SIMULATION, FIXTURE
        except ModuleNotFoundError:
            from tests.test_uiclient2 import SIMULATION, FIXTURE
        initial = uispec.generate("control", "Mercado", screens=["menu", "hud", "inventory", "settings"])
        viewports = ", ".join(f"{{{w-dx}, {h-dy}}}" for w,h,dx,dy in uiqa.DEVICES.values())
        with TemporaryDirectory() as temp:
            for family, layout in [("kitchen", "hud"), ("tycoon", "hotbar"), ("terminal", "rail")]:
                layout_spec = uicompose.arrange(initial, uidirection.direction(family=family),
                                                layouts={"menu":"split", "hud":layout})
                code = SIMULATION + FIXTURE + "\nlocal function start()\n" + uiclient.render(layout_spec)
                checks = CHECKS.replace("@VIEWPORTS@",viewports)
                path = Path(temp) / "test.luau"
                path.write_text(code + "\nend\n" + checks, encoding="utf8")
                result = subprocess.run([tc.need("lune"), "run", path.name], cwd=temp,
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr[-1200:])
                self.assertIn(b"REFLOW OK", result.stdout)


CHECKS = """
total=24
gui.ReducedMotionEnabled=true
input.PreferredInput=Enum.PreferredInput.Touch
start()
local ui=host:FindFirstChild("HarnessUI_control")
local nav=ui:FindFirstChild("Navigate")
local shade=ui:FindFirstChild("Backdrop")
local panel=shade:FindFirstChild("Panel")
local scroll=panel:FindFirstChild("Content")
local items=scroll:FindFirstChild("Items")
local detail=scroll:FindFirstChild("Detail")
for _,bounds in {@VIEWPORTS@} do
    local w,h=bounds[1],bounds[2]
    shade.AbsoluteSize=Vector2.new(w,h)
    shade.signals.AbsoluteSize:Fire()
    nav:Fire("menu")
    assert(scroll:FindFirstChild("Brand").Visible == (w>=480 and h>=400))
    if w<480 then
        assert(detail:FindFirstChild("Artwork").Size.X.Offset==36)
    end
    nav:Fire("hud")
    local width,height=panel.Size.X.Offset,panel.Size.Y.Offset
    assert(width*height<=w*h*.2 and height>=44)
    local first=items:FindFirstChild("return")
    assert(first.Position.Y.Offset == 0 and first.Size.Y.Offset>=44)
    if w==320 then
        local left=items:FindFirstChild("health")
        local right=items:FindFirstChild("energy")
        assert(left.Position.Y.Offset >= first.Size.Y.Offset)
        assert(left.Position.Y.Offset == right.Position.Y.Offset)
        assert(left.Position.X.Offset + left.Size.X.Offset < right.Position.X.Offset)
        assert(panel.AnchorPoint.Y==0)
    end
    first.Activated:Fire()
    assert(ui.Screen=="menu")
end
print("REFLOW OK")
"""
