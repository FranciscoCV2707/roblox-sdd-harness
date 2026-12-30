from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import (guides26, policy25, skill_cli, skill_exchange21, skill_router as router,
                       uicompose, uidirection, uiqa, uirefine, uispec)


class MobileGuides(TestCase):
    def test_sources_routing_and_cost(self):
        all_cards = guides26.index()
        self.assertEqual(len(all_cards), 10)
        self.assertEqual(len({card["source"] for card in all_cards.values()}), 4)
        for key, row in all_cards.items():
            self.assertRegex(row["blob"], r"^[a-f0-9]{40}$")
            self.assertIn(row["revision"] + "/" + row["upstream"], row["reference"])
            self.assertIn(key, router.select(dict(name=key))["selected"])
        self.assertTrue(all(row["match"] for row in skill_cli.benchmark()["mobile"]))
        query = dict(name="Interfaz móvil HUD para celular que no se vea genérica")
        with patch.object(router, "load_block", wraps=router.load_block) as read:
            result = router.select(query)
            self.assertTrue({"roblox-ui-mobile", "roblox-ui-identity"} <= set(result["selected"]))
            self.assertLessEqual(read.call_count, 3)
            self.assertLessEqual(result["estimated_tokens"], router.DEFAULT_BUDGET)
            self.assertNotIn("https:", result["context"])
        self.assertIn("seguridad", router.select(dict(name=query["name"] + " y RemoteEvent"))["selected"])
        self.assertFalse(set(all_cards) & set(router.select(dict(name="Optimizar CPU en celular"))["selected"]))

    def test_offline_export_and_pins(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            shutil.copytree(router.ROOT / "skills", root / "skills")
            data = skill_exchange21.pack("juego", ["roblox-ui-review","roblox-ui","brain-ui"], root)
            self.assertFalse(data["sent"] or data["installed"])
            self.assertTrue({"MIT.md", "UI-MIT.md", "LICENSE.md"} <= data["notices"].keys())
            for name in ("roblox-ui-review.md", "index.json", "NOTICE.md"):
                path = root / "skills" / "guides26" / name
                original = path.read_bytes()
                path.write_bytes(original+b"!")
                with self.assertRaisesRegex(ValueError, "Integridad"):
                    router.audit(root)
                path.write_bytes(original)

    def test_distinct_reviewers_and_public_context(self):
        agents = list(policy25.AGENTS)
        cfg = dict(agents=agents, rotate=False, blocked=[], model="opencode-go/mock")
        reviewers = [policy25.candidates(cfg, author, exclude=author)[0] for author in agents]
        self.assertEqual(reviewers, agents[1:] + agents[:1])
        for query, key in (("tycoon", "studs"), ("naves", "scifi"), ("café", "identity")):
            task = guides26.briefing(query+" NO_EXPORTAR")
            self.assertIn(key, task)
            self.assertNotIn("NO_EXPORTAR", task)
            self.assertNotIn("https:", task)
        self.assertIn("roblox-ui-review", guides26.briefing("", review=True))


class MobileRules(TestCase):
    def setUp(self):
        self.spec = uicompose.arrange(uispec.generate("vista", "Prueba", screens=[
            "menu","hud","inventory","settings"]), uidirection.direction(family="kitchen"))

    def test_adaptive_hud_every_family(self):
        for family in uidirection.FAMILIES:
            for mode in ("rail", "hotbar", "hud"):
                spec = uicompose.arrange(self.spec, uidirection.direction(family=family), layouts={"hud": mode})
                report = uiqa.audit(spec)
                self.assertTrue(report["passed"], (family, mode, report["issues"]))
                self.assertGreaterEqual(report["mobile"]["devices"], 12)
                self.assertEqual(report["mobile"]["artistic_review"], "pending")
                samples = report["estimates"]["hud"]
                for name, row in samples.items():
                    self.assertLessEqual(max(row["fraction"],row["fraction_long"]), .20, (mode, name))
                    self.assertTrue(row["first_action_visible"], (mode, name))
                if mode != "hotbar":
                    self.assertTrue(samples["compacto"]["paired"])

    def test_fix_does_not_rewrite_actions_or_labels(self):
        self.spec["screens"][1]["layout"] = "panel"
        for item in self.spec["screens"][0]["items"][:2]:
            item["primary"] = True
        original = deepcopy(self.spec)
        new, result = uirefine.refine(self.spec)
        before = result["history"][0]
        self.assertIn("occlusion", before["penalties"]["hud"])
        self.assertIn("competing", before["penalties"]["menu"])
        self.assertFalse(result["review"]["blockers"])
        self.assertNotIn("competing", result["review"]["penalties"].get("menu", {}))
        self.assertEqual(self.spec, original)
        self.assertEqual(uicompose.contract(new), uicompose.contract(original))
        self.assertEqual([x["text"] for p in new["screens"] for x in p["items"]],
                         [x["text"] for p in original["screens"] for x in p["items"]])

    def test_generic_copy_and_repeated_undifferentiated_boxes(self):
        menu = self.spec["screens"][0]
        menu["layout"] = "panel"
        for i in range(6):
            menu["items"].append(dict(id=f"aux-{i}",kind="button",action=f"aux-{i}",text="Button 1"))
        for row in menu["items"]:
            row.pop("icon", None)
            row.pop("primary", None)
        review = uirefine.evaluate(self.spec)
        self.assertTrue({"placeholder","flat","duplicate"} <= review["penalties"]["menu"].keys())
        self.assertLess(review["technical_score"], 85)
        self.assertNotIn("Button 1", str(review["mobile"]))
