"""Composición local desde un plan personalizado. Sin proveedores, imágenes o preferencias externas."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools.rbx import (forge27, gameplan as gp, interface27 as ui, studio27, toolchain as tc,
                       uicompose, uiproduction, uiqa, uiteam)


def plan():
    hud = dict(id="hud", title="Vuelo", subtitle="", layout="hud", items=[
        dict(id="route", kind="button", text="Trazar ruta", action="route", icon="map", primary=True),
        dict(id="fuel", kind="meter", text="Propulsor", value=.85),
        dict(id="book", kind="button", text="Bitácora", to="book"),
    ])
    book = dict(id="book", title="Bitácora", subtitle="Elige un rumbo", layout="grid", items=[
        dict(id="back", kind="button", text="A volar", to="hud", primary=True),
        dict(id="radio", kind="toggle", text="Radio", value=False, action="radio"),
        dict(id="log", kind="label", text="Cargamento verificado"),
    ])
    return dict(name="Huerto de cometas", interface=dict(family="orbit", start="hud", screens=[hud, book]))


class InterfaceTests(TestCase):
    def test_optional_interface_has_no_fallback_template(self):
        for data in ({}, {"interface": None}):
            self.assertIsNone(ui.compose("cometas", data))
        with self.assertRaises(ValueError):
            ui.compose("cometas", dict(interface={}))

    def test_same_contract_in_client_and_workbench_for_all_redesigns(self):
        data = plan()
        before = deepcopy(data)
        with patch.object(uiteam, "round_start", side_effect=AssertionError), \
                patch.object(uiproduction, "team_phase", side_effect=AssertionError):
            result = ui.compose("mis-cometas", data)
            self.assertEqual(ui.compose("mis-cometas", data), result)
        self.assertEqual(before, data)
        self.assertEqual(set(result), {"source", "preview", "report"})
        source, preview, report = result["source"], result["preview"], result["report"]
        spec = json.loads(source.split("[=[", 1)[1].split("]=]", 1)[0])["spec"]
        html = json.loads(preview.split('<script id="bundle" type="application/json">')[1].split("</script>", 1)[0])
        self.assertEqual(spec, html["spec"])
        self.assertEqual(spec["id"], "mis-cometas")
        self.assertEqual(spec["title"], data["name"])
        self.assertEqual(spec["style"]["family"], "orbit")
        self.assertEqual(spec["start"], "hud")
        self.assertEqual([page["items"] for page in spec["screens"]],
                         [page["items"] for page in data["interface"]["screens"]])
        self.assertEqual(report["digest"], gp.digest(spec))
        self.assertEqual(report["contract"], uicompose.contract(data["interface"]))
        self.assertEqual({row["action"] for row in report["actions"]}, {"route", "radio"})
        self.assertEqual(len({row["composition"] for row in report["candidates"]}), 3)
        self.assertGreaterEqual(report["technical_score"], 90)
        self.assertEqual(report["devices"], list(uiqa.DEVICES))
        self.assertEqual(report["mobile"]["text_scales"], [1, 1.35])
        self.assertLessEqual(report["mobile"]["hud"][0]["peak_pct"], 20)
        self.assertTrue(report["passed"])
        self.assertFalse(report["approved"] or report["published"])
        self.assertEqual(report["studio"], "pending")
        self.assertEqual(report["measurement"], "estimated")
        for token in ('"HarnessUI_" .. spec.id', 'channel("Action")', 'channel("Navigate")', 'channel("Update")',
                      'Enum.ScreenInsets.CoreUISafeInsets', 'button.Activated:Connect'):
            self.assertIn(token, source)
        self.assertNotIn("FireServer", source)
        json.dumps(result, allow_nan=False)

    def test_labels_are_data_in_both_outputs(self):
        data = plan()
        text = '</script><script>error("bad")</script>]=]'
        data["interface"]["screens"][1]["items"][2]["text"] = text
        result = ui.compose("cometas", data)
        self.assertNotIn(text, result["source"])
        self.assertNotIn(text, result["preview"])
        spec = json.loads(result["source"].split("[=[", 1)[1].split("]=]", 1)[0])["spec"]
        self.assertEqual(spec["screens"][1]["items"][2]["text"], text)

    def test_invalid_family_extra_fields_unknown_icons_and_broken_links(self):
        interface = plan()["interface"]
        for changes in (dict(start="gone"), dict(family="other"), dict(family=[]), dict(extra=1),
                        dict(screens=[]), dict(screens=["hud"]), dict(forgeIcons={"play": "bad"})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ui.compose("cometas", dict(interface={**interface, **changes}))
        for changes in (dict(icon="unknown"), dict(to="book"), dict(action="../path"), dict(text="")):
            data = plan()
            data["interface"]["screens"][0]["items"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ui.compose("cometas", data)

    def test_block_unknown_navigation_and_generic_or_ambiguous_actions(self):
        for changes in (dict(to="book"), dict(text="Botón 1"), dict(text="RADIO")):
            data = plan()
            data["interface"]["screens"][1]["items"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ui.compose("cometas", data)

    def test_reject_replacement_of_declared_actions(self):
        variants = uiteam.distinct

        def replace(spec, **options):
            rows = deepcopy(variants(spec, **options))
            rows[1]["screens"][0]["items"][0]["action"] = "changed"
            return rows

        with patch.object(uiteam, "distinct", side_effect=replace), self.assertRaises(ValueError):
            ui.compose("cometas", plan())

    def test_can_select_a_better_layout_without_changing_controls(self):
        data = plan()
        book = data["interface"]["screens"][1]
        book["layout"] = "split"
        book["subtitle"] = "Marca un destino para el siguiente tramo de la expedición"
        result = ui.compose("cometas", data)
        report = result["report"]
        self.assertEqual(report["contract"], uicompose.contract(data["interface"]))
        self.assertGreaterEqual(report["technical_score"], report["candidates"][0]["technical_score"])
        self.assertIn(report["layouts"]["hud"], ("hud", "hotbar", "rail"))

    @skipUnless(tc.types_ready() and all(tc.resolve(t) for t in ("rojo", "lune", "luau-lsp")),
                "Requiere las herramientas y tipos locales.")
    def test_real_build_analyzes_and_compiles_ui_with_the_local_place(self):
        with TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            state = dict(id="mis-cometas", approval="local-test", assets={}, accepted={
                "flight": dict(code={
                    "src/client/Flight.client.luau": (
                        '--!strict\nlocal gui = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")\n'
                        'local hud = gui:WaitForChild("HarnessUI_mis-cometas")\n'
                        'local event = hud:WaitForChild("Action") :: BindableEvent\n'
                        'event.Event:Connect(function(screen: string) print(screen) end)\n'),
                    "src/server/Flight.server.luau": '--!strict\nworkspace:SetAttribute("Ready", true)\n',
                })
            })
            result = ui.compose(state["id"], plan())
            info = forge27.build(state, result)
            folder = forge27.audit(info)
            self.assertEqual((folder / "UI.html").read_text(encoding="utf-8"), result["preview"])
            self.assertEqual((folder / "src/client/GameUI.client.luau").read_text(encoding="utf-8"), result["source"])
            self.assertEqual(info["compiled"], 4)
            self.assertTrue(info["deserialized"])
            self.assertFalse(info["executed"] or info["published"])
            self.assertEqual(info["place_sha256"], info["hashes"]["Juego.rbxlx"])
            place = folder / "Juego.rbxlx"
            copy = studio27._copy(folder, place, info["marker"], info["place_sha256"])
            self.assertEqual(copy.read_bytes(), place.read_bytes())
            self.assertEqual(forge27.audit(info), folder)
