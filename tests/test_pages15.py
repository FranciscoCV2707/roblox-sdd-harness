"""El cuaderno debe funcionar sin red y separar simulación, Studio y venta."""
import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest

from tools.rbx import pages15 as pages


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def sample():
    profile = dict(status="simulated", scenario="Completar la primera ronda.",
                   result=dict(actions=12, rejected=2, seconds=2.8))
    qa = dict(place_sha256="a"*64, passed=True, simulated=True, sessions=2, pending=["Probar en un teléfono físico."],
              profiles={"beginner": profile, "cooperative": dict(profile, scenario="Coordinar a dos participantes."),
                        "buyer": dict(status="not_applicable", scenario="Probar la tienda en memoria.")})
    metrics = dict(profile="eco", seconds=12.3, workers=1, counters=dict(cpu_s=6.9, peak_commit_mib=422,
                   read_bytes=128*2**20, write_bytes=2**20), limits={"target_percent": 25},
                   host=dict(free_ram_mib=6200, gpu=[{"free_mib": 3500}]),
                   tools={"lune": dict(calls=2, failures=0, seconds=1.5, peak_mib=9)})
    return dict(title="Las islas de ámbar", version="14.0.0", place_sha256="a"*64, studio="pending", status="review",
                sales=False, published=False, commercial_candidate=False, commercial_blockers=["Revisar permisos."],
                tasks=["Completar la misión del faro.", "Comprobar las recompensas al volver a entrar."],
                qa=qa, metrics=metrics, audio=dict(id="prueba", take="main", silent=True, credits=["Autor de prueba"]),
                art=dict(origin="local"), store=dict(products=[dict(label="Estela azul", amount=5, id=0)], passes=[]),
                phases=[dict(stage="models", seconds=2.1, cached=True), dict(stage="compile", success=True, seconds=6.5)])


class Reports(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.data = sample()

    def read(self, name):
        return (self.root / name).read_text(encoding="utf-8")

    def test_portability_and_determinism(self):
        for file in ("Juego.rbxlx", "Proyecto.zip", "Pruebas.json", "ABRIR-JUEGO.cmd"):
            (self.root / file).touch()
        files = pages.write(self.root, self.data)
        self.assertEqual(len(files), 6)
        before = {file: self.read(file) for file in files}
        pages.write(self.root, self.data)
        self.assertEqual(before, {file: self.read(file) for file in files})
        for file in pages.PAGES:
            page = self.read(file)
            parser = Tags()
            parser.feed(page)
            self.assertEqual(sum(tag == "h1" for tag, _ in parser.tags), 1)
            self.assertEqual(sum(attrs.get("aria-current") == "page" for _, attrs in parser.tags), 1)
            self.assertIn('name="viewport"', page)
            self.assertIn('lang="es"', page)
            self.assertIn("default-src 'none'", page)
            css = page.split("<style>")[1].split("</style>")[0].encode()
            digest = base64.b64encode(hashlib.sha256(css).digest()).decode()
            self.assertIn("style-src 'sha256-" + digest + "'", page)
            for tag, attrs in parser.tags:
                self.assertNotIn(tag, ("script", "form", "iframe"))
                if tag == "a" and not attrs["href"].startswith("#"):
                    self.assertIn(attrs["href"], set(pages.FILES) | set(pages.PAGES))
                    self.assertTrue((self.root / attrs["href"]).is_file())
        self.assertIn('href="Juego.rbxlx"', before["Informe.html"])
        self.assertIn("Autor de prueba", before["Licencias.md"])
        self.assertIn("Revisar permisos.", before["Pendientes.md"])

    def test_simulation_is_distinct_from_real_evidence(self):
        pages.write(self.root, self.data)
        quality = self.read("Calidad.html")
        self.assertIn("Simulado", quality)
        self.assertIn("No aplica", quality)
        self.assertIn("Pendiente", quality)
        self.assertNotIn("Prueba observada", quality)
        self.assertIn("Desactivadas", self.read("Monetizacion.html"))
        self.assertIn("Sin ID", self.read("Monetizacion.html"))
        self.assertNotIn("Robux", self.read("Monetizacion.html"))
        self.data["qa"]["place_sha256"] = "b"*64
        pages.write(self.root, self.data)
        self.assertIn("difiere", self.read("Calidad.html"))
        self.assertNotIn("Simulado", self.read("Calidad.html"))
        self.assertNotIn("Superadas", self.read("Informe.html"))

    def test_measured_and_missing_values(self):
        pages.write(self.root, self.data)
        report = self.read("Rendimiento.html")
        self.assertIn("422.0 MiB", report)
        self.assertIn("Memoria comprometida", report)
        self.assertIn("Reutilizada", report)
        self.assertIn("Compilación", report)
        self.assertIn("Lune", report)
        self.assertIn('value="2.1"', report)
        pages.write(self.root, dict(metrics={}, qa=None, art=None, store=None))
        self.assertIn("Sin medición", self.read("Rendimiento.html"))
        self.assertNotIn('href="Juego.rbxlx"', self.read("Informe.html"))
        self.assertNotIn("Superadas", self.read("Informe.html"))
        self.assertNotIn("Candidata", self.read("Monetizacion.html"))

    def test_untrusted_text_is_not_markup_or_paths(self):
        value = '<script>alert(0)</script> [enlace](javascript:alert) ">'
        self.data.update(title=value, tasks=[value], commercial_blockers=[value], credentials="SECRET-STUB")
        self.data["metrics"]["tools"]["/privado/programa"] = {}
        pages.write(self.root, self.data)
        for path in self.root.iterdir():
            text = self.read(path.name)
            self.assertNotIn("<script>", text)
            self.assertNotIn("SECRET-STUB", text)
            self.assertNotIn("/privado/programa", text)
            self.assertNotIn('href="javascript:', text)
            if path.suffix == ".md":
                self.assertNotIn("[enlace](", text)
        self.assertIn("&lt;script&gt;", self.read("Informe.html"))

    def test_linked_destination_is_refused(self):
        target = self.root / "outside"
        target.write_bytes(b"original")
        try:
            (self.root / "Informe.html").symlink_to(target)
        except OSError:
            self.skipTest("El sistema no permite crear el enlace de prueba")
        with self.assertRaises(ValueError):
            pages.write(self.root, self.data)
        self.assertEqual(target.read_bytes(), b"original")
