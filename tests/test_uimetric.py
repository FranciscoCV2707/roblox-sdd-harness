import unittest
from tools.rbx import uicompose, uidirection, uiqa, uispec, uimetric


class Sizes(unittest.TestCase):
    def setUp(self):
        self.data = uicompose.arrange(uispec.generate("x","Prueba",screens=list(uispec.PAGES)),
                                     uidirection.direction("aventura"))

    def test_each_layout_and_long_text(self):
        for form in uispec.LAYOUTS:
            page=self.data["screens"][0]
            page["layout"]=form
            for name in uiqa.DEVICES:
                a,b=[uimetric.estimate(self.data,page,name,k) for k in [1,1.35]]
                self.assertGreaterEqual(b["overflow"],a["overflow"])
                self.assertGreater(a["width"],0)
                self.assertLessEqual(a["fraction"],1)

    def test_reserves_and_routes(self):
        r=uiqa.audit(self.data)
        self.assertEqual(r["paths"]["shop"],["go-shop"])
        self.assertEqual(r["estimates"]["menu"]["tv"]["columns"],3)
        self.assertTrue(any("menú" in w for w in r["warnings"]))
        self.assertEqual(r["studio"],"pending")

    def test_grid_narrows(self):
        p=self.data["screens"][0]
        self.assertEqual(uimetric.estimate(self.data,p,"compacto",1)["columns"],1)
        self.assertGreater(uimetric.estimate(self.data,p,"compacto",1)["overflow"],0)
