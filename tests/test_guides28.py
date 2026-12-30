"""Probar la selección real para game create, sin enviar encargos."""
import re
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import design27, dispatch27, gameplan as gp, guides28, skill_router as router


def feature(slug, goal, name, accept="Se admite la acción una sola vez."):
    return dict(slug=slug, goal=goal, files=["src/"+name+".luau"], depends_on=[],
                criteria=[dict(accept=accept, refs=["S00001"], mode="studio",
                               test="Probar al inicio y al volver a entrar.")])


def selected(context):
    return re.findall(r"^### ([\w-]+)$", context, re.M)


class GuidesTests(TestCase):
    def test_real_map_combat_hud_animation_assets_and_gameplay(self):
        plan = dict(features=[
            feature("mapa", "Generar el mapa de una isla flotante", "server/Map.server"),
            feature("combate", "Implementar combate con espada y daño", "server/Combat.server"),
            feature("hud", "HUD para celular", "client/HUD.client", "Las acciones no tapan el mapa."),
            feature("movimientos", "Animaciones de salto", "client/Motion.client"),
            feature("piezas", "Modelos 3D para el mundo", "server/Models"),
            feature("mecanicas", "Jugabilidad y ritmo de las rondas", "shared/Loop"),
            feature("mente", "Enemigos que patrullan", "server/AI.server"),
            feature("efectos", "Partículas al alcanzar la meta", "client/FX.client"),
            feature("vistas", "Cámara junto al avatar", "client/PlayerView.client"),
            feature("sonido", "Sonidos de aviso", "client/Alerts.client"),
        ])
        wanted = dict(mapa="level-design", combate="roblox-physics", hud="roblox-ui-mobile",
                      movimientos="animacion", piezas="create-game-assets", mecanicas="game-loop",
                      mente="game-ai", efectos="suite-vfx", vistas="camera-systems", sonido="audio-design")
        with patch.object(router, "catalog", wraps=router.catalog) as catalog:
            actual = design27.guides(plan)
            catalog.assert_called_once()
        self.assertEqual(actual, guides28.guides(plan))
        self.assertEqual(set(actual), set(wanted))
        self.assertIn("seguridad", selected(actual["combate"]))
        self.assertNotIn("level-design", selected(actual["hud"]))
        old = design27.guides(plan, legacy=True)
        self.assertLess(router.tokens(actual["hud"]), router.tokens(old["hud"]))
        for slug, label in wanted.items():
            with self.subTest(feature=slug):
                cards = selected(actual[slug])
                self.assertIn(label, cards)
                self.assertEqual(len(cards), len(set(cards)))
                self.assertLessEqual(len(cards), router.MAX_SKILLS)
                self.assertLessEqual(router.tokens(actual[slug]), guides28.BUDGET)

    def test_paths_constraints_and_unknown_work_preserve_existing_fallback(self):
        plan = dict(features=[
            feature("inicio", "Montar la escena", "server/MapBuilder.server"),
            feature("sistema", "Coordinar acciones", "server/CombatService"),
            feature("panel", "Actualizar el estado", "client/HUDController.client"),
            feature("entrada", "Sin mapa ni combate, usar HUD móvil", "client/Main.client"),
            feature("control", "Mapa 3D y animaciones", "server/Rounds", "Rechazar el RemoteEvent repetido."),
            feature("otra", "Reunir las referencias", "shared/Core", "Confirmar la respuesta."),
        ])
        data = guides28.guides(plan)
        self.assertIn("level-design", selected(data["inicio"]))
        self.assertIn("roblox-physics", selected(data["sistema"]))
        self.assertIn("roblox-ui-mobile", selected(data["panel"]))
        self.assertNotIn("level-design", selected(data["entrada"]))
        self.assertNotIn("roblox-physics", selected(data["entrada"]))
        self.assertEqual(selected(data["control"])[0], "seguridad")
        self.assertIn("level-design", selected(data["control"]))
        self.assertIn("luau", selected(data["otra"]))

    def test_catalog_checked_once_per_block_and_privacy_gate_for_full_prompts(self):
        plan = dict(name="Destino", genre="Exploración", assets={}, features=[
            feature("hud-"+str(i), "HUD para celular", "client/Gauge"+str(i)) for i in range(6)])
        with patch.object(router, "load_block", wraps=router.load_block) as load:
            data = guides28.guides(plan)
            self.assertEqual(load.call_count, len(selected(data["hud-0"])))
        refs = {"S00001":"Llevar una linterna al faro en la isla."}
        state = dict(id="faro", plan=plan, guides=data, assets={})
        dispatch27._privacy(dispatch27._task(design27.plan_prompt("Destino", refs, {}), "a"*32))
        for row, item, cases in design27.tasks(plan):
            for review in (True, False):
                prompt = design27.work_prompt(state, refs, row, item, cases, {}, "", review=review)
                dispatch27._privacy(dispatch27._task(prompt, "a"*32))
                self.assertIn("roblox-ui-mobile", prompt)
        for key, text in data.items():
            self.assertNotIn(key, text)
            self.assertNotIn(refs["S00001"], text)
        self.assertEqual(gp.digest(data), gp.digest(guides28.guides(plan)))
