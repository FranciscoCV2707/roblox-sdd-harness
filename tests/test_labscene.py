import argparse
import unittest

from tools.rbx import lab, labrecipe, labscene, labworld


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.scene = labscene.load("examples/lab/harbor.json")

    def test_layouts_all_export(self):
        for n in range(3, 17):
            for layout in labrecipe.LAYOUTS:
                spec = dict(count=n, seed=42, layout=layout, family="journal")
                world = labworld.layout(spec)
                data = labscene.extract(world)
                self.assertEqual(len(labscene.validate(data, n)["walkFromStart"]), n)

    def test_solid_wall_offers_no_path(self):
        scene = dict(self.scene, props=[dict(self.scene["props"][0], w=32, d=3, x=x, z=0) for x in (-32,0,32)])
        with self.assertRaisesRegex(ValueError, "Sin paso"):
            labscene.validate(scene)
        scene["props"][1]["solid"] = False
        self.assertGreater(min(labscene.validate(scene)["walkFromStart"]), 0)

    def test_reject_invalid_geometry_and_untrusted_properties(self):
        for bad in (dict(x=0,z=-30),dict(x=0,z=34),dict(x=float("nan")),dict(x=2**64),
                    dict(w=False),dict(h=33),dict(w=7, shape="Ball"),dict(color="red"),dict(Source="a"),
                    dict(material="Glass"),dict(shape="MeshPart"),dict(solid=1),dict(z=0.00001)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                labscene.validate(dict(self.scene,props=[dict(self.scene["props"][0],**bad)]))
        with self.assertRaisesRegex(ValueError, "solapa"):
            labscene.validate(dict(self.scene,props=self.scene["props"]*2))
        for bad in (dict(index=True),dict(index=3),dict(x=48),dict(x=27,z=16)):
            with self.assertRaises(ValueError):
                labscene.validate(dict(self.scene,targets=[dict(self.scene["targets"][0],**bad),*self.scene["targets"][1:]]))

    def test_offset_spawn_project_and_rojo_objects(self):
        parser = argparse.ArgumentParser()
        lab.parser(parser.add_subparsers())
        args = ["lab","build","prueba","--scene","examples/lab/harbor.json"]
        spec,_ = labrecipe.parse(parser.parse_args(args))
        self.assertEqual(spec["count"], 5)
        for option in (["--layout","trail"],["--count","6"]):
            with self.assertRaises(ValueError):
                labrecipe.parse(parser.parse_args(args + option))
        world = labworld.layout(spec)
        scene = labworld.project(spec,world,"Lab_x")["tree"]["Workspace"]["LabWorld"]
        self.assertEqual(scene["Start"]["$properties"]["CFrame"][:3], [6,.5,34])
        obj = scene["Scenery"]["Prop03"]["$properties"]
        self.assertEqual((obj["Size"], obj["CanCollide"], obj["Shape"]), ([15,5,5], True, "Cylinder"))
        self.assertFalse(any(name.startswith("Mark") for name in scene["Scenery"]))
