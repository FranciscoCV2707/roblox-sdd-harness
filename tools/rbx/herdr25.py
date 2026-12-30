"""Transporte local de Herdr 0.9.5. El coordinador autoriza cada turno y vigila sus archivos."""
import json
import os
from pathlib import Path
import re
import subprocess

from lib.harness.subscriptions import unique_fields
from . import native_client
from .policy25 import OVERRIDES

KINDS = {"claude": "claude", "codex": "codex", "antigravity": "agy", "opencode": "opencode"}
INSTRUCTION = ("Lee task.md de tu carpeta actual y realiza solo ese encargo. Trabaja dentro de esta carpeta. "
               "No autorices gastos, no publiques ni cambies de proveedor. Si falta permiso o cuota, detente.")
NAME = re.compile(r"[a-z][a-z0-9_-]{0,31}")
MODEL = re.compile(r"opencode-go/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")


def _env():
    # El socket heredado de un panel no debe redirigir la orden a otra sesión.
    return {k: v for k, v in os.environ.items() if k not in OVERRIDES and not k.startswith("HERDR_")}


def _opencode_args(folder, model):
    # v2 trasladó --model a la interfaz interactiva mini. Nunca iniciar sin el modelo explícito.
    try:
        raw = subprocess.run([native_client.executable("opencode"), "--version"], cwd=folder,
                             env=_env(), shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, check=True, timeout=10).stdout
        version = re.fullmatch(rb"(?:opencode\s+)?v?([12])\.\d+\.\d+(?:[-+][\w.-]+)?", raw.strip(), re.I)
        if version:
            mode = ["mini", "--standalone"] if version[1] == b"2" else []
            return ["--", *mode, "--model", model]
    except (OSError, subprocess.SubprocessError):
        pass
    raise ValueError("No se confirmó una CLI de OpenCode v1 o v2 compatible.")


def _validate(meta):
    # Los identificadores públicos de Herdr incluyen letras en base 32 y el prefijo del espacio.
    if not (isinstance(meta, dict) and isinstance(meta.get("workspace_id"), str)
            and re.fullmatch(r"w[a-zA-Z0-9]{1,32}", meta["workspace_id"]) and isinstance(meta.get("pane_id"), str)
            and re.fullmatch(meta["workspace_id"] + r":p[a-zA-Z0-9]{1,32}", meta["pane_id"])
            and isinstance(meta.get("terminal_id"), str) and 0 < len(meta["terminal_id"]) <= 128
            and meta.get("agent") in KINDS.values()):
        raise ValueError("Herdr no identificó el espacio, el panel y la terminal del encargo.")


def _matches(agent, name, meta):
    return (isinstance(agent, dict) and agent.get("name") == name and not agent.get("launch_pending")
            and all(agent.get(k) == meta[k] for k in ("workspace_id", "pane_id", "terminal_id", "agent")))


class Herdr:
    def __init__(self, session: str):
        if not isinstance(session, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", session):
            raise ValueError("Nombre de sesión Herdr inválido.")
        self.session = session
        self._ready = {}

    def _call(self, *args, timeout=15):
        try:
            program = native_client.executable("herdr")
            raw = subprocess.run([program, "--session", self.session, *args], env=_env(), shell=False,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 check=True, timeout=timeout).stdout
            if len(raw) <= 4 * 1024 * 1024:
                reply = json.loads(raw, object_pairs_hook=unique_fields)
                if isinstance(reply, dict) and "error" not in reply and isinstance(reply.get("result"), dict):
                    return reply["result"]
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
            pass
        # No incluir la salida del proceso, el entorno ni los datos del panel en el diagnóstico.
        raise ValueError(f"Herdr no confirmó {args[0]} {args[1]}. Revisa la sesión antes de continuar.")

    def check(self):
        if not isinstance(self._call("workspace", "list").get("workspaces"), list):
            raise ValueError("Herdr no devolvió el inventario de la sesión.")

    def start(self, name: str, agent: str, folder: Path, model: str | None = None):
        if not NAME.fullmatch(name) or name in self._ready or agent not in KINDS:
            raise ValueError("Nombre o cliente de Herdr inválido.")
        if agent == "opencode":
            if not MODEL.fullmatch(model or ""):
                raise ValueError("Indica un modelo de opencode-go/ incluido en tu plan.")
        elif model is not None:
            raise ValueError("Solo OpenCode Go acepta un modelo explícito.")
        if not folder.is_absolute() or folder.resolve(strict=True) != folder or not folder.is_dir():
            raise ValueError("Se necesita una carpeta exclusiva sin enlaces.")
        extra = _opencode_args(folder, model) if agent == "opencode" else []
        # El servidor ya abierto tiene su propio entorno, diferente del que llama a esta CLI.
        reset = dict.fromkeys(OVERRIDES, "")
        if agent == "opencode":
            # OpenCode v2 intenta analizar la cadena vacía como un documento JSON.
            reset["OPENCODE_CONFIG_CONTENT"] = json.dumps({"model": model}, separators=(",", ":"))
        overrides = [part for k, v in reset.items() for part in ("--env", k + "=" + v)]
        created = self._call("workspace", "create", "--cwd", str(folder), "--label", "RBX-" + name,
                             "--no-focus", *overrides)
        space, pane = created.get("workspace"), created.get("root_pane")
        if not isinstance(space, dict) or not isinstance(pane, dict):
            raise ValueError("Herdr no devolvió el panel inicial.")
        meta = dict(workspace_id=space.get("workspace_id"), pane_id=pane.get("pane_id"),
                    terminal_id=pane.get("terminal_id"), agent=KINDS[agent])
        _validate(meta)
        started = self._call("agent", "start", name, "--kind", meta["agent"], "--pane", meta["pane_id"],
                             "--timeout", "30000", *extra, timeout=45).get("agent")
        if (not _matches(started, name, meta) or started.get("interactive_ready") is not True
                or started.get("agent_status") not in (("idle", "done", "unknown") if agent == "codex"
                                                       else ("idle", "done"))):
            raise ValueError("El cliente solicitado no está listo en la terminal asignada.")
        cwd = started.get("foreground_cwd") or started.get("cwd")
        if not isinstance(cwd, str) or not Path(cwd).is_absolute() or not folder.samefile(cwd):
            raise ValueError("El cliente cambió de carpeta durante el arranque.")
        self._ready[name] = meta.copy()
        return meta

    def prompt(self, name: str, text: str = INSTRUCTION):
        """El texto del diseño permanece en task.md. El acuse solo confirma la escritura."""
        if text != INSTRUCTION or name not in self._ready:
            raise ValueError("El turno Herdr no está disponible.")
        # Una respuesta incierta consume igualmente este permiso de envío.
        meta = self._ready.pop(name)
        result = self._call("agent", "prompt", name, INSTRUCTION)
        if not _matches(result.get("agent"), name, meta):
            raise ValueError("Herdr no confirmó la terminal de destino.")

    def close(self, name: str, meta: dict) -> bool:
        """Tras el recibo final, cierra únicamente el panel original si sigue solo e inactivo."""
        try:
            _validate(meta)
            if not NAME.fullmatch(name):
                return False
            space = self._call("workspace", "get", meta["workspace_id"])["workspace"]
            if (space.get("workspace_id") != meta["workspace_id"] or space.get("label") != "RBX-" + name
                    or space.get("tab_count") != 1 or space.get("pane_count") != 1 or space.get("worktree")):
                return False
            current = self._call("agent", "get", name)["agent"]
            if not _matches(current, name, meta) or current.get("agent_status") not in ("idle", "done"):
                return False
            # No cerrar el espacio completo si apareció otra pestaña entre la lectura y el cierre.
            return self._call("pane", "close", meta["pane_id"]).get("type") == "ok"
        except (ValueError, OSError, KeyError, AttributeError, TypeError):
            return False
