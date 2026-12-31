"""Recibos, fuentes y capturas de prueba en un proyecto desechable, sin clientes ni cuentas."""
from copy import deepcopy
import os
import unittest
from unittest.mock import patch

import test_game27 as fixture
from test_evaluation25 import png
from test_studio27 import MARKER, xml
from tools.rbx import design27, dispatch27, forge27, game27, gameplan as gp, learn31, studio27, toolchain as tc


SLUG = "hatch-egg"
LU = "RBX-001-R1"
QA = "RBX-001-R2"
NAMES = ["map", "hud", "mobile", "other"]
BODY = "Reserva las esquinas para los controles."
HASHES = {k: tc.sha(BODY.encode()) for k in NAMES}


def observed(root, place, marker, *, execute, probes, expected_sha256):
    """Ejercicio del contrato de evidencias con dos imágenes generadas, sin abrir Studio."""
    studio27._copy(root, place, marker, expected_sha256)
    qa = fixture.simulated(root, place, marker, execute=execute, probes=probes, expected_sha256=expected_sha256)
    qa.update(seconds=4, interactions={})
    for screen, shot in qa["captures"].items():
        path = root/shot["image"]
        tc.write(path, png(screen == "mobile"))
        shot.update(play="stopped", restore="done", image_sha256=tc.file_sha(path), cases=dict.fromkeys(probes, True),
                    layout={"status": "ok"}, game_ui=False, menu=False, error_signals=0)
    studio27._finish(root, qa, probes)
    return qa


class Learn31(unittest.TestCase):
    def setUp(self):
        self.x = fixture.GameTests()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)
        self.db = tc.ROOT/".agent-team/knowledge31/learning.sqlite3"
        self.folder = self.x.folder
        self.cache = self.folder/"dispatch27"
        self.cache.mkdir(parents=True)
        commit = forge27.branch(self.folder, "tasks/impl-RBX-001-1", fixture.CODE)
        main = forge27.branch(self.folder, "main", fixture.CODE, [commit])
        build = tc.ROOT/"build/games/demo"
        place = build/"Juego.rbxlx"
        files = {**fixture.CODE, "Juego.rbxlx": xml().decode()}
        for name, src in files.items():
            tc.write(build/name, src.encode())
        info = dict(root="build/games/demo", hashes={k: tc.sha(v.encode()) for k, v in files.items()},
                    place_sha256=tc.file_sha(place))
        qa = observed(build, place, MARKER, execute=True, probes=[QA], expected_sha256=info["place_sha256"])
        verdict = dict(issues=[], cases={LU: True, QA: True}, coverage={"S00001": True})
        item = dict(author="claude", reviewer="antigravity", tests={LU: True}, verdict=verdict,
                    commit=commit, code=fixture.CODE)
        card = dict(id="mobile", topic="ui", source="external", sha256=HASHES["mobile"])
        guides = {SLUG: {"author": "### auto31-mobile\n" + BODY, "review": "### auto31-mobile\n" + BODY}}
        self.s = dict(id="criadero", source=gp.digest(fixture.IDEA), plan=self.x.plan,
                      knowledge=dict(tasks={SLUG: dict(author=[card], review=[card])}),
                      schema=5, assets={}, cfg=dispatch27.config(), rounds=3, guides=guides, ui={},
                      blender=False, production={}, matrix=None, reuse=None, auto_repair=False, epoch=0,
                      accepted={SLUG: item}, candidates={}, checks=verdict["cases"], attempts={}, transport=[],
                      status="verified", phase="complete", integrated=main, build=info, studio=qa, legacy=False)
        self.bind()

    def bind(self):
        s = self.s
        s["approval"] = s["digest"] = game27.scope(s)
        s["skill_turns"] = {}
        row, f, cases = design27.tasks(s["plan"])[0]
        item = s["accepted"][SLUG]
        for who, key in (("author", "impl-RBX-001-1"), ("reviewer", "review-RBX-001-1")):
            review = who == "reviewer"
            prompt = design27.work_prompt(s, {"S00001": self.x.first}, row, f, cases,
                                          item["code"] if review else {}, "", review)
            request = dict(prompt=prompt, exclude=item["author"] if review else None)
            raw = gp.encode(item["verdict" if review else "code"]).encode()
            receipt = dict(id=key, status="ready", agent=item[who], reason="received", session="roblox",
                           binding=dispatch27._binding(key, request, s["cfg"]),
                           ticket="1"*32, prompt_sha256=tc.sha(prompt.encode()), answer_sha256=tc.sha(raw))
            dispatch27._save(self.cache, receipt, new=key not in s["transport"])
            tc.write(dispatch27._answer(self.cache, key), raw)
            s["transport"].append(key)
            learn31.sent(s, {key: request}, {key: (SLUG, f, cases)}, review=review)

    def rank(self, role="author", topic="ui", hashes=HASHES):
        return learn31.rank(NAMES, role=role, topic=topic, hashes=hashes)

    def test_vote_once_per_idea_and_role_with_versioned_one_slot_influence(self):
        self.assertEqual(self.rank(), NAMES)
        self.assertFalse(self.db.exists())
        self.assertEqual(learn31.record(self.s), dict(status="saved", saved=2))
        self.assertEqual(learn31.record(self.s), dict(status="unchanged", saved=0))
        self.assertEqual(self.rank(), NAMES)
        self.s["source"] = gp.digest("Otra idea")
        self.bind()
        self.assertEqual(learn31.record(self.s)["saved"], 2)
        self.assertEqual(learn31.summary()["wins"], 4)
        self.assertEqual(self.rank(), ["map", "mobile", "hud", "other"])
        self.assertEqual(self.rank(role="review"), self.rank())
        self.assertEqual(self.rank(topic="audio"), NAMES)
        self.assertEqual(self.rank(hashes=dict(HASHES, mobile="0"*64)), NAMES)
        self.assertEqual(self.rank(hashes=None), NAMES)
        if os.name != "nt":
            self.assertEqual(self.db.stat().st_mode & 0o077, 0)
        raw = self.db.read_bytes()
        for word in (SLUG, "criadero", "antigravity", "mobile", BODY, "ServerScriptService"):
            self.assertNotIn(word.encode(), raw)

    def test_no_simulations_reuse_unchecked_or_tampered_receipts(self):
        for mutate in (
            lambda s: s.update(status="studio_pending"),
            lambda s: s.update(integrated="0"*40),
            lambda s: s.update(skill_turns={}),
            lambda s: s["accepted"][SLUG].update(source_project="otro"),
            lambda s: s["accepted"][SLUG].update(reviewer="claude"),
            lambda s: s["studio"].update(executed=False),
            lambda s: s["studio"].update(simulated=True),
            lambda s: s["studio"]["captures"]["desktop"]["visual"].update(sha256="0"*64),
            lambda s: s["studio"]["captures"]["mobile"].pop("play"),
            lambda s: s["studio"].update(place_sha256="0"*64),
            lambda s: s["checks"].update({QA: False}),
            lambda s: s["skill_turns"][SLUG]["author"].update(prompt="0"*64),
        ):
            s = deepcopy(self.s)
            mutate(s)
            self.assertEqual(learn31.record(s)["saved"], 0)
        dispatch27._answer(self.cache, "review-RBX-001-1").write_text("{}")
        self.assertEqual(learn31.record(self.s)["saved"], 0)
        self.assertFalse(self.db.exists())

    def test_missing_card_in_actual_prompt(self):
        self.s["guides"][SLUG]["author"] = "Otra guía."
        self.bind()
        self.assertEqual(learn31.record(self.s)["saved"], 0)

    def test_lune_only_penalizes_author_with_failed_local_check(self):
        for i in range(2):
            self.s["source"] = gp.digest(str(i))
            self.bind()
            candidate = dict(self.s["accepted"][SLUG], tests={})
            s = dict(self.s, phase="implement", candidates={SLUG: candidate}, accepted={}, integrated=None)
            for kind, ids in (("build", [LU]), ("lune", [QA]), ("review", [LU]), ("lune", [])):
                self.assertEqual(learn31.failure(s, [SLUG], kind=kind, failed=ids)["saved"], 0)
            self.assertEqual(learn31.failure(s, [SLUG], kind="lune", failed=[LU])["saved"], 1)
            self.assertEqual(learn31.failure(s, [SLUG], kind="lune", failed=[LU])["saved"], 0)
        self.assertEqual(learn31.summary()["failures"], 2)
        self.assertEqual(self.rank(), ["map", "hud", "other", "mobile"])
        self.assertEqual(self.rank(role="review"), NAMES)

    def test_attributable_regression_then_recovery_not_another_win(self):
        s = deepcopy(self.s)
        s.update(phase="studio", status="studio_pending", integrated=None)
        s["studio"].update(status="failed")
        self.assertEqual(learn31.failure(s, [SLUG], kind="studio")["saved"], 0)
        s["studio"]["cases"][QA] = False
        s["studio"]["captures"]["mobile"]["cases"][QA] = False
        self.assertEqual(learn31.failure(s, ["other"], kind="studio")["saved"], 0)
        self.assertEqual(learn31.failure(s, [SLUG], kind="studio")["saved"], 2)
        self.assertEqual(learn31.summary()["regressions"], 2)
        learn31.record(self.s)
        self.assertEqual(learn31.summary(), dict(status="ok", samples=2, wins=0, recovered=2,
                                                regressions=0, failures=0))

    def test_window_and_corruption(self):
        with patch.object(learn31, "WINDOW", 2):
            for i in range(3):
                self.s["source"] = gp.digest(str(i))
                self.bind()
                learn31.record(self.s)
        self.assertEqual(learn31.summary()["samples"], 4)
        self.db.write_bytes(b"not a database")
        self.assertEqual(learn31.summary()["status"], "unavailable")
        self.assertEqual(self.rank(), NAMES)
        self.assertEqual(learn31.record(self.s)["saved"], 0)

    def test_symlink_to_external_file_ignored(self):
        self.db.parent.mkdir()
        other = tc.ROOT/"other"
        other.write_text("no tocar")
        for file in (self.db, self.db.with_name(self.db.name+"-journal")):
            try:
                file.symlink_to(other)
            except OSError:
                self.skipTest("No se pueden crear enlaces en este sistema.")
            self.assertEqual(learn31.record(self.s)["status"], "unavailable")
            self.assertEqual(self.rank(), NAMES)
            self.assertEqual(other.read_text(), "no tocar")
            file.unlink()


class LearningRoundTrip(unittest.TestCase):
    def test_resume_uses_original_receipts_and_does_not_repeat_votes(self):
        x = fixture.GameTests()
        x.setUp()
        self.addCleanup(x.doCleanups)
        x.need_tools()

        def batch(folder, cfg, requests, **options):
            results = x.batch(folder, cfg, requests, **options)
            cache = folder/"dispatch27"
            cache.mkdir(exist_ok=True)
            for key, reply in results.items():
                request = requests[key]
                raw = reply["output"].encode()
                row = dict(id=key, agent=reply["agent"], reason="received", session=cfg["session"],
                           ticket=gp.digest(key)[:32], status="ready", declined=[], answer_sha256=tc.sha(raw),
                           binding=dispatch27._binding(key, request, cfg), prompt_sha256=tc.sha(request["prompt"].encode()))
                dispatch27._save(cache, row, new=True)
                tc.write(dispatch27._answer(cache, key), raw)
            return results

        with patch.object(dispatch27, "batch", side_effect=batch), patch.object(studio27, "check", side_effect=observed):
            draft = x.create("--offline-skills", *fixture.QUOTA)
            candidate = x.run_game("approve", "--digest", draft["digest"], *fixture.QUOTA)
            self.assertEqual(candidate["status"], "studio_pending")
            state, _ = game27.read(x.folder)
            self.assertEqual(set(state["skill_turns"][SLUG]), {"author", "review"})
            count = sum(map(len, state["knowledge"]["tasks"][SLUG].values()))
            self.assertGreater(count, 0)
            self.assertEqual(learn31.summary()["samples"], 0)
            self.assertEqual(x.run_game("resume", "--studio-qa")["status"], "verified")
            x.run_game("status")
            x.run_game("resume")
            self.assertEqual(learn31.summary()["wins"], count)
            self.assertEqual(x.turns, ["plan", "impl-RBX-001-1", "review-RBX-001-1"])
