"""Expedientes sintéticos, validación independiente y crítica de visión local simulada."""
from argparse import ArgumentParser
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape

from tools.art import pixels
from tools.rbx import ui, uiblind as m, uidirection


class BlindTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Variantes ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        root = patch.object(m.tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        parser = ArgumentParser()
        m.options(parser.add_subparsers())
        self.args = parser.parse_args(["blind", "viaje", "--tour", self.fixture()])

    def fixture(self, style="journal", inputs=2, rojo=False):
        key = "viaje"
        base = m.uispec.generate(key, "Prueba", screens=["menu", "inventory"])
        spec = m.uicompose.arrange(base, uidirection.direction(family=style))
        digest = m.gp.digest(spec)
        source = m.uiclient.render(spec)
        marker = "UI_" + digest[:32]
        run = ui.build(spec, studio=rojo)
        folder = m.art.local(run["client"]).parent
        place = folder/"demo.rbxlx"
        if not rojo:
            xml = '<roblox><string>' + marker + '</string><Item class="LocalScript"><Properties>'
            xml += '<ProtectedString name="Source">' + escape(source) + '</ProtectedString></Properties></Item></roblox>'
            place.write_bytes(xml.encode())
            run["sha256"][place.name] = m.art.fingerprint(place)
            m.art.save(folder/"report.json", run)
        steps = m.uitour.itinerary(spec, None)
        target = folder / "tour-author"
        target.mkdir()
        frames = []
        for idx, step in enumerate([dict(expected="menu", button="", action=""), *steps]):
            screen = step["expected"]
            page = next(p for p in spec["screens"] if p["id"] == screen)
            items = [dict(id=x["id"], x=16, y=100+i*64, width=270, height=56, fits=True)
                     for i, x in enumerate(page["items"])]
            layout = dict(screen=screen, width=320, height=540, canvasHeight=540, items=items)
            png = pixels.png(160, 160, bytes([10, 22, idx*12, 255, 250, 232, 231, 255])*12800)
            (target/f"{idx:02}.png").write_bytes(png)
            frames.append(dict(count=idx, last=step["button"], action=step["action"], viewport=[320, 540],
                               clipped=0, inputs=inputs if idx else 0, frame_ms=18.0,
                               layout=layout, review=m.uiqa.geometry(spec, layout),
                               image=dict(sha256=m.tc.sha(png), width=160, height=160)))
        tour = dict(id=key, digest=digest, marker=marker, passed=True, issues=[], preview=False,
                    transport="studio-mcp", studio="demo-tested", light="day", input="keyboard", steps=steps,
                    place_sha256=m.art.fingerprint(place), client_sha256=m.tc.sha(source.encode()), frames=frames)
        m.art.save(target/"tour.json", tour)
        return ui.relative(target/"tour.json")

    def test_integrity_only_never_calls_vision(self):
        self.args.tour.append(self.fixture("orbit", 1))
        with patch.object(m.eyes, "critique") as critique:
            result = m.blind(self.args)
            critique.assert_not_called()
        self.assertEqual(result["technical_leader"], "B")
        self.assertEqual(sum(result["pending"].values()), 100)
        self.assertEqual(result["scope"], "evidence-only")
        self.assertIsNone(result["suggested"])
        self.assertIsNone(result["total"])
        self.assertFalse(result["approved"] or result["published"])
        self.assertEqual(m.gp.read(self.root / result["report"]), result)

    def test_local_vision_is_blind_and_limited(self):
        self.args.vision = "local:test"
        self.args.tour.append(self.fixture("orbit"))
        def respond(endpoint, body):
            self.assertEqual(endpoint, "/api/chat")
            self.assertEqual(body["model"], self.args.vision)
            request = body["messages"][1]
            self.assertEqual(len(request["images"]), 4)
            for name in ("author", "viaje", "orbit", "journal", "build/", "candidate"):
                self.assertNotIn(name, request["content"])
            assessment = dict(scores=dict(m.VISION, identity=14), observations=["Veo las opciones."],
                              blockers=["Texto ilegible."] if call.call_count == 2 else [], fixes=[])
            return dict(done=True, done_reason="stop", model=self.args.vision,
                        message=dict(role="assistant", content=json.dumps(assessment)))
        with patch.object(m.eyes, "_check_model"), patch.object(m.eyes, "_post", side_effect=respond) as call:
            result = m.blind(self.args)
        self.assertEqual(call.call_count, 2)
        self.assertTrue(result["passed"])
        self.assertEqual(result["observed_max"], 60)
        self.assertEqual(result["candidates"][0]["observed_points"], 54)
        self.assertEqual(result["candidates"][0]["observed_percent"], 90)
        self.assertEqual(sum(result["pending"].values()), 40)
        self.assertEqual(result["suggested"], "A")
        self.assertIsNone(result["technical_leader"])
        self.assertIsNone(result["total"])
        self.assertFalse(result["approved"])

    def test_rejects_untrusted_and_incomplete_frames(self):
        path = self.root / self.args.tour[0]
        for change in ("transport", "studio", "digest", "marker", "client_sha256", "place_sha256",
                       "count", "last", "action", "clipped", "inputs", "geometry", "steps"):
            with self.subTest(change=change):
                before = path.read_bytes()
                tour = m.gp.read(path)
                frame = tour["frames"][1]
                if change in tour:
                    tour[change] = [] if change == "steps" else "simulated"
                elif change == "geometry":
                    frame["layout"]["items"][0]["fits"] = False
                else:
                    frame[change] = "wrong"
                m.art.save(path, tour)
                with self.assertRaises(ValueError):
                    m.blind(self.args)
                path.write_bytes(before)

    def test_rejects_altered_files(self):
        folder = (self.root/self.args.tour[0]).parent
        for path in (folder/"02.png", folder.parent/"demo.rbxlx",
                     folder.parent/"design.json", folder.parent/"UI_viaje.client.luau"):
            with self.subTest(file=path.name):
                before = path.read_bytes()
                path.write_bytes(before + b" ")
                with self.assertRaises(ValueError):
                    m.blind(self.args)
                path.write_bytes(before)

    def test_rejects_mixed_sessions_and_cloud_before_critique(self):
        self.args.vision = "cloud:test"
        with patch.object(m.eyes, "critique") as call:
            with self.assertRaises(ValueError):
                m.blind(self.args)
            self.args.vision = "local:test"
            self.args.tour.append(self.args.tour[0])
            with self.assertRaisesRegex(ValueError, "repite"):
                m.blind(self.args)
            self.args.tour[1] = self.fixture("orbit")
            path = self.root / self.args.tour[1]
            m.art.save(path, dict(m.gp.read(path), light="night"))
            with self.assertRaisesRegex(ValueError, "iluminación"):
                m.blind(self.args)
            call.assert_not_called()

    def test_real_rojo_consistency(self):
        if not m.tc.resolve("rojo"):
            self.skipTest("Requiere Rojo")
        self.args.tour = [self.fixture("arcade", rojo=True)]
        self.assertTrue(m.blind(self.args)["integrity"])
