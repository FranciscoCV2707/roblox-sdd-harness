"""Consulta de solo lectura. Nunca solicita historial, mensajes ni nuevas sesiones."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

STATES = ("working", "blocked", "done", "idle", "unknown")


def summarize(response):
    """Reduce una respuesta de agent.list a contadores sin datos de las sesiones."""
    if not isinstance(response, dict) or response.get("error"):
        raise ValueError("Respuesta de error")
    result = response.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("agents"), list):
        raise ValueError("Falta result.agents")
    counters = dict.fromkeys(STATES, 0)
    for row in result["agents"]:
        if not isinstance(row, dict):
            raise ValueError("Registro de agente inválido")
        state = row.get("agent_status")
        counters[state if state in STATES else "unknown"] += 1
    return {"total": sum(counters.values()), "by_state": counters}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", help="Nombre de la sesión que ya está en marcha")
    args = parser.parse_args(argv)
    if args.session is not None and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", args.session):
        parser.error("Usa de 1 a 48 letras ASCII, números, guiones o guiones bajos. Inicia con letra o número.")
    binary = shutil.which("herdr.exe" if os.name == "nt" else "herdr")
    if not binary:
        print("Herdr no se encontró en PATH. Es opcional.", file=sys.stderr)
        return 2
    executable = Path(binary).resolve()
    if Path(__file__).resolve().parents[2] in executable.parents:
        print("Instala Herdr fuera del repositorio.", file=sys.stderr)
        return 2
    command = [str(executable)]
    env = None
    if args.session:
        # Igual que agent-team, respeta la sesión solicitada dentro de otro panel.
        env = os.environ.copy()
        env.pop("HERDR_SOCKET_PATH", None)
        env.pop("HERDR_ENV", None)
        command.extend(["--session", args.session])
    command.extend(["agent", "list"])
    try:
        report = subprocess.run(
            command, check=True, timeout=5, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        summary = summarize(json.loads(report.stdout))
    except (OSError, subprocess.SubprocessError):
        print("No se pudo consultar Herdr. Revisa la sesión local y su versión.", file=sys.stderr)
        return 3
    except ValueError:
        print("Respuesta de Herdr no reconocida. Revisa la versión de la CLI.", file=sys.stderr)
        return 4
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
