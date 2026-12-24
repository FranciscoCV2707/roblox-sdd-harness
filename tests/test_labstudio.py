"""Pruebas del contrato de Studio por stdio. No requieren cuenta ni instalación."""
import base64
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import labstudio as m


SERVER = r'''
import json, re, sys
mode, log, marker, hashes, images = sys.argv[1:]
hashes, images = json.loads(hashes), json.loads(images)
def schema(name, **props):
    props["studio_id"] = {}
    return dict(name=name,inputSchema=dict(properties=props,required=list(props)))
models = ["Edit","Client"] if mode == "missing" else ["Edit","Client","Server"]
tools = [schema("execute_luau",code={},datamodel_type={"enum":models}),
         schema("get_studio_state"),schema("screen_capture",datamodel_type={}),
         schema("start_stop_play",is_start={"type":"boolean"})]
def encode(data):
    value = "LAB_DATA_" + json.dumps(data).encode().hex() + "_END"
    return value + " " + value if mode == "duplicate" else value
playing, progress, inspected = False, -1, False
for line in sys.stdin:
    msg = json.loads(line)
    if msg["method"]=="initialize":
        result = dict(protocolVersion="2025-06-18",capabilities={"tools":{}})
    elif msg["method"]=="notifications/initialized":
        continue
    elif msg["method"]=="tools/list":
        result = {"tools":tools}
    else:
        name,args = msg["params"]["name"], msg["params"]["arguments"]
        assert args["studio_id"]=="local"
        text = "ok"
        event = name
        if name=="execute_luau":
            code,side = args["code"],args["datamodel_type"]
            assert "PROMPT_PRIVADO" not in code and "SetAttribute" not in code and "FireServer" not in code
            event = side
            if not playing:
                assert side=="Edit" and "PivotTo" not in code
                if "ComputeStringHash" in code:
                    assert "LuaSourceContainer" in code and "GetDescendants" in code and "item.Parent" in code
                    inspected = True
                    if mode=="hash": hashes["Game"]="f"*64
                    if mode=="extra": hashes["Otro"]="e"*64
                    text=encode(hashes)
                elif "FindFirstChild" in code:
                    assert marker in code
                    text="WRONG_COPY" if mode=="wrong" else "CHECKED_"+marker
                else:
                    text="DENIED" if mode=="cloud" else "RBX_LOCAL_EDIT_OK"
            else:
                assert side in ("Server","Client") and "Is"+side+"()" in code and "game.PlaceId == 0" in code
                if "GetLogHistory" in code:
                    text=encode(dict(messages=4,errors=int(mode=="error" and side=="Client"),warnings=1))
                else:
                    step=int(re.search(r"local step = (\d+)",code)[1])
                    count=int(re.search(r"local count = (\d+)",code)[1])
                    current=int(re.search(r"local round = (\d+)",code)[1])
                    won=step==count
                    record=dict(progress=step,mask=2**step-1,round=current,won=won,restart=won)
                    event += str(step)
                    if side=="Server":
                        assert marker in code and "Character:PivotTo" in code and "#players:GetPlayers() ~= 1" in code
                        assert step==progress+1 or (step==0 and current==2 and progress==count)
                        progress=step
                        if mode=="stuck" and step==2: record["progress"]=1
                        if mode=="reset" and current==2: record["round"]=1
                    else:
                        assert "PivotTo" not in code and "LabHUD" in code and "RenderStepped" in code and progress==step
                        record.update(hud=dict(progress=step,round=current,won=won,visible=True,fits=mode!="clip"),
                                      fps=14 if mode=="slow" else 60)
                    if "local custom = true" in code:
                        target=int(re.search(r"local target = (\d+)",code)[1])
                        assert target==[0,2,1,3][step]
                        assert "LabBalance" in code and "LabScore" in code
                        info=dict(mask=[0,2,3,7][step],balance=[0,3,0,0][step],score=[0,4,9,16][step])
                        record.update(info)
                        if side=="Client":
                            record["hud"].update(info)
                            if mode=="debt" and step==1: record["hud"]["balance"]=0
                    text=encode(record)
        if name=="start_stop_play":
            assert inspected and args["is_start"] != playing
            playing=args["is_start"]
            event="start" if playing else "stop"
        with open(log,"a") as stream:
            print(event,file=stream)
        if name=="screen_capture":
            assert playing and args["datamodel_type"]=="Client"
            image=images[int(progress>0 and mode!="repeat")]
            result=dict(content=[dict(type="image",data=image)],isError=mode=="broken")
        else:
            result=dict(content=[dict(type="text",text=text)],isError=mode=="stop" and event=="stop")
    print(json.dumps(dict(jsonrpc="2.0",id=msg["id"],result=result)),flush=True)
'''


class LabStudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Prueba de partida ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.log = self.root / "log"
        self.data = dict(report="build/report.json", place="build/demo.rbxlx", id="ruta",
                         recipe=dict(mode="route", count=3, title="PROMPT_PRIVADO"), digest="a"*64,
                         marker="Lab_" + "a"*32)
        for obj, key, value in ((m.tc, "ROOT", self.root), (m, "checked", lambda report: self.data)):
            change = patch.object(obj, key, value)
            change.start()
            self.addCleanup(change.stop)
        self.hashes = {}
        xml = "<roblox>"
        for name, cls in dict(Game="Script", Rules="ModuleScript", LabConfig="ModuleScript", HUD="LocalScript").items():
            source = "-- " + name + "\r\nreturn 1"
            self.hashes[name] = m.tc.sha(source.replace("\r\n", "\n").encode())
            xml += (f'<Item class="{cls}"><Properties><string name="Name">{name}</string>'
                    f'<ProtectedString name="Source">{source}</ProtectedString></Properties></Item>')
        self.place = self.root / self.data["place"]
        m.tc.write(self.place, (xml + "</roblox>").encode())
        self.data["hashes"] = {"game.rbxlx": m.art.fingerprint(self.place), "Game.server.luau": self.hashes["Game"],
                               "Rules.luau": self.hashes["Rules"], "HUD.client.luau": self.hashes["HUD"],
                               "LabConfig.luau": self.hashes["LabConfig"]}
        m.art.save(self.root / self.data["report"], self.data)
        parser = ArgumentParser()
        m.options(parser.add_subparsers())
        self.args = parser.parse_args(["playtest", self.data["report"], "--execute", "--studio-id", "local",
                                       "--delay", "0", "--min-fps", "30"])

    def simulate(self, mode="ok"):
        self.log.write_text("")
        images = []
        for n in (20, 90):
            rgba = bytes((15, n, 22, 255, 240, 224, 251, 255)) * (160 * 160 // 2)
            images.append(base64.b64encode(pixels.png(160, 160, rgba)).decode())
        argv = [sys.executable, "-I", "-u", "-c", SERVER, mode, str(self.log), self.data["marker"],
                json.dumps(self.hashes), json.dumps(images)]
        server = m.studio_mcp.Studio(argv=argv, timeout=4)
        with patch.object(m.studio_mcp, "Studio", return_value=server):
            return m.playtest(self.args)

    def test_custom_order_and_wallet_checked_in_hud(self):
        self.data["recipe"].update(mode="team", mechanics=dict(shared=True,resetSeconds=8,steps=[
            dict(label="Pagar",requires=[],cost=3,grant=0,points=5),
            dict(label="Reunir",requires=[],cost=0,grant=3,points=4),
            dict(label="Enviar",requires=[1],cost=0,grant=0,points=7)]))
        self.data["simulation"] = dict(order=[2,1,3])
        report = self.simulate()
        self.assertEqual(report["targets"], ["N02","N01","N03"])
        self.assertEqual(report["steps"][1]["target"], 2)
        self.assertEqual(report["steps"][2]["server"]["balance"], 0)
        self.assertEqual(report["steps"][-1]["client"]["hud"]["score"], 16)
        self.assertEqual(report["reset"]["server"]["score"], 0)
        with self.assertRaisesRegex(ValueError, "HUD"):
            self.simulate("debt")
        self.assertEqual(self.log.read_text().splitlines()[-1], "stop")
        self.data["simulation"]["order"] = [1,2,3]
        with self.assertRaises(ValueError):
            self.simulate()
        self.assertEqual(self.log.read_text(), "")

    def test_previa_sin_conexion_ni_resultados(self):
        self.args.execute = False
        self.args.studio_id = None
        with patch.object(m.studio_mcp, "Studio") as factory:
            preview = m.playtest(self.args)
            self.assertTrue(preview["preview"])
            self.assertEqual(preview["sources"], self.hashes)
            self.assertEqual(preview["targets"], ["N01", "N02", "N03"])
            self.assertNotIn("passed", preview)
            self.assertFalse(list(self.root.rglob("playtest-*")))
            self.args.execute = True
            with self.assertRaisesRegex(ValueError, "studio-id"):
                m.playtest(self.args)
            factory.assert_not_called()

    def test_previa_rechaza_codigo_extra_y_marca_invalida(self):
        self.args.execute = False
        self.data["marker"] = 'Lab_")'
        with self.assertRaises(ValueError):
            m.playtest(self.args)
        self.data["marker"] = "Lab_" + "a"*32
        self.place.write_bytes(self.place.read_bytes().replace(b"</roblox>", b'<Item class="Script"/></roblox>'))
        with self.assertRaisesRegex(ValueError, "inesperado"):
            m.playtest(self.args)

    def test_recorrido_completo_y_evidencia_sin_certificar_studio(self):
        for mode, count in (("route", 3), ("collect", 6), ("team", 16)):
            with self.subTest(mode=mode):
                self.data["recipe"].update(mode=mode, count=count)
                result = self.simulate()
                self.assertTrue(result["passed"])
                self.assertEqual(result["transport"], "simulated")
                self.assertEqual(result["studio"], "pending")
                self.assertEqual(result["multiplayer"], "pending")
                self.assertFalse(result["published"] or result["approved"])
                self.assertEqual(result["console"]["Server"]["warnings"], 1)
                self.assertTrue(result["steps"][-1]["client"]["hud"]["won"])
                self.assertEqual(result["reset"]["client"]["hud"]["round"], 2)
                self.assertEqual(len(result["steps"]), count + 1)
                self.assertEqual(m.gp.read(self.root / result["report"]), result)
                self.assertEqual(len(result["frames"]), 2)
                for frame in result["frames"]:
                    self.assertEqual(m.art.fingerprint(self.root / frame["path"]), frame["sha256"])
                self.assertEqual(self.log.read_text().splitlines()[-1], "stop")

    def test_rechaza_antes_de_iniciar(self):
        for mode in ("hash", "extra", "cloud", "wrong", "duplicate", "missing"):
            with self.subTest(mode=mode):
                with self.assertRaises(ValueError):
                    self.simulate(mode)
                self.assertNotIn("start", self.log.read_text())

    def test_rechaza_cambios_entre_reconstruccion_y_lectura(self):
        self.place.write_bytes(self.place.read_bytes().replace(b"return 1", b"return 2"))
        with self.assertRaisesRegex(ValueError, "cambió"):
            self.simulate()
        self.assertEqual(self.log.read_text(), "")

    def test_detiene_ante_fallos_y_persiste_el_paso(self):
        for mode in ("clip", "stuck", "broken", "stop", "reset"):
            with self.subTest(mode=mode):
                with self.assertRaises(ValueError):
                    self.simulate(mode)
                events = self.log.read_text().splitlines()
                self.assertEqual(events.count("stop"), 1)
                self.assertEqual(events[-1], "stop")
        reports = [m.gp.read(p) for p in self.root.rglob("result.json")]
        self.assertEqual(len(reports), 5)
        self.assertTrue(all(not r["passed"] for r in reports))
        self.assertTrue(all("Server" in r["console"] for r in reports))
        self.assertIn("servidor 2/3", [r["stage"] for r in reports])
        self.assertIn("servidor reinicio", [r["stage"] for r in reports])

    def test_bajo_rendimiento_errores_e_imagen_repetida_bloquean_el_resultado(self):
        for mode in ("slow", "error", "repeat"):
            with self.subTest(mode=mode):
                result = self.simulate(mode)
                self.assertTrue(result["stopped"])
                self.assertFalse(result["passed"])
                self.assertTrue(result["issues"])
