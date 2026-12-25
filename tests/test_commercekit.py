import shutil
import tempfile
import unittest
from pathlib import Path

from tools.rbx import commercekit, toolchain as tc


class ProfileTests(unittest.TestCase):
    def test_profile_session_lune(self):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune")
        test = tc.run("lune", "run", "tools/commercekit/check-profile.luau", capture=True)
        self.assertIn("PROFILE OK", test)

    def test_only_replace_worldkit_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            server = root / "src/server"
            server.mkdir(parents=True)
            hooks = server / "Hooks.luau"
            hooks.write_text("custom")
            with self.assertRaises(ValueError):
                commercekit.install({"persistence": True, "id":"mina"},root)
            self.assertEqual(hooks.read_text(), "custom")
            shutil.copy(tc.ROOT/"tools/worldkit/Hooks.luau", hooks)
            original = hooks.read_bytes()
            self.assertFalse(commercekit.install({"persistence": False, "id":"mina"},root)["persistence"])
            self.assertEqual(hooks.read_bytes(),original)
            self.assertTrue(commercekit.install({"persistence": True, "id":"mina"},root)["persistence"])
            self.assertIn(b"IsStudio",hooks.read_bytes())
            self.assertIn(b"Progress_mina",hooks.read_bytes())
            self.assertTrue((server/"Profile.luau").is_file())
            with self.assertRaises(ValueError):
                commercekit.install({"persistence": True, "id":"mina"},root)

    def test_no_untrusted_datastore_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            for spec in ({"persistence":True,"id":'"); error("x'}, {"persistence":"yes","id":"arena"}):
                with self.assertRaises(ValueError):
                    commercekit.install(spec,Path(tmp).resolve())
