"""Encargos de Herdr en una copia desechable, sin clientes, red ni datos de cuenta."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.rbx import gameplan, scaffold


# Se recorre la reserva y la escritura del encargo. El ensayo se detiene justo
# donde empezarían los argumentos del cliente, antes de crear un panel.
ROUND = r"""
source scripts/agent-team help >/dev/null
f=panel-hud
role=$1
why=$2
kind=$3
path="$ROOT/copia de prueba"
WORK="$ROOT/.agent-team"
request=round.Test
choice=''
model=''
mkdir -p "$WORK/state" "$path"
printf 'path=%s\nbranch=equipo/%s\nbase=main\nslot=1\n' "$path" "$f" >"$WORK/state/$f"
ensure_workspace() { :; }
record_output() { :; }
agent_args() { exit 0; }
hd() { die "Herdr no debe ejecutarse en este ensayo"; }
# Registra los parámetros del selector sin interceptar su salida.
python3() {
  printf '%s\n' "$*" >>"$WORK/calls"
  command python3 "$@"
}
prepare_launch
"""


@unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("python3"),
                     "El coordinador de Herdr requiere Bash y Python 3 en Unix o WSL")
class HerdrSkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = scaffold.create(Path(temp.name) / "juego", "Juego")
        plan = gameplan.read(self.root / "examples/plans/creativo.json")
        plan["features"] = [dict(slug="panel-hud", goal="Diseñar un HUD móvil",
                                 files=["src/client/Hud.luau"], depends_on=[],
                                 criteria=[dict(accept="El panel se ve con controles táctiles.",
                                                test="Abrir el panel en un teléfono y comprobar los botones.",
                                                mode="studio")])]
        (self.root / gameplan.PLAN).write_text(gameplan.encode(plan), encoding="utf-8")
        gameplan.apply(self.root)
        self.work = self.root / ".agent-team"
        self.brief = self.root / "copia de prueba/.agent-team/encargo.md"
        # El libro mayor de prueba y las reservas quedan aislados del proyecto.
        (self.root / "init.config.sh").write_text(
            "TEAM_BUDGET_PERIOD=feature\nTEAM_TOKEN_BUDGET=100\nROUND_TOKEN_RESERVE=100\n",
            encoding="utf-8",
        )

    def shell(self, script, *args):
        return subprocess.run(
            ["bash", "-c", script, "test", *args], cwd=self.root,
            env={"HOME": str(self.root), "PATH": os.environ["PATH"], "RBX_SKILLS_OFFLINE": "1"},
            capture_output=True, encoding="utf-8", timeout=15,
        )

    def start(self, role, reason="nueva", agent="codex"):
        return self.shell(ROUND, role, reason, agent)

    def test_pending_reservations_are_scoped_to_the_task(self):
        result = self.shell("""
source scripts/agent-team help >/dev/null
team_budget reserve panel-hud implementer codex round.Test
team_budget check otra-tarea
echo 'otra tarea admitida'
team_budget check panel-hud
""")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("otra tarea admitida", result.stdout)
        self.assertIn("Presupuesto de tokens insuficiente", result.stderr)

    def test_unapproved_plan_stops_before_reserving(self):
        result = self.start("implementer")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("plan al 100", result.stderr)
        self.assertFalse((self.work / "usage/rounds.tsv").exists())
        self.assertFalse(self.brief.exists())

    def test_one_context_per_round(self):
        # Simula las dos aprobaciones exclusivamente en la copia temporal de la prueba.
        gameplan.approve(self.root, gameplan.dashboard(self.root)["digest"])
        board = gameplan.read(self.root / "feature_list.json")
        board[0]["status"] = "spec_ready"
        (self.root / "feature_list.json").write_text(gameplan.encode(board), encoding="utf-8")
        req = self.root / "specs/panel-hud/requirements.md"
        text = req.read_text(encoding="utf-8").replace("status: draft", "status: approved")
        req.write_text(text.replace("[ ]", "[x]").replace("____-__-__", "2026-01-01"), encoding="utf-8")
        for role, reason, mode, kind in (("implementer", "nueva", "implement", "codex"),
                                         ("implementer", "correcciones", "fix", "claude"),
                                         ("reviewer", "reinicio", "review", "agy"),
                                         ("spec_author", "nueva", "spec", "opencode")):
            with self.subTest(role=role, reason=reason):
                if self.work.exists():
                    shutil.rmtree(self.work)
                result = self.start(role, reason, kind)
                agent = "antigravity" if kind == "agy" else kind
                self.assertEqual(result.returncode, 0, result.stderr)
                calls = (self.work / "calls").read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(calls), 2)
                self.assertEqual(calls[1], "-I lib/harness/providers.py privacy-workspace")
                self.assertTrue(calls[0].endswith(
                    f"harness.py skills panel-hud --context --role {mode} --agent {agent}"))
                text = self.brief.read_text(encoding="utf-8")
                self.assertEqual(text.count("## Contexto seleccionado"), 1)
                self.assertEqual(text.count("### ui\n"), 1)
                self.assertNotIn("### modelado\n", text)
                self.assertEqual(text.count("### pruebas\n"), int(mode in ("fix", "review")))
                self.assertIn(f"handoff panel-hud --agent {agent}", text)
                self.assertIn("No instales skills", text)
                if role != "spec_author":
                    self.assertIn("check --fresh --brief", text)

    def test_private_workspace_rejected_before_reserving(self):
        (self.root / "privacy.json").write_text('{"confidential":true}')
        result = self.start("reviewer")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("privacidad", result.stderr)
        self.assertFalse((self.work / "usage/rounds.tsv").exists())
        self.assertFalse(self.brief.exists())

    def test_corrupt_skill_stops_before_reserving(self):
        skill = self.root / "skills/ui/SKILL.md"
        with skill.open("ab") as stream:
            stream.write(b"modified")
        result = self.start("implementer")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("skills", result.stderr)
        self.assertFalse((self.work / "usage/rounds.tsv").exists())
        self.assertFalse(self.brief.exists())

    def test_other_stacks_can_still_prepare_briefs(self):
        (self.root / "rbx.json").unlink()
        (self.root / "harness.py").unlink()
        result = self.start("reviewer")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.work / "calls").read_text().splitlines(), ["-I lib/harness/providers.py privacy-workspace"])
        self.assertNotIn("## Contexto seleccionado", self.brief.read_text(encoding="utf-8"))
