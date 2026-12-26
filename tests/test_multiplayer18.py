from unittest import TestCase
from unittest.mock import patch

from tools.rbx import multiplayer18 as m, toolchain as tc


class LocalMultiplayer(TestCase):
    def exercise(self, cfg, clients=4, slot="a"):
        family = "venue" if "venue" in cfg else "campaign"
        return m.exercise(family, slot, cfg, clients, tc.sha(m.compile_rules(family, slot)))

    def test_every_venue_and_rule_rejects_double_spend(self):
        for name, target in (("restaurant",30), ("tycoon",6), ("horror",5)):
            for n, slot in zip((2,4,8),"abc"):
                with self.subTest(name=name,n=n):
                    row = self.exercise(dict(venue=name,target=target,difficulty="hard"),n,slot)
                    self.assertEqual(row["accepted"],row["turns"])
                    self.assertEqual(row["rejected"],row["turns"]*(2*n-1))
                    self.assertEqual(row["reconnects"],1)
                    self.assertTrue(row["won"])

    def test_shared_and_individual_campaigns(self):
        goals = [dict(kind="puzzle",count=2,cost=0,reward=55,grant=2),
                 dict(kind="craft",count=3,cost=2,reward=35,grant=0)]
        for shared in (False,True):
            row = self.exercise(dict(goals=goals,cooperative=shared,reset_seconds=3))
            self.assertEqual(row["score"],90)
            self.assertEqual(row["accepted"],5 if shared else 20)
            self.assertEqual(row["stale_snapshots"],20)
            self.assertEqual(row["late_joins"],1)

    def test_local_only_and_verified_rules(self):
        with patch.object(m.meter14,"run",side_effect=AssertionError):
            with self.assertRaises(ValueError):
                m.exercise("venue","a",{},3,"bad")
            with self.assertRaises(ValueError):
                m.check(None,{"slots":{}},2)
            for n in (True,1,9):
                with self.assertRaises(ValueError):
                    m.exercise("venue","a",{},n,"bad")
