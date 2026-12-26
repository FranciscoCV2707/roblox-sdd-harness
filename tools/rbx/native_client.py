"""Clientes de suscripción sin shell. Una petición, texto por stdin y sin reintento automático."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from lib.harness import subscriptions
from . import privacy19, team, toolchain as tc

ERRORS = (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError,
          ArithmeticError, RuntimeError, subprocess.SubprocessError)
OVERRIDES = (*subscriptions.OVERRIDES, "OPENAI_API_BASE_URL", "CODEX_MODEL_PROVIDER",
             "CLAUDE_CODE_USE_AZURE", "ANTHROPIC_FOUNDRY_API_KEY", "ANTHROPIC_API_URL",
             "OPENAI_ACCESS_TOKEN", "CODEX_ACCESS_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN_FD")


def executable(agent):
    name = shutil.which(agent)
    if not name or not Path(name).is_absolute():
        raise ValueError(f"Instala {agent} en PATH. En Windows se requiere el ejecutable .exe.")
    path = Path(name).resolve(strict=True)
    if path.is_relative_to(tc.ROOT) or not path.is_file():
        raise ValueError("El cliente debe estar instalado fuera del proyecto.")
    if os.name == "nt":
        if path.suffix.lower() != ".exe" or (tc.ROOT / (agent + ".exe")).exists():
            raise ValueError(f"Usa {agent}.exe nativo fuera del proyecto. No se admiten .cmd ni .bat.")
    return str(path)


def _admit(agent):
    privacy19.allow(tc.ROOT)
    if agent not in subscriptions.CLIENTS:
        raise ValueError("El modo nativo solo admite Claude Code y Codex por suscripción.")
    if (os.environ.get("HARNESS_SPEND_POLICY", "subscription") != "subscription"
            or any(os.environ.get(key) for key in OVERRIDES)):
        raise ValueError("Revisa la política y retira las variables de API o de proveedor externo.")
    work = tc.ROOT / ".agent-team"
    now = int(time.time())
    try:
        data = team.read(work / f"availability-{agent}.json")
        admitted = (data["state"] == "included" and type(data["until"]) is int
                    and now < data["until"] <= now + 86400
                    and team.availability(work, agent, now)["state"] == "included")
    except ERRORS:
        admitted = False
    if not admitted:
        raise ValueError(f"Revisa team quota de {agent}. Se necesita una declaración local vigente de cuota incluida.")


def _preflight(agent):
    _admit(agent)
    program = executable(agent)
    if not subscriptions.signed_in(agent):
        raise ValueError(f"Falta verificar la sesión de suscripción de {agent}.")
    # La declaración puede expirar mientras el cliente comprueba su cuenta.
    _admit(agent)
    return program


def check(agent):
    """Comprueba autorización y sesión local sin iniciar un turno."""
    _preflight(agent)


def _args(agent):
    if agent == "claude":
        return ["-p", "--tools", "", "--strict-mcp-config", "--permission-mode", "dontAsk",
                "--no-session-persistence", "--output-format", "stream-json", "--verbose",
                "--max-turns", "1"]
    return ["exec", "--ignore-user-config", "--sandbox", "read-only",
            "--skip-git-repo-check", "--ephemeral", "--json",
            "-c", 'forced_login_method="chatgpt"', "-c", 'model_provider="openai"',
            "-c", 'web_search="disabled"', "-c", "features.multi_agent=false",
            "-c", "features.shell_tool=false", "-c", "mcp_servers={}", "-"]


def _parse(agent, raw):
    # El adaptador histórico admite el uso como script aislado. No propagar sus ajustes globales.
    original, no_bytecode = sys.path[:], sys.dont_write_bytecode
    try:
        from lib.harness import providers
    finally:
        sys.path[:] = original
        sys.dont_write_bytecode = no_bytecode
    if not raw or len(raw) > 16 * 1024 * 1024:
        raise ValueError
    if agent == "claude":
        final = None
        for line in raw.splitlines():
            item = json.loads(line, object_pairs_hook=subscriptions.unique_fields)
            if item["type"] == "rate_limit_event":
                info = item["rate_limit_info"]
                if info.get("status") == "rejected" or info.get("isUsingOverage"):
                    raise ValueError
            if item["type"] == "result":
                if final is not None:
                    raise ValueError
                final = line
        if final is None:
            raise ValueError
        answer, usage = providers.claude(final)
        if usage["provider"] not in ("anthropic", "unknown"):
            raise ValueError
    else:
        answer, usage = providers.codex(raw)
    if (not isinstance(answer, str) or not answer.strip() or len(answer.encode()) > 1048576
            or usage["input_tokens"] <= 0 or usage["output_tokens"] <= 0):
        raise ValueError
    return dict(text=answer, input_tokens=usage["input_tokens"], output_tokens=usage["output_tokens"],
                cached_tokens=usage["cache_read"], model=usage["model"])


def send(agent, prompt):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode()) > 1048576:
        raise ValueError("El encargo debe tener texto y ocupar hasta 1 MiB.")
    privacy19.agent(tc.ROOT, prompt)
    program = _preflight(agent)
    try:
        with tempfile.TemporaryDirectory(prefix="rbx-client-") as current:
            if Path(current).resolve().is_relative_to(tc.ROOT):
                raise ValueError
            proc = subprocess.run([program, *_args(agent)], cwd=current, shell=False, input=prompt.encode("utf-8"),
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180, check=True)
            return _parse(agent, proc.stdout)
    except ERRORS:
        # Ni el texto del agente ni los mensajes del cliente llegan a los errores del coordinador.
        raise ValueError("Resultado nativo incierto o uso incompleto. Revisa la sesión y la cuota antes de reintentar.") from None
