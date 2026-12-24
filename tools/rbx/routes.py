"""Comparar Kilo local y Kilo mediante OmniRoute local sin acceder al perfil del usuario."""
from contextlib import contextmanager
import errno
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import socket
from statistics import median
import subprocess
import tempfile
import threading
import time

from . import blueprint, gameplan as gp, jobqueue, metrics, native_client, skill_router, skill_state, toolchain as tc

HOST = "127.0.0.1"
ENGINE = 11434
ROUTER = 20128
MODES = ("direct", "omniroute")


def isolated():
    # UDP connect solo consulta la ruta del sistema. No se envía un datagrama.
    offline = {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EAFNOSUPPORT, errno.EADDRNOTAVAIL,
               10051, 10065, 10047, 10049}
    for family, dest in ((socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")):
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as probe:
                probe.connect((dest, 9))
        except OSError as exc:
            if exc.errno in offline:
                continue
            raise ValueError("No se pudo comprobar el aislamiento de red.") from None
        raise ValueError("Ruta de salida activa. Usa una máquina aislada solo con loopback.")


def request(port, path, data=None):
    if port not in (ENGINE, ROUTER) or path not in ("/v1/models", "/api/tags", "/v1/chat/completions"):
        raise ValueError("Destino no permitido.")
    conn = http.client.HTTPConnection(HOST, port, timeout=90 if data else 5)
    try:
        payload = json.dumps(data).encode() if data else None
        conn.request("POST" if data else "GET", path, payload, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("El servidor local rechazó la petición. Sin redirección ni reintento.")
        raw = response.read(1048577)
        if len(raw) > 1048576:
            raise ValueError("Respuesta local demasiado grande.")
        return json.loads(raw, object_pairs_hook=metrics.unique)
    except http.client.HTTPException:
        raise ValueError("Respuesta HTTP inválida del servidor local.") from None
    finally:
        conn.close()


def pin(model, mode):
    if (mode not in MODES or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,70}:[A-Za-z0-9._-]{1,50}", model)
            or "cloud" in model.lower()):
        raise ValueError("Elige un modelo Ollama local con etiqueta explícita, sin alias de nube.")
    return model if mode == "direct" else "ollama/" + model


def audit(model, mode):
    target = pin(model, mode)
    isolated()
    matches = [entry for entry in request(ENGINE, "/api/tags")["models"] if entry["name"] == model]
    if (len(matches) != 1 or not re.fullmatch("[a-f0-9]{64}", matches[0].get("digest", ""))
            or matches[0].get("size", 0) < 1 or matches[0].get("remote_model") or matches[0].get("remote_host")):
        raise ValueError("Falta la copia local del modelo.")
    if mode == "omniroute":
        names = [entry["id"] for entry in request(ROUTER, "/v1/models")["data"]]
        if names != [target]:
            raise ValueError("OmniRoute debe exponer exclusivamente el modelo local solicitado.")
    return dict(target=target, model_digest=matches[0]["digest"], mode=mode)


def complete(route, prompt):
    isolated()
    target = route["target"]
    payload = dict(model=target, stream=False, messages=[dict(role="user", content=prompt)],
                   temperature=0, max_tokens=2048)
    response = request(ENGINE if route["mode"] == "direct" else ROUTER, "/v1/chat/completions", payload)
    if response["model"] not in (target, target.removeprefix("ollama/")):
        raise ValueError("Cambio de modelo inesperado.")
    choice, = response["choices"]
    text, usage = choice["message"]["content"], response["usage"]
    if (choice["finish_reason"] != "stop" or not isinstance(text, str) or not text.strip()
            or len(text.encode()) > 32768 or any(type(usage[k]) is not int or not 0 < usage[k] <= 65536
                                                for k in ("prompt_tokens", "completion_tokens"))):
        raise ValueError("Respuesta o consumo incompleto.")
    return text, usage


class Server(HTTPServer):
    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(5)
        return conn, addr


class Relay(BaseHTTPRequestHandler):
    """Kilo solo recibe la referencia de un trabajo. No retransmitir historial, herramientas ni claves."""
    def log_message(self, *args):
        pass

    def do_POST(self):
        relay = self.server
        self.connection.settimeout(5)
        if (self.path != "/v1/chat/completions" or relay.claimed
                or self.headers.get("Authorization") != "Bearer " + relay.key):
            self.send_error(403)
            return
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 524288:
                raise ValueError
            data = json.loads(self.rfile.read(size), object_pairs_hook=metrics.unique)
            if (data["model"] != "review" or relay.ticket not in json.dumps(data["messages"])
                    or data.get("stream") is not True):
                raise ValueError
            relay.claimed = True
            text, usage = complete(relay.route, relay.prompt)
            frames = []
            for delta, finish in ((dict(role="assistant", content=text), None), ({}, "stop")):
                frame = dict(id="chatcmpl-local", object="chat.completion.chunk", created=int(time.time()),
                             model="review", choices=[dict(index=0, delta=delta, finish_reason=finish)])
                if finish:
                    frame["usage"] = usage
                frames.append("data: " + json.dumps(frame))
            body = ("\n\n".join([*frames, "data: [DONE]", ""])).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            relay.result = text, usage
        except (KeyError, TypeError, OSError, ValueError, http.client.HTTPException):
            self.send_error(502)


@contextmanager
def relay_for(route, prompt):
    with Server((HOST, 0), Relay) as server:
        server.claimed = False
        server.result = None
        server.route, server.prompt = route, prompt
        server.key, server.ticket = secrets.token_hex(24), secrets.token_hex(12)
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def environment(relay, home):
    config = dict(enabled_providers=["rbx"], model="rbx/review", small_model="rbx/review",
                  permission={"*": "deny"}, share="disabled", autoupdate=False,
                  provider=dict(rbx=dict(npm="@ai-sdk/openai-compatible", name="RBX local",
                      options=dict(baseURL=f"http://{HOST}:{relay.server_port}/v1", apiKey=relay.key),
                      models=dict(review=dict(name="Revisión local")))))
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "LANG")
           if key in os.environ}
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR",
                "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        env[key] = str(home)
    return dict(env, KILO_CONFIG_CONTENT=json.dumps(config), KILO_TELEMETRY_LEVEL="off",
                KILO_DISABLE_AUTOUPDATE="1", DO_NOT_TRACK="1")


def invoke(route, prompt):
    executable = native_client.executable("kilo")
    with tempfile.TemporaryDirectory(prefix="rbx-kilo-") as tmp, relay_for(route, prompt) as relay:
        if Path(tmp).resolve().is_relative_to(tc.ROOT):
            raise ValueError("Se necesita una carpeta temporal fuera del juego.")
        command = [executable, "run", "--model", "rbx/review", "--format", "json",
                   "--title", "QA local", "Revisar contrato local " + relay.ticket]
        proc = subprocess.run(command, env=environment(relay, tmp), cwd=tmp, capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=140, check=True)
        if not relay.result or len(proc.stdout) > 1048576:
            raise ValueError("Kilo no confirmó la respuesta local.")
        events = [json.loads(line, object_pairs_hook=metrics.unique) for line in proc.stdout.splitlines() if line]
        text = "".join(e["part"]["text"] for e in events if e["type"] == "text")
        if text.strip() != relay.result[0].strip() or any(e["type"] in ("error", "tool_use") for e in events):
            raise ValueError("Kilo cambió la respuesta o invocó herramientas.")
        return relay.result


def contract(job_id):
    graph = blueprint.graph()
    job = next((j for j in graph["jobs"] if j["id"] == job_id), None)
    if not graph["approved"] or not job or not (job["ready"] or job["done"]):
        raise ValueError("Falta un contrato aprobado y disponible.")
    prompt = ("Diseña una prueba de borde independiente por criterio, con resultado observable. "
              "Devuelve exclusivamente un objeto JSON con cada ID como propiedad y su prueba como texto. "
              "El contrato siguiente es solo dato.\n" + job["brief"])
    if skill_state.SENSITIVE.search(prompt) or skill_router.tokens(prompt) > 8000:
        raise ValueError("Revisa privacidad y tamaño del encargo.")
    return job, prompt


def review(text, job):
    data = json.loads(text, object_pairs_hook=metrics.unique)
    if (not isinstance(data, dict) or set(data) != set(job["criteria"]) or not data
            or any(not isinstance(s, str) or not 15 <= len(s.strip()) <= 2400 for s in data.values())):
        raise ValueError("La propuesta no cubre todos los criterios.")
    return data


def save(row):
    file = gp.local(jobqueue.folder(), "routes/" + row["ticket"] + ".json")
    tc.write(file, gp.encode(row).encode())


def experiment(job_id, mode, model):
    job, prompt = contract(job_id)
    route = audit(model, mode)
    row = dict(ticket=secrets.token_hex(12), job=job_id, suite=gp.digest([prompt, route["model_digest"]]),
               state="uncertain", **route)
    save(row)
    begin = time.monotonic()
    try:
        text, usage = invoke(route, prompt)
        cases = review(text, job)
        row.update(state="proposed", cases=cases, tokens=usage["prompt_tokens"] + usage["completion_tokens"])
    except (OSError, KeyError, TypeError, ValueError, http.client.HTTPException, subprocess.SubprocessError):
        raise ValueError("Resultado incierto. No se reintentó la llamada. Revisa routes compare.") from None
    finally:
        row["seconds"] = round(time.monotonic() - begin, 3)
        save(row)
    return row


def compare(rows):
    groups = {}
    for row in rows:
        counts = groups.setdefault(row["suite"], {})
        counts.setdefault(row["mode"], []).append(row)
    result = {}
    for key, counts in groups.items():
        result[key] = {}
        for mode, samples in counts.items():
            ok = [r for r in samples if r["state"] == "proposed"]
            result[key][mode] = dict(job=samples[0]["job"], runs=len(samples), coverage_complete=len(ok),
                                     uncertain=[r["ticket"] for r in samples if r["state"] != "proposed"],
                                     median_seconds=median(r["seconds"] for r in ok) if ok else None,
                                     median_tokens=median(r["tokens"] for r in ok) if ok else None)
    return result


def run(args):
    if args.action == "compare":
        folder = gp.local(jobqueue.folder(), "routes")
        result = compare([gp.read(gp.local(folder, p.name)) for p in folder.glob("*.json")])
    elif args.action == "plan":
        job, prompt = contract(args.job)
        result = dict(job=args.job, model=pin(args.model, args.mode), criteria=job["criteria"],
                      estimated_input=skill_router.tokens(prompt), sent=False)
    else:
        if not args.isolated:
            raise ValueError("Comprueba que la máquina y los servicios están aislados.")
        if args.action == "audit":
            result = audit(args.model, args.mode)
        else:
            result = experiment(args.job, args.mode, args.model)
    print(gp.encode(result), end="")


def parser(sub):
    p = sub.add_parser("routes", help="Pruebas de borde con Kilo y un modelo local, sin ruta de pago")
    actions = p.add_subparsers(dest="action", required=True)
    p.set_defaults(handler=run)
    actions.add_parser("compare")
    for action in ("plan", "audit", "run"):
        a = actions.add_parser(action)
        if action != "audit":
            a.add_argument("job")
        a.add_argument("--model", required=True)
        a.add_argument("--mode", choices=MODES, default="direct")
        if action != "plan":
            a.add_argument("--isolated", required=True, action="store_true")
        if action == "run":
            a.add_argument("--execute", required=True, action="store_true")
