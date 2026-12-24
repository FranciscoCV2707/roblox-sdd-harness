"""Comprueba el código Luau generado con Lune. No suplanta capturas ni permisos de Studio."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.rbx import toolchain as tc, uiclient, uispec

try:
    from test_uiclient import SIMULATION
except ModuleNotFoundError:
    from tests.test_uiclient import SIMULATION


FORMS = ("panel", "hud", "grid", "split", "radial", "rail", "track", "map", "dialogue", "tree", "carousel", "hotbar")


def example():
    spec = uispec.generate("expedicion", "Ruta y refugio", screens=uispec.PAGES)
    spec.update(schema=2, style=dict(family="journal", font="Antique", radius=8, gap=10, stroke=2,
                                     motion=0, density="regular"))
    for i, screen in enumerate(spec["screens"]):
        screen["layout"] = FORMS[i]
        screen["items"] = [
            dict(id="next", kind="button", text="Avanzar", to=spec["screens"][(i+1) % len(FORMS)]["id"]),
            dict(id="inspect", kind="button", text="Inspeccionar", icon="map", action="inspect-map"),
            dict(id="progress", kind="meter", text="Progreso", value=0.78),
            dict(id="pin", kind="toggle", text="Fijar", value=False, action="mark"),
        ] + [dict(id=f"offer-{k}", kind="button", text="Herramienta " + "x" * (k+5), action="pick")
             for k in range(20)]
    return spec


class ClientLayouts(unittest.TestCase):
    def test_controls_cannot_change_authority(self):
        data = example()
        data["screens"][3]["title"] = 'x ]=] require(123) ◇ 👋'
        client = uiclient.render(data)
        self.assertEqual(client.count("]=]"), 1)
        for forbidden in ("require(", "MarketplaceService", "FireServer", "RemoteEvent", "loadstring", "rbxassetid:"):
            self.assertNotIn(forbidden, client)

    def test_generated_layouts_in_lune(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        code = SIMULATION + FIXTURE + "\nlocal function start()\n" + uiclient.render(example()) + "\nend\n" + VERIFY
        with tempfile.TemporaryDirectory(prefix="Interfaz adaptable ") as tmp:
            path = Path(tmp) / "client.luau"
            path.write_text(code, encoding="utf8")
            result = subprocess.run([tc.need("lune"), "run", path.name], cwd=tmp, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1600:])
            self.assertIn(b"LAYOUT OK", result.stdout)


FIXTURE = """
local new = Instance.new
Instance.new = function(class)
    local item = new(class)
    function item:IsA(test) return class == test end
    item.MouseEnter=signal()
    return item
end
local total
local decode=services.HttpService.JSONDecode
local model
services.HttpService.JSONDecode=function(self,data)
    local bundle=decode(self,data)
    model=bundle.spec
    for _,screen in model.screens do
        while #screen.items>total do table.remove(screen.items) end
    end
    return bundle
end
services.TextService.GetTextSize=function(_,text,size,font,bounds)
    return Vector2.new(#text*size*0.6,size*math.ceil(#text*size*0.6/math.max(bounds.X,1)))
end
"""


VERIFY = """
local function fit(rect, others, w,h)
    local x, y, right, bottom = table.unpack(rect)
    assert(x>=0 and y>=0 and right<=w and bottom<=h, "Control fuera del lienzo")
    for _, prior in others do
        assert(math.max(x,prior[1])>=math.min(right,prior[3]) or
               math.max(y,prior[2])>=math.min(bottom,prior[4]),"Solapamiento")
    end
    table.insert(others,rect)
end

for _,count in {1,2,3,4,5,6,7,8,12,24} do
    total=count
    host=Instance.new("PlayerGui")
    gui.SelectedObject=nil
    start()
    local ui=host:FindFirstChild("HarnessUI_expedicion")
    local shade=ui:FindFirstChild("Backdrop")
    local panel=shade:FindFirstChild("Panel")
    local scroll=panel:FindFirstChild("Content")
    local group=scroll:FindFirstChild("Items")
    local detail=scroll:FindFirstChild("Detail")
    local nav=ui:FindFirstChild("Navigate")
    local n=0
    for _,page in model.screens do
        nav:Fire(page.id)
        for _,size in {{320,504},{390,752},{752,330},{768,956},{1366,704},{1760,972}} do
            shade.AbsoluteSize=Vector2.new(size[1],size[2])
            shade.signals.AbsoluteSize:Fire()
            local rects={}
            local w,h=panel.Size.X.Offset,scroll.CanvasSize.Y.Offset
            assert(w<=size[1]-24 and panel.Size.Y.Offset<=size[2]-24)
            if detail.Visible then
                local x,y=detail.Position.X.Offset,detail.Position.Y.Offset
                fit({x,y,x+detail.Size.X.Offset,y+detail.Size.Y.Offset},rects,w,h)
            end
            for _,item in page.items do
                local row=group:FindFirstChild(item.id)
                local x=group.Position.X.Offset+row.Position.X.Offset
                local y=group.Position.Y.Offset+row.Position.Y.Offset
                assert(row.Size.X.Offset>=44 and row.Size.Y.Offset>=44)
                fit({x,y,x+row.Size.X.Offset,y+row.Size.Y.Offset},rects,w,h)
            end
        end
        if count>=2 then
            group:FindFirstChild("inspect").MouseEnter:Fire()
            assert(detail:FindFirstChild("Caption").Text=="Inspeccionar")
            group:FindFirstChild("inspect").Activated:Fire()
            n+=1
            assert(ui.LastInput=="inspect" and ui.LastActionId=="inspect-map" and ui.InputCount==n)
        end
        group:FindFirstChild("next").Activated:Fire()
        n+=1
        assert(ui.Screen==page.items[1].to and ui.LastInput=="next" and ui.LastActionId=="" and ui.InputCount==n)
    end
    ui.Destroying:Fire()
end
print("LAYOUT OK")
"""
