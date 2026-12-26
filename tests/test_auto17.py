from argparse import ArgumentParser
import unittest
from unittest.mock import patch

from tools.rbx import fusion16, variants16 as variants, triple17


class Automatic(unittest.TestCase):
    def setUp(self):
        self.cli = ArgumentParser()
        variants.register(self.cli.add_subparsers())

    def test_single_command_gates(self):
        args = self.cli.parse_args(["variants","auto","ensayo","--query","Taller"])
        self.assertTrue(args.auto_fix)
        self.assertEqual(args.pick, [])
        self.assertEqual(args.mode,"eco")
        self.assertIsNone(args.provider)
        self.assertTrue(args.complete)
        args.threshold = -5
        with patch.object(variants,"generate") as create, self.assertRaises(ValueError):
            variants.run(args)
        create.assert_not_called()

    def test_failed_cross_build_reconsiders_one_winner(self):
        args = self.cli.parse_args(["variants","auto","ensayo","--design","test.json"])
        doc = {"components":{"mapa":{}, "interfaz":{}}}
        report = dict(selection=dict(mapa="b", interfaz="c"),
                      components={k:dict(warnings=[]) for k in doc["components"]})
        def verify(selected, output):
            if selected["mapa"] == "b":
                raise ValueError("Tipos incompatibles")
            return {"tree_verified":True}
        with patch.object(fusion16,"compose",return_value=(b"ok",{})):
            _,_,repairs = fusion16.attempt(None,None,doc,report,args,verify)
        self.assertTrue(repairs)
        self.assertTrue(report["project"]["tree_verified"])
        self.assertEqual(report["selection"],dict(mapa="a",interfaz="c"))

    def test_existing_xml_never_becomes_a_local_project(self):
        state = dict(slots={"a":{"origin":"xml"}})
        self.assertFalse(triple17.local_projects(state))
        with self.assertRaises(ValueError):
            triple17.files_for(None,state,{})

    def test_id_and_private_guards(self):
        for flags in (["--mode","competitive","--private"],["--mode","custom"],
                      ["--mode","hybrid","--no-extra-cost"]):
            args = self.cli.parse_args(["variants","auto","ensayo","--query","Taller",*flags])
            with patch.object(triple17,"generate") as runner, self.assertRaises(ValueError):
                variants.run(args)
            runner.assert_not_called()

    def test_bound_icon_only_on_c_and_no_source_injection(self):
        from tools.rbx import hud17
        marker = 'gui:SetAttribute("Interface17", "c")'
        for bad in ('rbxassetid://0','rbxassetid://7"','https://server','rbxassetid://9223372036854775808'):
            with self.assertRaises(ValueError):
                hud17.badge(marker, "venue", bad)
        for family, widget in (("venue","menu"),("campaign","open")):
            text = hud17.badge(marker, family, "rbxassetid://7")
            self.assertIn("badge17.Parent = " + widget,text)
            with self.assertRaises(ValueError):
                hud17.badge("missing",family,"rbxassetid://7")
