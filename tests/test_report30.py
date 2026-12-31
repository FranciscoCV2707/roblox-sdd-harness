"""El catálogo orienta, la matriz acredita y las tomas aportan observaciones separadas."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_game27 as t
from tools import rbx
from tools.rbx import report27, report30, review29


def sample():
    item = dict(id="33.02", titulo='Mesa "A" <script>prueba</script>', area="Gestión", tipo="Género",
                cobertura="sin skill", skill=None, prueba="Reservar una mesa.", estado="planificado",
                criterios=["RBX-001-R1"], evidencia=[], nota="Solo una silla.", guia=True, origen="explícito",
                ref="S00001", descripcion="Coordina la reserva.")
    return dict(items=[item], sugeridos=[dict(id="33.04", titulo="Comandas", area="Gestión")],
                summary=dict(total=1, verificados=0, pendientes=1, excluidos=0))


class Report30(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        p = patch.object(t.tc, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def test_report_keeps_guide_and_check_results_separate(self):
        plan = t.example()
        keys = [k for _, _, cases in t.design.tasks(plan) for k in cases]
        s = dict(schema=4, plan=plan, accepted={}, manual={}, checks=dict.fromkeys(keys, True),
                 integrated="a"*40, status="verified", build=None, studio=None, id="demo", phase="complete",
                 source="b"*64, blocks=1, approval="huella", digest="huella", waiting={}, notices=[], events=[],
                 cfg=dict(agents=["codex", "claude"], agent_turns={"claude": 3}), attempts={}, rounds=2,
                 agent_usage={"claude": {"reserved": 2, "pending": 1, "limit": 3}},
                 production={"budget": 400}, reuse={"project": "otro"}, reused=["hatch-egg"], assets={},
                 matrix={"selected": ["33.02"]})
        report27.recovery28.init(s)
        data = sample()
        with patch.object(rbx, "coverage30", create=True) as coverage:
            coverage.report.return_value = data
            result = report27.render(self.root, s, {"S00001": "Diseño."})
        self.assertFalse(result["ready"])
        self.assertEqual(result["coverage"]["pendientes"], 1)
        self.assertNotIn("matrix", result)
        audit = t.gp.read(self.root/"audit.json")
        self.assertEqual(audit["matrix"], data)
        self.assertEqual(audit["reuse_source"], "otro")
        self.assertEqual(audit["reused"], ["hatch-egg"])
        self.assertEqual(audit["agent_turns"], {"claude": 3})
        html = (self.root/"Resumen.html").read_text(encoding="utf-8")
        for text in ("400 tokens", "Criterios", 'href="#test-RBX-001-R1"', 'id="test-RBX-001-R1"',
                     "2 turnos reservados · 1 sin confirmar", 'href="#ref-S00001"', 'id="ref-S00001"',
                     "explícito", "hatch-egg", "claude · 3", "Comandas", "puntos.json", "faltan"):
            self.assertIn(text.casefold(), html.casefold())
        self.assertNotIn("<script>prueba", html)
        self.assertIn("&lt;script&gt;prueba", html)
        s.pop("matrix")
        self.assertTrue(report27.render(self.root, s, {"S00001":"Otro"})["ready"])
        self.assertNotIn("data-point=", (self.root/"Resumen.html").read_text(encoding="utf-8"))

    def test_entire_matrix_without_dispatch_or_false_positives(self):
        x = t.GameTests()
        x.setUp()
        self.addCleanup(x.doCleanups)
        with patch.object(t.dispatch27, "batch", side_effect=AssertionError("No hay cuota declarada.")):
            result = x.create("--points", "01.01-36.24", "--auto-skills", "--auto-coverage",
                              "--agent-turns", "codex=1", "--no-extra-cost")
        self.assertEqual(result["status"], "quota_required")
        self.assertEqual(result["coverage"], dict(total=864, pendientes=864, verificados=0, excluidos=0))
        audit = t.gp.read(x.folder/"audit.json")
        self.assertEqual(len(audit["matrix"]["items"]), 864)
        self.assertFalse(any(x["evidencia"] for x in audit["matrix"]["items"]))
        self.assertEqual((x.folder/"Resumen.html").read_text(encoding="utf-8").count("data-point="), 864)

    def test_static_rows_and_only_constant_script_allowed(self):
        data = sample()
        data["items"].append(dict(data["items"][0], id="33.03", estado="excluido", area='X" onclick="Y',
                                  origen="excluido", evidencia=['</script><img src=x>']))
        html = report30.matrix_html(data)
        self.assertEqual(html.count("data-point="), 2)
        self.assertNotIn(' onclick="Y', html)
        self.assertNotIn('<img', html)
        self.assertIn("d.state !== 'excluido'", html)
        code = html.split('<script type="text/javascript">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(code, report30.SCRIPT)
        self.assertIn(b64encode(sha256(code.encode()).digest()).decode(), report30.CSP)
        data["items"] = []
        html = report30.matrix_html(data)
        self.assertIn("Comandas", html)
        self.assertNotIn("<script", html)

    def test_static_scene_and_models_do_not_invent_studio_observations(self):
        s = dict(plan={"environment": dict(world=dict(size=[40, 40]), paths=[[[0, 0, 0], [0, 0, 30]]]),
                       "models":[dict(id="Farol", at=[19, 2, 0], parts=[dict(at=[2, 1, 0])])]},
                 ui={"technical_score": 82})
        result = report30.visual_audit(s)
        self.assertEqual(result["models_planned"], 1)
        self.assertEqual(result["models_inspected"], 0)
        self.assertEqual(len(result["alerts"]), 2)
        self.assertFalse(result["generated"])
        self.assertEqual(result["views"], {})
        s["build"] = dict(models=dict(items=[dict(id="Farol", preview={"warnings":["Revisa la silueta."]})]),
                          workshops={"environment":{"runtime":True}})
        html = report30.visual_html(report30.visual_audit(s))
        for text in ("estimada", "silueta", "Faltan las capturas", "1/1"):
            self.assertIn(text, html)

    def test_gameplay_and_menu_occupancy_distinguished(self):
        shot = dict(layout=dict(status="observed", metrics={"coverage_pct": 27}),
                    visual=dict(status="review", findings=["Contraste bajo."], metrics={"luma_span": 8}))
        qa = dict(captures={"desktop": dict(shot,menu=True)}, interactions={"Caso1":{"mobile":shot}})
        data = report30.visual_audit({"studio":qa})
        self.assertEqual(len(data["views"]["inicio · desktop"]["findings"]), 1)
        self.assertEqual(len(data["views"]["Caso1 · mobile"]["findings"]), 2)
        html = report30.visual_html(data)
        for text in ("HUD ≈ 27", "Menú ≈ 27", "20 %", "Rango de luminancia 8"):
            self.assertIn(text, html)

    def test_single_local_critique_with_compact_context(self):
        plan = t.example()
        plan.update(environment={"lighting":"day"}, models=[{"id":"Farol"}],
                    interface=dict(start="Inicio", family="arena"), extra="fuera")
        shots = {}
        for name in ("desktop", "mobile"):
            f = self.root/(name+".png")
            f.write_bytes(name.encode())
            shots[name] = dict(image=f.name, image_sha256=t.tc.file_sha(f))
        s = dict(studio=dict(captures=shots, place_sha256="x"), plan=plan, vision_model="visual:local")
        verdict = dict(scores=review29.RUBRIC, observations=["Lectura clara."], fixes=[], blockers=[])
        with patch.object(review29.eyes, "critique", return_value=verdict) as critique:
            self.assertEqual(review29.judge(s, self.root), review29.judge(s, self.root))
            self.assertEqual(critique.call_count, 1)
            brief = json.loads(critique.call_args.args[1])
        self.assertEqual(brief["modelos"], ["Farol"])
        self.assertEqual(brief["escenario"]["luz"], "day")
        self.assertEqual(brief["interfaz"]["inicio"], "Inicio")
        self.assertNotIn("extra", brief)
