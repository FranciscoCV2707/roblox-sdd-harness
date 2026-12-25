import unittest
from tools.rbx import venue13, market13, toolchain as tc, commerceoffers


class Market(unittest.TestCase):
    def test_sandbox(self):
        for kind in venue13.PROFILES:
            spec=venue13.plan(dict(venue=kind),True)["spec"]
            store=market13.catalog(spec)
            self.assertEqual(store["universe"],0)
            self.assertIn(b"enabled = false",commerceoffers.content(store))
            self.assertTrue(all(p["id"]==0 for p in store["products"]+store["passes"]))
            self.assertEqual(len(store["passes"]),2)
        self.assertIsNone(market13.catalog(dict(monetization="free")))

    def test_catalog(self):
        offer=dict(label="Chef",key="chef",id=25)
        raw=dict(venue="restaurant",store=dict(universe=100,products=[],passes=[offer]))
        with self.assertRaises(ValueError):
            venue13.plan(raw,False)
        spec=venue13.plan(raw,True)["spec"]
        self.assertEqual(market13.catalog(spec),raw["store"])
        raw["store"]["passes"].append(dict(offer,key="chef2"))
        with self.assertRaises(ValueError):
            venue13.plan(raw,True)
