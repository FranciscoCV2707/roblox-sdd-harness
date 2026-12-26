import unittest
from tools.rbx import build17 as b


class Build(unittest.TestCase):
    def test_targets(self):
        for family in b.TARGETS:
            self.assertEqual(set(b.contract(family)["components"]), {"mapa","mecanicas","interfaz"})
        self.assertEqual(b.logical("src/server/Gameplay/Story.luau"), "ServerScriptService/Server/Gameplay/Story")
        self.assertEqual(b.logical("src/client/HUD.client.luau"),"StarterPlayer/StarterPlayerScripts/Client/HUD")

    def test_unknown_file_not_written(self):
        with self.assertRaises(ValueError):
            b.build({"../otro.luau":b""})

    def test_same_name_other_source(self):
        raw = b"""<roblox><Item class="ServerScriptService"><Item class="Folder"><Properties>
        <string name="Name">Server</string></Properties><Item class="ModuleScript"><Properties>
        <string name="Name">Rules</string><string name="Source">return 1</string>
        </Properties></Item></Item></Item></roblox>"""
        b.inspect_sources(raw, {"src/server/Rules.luau":b"return 1"})
        for item in ({"src/server/Rules.luau":b"return 2"}, {"src/server/Rules.server.luau":b"return 1"},
                     {"src/server/Gameplay/Rules.luau":b"return 1"}):
            with self.assertRaises(ValueError):
                b.inspect_sources(raw, item)
