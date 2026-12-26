from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import build17, source17, toolchain as tc, triple17, variants16 as v


class Triples(TestCase):
    def test_mixed_server_reads_the_winning_module(self):
        for family, area, name, var in (("venue", "venue","World","rules"),("campaign","worldkit","Main","Rules")):
            key = "src/server/" + name + ".server.luau"
            data = (tc.ROOT / "tools" / area / Path(key).name).read_bytes()
            p = source17.Project(family, {}, {key:data}, {}, b"")
            wired = triple17.wire(p)[key].decode()
            self.assertIn('SetAttribute("VariantRule", ' + var + '.variantRule)', wired)
            self.assertEqual(wired.count("Rules.assist(s, player.Character)"), int(family == "campaign"))
            self.assertEqual(data,p.files[key])

    def test_unknown_server_is_not_silently_replaced(self):
        p = source17.Project("campaign", {}, {"src/server/Main.server.luau":b"custom"}, {}, b"")
        with self.assertRaises(ValueError):
            triple17.wire(p)

    def test_refuses_combining_generators(self):
        parser = ArgumentParser()
        v.register(parser.add_subparsers())
        with TemporaryDirectory() as folder, patch.object(tc, "ROOT", Path(folder).resolve()), \
                patch.object(source17, "capture") as capture:
            for args in ([], ["--place","other.rbxlx"],["--query","idea","--b-design","other.json"],
                         ["--query","idea","--contract","x.json"]):
                cmd = parser.parse_args(["variants","generate","prueba","--title","Prueba","--complete",*args])
                with self.assertRaises(ValueError):
                    v.run(cmd)
            capture.assert_not_called()
            self.assertFalse(v.home("prueba").exists())

    def test_first_failure_leaves_no_experiment(self):
        parser = ArgumentParser()
        v.register(parser.add_subparsers())
        with TemporaryDirectory() as folder, patch.object(tc, "ROOT", Path(folder).resolve()), \
                patch.object(triple17, "generate", side_effect=ValueError("Ensayo fallido")):
            args = parser.parse_args(["variants","generate","fallo","--title","Demo","--complete","--query","hola"])
            with self.assertRaisesRegex(ValueError,"Ensayo fallido"):
                v.run(args)
            self.assertFalse(v.home("fallo").exists())

    def test_unique_contract_across_families(self):
        for family in build17.TARGETS:
            keys = {x["path"] for x in build17.contract(family)["components"].values()}
            self.assertEqual(len(keys), 3)
            self.assertTrue("ServerScriptService/Server/Rules" in keys)
