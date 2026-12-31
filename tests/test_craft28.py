"""Guías creativas en el encargo real, sin enviar datos a clientes."""
from unittest import TestCase

from tools.rbx import design27, dispatch27, gameplan, guides28, skill_router


EXAMPLES = (
    ("Mapa de pueblo y caminos", "level-design", "silueta"),
    ("Luz de atardecer y faroles", "game-visuals", "faroles"),
    ("Texturas PBR del suelo de barro", "materiales", "rugosidad"),
    ("Modelos 3D del molino", "create-game-assets", "perfil"),
    ("Banderines de papel movidos por el viento", "suite-vfx", "ráfaga"),
    ("Música para explorar", "audio-design", "bucle"),
    ("Sonidos de viento y roce de papel", "audio-design", "variantes"),
    ("HUD para celular", "roblox-ui-mobile", "pulgar"),
    ("Revisión visual de la escena", "game-visuals", "capturas"),
)


def plan_for(goals):
    return dict(name="Feria", genre="Exploración", features=[
        dict(slug="tarea-"+str(i), goal=goal, files=["src/client/X"+str(i)+".client.luau"],
             depends_on=[], criteria=[dict(accept="Cumple las condiciones de la plaza.", mode="studio",
             refs=["S00001"], test="Comprobar en dos perfiles de pantalla.")]) for i, goal in enumerate(goals)])


class Craft(TestCase):
    def test_roles_are_distinct_bound_and_private(self):
        plan = plan_for([x[0] for x in EXAMPLES])
        data = design27.guides(plan, by_role=True)
        state = dict(id="feria", plan=plan, assets={}, guides=data)
        for (row, task, cases), (_, primary, token) in zip(design27.tasks(plan), EXAMPLES):
            with self.subTest(task=task["goal"]):
                entry = data[row["name"]]
                self.assertIn(token, entry["author"])
                self.assertNotEqual(entry["author"], entry["review"])
                for role in ("author", "review"):
                    context = entry[role]
                    self.assertIn("### "+primary+"\n", context)
                    self.assertLessEqual(skill_router.tokens(context), guides28.BUDGET)
                    self.assertLessEqual(context.count("### "), skill_router.MAX_SKILLS)
                    prompt = design27.work_prompt(state, {"S00001": task["goal"]}, row, task, cases,
                                                  {}, "", review=role == "review")
                    self.assertIn(gameplan.encode(context).strip(), prompt)
                    dispatch27._privacy(dispatch27._task(prompt, "a"*32))

    def test_safety_precedes_art_and_negation_is_preserved(self):
        plan = plan_for(["Viento por RemoteEvent en la plaza", "Sin viento, HUD para celular",
                         "Combate y daño de las espadas"])
        data = design27.guides(plan, by_role=True)
        for role in ("author", "review"):
            self.assertTrue(data["tarea-0"][role].startswith("### seguridad\n"))
            self.assertIn("suite-vfx", data["tarea-0"][role])
            self.assertNotIn("suite-vfx", data["tarea-1"][role])
            self.assertIn("roblox-ui-mobile", data["tarea-1"][role])
        self.assertEqual(data["tarea-2"], design27.guides(plan)["tarea-2"])

    def test_wind_audio_does_not_request_geometry(self):
        data = design27.guides(plan_for(["Sonido del viento en los árboles", "Sonido y mover banderines al viento"]), by_role=True)
        self.assertNotIn("suite-vfx", data["tarea-0"]["author"])
        self.assertIn("suite-vfx", data["tarea-1"]["author"])

    def test_legacy_strings_are_used_verbatim(self):
        plan = plan_for(["Luz para la tarde"])
        row, task, cases = design27.tasks(plan)[0]
        state = dict(id="feria", plan=plan, assets={}, guides={"tarea-0": "Contrato anterior intacto."})
        for role in (False, True):
            prompt = design27.work_prompt(state, {"S00001": "Feria"}, row, task, cases, {}, "", role)
            self.assertIn('"guides": "Contrato anterior intacto."', prompt)
