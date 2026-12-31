"""Cobertura de integración. Transporte, crítica y Studio simulados, sin publicar recursos."""
from copy import deepcopy
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import test_game27 as t
from tools.rbx import (catalog29, forge27, game27, guides28, preview29, review29, skill_router,
                       stages29, toolchain as tc)


def critique(score=0, blocked=True):
    return dict(scores={k: int(v*score) for k, v in review29.RUBRIC.items()},
                observations=["<img src=x> observación de la toma."],
                fixes=["Contenido del crítico que nunca debe salir del proceso local."],
                blockers=["La ruta está tapada."] if blocked else [])


class Game29(unittest.TestCase):
    def setUp(self):
        x = self.x = t.GameTests()
        x.setUp()
        self.addCleanup(x.doCleanups)
        self.run_game = x.run_game

    def fixture(self, *opts):
        self.x.need_tools()
        p = patch.object(t.dispatch27, "batch", side_effect=self.x.batch)
        self.dispatch = p.start()
        self.addCleanup(p.stop)
        q = patch.object(t.studio27, "check", side_effect=t.simulated)
        self.studio = q.start()
        self.addCleanup(q.stop)
        result = self.x.create(*t.QUOTA, *opts)
        self.assertEqual(result["status"], "approval_required", result["notices"])
        return result["digest"]

    def test_automatic_prompts_and_private_contract(self):
        refs = {"S00001": "Un mundo con faroles y viento. Texturas y música de ambiente."}
        self.assertEqual(stages29.choose("auto", refs, {}), list(stages29.KEYS))
        self.assertFalse(stages29.choose("off", refs, {}))
        self.assertFalse(stages29.choose("auto", {"S00001": "Combinar dos números sin música."}, {}))
        prompt = t.design.plan_prompt("Bosque", refs, {}, workshops=stages29.KEYS)
        t.dispatch27._privacy(t.dispatch27._task(prompt, "a"*32))
        for k in stages29.KEYS:
            self.assertIn(stages29.module(k).GUIDE, prompt)
        with self.assertRaises(ValueError):
            t.design.combine([self.x.plan, dict(self.x.plan, environment=dict(lighting="day"))])

    def test_all_stages_in_one_candidate_and_integrity(self):
        x = self.x
        x.first = "Abrir huevos junto al camino en una plaza con luces, textura de papel y sonido de viento."
        x.plan.update(environment=dict(world=dict(biome="plaza", size=[48, 48]), wind=[0,0,-15],
                                       banners=[dict(at=[0, 10, -14], count=3)], lighting="sunset"),
                      artstage=dict(surfaces=[dict(id="Skin", style="paper", color="#BD705F")]),
                      soundstage=dict(previews={"paso":"step"}, soundfont=True))
        token = self.fixture()
        result = self.run_game("approve", "--digest", token, *t.QUOTA)
        self.assertEqual(result["status"], "studio_pending", result["notices"])
        self.assertEqual(result["budget"]["reserved"], 3)
        self.assertEqual(result["workshops"]["environment"]["banners"], 3)
        self.assertFalse(result["workshops"]["soundstage"]["runtime"])
        root = x.root/result["build"]
        self.assertTrue((root/"art/Skin/normal.png").exists())
        self.assertTrue((root/"src/client/Environment.client.luau").exists())
        self.assertTrue((root/"audio/music-skill/song.json").exists())
        self.assertIn("GameEnvironment", self.dispatch.call_args_list[1].args[2]["impl-RBX-001-1"]["prompt"])
        with patch.object(stages29, "produce", side_effect=AssertionError):
            ready = self.run_game("resume", "--studio-qa")
        self.assertTrue(ready["ready"])
        self.assertEqual(ready["budget"]["reserved"], 3)
        (root/"audio/previews/paso-1.wav").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "modificada"):
            self.run_game("audit")

    def test_approved_aliases_and_reserved_paths(self):
        assets = {"Color": dict(kind="material", id=3456789, permission="Archivo autorizado por su autor.")}
        game27.write(self.x.root, "media.json", assets)
        self.assertEqual(t.design.assets("media.json"), assets)
        p = self.x.plan
        p["environment"] = dict(lighting="sunset")
        refs = {"S00001":"Luz de atardecer en el criadero."}
        with self.assertRaisesRegex(ValueError, "desactivados"):
            t.design.validate(p, refs, workshops="off")
        for path in ("src/server/Environment.server.luau", "src/server/ArtAssets/Bad.luau",
                     "src/client/Soundstage.client.luau", "src/client/ArtStage.luau"):
            other = deepcopy(p)
            other["features"][0]["files"].append(path)
            with self.assertRaises(ValueError):
                t.design.validate(other, refs)
        p["soundstage"] = dict(events={"paso":["Color"]})
        with self.assertRaises(ValueError):
            t.design.validate(p, refs, assets=assets)

    def test_failure_of_local_renderer_never_calls_an_agent(self):
        self.x.plan["environment"] = dict(lighting="day")
        token = self.fixture()
        with patch.object(stages29, "produce", side_effect=OSError("Taller en pausa")):
            failed = self.run_game("approve", "--digest", token, *t.QUOTA)
        self.assertEqual(failed["status"], "workshop_pending")
        done = self.run_game("resume", "--studio-qa")
        self.assertTrue(done["ready"])
        self.assertEqual(self.dispatch.call_count, 3)

    def test_visual_judge_preserves_build_and_human_verdict_is_bound(self):
        token = self.fixture("--vision-model", "vision:tiny")
        with patch.object(review29.eyes, "critique", return_value=critique()) as judge:
            held = self.run_game("approve", "--digest", token, *t.QUOTA, "--studio-qa")
            self.assertEqual(held["status"], "visual_review")
            self.assertFalse(held["ready"])
            self.assertNotIn("<img src=x>", (self.x.folder/"Resumen.html").read_text())
            with self.assertRaises(ValueError):
                self.run_game("resume", "--accept-visual", "wrong")
            done = self.run_game("resume", "--accept-visual", held["place_sha256"])
            self.assertTrue(done["ready"])
            self.assertEqual((judge.call_count, self.dispatch.call_count), (1, 3))

    def test_visual_repair_only_once_and_only_fixed_feedback(self):
        token = self.fixture()
        old = t.CODE[t.CLIENT]
        edited = old.replace("print(player:", 'print("Resultado", player:')
        with patch.object(review29.eyes, "critique", side_effect=[critique(), critique(.45)]) as judge:
            def responses(folder, cfg, reqs, **opts):
                if "impl-RBX-001-2" in reqs:
                    prompt = reqs["impl-RBX-001-2"]["prompt"]
                    self.assertNotIn("Contenido del crítico", prompt)
                    self.assertIn(review29.ADVICE["focus"], prompt)
                    with patch.dict(t.CODE, {t.CLIENT: edited}):
                        return self.x.batch(folder, cfg, reqs, **opts)
                return self.x.batch(folder, cfg, reqs, **opts)
            self.dispatch.side_effect = responses
            held = self.run_game("approve", "--digest", token, *t.QUOTA, "--studio-qa",
                                 "--vision-model", "visor:1", "--visual-repair", "hatch-egg")
            self.assertEqual(held["status"], "visual_review", held["notices"])
            self.assertTrue(held["visual_repair_used"])
            self.assertGreater(held["critique"]["comparison"]["change"], 0)
            again = self.run_game("resume", *t.QUOTA, "--studio-qa", "--visual-repair", "hatch-egg")
            self.assertEqual(again["budget"]["reserved"], 5)
            self.assertEqual((judge.call_count, self.studio.call_count), (2, 2))

    def test_missing_visual_model_has_explicit_recovery(self):
        with self.assertRaises(ValueError):
            self.x.create("--vision-model", "vision:cloud")
        token = self.fixture("--vision-model", "vision:tiny")
        with patch.object(review29.eyes, "critique", side_effect=ValueError("Falta el modelo")):
            pending = self.run_game("approve", "--digest", token, *t.QUOTA, "--studio-qa")
        self.assertEqual(pending["status"], "vision_pending")
        self.assertFalse(pending["ready"])
        done = self.run_game("resume", "--defer-vision")
        self.assertTrue(done["ready"] and done["vision_deferred"])
        self.assertEqual(self.dispatch.call_count, 3)

    def test_v28_resumes_with_original_digest(self):
        token = self.fixture()
        s, _ = game27.read(self.x.folder)
        s.update(schema=2)
        s.pop("production")
        s["guides"] = {k:v["author"] if isinstance(v,dict) else v for k,v in s["guides"].items()}
        s["digest"] = game27.scope(s)
        self.assertNotEqual(token, s["digest"])
        game27.persist(self.x.folder, s)
        r = self.run_game("approve", "--digest", s["digest"], *t.QUOTA, "--studio-qa")
        self.assertTrue(r["ready"])
        self.assertEqual(r["digest"], s["digest"])

    def test_preview_local_only_and_cache(self):
        self.x.need_tools()
        scene = dict(environment=dict(lighting="mist"))
        game27.write(self.x.root, "scene.json", scene)
        with patch.object(t.dispatch27, "batch", side_effect=AssertionError):
            first = preview29.create("isla", "scene.json")
            with patch.object(stages29, "produce", side_effect=AssertionError):
                self.assertEqual(first, preview29.create("isla", "scene.json"))
        self.assertFalse(first["ready"])
        self.assertEqual(first["turns"], 0)
        self.assertTrue((self.x.root/first["place"]).exists())
        game27.write(self.x.root, "scene.json", dict(scene, source="not allowed"))
        with self.assertRaises(ValueError):
            preview29.create("isla", "scene.json")

    def test_catalog_cannot_load_unregistered_third_party(self):
        result = catalog29.listing()
        self.assertEqual((result["count"],result["repositories"]), (152,51))
        self.assertEqual(sum(r["priority"] for r in result["items"]), 9)
        with patch.object(t.dispatch27, "batch", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "Falta la ficha"):
                self.x.create(*t.QUOTA, "--guide", "unknown")
            with self.assertRaises(ValueError):
                self.x.create(*t.QUOTA, "--guide-budget", "4001")

    def test_expanded_context_only_for_explicit_local_matching_author(self):
        name = "c29-roblox-lighting"
        reference = catalog29.index()["roblox-lighting"]
        catalog = skill_router.catalog()
        text = "### "+name+"\n"+"Probar la luz de cada esquina. "*56
        catalog[name] = dict(strong=["faroles"], keywords=[], revision=reference["revision"],
                             source="https://github.com/"+reference["repo"], sha256=tc.sha(text.encode()),
                             block_bytes=len(text.encode()))
        loader = skill_router.load_block
        def load(key, entry):
            return text if key == name else loader(key, entry)
        plan = self.x.plan
        plan["features"][0]["goal"] = "Preparar faroles y luz sobre el criadero."
        with patch.object(skill_router, "catalog", return_value=catalog), patch.object(skill_router,"load_block",side_effect=load):
            frozen = catalog29.freeze(["roblox-lighting"], 800)
            regular = guides28.guides(plan, by_role=True)["hatch-egg"]
            extended = guides28.guides(plan, by_role=True, approved=frozen, budget=800)["hatch-egg"]
            self.assertNotIn(text, regular["author"])
            self.assertIn(text, extended["author"])
            self.assertLessEqual(skill_router.tokens(extended["author"]), 800)
            self.assertLessEqual(skill_router.tokens(extended["review"]), 300)
            self.assertNotIn(text, extended["review"])
            catalog[name]["sha256"] = "1"*64
            with self.assertRaises(ValueError):
                guides28.guides(plan, approved=frozen, budget=800)

    def test_performance_bounded_and_aggregated(self):
        raw = dict(frames=[16]*42+[60]*3, memory=511, instances=15300, growth=20, delta=301)
        result = review29.performance(raw)
        self.assertEqual(result["p95_ms"],60)
        self.assertEqual(len(result["warnings"]), 2)
        for bad in [None, {}, dict(raw, frames=[1]*46), dict(raw, frames=[float("nan")]), dict(raw, memory=False)]:
            self.assertEqual(review29.performance(bad), {"status":"unavailable"})
