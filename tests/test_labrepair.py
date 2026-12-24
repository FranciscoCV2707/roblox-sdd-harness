"""Pruebas de corrección acotada. El doble de Studio jamás acredita una prueba real."""
import argparse
import base64
import copy
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import labrepair as m

MARKER = "Lab_" + "a"*32
SOURCES = {k:m.tc.sha(k.encode()) for k in ("Game","Rules","HUD","LabConfig")}


def response(data):
    return "LAB_DATA_" + json.dumps(data).encode().hex() + "_END"


class LocalStudio:
    argv = ["doble"]

    def __init__(self, rows, failure="", marker=MARKER, hashes=None):
        self.marker, self.hashes = marker, hashes or SOURCES
        self.rows = copy.deepcopy(rows)
        self.binding = m.tc.sha((MARKER+"/LabWorld/Targets/Start/N01/N02/N03").encode())
        self.failure = failure
        self.started = self.stopped = self.writes = 0
        self.codes = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def require_local_edit(self, session):
        if self.failure == "cloud" or session != "local" or self.started != self.stopped:
            raise ValueError("No es una copia local en edición.")

    def properties(self, name):
        if name == "execute_luau":
            return {"code":{}, "datamodel_type":{"enum":["Edit","Server","Client"]}}
        return {"studio_id":{}}

    def execute(self, session, code):
        self.require_local_edit(session)
        assert not any(word in code for word in ("Source =", "Destroy(", "LoadAsset", "Publish", "PROMPT_PRIVATE"))
        if code == m.labstudio._INSPECT:
            return response(self.hashes)
        assert self.marker in code
        if "local function readState()" not in code:
            return "WRONG" if self.failure == "other" else "CHECKED_" + self.marker
        self.codes.append(code)
        if self.failure == "script" or not all(v in code for v in self.hashes.values()):
            raise ValueError("Código modificado")
        if "local function apply(rows)" in code:
            self.writes += 1
            old, new = [json.loads(re.search("local "+key+r" = http:JSONDecode\(\[=\[(.*)\]=\]\)", code)[1])
                        for key in ("old","new")]
            assert not m.changes(self.rows, old) and self.binding in code
            self.rows = new
            if self.failure == "timeout" and self.writes == 1:
                raise ValueError("Respuesta incierta")
        return response(dict(rows=self.rows,binding=self.binding))

    def play(self, session, start):
        if start:
            self.require_local_edit(session)
            self.started += 1
        elif self.failure == "running":
            raise ValueError("Sigue en ejecución")
        else:
            self.stopped += 1

    def call(self, name, session, **params):
        assert self.started == 1 and self.stopped == 0 and session == "local"
        if name == "screen_capture":
            rgba = bytes((15, 90 if self.progress else 20, 22, 255, 240, 224, 251, 255)) * (160 * 160 // 2)
            return [dict(type="image",data=base64.b64encode(pixels.png(160,160,rgba)).decode())]
        assert name == "execute_luau"
        code = params["code"]
        if "GetLogHistory" in code:
            return response(dict(messages=4,errors=0,warnings=0))
        self.progress = step = int(re.search(r"local step = (\d+)",code)[1])
        current = int(re.search(r"local round = (\d+)",code)[1])
        won = step == len(self.rows)-1
        result = dict(progress=step,mask=2**step-1,round=current,won=won,restart=won)
        if params["datamodel_type"] == "Client":
            result.update(fps=60,hud=dict(progress=step,round=current,won=won,visible=True,fits=True))
        if "local custom = true" in code:
            action = int(re.search(r"local target = (\d+)", code)[1])
            assert action == [0, 2, 1, 3][step]
            state = dict(mask=[0, 2, 3, 7][step], balance=[0, 3, 0, 0][step], score=[0, 4, 9, 16][step])
            result.update(state)
            if "hud" in result:
                result["hud"].update(state)
        return response(result)

    def traverse(self, client, args, result, dest, field):
        assert client is self and self.started == 1
        assert all(row[6] and row[7] and row[8] for row in self.rows)
        assert all(row[9] == i for i,row in enumerate(self.rows[1:],1))
        if self.failure in ("fps","concurrent","replaced"):
            result["issues"].append("FPS insuficientes")
        if self.failure == "concurrent":
            self.rows[2][0] = 93
        if self.failure == "replaced":
            self.binding = "b"*64
        if self.failure == "hud":
            raise ValueError("HUD sin progreso")
        result.update(steps=[{"server":{"progress":3}}], reset={"server":{"round":2}})


# Ejecuta el código Luau de Edit sobre objetos controlados. Usa los tipos de Roblox de Lune.
_LUNE = r'''
local r = require("@lune/roblox")
local Vector3,CFrame,Enum = r.Vector3,r.CFrame,r.Enum
local serde = require("@lune/serde")
local run = {IsStudio=function() return true end, IsRunning=function() return false end, IsEdit=function() return true end}
local http = {
    JSONDecode=function(_, s) return serde.decode("json",s) end,
    JSONEncode=function(_, data) return serde.encode("json",data) end,
}
local encoding = {ComputeStringHash=function(_,s) return serde.hash("sha256",s) end}
local function obj(name, class, parent)
    local t = {Name=name, ClassName=class, Parent=parent, children={}}
    if parent then
        parent[name] = t
        table.insert(parent.children,t)
    end
    function t:GetDebugId() return self.Name end
    function t:GetChildren() return self.children end
    return t
end
local workspace = obj("Workspace","Workspace")
local services = {RunService=run,HttpService=http,EncodingService=encoding,CoreGui={}}
local game = {PlaceId=0,GameId=0}
function game:GetService(name) return services[name] end
local scripts = {}
for _,name in {"ServerScriptService","ReplicatedStorage","StarterPlayer"} do services[name]=obj(name,name) end
obj("StarterPlayerScripts","StarterPlayerScripts",services.StarterPlayer)
obj("@MARKER@","Folder",services.ServerScriptService)
local function scriptObj(name,class,parent)
    local t = obj(name,class,parent)
    t.Source,t.Enabled = name,true
    function t:IsA(k) return k=="LuaSourceContainer" or k=="BaseScript" and self.ClassName~="ModuleScript" end
    function t:IsDescendantOf() return false end
    table.insert(scripts,t)
end
scriptObj("Game","Script",services.ServerScriptService)
scriptObj("Rules","ModuleScript",services.ServerScriptService)
scriptObj("HUD","LocalScript",services.StarterPlayer.StarterPlayerScripts)
scriptObj("LabConfig","ModuleScript",services.ReplicatedStorage)
function game:GetDescendants() return scripts end
local world = obj("LabWorld","Folder",workspace)
local targets = obj("Targets","Folder",world)
for n,row in serde.decode("json",[=[@ROWS@]=]) do
    local part = if n==1 then obj("Start","SpawnLocation",world) else obj(string.format("N%02d",n-1),"Part",targets)
    part.Shape,part.CFrame = Enum.PartType.Block,CFrame.identity
    part.Position = Vector3.new(row[1],row[2],row[3])
    part.Size = Vector3.new(row[4],row[5],row[6])
    part.Anchored,part.CanCollide,part.CanTouch = row[7],row[8],row[9]
    if n==1 then
        part.Enabled,part.Neutral,part.AllowTeamChangeOnTouch,part.Duration = row[10],row[11],row[12],row[13]
    elseif row[10] ~= false then
        part.Index = row[10]
    end
    function part:GetJoints() return {} end
    function part:FindFirstChildOfClass() return nil end
    function part:GetAttribute(k) return self[k] end
    function part:SetAttribute(k,v) self[k]=v end
end
'''


class RepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Corrección local ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        ctx = patch.object(m.tc,"ROOT",self.root)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.world = self.root/"build"/"world.json"
        m.art.save(self.world,dict(start=dict(x=10,z=25),targets=[dict(index=i,x=i*18,z=-10) for i in (1,2,3)]))
        self.record = dict(report="build/report.json", recipe=dict(count=3,mode="team",title="PROMPT_PRIVATE"),
                           hashes={"world.json":m.art.fingerprint(self.world)})
        self.target = m.desired(self.record)
        self.broken = copy.deepcopy(self.target)
        self.broken[0][9] = False
        self.broken[1][0] = 42
        self.broken[1][9] = False
        self.broken[2][4] = 3
        self.broken[2][6] = False
        self.broken[3][7] = self.broken[3][8] = False
        p = argparse.ArgumentParser()
        m.options(p.add_subparsers())
        self.args = p.parse_args(["repair",self.record["report"],"--execute","--studio-id","local","--delay","0"])

    def simulate(self, mode="", rows=None):
        self.client = LocalStudio(self.broken if rows is None else rows, mode)
        result = dict(count=3,mode=self.record["recipe"]["mode"],sources=SOURCES,marker=MARKER,
                      studio="pending",multiplayer="pending",preview=not self.args.execute,approved=False,published=False)
        with patch.object(m.studio_mcp,"Studio",return_value=self.client) as factory, \
             patch.object(m.labstudio,"prepare",return_value=(self.record,result)), \
             patch.object(m.labstudio,"checked",return_value=self.record), \
             patch.object(m.labstudio,"traverse",side_effect=self.client.traverse):
            self.factory = factory
            return m.repair(self.args)

    def test_preview_no_connection_and_requires_id(self):
        self.args.studio_id = None
        self.args.execute = False
        preview = self.simulate()
        self.factory.assert_not_called()
        self.assertTrue(preview["preview"])
        self.assertNotIn("passed",preview)
        self.assertFalse(list(self.root.rglob("repair-*")))
        self.args.execute = True
        with self.assertRaisesRegex(ValueError,"studio-id"):
            self.simulate()
        self.factory.assert_not_called()

    def test_invalid_or_incomplete_snapshot_never_trusted(self):
        for value in (True, float("nan"), float("inf"), 'a"]=]', {}, 100000):
            bad = copy.deepcopy(self.target)
            bad[1][0] = value
            with self.assertRaises(ValueError):
                m.validate(bad,3)
        self.world.write_text("{}")
        with self.assertRaisesRegex(ValueError,"mapa"):
            self.simulate()
        self.factory.assert_not_called()

    def test_inspect_only_and_lock(self):
        self.args.inspect_only = True
        with m.jobqueue.exclusive("studio-capture.lock"), self.assertRaises(ValueError):
            self.simulate()
        self.factory.assert_not_called()
        data = self.simulate()
        self.assertTrue(data["diagnosed"])
        self.assertEqual(len(data["changes"]),7)
        self.assertNotIn("passed",data)
        self.assertEqual((self.client.writes,self.client.started),(0,0))
        self.assertEqual(self.client.rows,self.broken)

    def test_own_window_and_original_scripts(self):
        for key in ("other","cloud","script"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.simulate(key)
            self.assertEqual((self.client.writes,self.client.started),(0,0))

    def test_repair_then_idempotent(self):
        for mode in ("team","route","collect"):
            self.record["recipe"]["mode"] = mode
            data = self.simulate()
            self.assertTrue(data["passed"])
            self.assertEqual(data["studio"],"pending")
            self.assertFalse(data["approved"] or data["published"] or data["saved"])
            self.assertEqual((self.client.writes,self.client.started,self.client.stopped),(1,1,1))
            self.assertEqual(data["state"],"verified")
            path = self.root/data["report"]
            self.assertEqual(m.gp.read(path),data)
            self.assertEqual(m.gp.read(path.with_name("before.json"))["rows"],self.broken)
            again = self.simulate(rows=self.client.rows)
            self.assertEqual(again["changes"],[])
            self.assertEqual((self.client.writes,self.client.started),(0,1))

    def test_rollback_after_failure_or_lost_acknowledgement(self):
        for mode in ("fps","hud","timeout"):
            with self.subTest(mode=mode):
                if mode == "fps":
                    data = self.simulate(mode)
                else:
                    previous = set(self.root.rglob("result.json"))
                    with self.assertRaises(ValueError):
                        self.simulate(mode)
                    data = m.gp.read(next(iter(set(self.root.rglob("result.json")) - previous)))
                self.assertFalse(data["passed"])
                self.assertEqual(data["rollback"],"verified")
                self.assertEqual(self.client.writes,2)
                self.assertEqual(self.client.rows,self.broken)

    def test_no_rollback_on_concurrent_change_or_running_copy(self):
        for mode in ("replaced","concurrent","running"):
            previous = set(self.root.rglob("result.json"))
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.simulate(mode)
            data = m.gp.read(next(iter(set(self.root.rglob("result.json")) - previous)))
            self.assertFalse(data["passed"])
            self.assertEqual((self.client.writes,data["rollback"]),(1,"manual-review"))

    def test_real_build_to_studio_adapter_uses_verified_world(self):
        if not all(m.tc.resolve(name) for name in ("rojo","lune")):
            self.skipTest("Instala Rojo y Lune para la integración.")
        from tools.rbx import lab
        spec = dict(id="canada",title="Cañada",mode="team",schema=1,count=3,seed=42,players=4,
                    family="classic",layout="trail")
        record = lab.build(spec,"rules")
        self.args.report = record["report"]
        self.args.execute = False
        preview = m.repair(self.args)
        self.args.execute = True
        rows = m.desired(record)
        rows[1][8] = False
        client = LocalStudio(rows,marker=record["marker"],hashes=preview["sources"])
        with patch.object(m.studio_mcp,"Studio",return_value=client):
            data = m.repair(self.args)
        self.assertEqual(len(data["steps"]),4)
        self.assertEqual(len(data["frames"]),2)
        self.assertEqual(data["reset"]["server"]["round"],2)
        self.assertTrue(data["passed"] and data["stopped"] and client.rows[1][8])
        self.assertEqual(data["studio"],"pending")
        self.assertEqual(data["changes"],[dict(object="N01",field="CanTouch",before=False,after=True)])

    def test_custom_unordered_mission_through_repair(self):
        if not all(m.tc.resolve(name) for name in ("rojo","lune")):
            self.skipTest("Se necesitan las herramientas locales.")
        from tools.rbx import lab
        rules = dict(shared=True,resetSeconds=8,steps=[
            dict(label="Pagar",requires=[],cost=3,grant=0,points=5),
            dict(label="Reunir",requires=[],cost=0,grant=3,points=4),
            dict(label="Enviar",requires=[1],cost=0,grant=0,points=7)])
        spec = dict(id="torre",title="Torre",mode="team",schema=2,count=3,seed=42,players=2,
                    family="classic",layout="trail",mechanics=rules)
        record = lab.build(spec,"rules")
        self.args.report = record["report"]
        rows = m.desired(record)
        rows[0][9] = False
        rows[2][9] = 3
        client = LocalStudio(rows, marker=record["marker"],hashes=m.labstudio.prepare(self.args)[1]["sources"])
        with patch.object(m.studio_mcp,"Studio",return_value=client):
            data = m.repair(self.args)
        self.assertEqual((data["attempts"],data["order"],data["passed"]),(1,[2,1,3],True))
        self.assertEqual(data["steps"][3]["client"]["hud"]["score"],16)
        self.assertEqual(data["reset"]["client"]["hud"]["balance"],0)
        self.assertEqual(client.rows, m.desired(record))

    def test_lune_runs_probes_and_blocks_replaced_objects(self):
        if not m.tc.resolve("lune"):
            self.skipTest("Lune no está instalado.")
        self.simulate("fps")
        read, fix, _, _, _, revert, _ = self.client.codes
        source = _LUNE.replace("@ROWS@",json.dumps(self.broken)).replace("@MARKER@",MARKER)
        for name, code in [("read",read),("fix",fix),("revert",revert)]:
            source += f"\nlocal function {name}()\n{code}\nend\n"
        source += """
print(read())
print(fix())
assert(not pcall(fix))
print(revert())
assert(targets.N01.Index == nil)
targets.N02.Locked = true
assert(not pcall(fix))
targets.N02.Locked = false
function targets.N02:GetDebugId() return "replaced" end
assert(not pcall(fix))
assert(targets.N01.Index == nil)
"""
        path = self.root/"cycle.luau"
        path.write_text(source,encoding="utf8")
        lines = m.tc.run("lune","run",str(path),capture=True).splitlines()
        self.assertEqual(len(lines),3)
        for line, expected in zip(lines,(self.broken,self.target,self.broken)):
            self.assertEqual(m.changes(m.labstudio.decode(line,"Lune")["rows"],expected),[])
