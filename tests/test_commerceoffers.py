import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import commerceoffers as co, shop, toolchain as tc, worldkit


class CommerceTests(unittest.TestCase):
    def test_lune_ledger(self):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune")
        self.assertIn("RECEIPT OK",tc.run("lune","run","tools/commercekit/check-receipt.luau",capture=True))

    def test_reject_invalid_offers(self):
        product = dict(label="Estrellas", key="pack", version=1, id=30, amount=100)
        self.assertEqual(co.catalog({"products":[product], "passes":[], "universe":54})["products"], [product])
        for bad in (dict(products=[product, product]), dict(products=[dict(product, amount=-4)]),
                    dict(products=[dict(product, id=True)]), dict(products=[]), dict(universe=1,enabled=True),
                    dict(products=[dict(product,key="bad key")]), dict(products=[dict(product,label="x\ny")])):
            with self.assertRaises(ValueError):
                co.catalog(dict({"products":[product], "passes":[], "universe":54}, **bad))

    def test_generated_model_is_disabled(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            spec=dict(id="taller", seed=34, title="La fragua", players=1, cooperative=False,
                      reset_seconds=8, persistence=True, monetization="cosmetics",
                      palette=dict.fromkeys(("sky","ground","accent","secondary","ink"),"111122"),
                      goals=[dict(id="mine",kind="collect",label="Oro",count=2,reward=30,grant=1),
                             dict(id="forge",kind="craft",label="Espada",count=1,reward=90,cost=1)])
            worldkit.build(spec, root)
            state=co.install(spec,root)
            self.assertEqual(state["shop"],"sandbox")
            self.assertFalse(state["sales"])
            self.assertTrue(state["commercial_blockers"])
            self.assertEqual(state["simulation"]["base_score"],120)
            self.assertEqual(len(state["simulation"]["profiles"]),6)
            self.assertIn("enabled = false",(root/"src/shared/Offers.luau").read_text(encoding="utf-8"))
            if tc.resolve("rojo"):
                tc.run("rojo","build",str(root / "default.project.json"),"-o",str(root / "test.rbxlx"),capture=True)
                place=(root / "test.rbxlx").read_text(encoding="utf-8")
                self.assertEqual(place.count("market.ProcessReceipt ="),1)
                self.assertIn("CommerceGranted",place)

    def test_commercial_intent_requires_live_mode(self):
        template=tc.ROOT/"tools/shop"
        with tempfile.TemporaryDirectory() as folder, patch.object(tc,"ROOT",Path(folder).resolve()):
            shutil.copytree(template,tc.ROOT/"tools/shop")
            self.assertTrue(shop.inspect()["ready"])
            (tc.ROOT/"game.plan.json").write_text('{"monetization":"support"}')
            state=shop.inspect()
            self.assertFalse(state["ready"])
            self.assertFalse(state["sales_ready"])
            self.assertTrue(state["technical"])
            self.assertTrue(state["blockers"])

    def test_simulated_sales_still_blocked_after_successful_receipt_suite(self):
        from tools.rbx import factory
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            shutil.copytree(tc.ROOT/"tools/shop",root/"tools/shop")
            for rel in shop.TARGETS:
                (root/rel).parent.mkdir(parents=True,exist_ok=True)
            with patch.object(tc,"ROOT",root):
                (root/"game.plan.json").write_text('{"monetization":"cosmetics"}')
                shop.install()
                with patch.object(tc,"run",return_value="".join(f"ok {i} - test\n" for i in range(1,7))+"1..6\n"):
                    shop.simulate()
                state=shop.inspect()
                self.assertTrue(state["technical"])
                self.assertFalse(state["sales_ready"])
                clean=dict(ready=True,gaps=[],blockers=[])
                gate=factory.assess("Kit",clean,clean,state,[])
                self.assertTrue(gate["playtest"])
                self.assertFalse(gate["commercial_candidate"])
