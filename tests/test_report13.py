"""Cuatro páginas locales. Sin métricas inventadas, ejecución de HTML ni dependencias de red."""
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest

from tools.rbx import report13


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.current = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for key, value in attrs:
            if key in ("href", "src"):
                self.urls.append(value)
            if key == "aria-current":
                self.current.append(value)


class LocalReport(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        self.spec = dict(venue="restaurant", title="Turno de noche", players=2, target=1)

    def html(self, name):
        return (self.out / name).read_text(encoding="utf-8")

    def test_missing_evidence_keeps_review_pending(self):
        files = report13.pages(self.out, self.spec, {})
        self.assertEqual(files, ["Informe.html", "Licencias.html", "Monetizacion.html", "Pendientes.html"])
        self.assertIn("Sin verificar", self.html("Informe.html"))
        self.assertIn("1 grupo", self.html("Informe.html"))
        self.assertNotIn("<img", self.html("Licencias.html"))
        self.assertNotIn("<audio", self.html("Informe.html"))
        for name in files:
            page = Links()
            page.feed(self.html(name))
            self.assertEqual(page.current, ["page"])
            self.assertEqual(page.tags.count("h1"), 1)
            self.assertLessEqual(set(page.urls), set(files) | {"#contenido"})

    def test_art_audio_offer_and_balance(self):
        for f in ("game.rbxlx", "art/view0.png", "audio/preview.wav", "config.json", "ABRIR-JUEGO.cmd"):
            target = self.out / f
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
        stats = dict(kind="restaurant", sessions=3, wins=1, losses=2, median_seconds=40,
                     profiles=[dict(profile="fast", sessions=3, wins=1, losses=2)])
        result = dict(rules="ok - venue", studio="observed", audio=dict(silent=True, credits=["Sol"]),
                      store=dict(products=[dict(label="Luna", id=0)]), balance=dict(results=[stats]),
                      commercial_blockers=["Cuenta pendiente"], resources=dict(cores=3))
        files = report13.pages(self.out, self.spec, result)
        before = [self.html(name) for name in files]
        for content in ("ABRIR-JUEGO.cmd", "Recorrido observado", "audio/preview.wav", "Núcleos lógicos"):
            self.assertIn(content, before[0])
        self.assertIn("art/view0.png", before[1])
        self.assertNotIn("art/view1.png", before[1])
        for content in ("Rápido", "1 de 3", "Ensayo", "Luna", "40 segundos"):
            self.assertIn(content, before[2])
        self.assertIn("Cuenta pendiente", before[3])
        report13.pages(self.out, self.spec, result)
        self.assertEqual(before, [self.html(name) for name in files])

    def test_escaped_design_and_review_text(self):
        source = '"><script>alert(1)</script><img src="https://example.org">'
        data = dict(commercial_blockers=[source], store=dict(passes=[dict(label=source)]),
                    audio=dict(credits=[source]), contract=dict(tasks=[dict(requirement=source)]))
        for f in report13.pages(self.out, dict(self.spec, title=source), data):
            page = Links()
            page.feed(self.html(f))
            self.assertNotIn("script", page.tags)
            self.assertNotIn("img", page.tags)
            self.assertNotIn("https://example.org", page.urls)
            self.assertIn("&lt;script&gt;", self.html(f))

    def test_instructions_follow_design(self):
        for genre, verb in (("restaurant", "Arrastra"), ("horror", "fusibles"), ("tycoon", "primeros racks")):
            report13.pages(self.out, dict(self.spec, venue=genre), {"studio":"failed"})
            self.assertIn(verb, self.html("Informe.html"))
            self.assertIn("Falló la prueba", self.html("Informe.html"))
