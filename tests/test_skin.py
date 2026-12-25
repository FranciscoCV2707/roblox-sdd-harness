from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import director, gameplan as gp, toolchain as tc, uidirection, uispec, worldart, worldkit


class Skin(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name).resolve()
        root=patch.object(tc,"ROOT",self.root)
        root.start()
        self.addCleanup(root.stop)
        spec=uispec.generate("mapa","Torres",screens=["menu","hud","quests"])
        spec.update(schema=2,style=uidirection.tokens("journal"))
        self.pack=self.root/"interfaces.zip"
        with ZipFile(self.pack,"w") as z:
            for key,layout in zip("ABC",("hud","hotbar","rail")):
                next(p for p in spec["screens"] if p["id"]=="hud")["layout"]=layout
                z.writestr(key+"/design.json", gp.encode(spec))
            z.writestr("A/nontrusted.luau","error('NeverImported')")
        self.ui=dict(archive=self.pack.name,sha256=tc.sha(self.pack.read_bytes()),alternatives=3,
                     candidates=[dict(label=x,technical_score=s,eligible=x!="C",blockers=[]) for x,s in zip("ABC",(80,90,99))])

    def test_select(self):
        self.assertEqual(worldart.skin(self.ui)["selected"], "B")
        self.assertEqual(worldart.skin(self.ui,"A")["layout"],"hud")
        self.assertEqual(worldart.skin(self.ui,"none"),{})
        self.assertEqual(worldart.skin(dict(alternatives=0)),{})
        for key in ("C","X"):
            with self.assertRaises(ValueError):
                worldart.skin(self.ui,key)

    def test_changed_archive(self):
        self.pack.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            worldart.skin(self.ui)

    def test_apply(self):
        place=self.root/"place"
        spec=director.normalize(dict(id="race",title="Carrera",genre="Karts",goals=[dict(kind="race",label="Pisa")]))
        worldkit.build(spec,place)
        hud=place/"src/client/HUD.client.luau"
        self.assertIn('throttle:FireServer(seat.ThrottleFloat > 0.1)',hud.read_text(encoding="utf8"))
        result=worldart.skin(self.ui)
        worldart.install_skin(place,result)
        source=hud.read_text(encoding="utf8")
        self.assertIn(result["digest"],source)
        self.assertNotIn("NeverImported",source)
        self.assertIn("ChallengeHint",source)
        with self.assertRaises(ValueError):
            worldart.install_skin(place,result)
