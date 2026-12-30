"""Diagnóstico estático. Los datos del autor nunca salen del XML de prueba."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.sax.saxutils import escape

from tools.rbx import evaluation25 as ev, synthesis24, variants16 as v


def item(kind, props="", children=""):
    return f'<Item class="{kind}"><Properties>{props}</Properties>{children}</Item>'


def place(children):
    return ('<roblox version="4">' + item("StarterGui", children=children) + '</roblox>').encode()


def metrics(nodes):
    return ev.metrics(place(item("ScreenGui", children=nodes)))


def udim(name, x, y, scale=0):
    return (f'<UDim2 name="{name}"><XS>{scale}</XS><XO>{x}</XO>'
            f'<YS>0</YS><YO>{y}</YO></UDim2>')


def control(x, y, *, kind="TextButton", text="Servir", props="", children="", scale=0):
    # Un nombre duplicado no impide contar las instancias por identidad.
    attrs = f'<string name="Name">PRIVADO</string><string name="Text">{escape(text)}</string>'
    return item(kind, attrs + udim("Size", 100, 50) + udim("Position", x, y, scale) + props, children)


class DonorLayout(TestCase):
    def test_generic_labels_are_aggregated_never_disclosed(self):
        labels = ["Botón 1", "TextLabel", "LÓREM", "Click HERE!", "Lorem ipsum dolor sit", "Aceptar",
                  "Haz clic aquí", "Comprar opción 2", "PRIVADO <script>DATA</script>"]
        ui = "".join(control(0, i*60, kind="TextLabel", text=value) for i, value in enumerate(labels))
        raw = place(item("ScreenGui", children=ui))
        row = ev.metrics(raw)
        self.assertEqual(row["generic_labels"], 5)
        self.assertEqual(row["labels"], len(labels))
        self.assertEqual(row["buttons"], 0)
        self.assertNotIn("PRIVADO", str(row))
        self.assertNotIn("DATA", str(row))
        self.assertNotIn("Aceptar", str(row))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            donor = v.file(folder, v.store(folder, raw))
            records, _ = synthesis24._compare(folder, {"a":donor})
            self.assertEqual(records["a"]["structure"]["generic_labels"], 5)
            self.assertNotIn("PRIVADO", str(records))

    def test_visibility_and_unknown_runtime(self):
        button = control(0, 0, text="Button")
        hidden = item("Frame", '<bool name="Visible">false</bool>', button)
        clear = item("CanvasGroup", '<float name="GroupTransparency">1</float>', button)
        visible = control(0, 0, props='<float name="TextTransparency">1</float>', text="Botón")
        xml = item("ScreenGui", '<bool name="Enabled">false</bool>', button)
        xml += item("SurfaceGui", children=button) + item("ScreenGui", children=hidden+clear+visible)
        row = ev.metrics(place(xml))
        self.assertEqual((row["buttons"], row["generic_labels"], row["labels"]), (1, 0, 0))
        self.assertEqual(row["ui_scope"], "static")
        self.assertEqual(row["dynamic_ui"], "unverified")
        row = metrics(item("LocalScript", '<ProtectedString name="Source">error("PRIVADO")</ProtectedString>'))
        self.assertEqual(row["ui_scope"], "unknown")
        self.assertNotIn("PRIVADO", str(row))

    def test_stacks_vertical_lists_and_different_styles(self):
        stack = "".join(control(5, 55*i, kind="Frame") for i in range(4))
        self.assertEqual(metrics(stack)["repeated_boxes"], 4)
        for extra in ('<float name="BackgroundTransparency">1</float>', '<int name="BorderSizePixel">8</int>'):
            self.assertEqual(metrics(stack.replace("</Properties>", extra + "</Properties>", 1))["repeated_boxes"], 0)
        row = metrics(item("UIListLayout") + control(0, 0)*4)
        self.assertEqual(row["repeated_boxes"], 4)
        self.assertEqual(row["fixed_overlaps"], 0)
        self.assertEqual(row["ui_scope"], "partial")
        horizontal = item("UIListLayout", '<token name="FillDirection">0</token>')
        self.assertEqual(metrics(horizontal + control(0, 0)*5)["repeated_boxes"], 0)
        self.assertEqual(metrics("".join(control(i*110, 0) for i in range(5)))["repeated_boxes"], 0)

    def test_overlap_requires_comparable_siblings(self):
        anchor = '<Vector2 name="AnchorPoint"><X>0.5</X><Y>0</Y></Vector2>'
        row = metrics(control(0, 0) + control(130, 0, props=anchor) + control(180, 0)
                      + item("Frame", children=control(0, 0)))
        self.assertEqual(row["fixed_rects"], 4)
        self.assertEqual(row["fixed_overlaps"], 1)
        for option in (dict(scale=0.5), dict(props='<float name="Rotation">17</float>'),
                       dict(props='<token name="AutomaticSize">1</token>'), dict(children=item("UIScale")),
                       dict(props='<bool name="Interactable">false</bool>'), dict(scale="NaN")):
            row = metrics(control(0, 0) + control(10, 10, **option))
            self.assertEqual(row["fixed_rects"], 1)
            self.assertEqual(row["fixed_overlaps"], 0)
            self.assertEqual(row["ui_scope"], "partial")

    def test_overlap_work_is_bounded_for_large_groups(self):
        row = metrics(control(1, 1)*257)
        self.assertEqual(row["ui_scope"], "partial")
        self.assertEqual(row["fixed_rects"], 256)
        self.assertEqual(row["fixed_overlaps"], 256*255//2)
