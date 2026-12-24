"""El kit es portable y no contiene scripts de arranque ni puntos de aparición."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools.rbx import lab, labkit, toolchain as tc


class KitTests(unittest.TestCase):
    def setUp(self):
        self.spec = dict(schema=1,id="equipo",title="Bahía",mode="team",layout="ring",family="orbit",
                         count=3,players=2,seed=4)

    def test_basic_modes_map_to_server_events(self):
        for mode in ("route","collect","team"):
            rules = labkit.mechanics(dict(self.spec,mode=mode))
            self.assertEqual(rules["shared"],mode=="team")
            self.assertEqual([s["requires"] for s in rules["steps"]],
                             [[],[1],[2]] if mode=="route" else [[],[],[]])
            self.assertTrue(all(s["cost"] == s["grant"] == s["points"] == 0 for s in rules["steps"]))

    def test_no_scripts_lighting_or_active_spawn(self):
        files,_,_,_ = lab.source_files(self.spec)
        tree = labkit.scene(files["default.project.json"])["tree"]
        self.assertEqual(tree["$className"],"Model")
        self.assertEqual(tree["Start"]["$className"],"Part")
        self.assertFalse(tree["Start"]["$properties"]["CanTouch"])
        self.assertFalse({"Neutral","Duration","Enabled","AllowTeamChangeOnTouch"} & tree["Start"]["$properties"].keys())
        self.assertFalse(any(name in json.dumps(tree) for name in ("Lighting","SpawnLocation","$path","Script")))

    def test_unexpected_items_rejected(self):
        for cls in ("SpawnLocation","ModuleScript","Script","Lighting"):
            xml = f"""<roblox><Item class="Model"><Properties><string name="Name">LabWorld</string></Properties>
            <Item class="Part"><Properties><string name="Name">Start</string></Properties></Item>
            <Item class="{cls}"/></Item></roblox>"""
            with self.assertRaises(ValueError):
                labkit.audit("Scene",xml,{})
        with self.assertRaises(ValueError):
            labkit.audit("Objectives",'<roblox><Item class="Script"/></roblox>',{})

    def test_verified_custom_kit_and_modified_template(self):
        if not all(tc.resolve(name) for name in ("lune","rojo")):
            self.skipTest("La integración necesita Rojo y Lune.")
        rules = dict(shared=True,resetSeconds=8,steps=[
            dict(label="Entrega",requires=[],cost=2,grant=0,points=14),
            dict(label="Recoger",requires=[],cost=0,grant=3,points=8),
            dict(label="Devolver",requires=[1],cost=1,grant=0,points=1)])
        scene = dict(schema=1,width=100,depth=100,start=dict(x=0,z=30),
                     targets=[dict(index=i,x=(i-2)*20,z=-15) for i in range(1,4)],
                     props=[dict(x=30,z=25,w=5,h=8,d=5,solid=True,shape="Block",material="Wood",color="#FDC142")])
        with tempfile.TemporaryDirectory(prefix="Juego de equipo ") as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()):
            record = lab.build(dict(self.spec,schema=2,mechanics=rules,scene=scene),"recipe")
            result = labkit.export(record["report"])
            self.assertEqual(result["simulation"],dict(mask=7,score=23,balance=0,count=3))
            self.assertFalse(result["installed"] or result["published"])
            with ZipFile(tc.ROOT/result["archive"]) as package:
                self.assertIsNone(package.testzip())
                self.assertEqual(set(package.namelist()),set(result["hashes"])-{"kit.zip"})
                self.assertEqual(json.loads(package.read("mechanics.json")),rules)
                self.assertIn(b"Prop01",package.read("Scene.rbxmx"))
                xml = ET.fromstring(package.read("Objectives.rbxmx"))
                self.assertEqual([i.get("class") for i in xml.iter("Item")],["Folder","ModuleScript","ModuleScript"])
                self.assertEqual(tc.sha(package.read("Scene.rbxmx")),result["hashes"]["Scene.rbxmx"])
            place = tc.ROOT/record["place"]
            (place.parent/"Rules.luau").write_text('error("modificado")',encoding="utf8")
            with self.assertRaises(ValueError):
                labkit.export(record["report"])
            self.assertEqual(len(list(place.parent.glob("kit-*"))),1)
