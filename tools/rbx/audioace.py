"""ACE-Step v1.5. Sólo texto a música con un modelo ya cargado en una API local."""
import http.client
import io
import json
import re
import struct
from urllib.parse import parse_qsl, urlencode
import wave

from . import audioexternal, audioplan, gameplan as gp, toolchain as tc

MODEL = "acestep-v15-turbo"
WAV_LIMIT = 20_000_000
JSON_LIMIT = 1024 * 1024


def _request(port, route, payload=None, *, audio=False):
    # HTTPConnection no lee proxies del entorno ni sigue redirecciones.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    limit = WAV_LIMIT - 1 if audio else JSON_LIMIT
    try:
        if payload is None:
            conn.request("GET", route)
        else:
            conn.request("POST", route, json.dumps(payload).encode(), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200 or (response.length or 0) > limit:
            raise ValueError(f"Respuesta ACE local rechazada (HTTP {response.status} o tamaño excesivo).")
        raw = response.read(limit + 1)
        if not raw or len(raw) > limit:
            raise ValueError("Longitud de respuesta ACE inválida.")
        if audio:
            return raw
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("code") != 200 or result.get("error"):
            raise ValueError("Respuesta incompatible con la API de ACE-Step 1.5.")
        return result["data"]
    except (OSError, RecursionError, http.client.HTTPException) as exc:
        raise ValueError("No se pudo completar la petición al servidor local de ACE-Step.") from exc
    finally:
        conn.close()


def _collect(port, task, out, result):
    batch = _request(port, "/query_result", {"task_id_list": [task]})
    if not isinstance(batch, list) or len(batch) != 1 or batch[0].get("task_id") != task:
        raise ValueError("La respuesta no corresponde a la tarea local.")
    item = batch[0]
    if item.get("status") == 0:
        return dict(result, status="running")
    if item.get("status") != 1:
        raise ValueError("ACE-Step no completó la tarea. Revisa la cola en el servidor local.")
    try:
        takes = json.loads(item["result"]) if isinstance(item["result"], str) else item["result"]
    except RecursionError:
        raise ValueError("Resultado ACE demasiado anidado.") from None
    if (not isinstance(takes, list) or len(takes) != 1 or takes[0].get("status") != 1
            or takes[0].get("dit_model", MODEL) != MODEL):
        raise ValueError("Se esperaba una sola toma del modelo seleccionado.")
    url = takes[0]["file"]
    prefix = "/v1/audio?"
    if not isinstance(url, str) or not url.startswith(prefix) or len(url) > 2048 or "#" in url:
        raise ValueError("Ruta de audio ACE no permitida.")
    fields = parse_qsl(url[len(prefix):], strict_parsing=True, keep_blank_values=True, max_num_fields=1)
    if (not fields or fields[0][0] != "path" or not fields[0][1].isprintable()
            or not fields[0][1].lower().endswith(".wav")):
        raise ValueError("Se requiere una única ruta WAV del servicio local.")
    raw = _request(port, prefix + urlencode(fields), audio=True)
    try:
        with wave.open(io.BytesIO(raw), "rb") as wav:
            frames, channels, rate = wav.getnframes(), wav.getnchannels(), wav.getframerate()
            if (channels not in (1, 2) or not 8000 <= rate <= 48000 or not 0 < frames <= 96 * rate
                    or wav.getsampwidth() not in (2, 3, 4)
                    or len(wav.readframes(frames)) != frames * channels * wav.getsampwidth()):
                raise ValueError("Toma WAV truncada o fuera de los límites de formato y duración.")
    except (wave.Error, EOFError, struct.error) as exc:
        raise ValueError("La toma de ACE-Step no es un WAV PCM válido.") from exc
    output = gp.local(out, "take.wav")
    if output.exists() and (output.stat().st_size != len(raw) or output.read_bytes() != raw):
        raise ValueError("Ya existe otra toma local. Elige otro ID.")
    if not output.exists():
        tc.write(output, raw)
    report = dict(result, status="received", file=output.relative_to(tc.ROOT).as_posix(),
                  sha256=tc.sha(raw), frames=frames, rate=rate, channels=channels,
                  task_id=task, model=MODEL, model_card="https://huggingface.co/ACE-Music/Ace-Step1.5")
    audioexternal.document(out / "receipt.json", report)
    return report


def register(sub):
    cmd = sub.add_parser("ace", help="Preparar un pedido instrumental de ACE-Step 1.5")
    cmd.add_argument("id")
    cmd.add_argument("--prompt", required=True)
    cmd.add_argument("--port", type=int, default=8001)
    cmd.add_argument("--submit-local", action="store_true",
                     help="Enviar a ACE-Step en 127.0.0.1 o consultar la tarea ya enviada")


def run(args):
    out = audioexternal.folder(args.id, "ace-step")
    if not 1024 <= args.port <= 65535:
        raise ValueError("El puerto local debe estar entre 1024 y 65535.")
    if not args.prompt.isprintable() or not 1 <= len(args.prompt.strip()) <= 1000:
        raise ValueError("Describe una composición original en hasta 1000 caracteres visibles.")
    path = gp.local(audioplan.folder(args.id), "plan.json")
    plan = audioexternal._plan(path if path.exists() else None, args.id, args.prompt)
    payload = dict(prompt="Original instrumental game music, no vocals. " + plan["brief"],
                   lyrics="[Instrumental]", audio_format="wav", task_type="text2music", model=MODEL,
                   thinking=False, use_cot_caption=False, use_cot_language=False, use_format=False,
                   sample_mode=False, use_random_seed=False, seed=plan["seed"], batch_size=1,
                   bpm=plan["bpm"], key_scale=plan["key"] + " " + plan["mode"].title(),
                   time_signature="4", audio_duration=max(10, min(90, 240 * plan["bars"] / plan["bpm"])))
    request = out / "request.json"
    digest = audioexternal.document(request, payload)
    result = dict(request=request.relative_to(tc.ROOT).as_posix(), request_sha256=digest,
                  submitted=args.submit_local, rights="pending")
    if not args.submit_local:
        return dict(result, status="draft")
    job = gp.local(out, "job.json")
    if job.exists():
        if job.stat().st_size > 2048:
            raise ValueError("Registro ACE demasiado grande.")
        state = gp.read(job)
        if (state["port"] != args.port or state["request_sha256"] != digest
                or not isinstance(state["task_id"], str)
                or not re.fullmatch("[A-Za-z0-9_-]{1,128}", state["task_id"])):
            raise ValueError("La tarea pertenece a otro pedido o puerto local.")
        return _collect(args.port, state["task_id"], out, result)
    service = _request(args.port, "/health")
    if service.get("status") != "ok" or service.get("service") != "ACE-Step API":
        raise ValueError("El servicio local no se identifica como ACE-Step API.")
    models = _request(args.port, "/v1/models")
    if not any(m.get("name") == MODEL and m.get("is_loaded") is True for m in models["models"]):
        raise ValueError("Carga previamente el modelo local " + MODEL + ". No se instala ningún peso.")
    # Reserva el ID antes del envío para prevenir envíos duplicados si dos agentes compiten.
    try:
        (out / "submitted.lock").touch(exist_ok=False)
    except FileExistsError:
        raise ValueError("Envío anterior sin confirmar. Comprueba la cola antes de usar otro ID.") from None
    task = _request(args.port, "/release_task", payload)["task_id"]
    if not isinstance(task, str) or not re.fullmatch("[A-Za-z0-9_-]{1,128}", task):
        raise ValueError("Identificador de tarea inválido.")
    audioexternal.document(job, dict(port=args.port, task_id=task, request_sha256=digest))
    return dict(result, status="queued", task_id=task)
