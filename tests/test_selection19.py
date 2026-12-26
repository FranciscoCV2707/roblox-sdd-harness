"""La evidencia y los derechos pertenecen a una compilación. No hay llamadas de red ni jugadores ficticios en producción."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import gameplan as gp, playtest19, toolchain as tc, variants16 as v


class Selection(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        scope = patch.object(tc, "ROOT", self.root)
        scope.start()
        self.addCleanup(scope.stop)
        self.cli = argparse.ArgumentParser()
        v.register(self.cli.add_subparsers())
        self.place = self.root / "Base.rbxlx"
        self.place.write_bytes(b'<roblox version="4"><Item class="Workspace"/></roblox>')
        self.rows = self.call("generate", "--place", self.place, "--title", "Taller", "--four")["variants"]

    def call(self, action, *args):
        return v.run(self.cli.parse_args(["variants", action, "lab", *map(str, args)]))

    def sessions(self, slot, value=3, **changes):
        doc = playtest19.template(self.rows[slot]["sha256"], ["luz", "entrada"])
        doc.update(scenario="Intro", device="Movil", sessions=[
            dict(fun=4, replay=True, completed=True, crashed=False, errors=0, ratings=dict(luz=3, entrada=value))
            for _ in range(3)])
        doc["sessions"][0].update(changes)
        return doc

    def load(self, slot, doc):
        path = self.root / "sesiones.json"
        path.write_text(gp.encode(doc), encoding="utf8")
        return self.call("playtest", slot, "--file", path)

    def test_d_overrides_neither_base_nor_classic_mode(self):
        self.assertEqual(len({row["sha256"] for row in self.rows.values()}), 4)
        self.assertEqual(self.call("merge", "--pick", "entrada=d")["selection"]["entrada"], "d")
        other = v.run(self.cli.parse_args(["variants","generate","demo","--place",str(self.place),"--title","Juego"]))
        self.assertEqual(set(other["variants"]), set("abc"))
        for command in (["compare","demo","--pick","luz=d"], ["import","demo","d",str(self.place)]):
            with self.assertRaises(ValueError):
                v.run(self.cli.parse_args(["variants", *command]))

    def test_player_score_and_stability_comparison_and_final_recovery(self):
        self.assertIsNone(self.call("compare")["playtests"]["a"])
        draft = self.call("playtest", "d")
        self.assertIn('"fun": null', (self.root/draft["template"]).read_text())
        for slot, score in zip("abcd", [2,3,5,4]):
            self.load(slot, self.sessions(slot,score,crashed=slot=="c"))
        result = self.call("merge", "--auto-fix")
        self.assertEqual(result["selection"]["entrada"], "d")
        self.assertEqual(result["selection"]["luz"], "a")
        self.assertEqual(result["playtests"]["c"]["crashes"], 1)
        self.assertIn("Diversión", (self.root/result["board"]).read_text(encoding="utf8"))
        self.assertIn("cierres", gp.read(self.root/result["report"])["components"]["entrada"]["blocked"]["c"][0])
        self.rows["final"] = result
        self.load("final", self.sessions("final", crashed=True))
        audit = self.call("audit","--auto-fix")
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["recovery"]["sha256"], self.rows["a"]["sha256"])

    def test_missing_noncomparable_mutated_and_invalid_sessions(self):
        self.load("a", self.sessions("a"))
        self.load("d", dict(self.sessions("d",5), seed=20))
        result = self.call("compare")
        self.assertEqual(result["selection"]["entrada"], "a")
        for slot in "bcd":
            self.assertTrue(gp.read(self.root/result["report"])["components"]["luz"]["blocked"][slot])
        for invalid in (dict(self.sessions("a"), sessions=[]), self.sessions("a", 6), self.sessions("a", True),
                        self.sessions("a", errors=-1), self.sessions("a", name="dato"),
                        self.sessions("a", ratings={"entrada":4}), self.sessions("b")):
            with self.assertRaises(ValueError):
                self.load("a", invalid)
        with self.assertRaisesRegex(ValueError, "Salida bloqueada"):
            self.load("a", dict(self.sessions("a"), device="nombre@example.invalid"))
        metrics = self.root / "metrica.json"
        metrics.write_text(gp.encode(dict(device="PC", scenario="nombre@example.invalid", seed=42,
            place_sha256=self.rows["a"]["sha256"], samples=[dict(fps=60,ram_mib=200,load_ms=300)]*3)))
        with self.assertRaisesRegex(ValueError, "Salida bloqueada"):
            self.call("metrics", "a", metrics)
        self.call("import", "d", self.place)
        self.assertIsNone(self.call("playtest", "d")["current"])

    def test_group_keeps_common_best_and_manual_pick(self):
        path = self.root / "contrato.json"
        doc = self.call("contract")["contract"]
        for item in doc["components"].values():
            item["group"] = "conjunto"
        path.write_text(gp.encode(doc))
        self.call("contract", "--file", path)
        for slot, x, y in zip("abcd", [40,90,52,85], [50,60,95,80]):
            for name,val in (("luz",x), ("entrada",y)):
                self.call("evidence",slot,name,"--quality",val)
        self.assertEqual(self.call("compare")["selection"], dict(luz="d", entrada="d"))
        self.assertEqual(self.call("compare","--pick","luz=b")["selection"],dict(luz="b",entrada="b"))

    def test_real_syntax_failure_recovers_next_best_candidate(self):
        copy = self.root/"import.rbxlx"
        raw = (self.root / self.rows["d"]["place"]).read_bytes()
        copy.write_bytes(raw.replace(b"gui:Destroy()",b"return ("))
        self.call("import","d",copy)
        sha = self.call("contract")["components"]["entrada"]["d"]["sha256"]
        self.call("review","d","entrada","--reviewed","--sha256",sha)
        for slot,score in zip("abcd", [50,63,90,98]):
            self.call("evidence",slot,"entrada","--quality",score)
        self.assertEqual(self.call("compare")["selection"]["entrada"], "d")
        with self.assertRaises(ValueError):
            self.call("merge","--auto-fix","--pick","entrada=d")
        fixed = self.call("merge","--auto-fix")
        self.assertEqual(fixed["selection"]["entrada"], "c")
        self.assertEqual(fixed["repairs"][0]["replacements"], {"entrada":"c"})

    def test_licenses_and_proof_bound_to_precise_result(self):
        copy = self.root/"import.rbxlx"
        raw = (self.root/self.rows["d"]["place"]).read_bytes()
        copy.write_bytes(raw.replace(b"</roblox>",b'<Item class="Sound"><Properties>'
                                      b'<Content name="SoundId"><url>rbxassetid://987</url></Content>'
                                      b'</Properties></Item></roblox>'))
        self.call("import","d",copy)
        contract = self.call("contract","--discover")["contract"]["components"]
        sound = next(k for k, item in contract.items() if item["path"]=="Sound")
        flags = ("--pick",sound+"=d")
        with self.assertRaises(ValueError):
            self.call("merge", *flags, "--require-licenses")
        final = self.call("merge", *flags)
        draft = self.call("licenses","final","--init")
        self.assertEqual(draft["status"],"pending")
        self.assertEqual(draft["assets"]["rbxassetid://987"]["origins"][0]["slot"],"d")
        path = self.root/draft["template"]
        doc = gp.read(path)
        def submit():
            path.write_text(gp.encode(doc),encoding="utf8")
            return self.call("licenses","final","--register",path,"--reviewed")
        doc.update(reviewed_on="2026-12-26",reviewed_by="prueba-qa",runtime_reviewed=True)
        with self.assertRaises(ValueError):
            submit()
        for row in doc["assets"].values():
            row.update(author="QA", source="archivo local", license="own",proof="prueba-interna",
                       revision="01", modifications="sin cambios",commercial=True,roblox=True,third_party_checked=True)
        self.assertEqual(submit()["status"], "declared")
        self.assertTrue(any("declaración vigente" in msg for msg in self.call("audit")["pending"]))
        final = self.call("merge", *flags, "--require-licenses")
        with ZipFile(self.root/final["archive"]) as z:
            self.assertNotIn(b"prueba-interna", z.read("Resultado.json"))
        verified = self.call("audit")["licenses"]
        self.assertEqual(verified["status"], "declared")
        receipt = v.file(self.root / ".agent-team/variants/lab", verified["registry_sha256"], ".json")
        original = receipt.read_bytes()
        receipt.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "registro de permisos"):
            self.call("licenses", "final")
        receipt.write_bytes(original)
        self.call("merge","--pick","entrada=b")
        self.assertEqual(self.call("licenses","final")["status"], "pending")
        with self.assertRaises(ValueError):
            submit()
