"""Informe de variantes sin recursos externos ni ejecución del contenido recibido."""
from base64 import b64encode
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import board16, forgevision


def example():
    row = dict(path="StarterGui/Tienda", winner="b", scores={"a": 72.25, "b": 94, "c": None},
               reasons=["B mejora la legibilidad."], blocked={"c": ["Falta la revisión."]},
               warnings=["Compara el contraste en móvil."])
    slots = {k: dict(origin=origin, instances=134, scripts=9, sha256=k * 64)
             for k, origin in zip("abc", ("rojo", "rebirth", "forgegui"))}
    metrics = dict(device="Teléfono", scenario="Plaza", seed=0, count=3, source="declared",
                   median=dict(fps=57.5, cpu_pct=0, ram_mib=540, load_ms=945), warnings=[])
    return dict(id="tienda-01", mode="hybrid", title="Paseo por el mercado", variants=slots,
                components={"Tienda": row}, selection={"Tienda": "a"}, metrics={"a": metrics, "b": None})


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.elements = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class Board(unittest.TestCase):
    def test_actual_decision_and_metrics(self):
        page = board16.render(example(), {})
        for text in ("Híbrido", "Recomendación B", "Selección A", "Falta la revisión.", "B mejora",
                     "Sin puntuación", "Compara el contraste", "57.5 FPS", "0 %", "540 MiB", "945 ms",
                     "aaaaaaaaaaaa", "Rebirth", "ForgeGUI", "Prueba pendiente en Studio"):
            self.assertIn(text, page)
        self.assertEqual(page.count("<meter "), 2)
        self.assertEqual(page.count('class="cell chosen"'), 1)
        self.assertIn("Sin datos", page)

    def test_missing_evidence_is_not_zero(self):
        page = board16.render(dict(components={"mapa": {}}), {})
        self.assertNotIn("<meter ", page)
        self.assertNotIn("0 FPS", page)
        self.assertIn("Selección pendiente", page)
        self.assertEqual(page.count("Sin puntuación"), 3)
        self.assertIn("Sin componentes", board16.render({}, {}))

    def test_text_is_inert(self):
        trap = '"><script>alert(1)</script><img src="https://x" onerror="x">'
        report = example()
        report.update(id=trap, title=trap, mode=trap)
        report["variants"]["a"].update(origin=trap, sha256=trap)
        report["metrics"]["a"].update(device=trap, scenario=trap, warnings=[trap])
        row = report["components"].pop("Tienda")
        row.update(path=trap, blocked={"a": [trap]}, warnings=[trap], reasons=[trap])
        report["components"][trap] = row
        page = board16.render(report, {})
        self.assertIn("default-src 'none'", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn(trap, page)
        for name, attrs in Tags(page).elements:
            self.assertNotIn(name, ("script", "img", "iframe", "object", "form", "link"))
            self.assertTrue(attrs.get("href", "#").startswith("#"))
            self.assertNotIn("onerror", attrs)

    def test_large_report_reuses_local_previews(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp).resolve() / "privado.png"
            source.write_bytes(pixels.png(128, 64, bytes([22, 90, 110, 255]) * 8192))
            report = example()
            report["components"] = {f"parte-{k}": report["components"]["Tienda"] for k in range(48)}
            images = {(k, "b"): source for k in report["components"]}
            with patch.object(forgevision, "preview", wraps=forgevision.preview) as preview:
                page = board16.render(report, images)
                preview.assert_called_once_with(source)
            self.assertNotIn(str(source), page)
            self.assertNotIn("privado.png", page)
            self.assertEqual(page.count("<article "), 48)
            self.assertEqual(page.count("Sin captura"), 96)
            data = "data:image/png;base64," + b64encode(forgevision.preview(source)).decode()
            self.assertEqual(page.count(data), 48)
