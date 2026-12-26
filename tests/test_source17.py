import copy
import unittest
from unittest.mock import patch

from tools.rbx import source17 as m, worldkit


class Sources(unittest.TestCase):
    def setUp(self):
        self.files = {f"src/{k}/Code.luau":b"test" for k in ("server","client","shared")}
        self.tree = copy.deepcopy(worldkit.PROJECT)

    def test_rojo_is_self_contained(self):
        self.files["src/server/Gameplay/Story.luau"] = b"subfolder"
        m.check_tree(self.tree, self.files)
        self.tree["tree"]["Workspace"] = {"$path":"art/Set.rbxmx"}
        with self.assertRaises(ValueError):
            m.check_tree(self.tree, self.files)
        self.files["art/Set.rbxmx"] = b"model"
        m.check_tree(self.tree, self.files)

    def test_no_paths_outside_template(self):
        for bad in ("../temp","/tmp", "src/other", "src/server", "C:/out", "src/shared/../server"):
            self.tree["tree"]["Other"] = {"$path":bad}
            with self.assertRaises(ValueError):
                m.check_tree(self.tree, self.files)

    def test_reject_missing_or_mixed_input(self):
        with patch.object(m.release,"invoke") as invoke:
            for inputs in ((None,None),("test","query")):
                with self.assertRaises(ValueError):
                    m.produce(*inputs)
            invoke.assert_not_called()

    def test_flags_cannot_escape_query(self):
        with patch.object(m.release,"invoke", return_value='{"virtual_qa":{"passed":false}}') as invoke:
            with self.assertRaises(ValueError):
                m.produce(None,"--execute-team")
            self.assertIn("--query=--execute-team", invoke.call_args.args)
            self.assertIn("--no-extra-cost", invoke.call_args.args)
            self.assertNotIn("--execute-team", invoke.call_args.args)
