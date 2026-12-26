"""Envío explícito de un recurso y recuperación por job_id. Sin recargas ni reenvíos."""
import base64
import binascii
import os
from pathlib import Path
import re
import tempfile
import uuid

from . import forgebudget as budget, forgemcp as mcp, gameplan as gp, privacy19, toolchain as tc

SUCCESS = {"success", "succeeded", "completed", "ready"}
STATES = SUCCESS | {"queued", "running", "processing", "pending", "failed", "cancelled", "canceled",
                    "outcome_unknown", "needs_reconciliation", "accepted", "in_progress"}
SAFE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}")
GUI = ("gui_icon", "gui_button", "gui_panel", "gui_frame", "gui_asset")


def _receipt(db, key):
    if not SAFE_ID.fullmatch(key):
        raise ValueError("ID inválido. Usa hasta 80 caracteres alfanuméricos, punto, guion o guion bajo.")
    return gp.local(db.parent, "jobs/" + tc.sha(key.encode()) + ".json")


def read_job(db, key):
    path = _receipt(db, key)
    if not path.exists():
        return None
    if path.stat().st_size > 4096:
        raise ValueError("Recibo local inválido.")
    job = gp.read(path)
    if (job["request"] != key or job["tool"] not in mcp.GENERATORS.values()
            or job["state"] not in STATES or not SAFE_ID.fullmatch(job["provider_request"])
            or not re.fullmatch("[0-9a-f]{64}", job["input_sha256"])
            or (job["job_id"] is not None and not SAFE_ID.fullmatch(job["job_id"]))):
        raise ValueError("El recibo no corresponde al trabajo.")
    return {k: job[k] for k in ("request", "provider_request", "input_sha256", "tool", "state", "job_id")}


def _arguments(args):
    prompt = args.prompt.strip()
    if not 1 <= len(prompt) <= 4000 or not prompt.isprintable():
        raise ValueError("Describe el recurso en una sola línea de 1 a 4000 caracteres.")
    params = {"prompt": prompt}
    if args.type:
        if args.kind == "model" or (args.kind == "gui" and args.type not in GUI):
            raise ValueError("Elige un tipo GUI compatible o consulta forgegui probe.")
        if not re.fullmatch("[a-z][a-z0-9_]{0,63}", args.type):
            raise ValueError("Tipo de imagen inválido.")
        params["type"] = args.type
    if args.kind == "model":
        params["quality"] = args.quality or "standard"
    elif args.quality:
        raise ValueError("--quality solo corresponde a modelos.")
    if args.reference_id:
        if len(args.reference_id) > 4 or any(not re.fullmatch(
                r"(?:[0-9a-fA-F-]{36}|mcp-artifact:[A-Za-z0-9_-]{1,80}:\d{1,3})", item)
                for item in args.reference_id):
            raise ValueError("Indica hasta cuatro referencias ya disponibles en ForgeGUI.")
        params["reference_asset_ids"] = args.reference_id
    return params


def _artifact(data, content, index):
    """Entrega directa únicamente. No confundir una miniatura con el modelo."""
    result = data.get("result") or data
    artifacts = result.get("artifacts") or []
    if artifacts:
        if not 0 <= index < len(artifacts):
            raise ValueError("Índice de recurso ausente en la entrega.")
        item = artifacts[index]
        url = item.get("download_url") or item.get("url") or item.get("signed_url")
        if isinstance(url, str):
            return mcp.download(url)
    else:
        embedded = [p for p in content if p.get("type") == "image" and p.get("mimeType") == "image/png"]
        if 0 <= index < len(embedded):
            try:
                return base64.b64decode(embedded[index]["data"], validate=True)
            except binascii.Error:
                raise ValueError("Imagen MCP corrupta.") from None
    raise ValueError("Sin archivo directo. Exporta el original y usa forgegui import con --request.")


def _import(root, job, data, content, args):
    from . import forgeassets
    raw = _artifact(data, content, args.index)
    suffix = {b"\x89PNG": "png", b"glTF": "glb", b"PK\x03\x04": "zip"}.get(raw[:4])
    expected = "glb" if job["tool"] == "generation_model_3d" else "png"
    if suffix not in ("zip", expected):
        raise ValueError("Formato incompatible con la solicitud. Conserva el trabajo y revisa el original.")
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp).resolve() / ("asset." + suffix)
        source.write_bytes(raw)
        return forgeassets.import_asset(root, args.import_as, source, reference=args.reference, request_id=job["request"])


def _receive(root, db, job, response, args):
    data, content = response
    key = job["request"]
    job_id = data.get("job_id") or job["job_id"]
    if (job_id is not None and (not isinstance(job_id, str) or not SAFE_ID.fullmatch(job_id))
            or job["job_id"] and job_id != job["job_id"]
            or data.get("request_id", job["provider_request"]) != job["provider_request"]):
        raise ValueError("El proveedor devolvió otro identificador. Revisa la reserva local.")
    status = str(data.get("status") or data.get("state") or "").lower()
    # Una imagen directa sin metadatos puede ser la entrega. En un trabajo con ID
    # también puede ser una miniatura, que no confirma el cargo ni el estado final.
    if (not data and not job_id and job["tool"] != "generation_model_3d"
            and any(block.get("type") == "image" and block.get("mimeType") == "image/png"
                    for block in content)):
        status = "completed"
    job.update(job_id=job_id, state=status if status in STATES else "outcome_unknown")
    tc.write(_receipt(db, key), gp.encode(job).encode())
    if not job_id and status not in SUCCESS:
        raise ValueError("Resultado incierto sin job_id. Revisa el proveedor antes de conciliar.")
    # Solo importes finales explícitos. La falta de datos nunca equivale a cero.
    charge = data.get("billing")
    if status in SUCCESS and isinstance(charge, dict) and not charge.get("commitDeferred"):
        actual = (charge.get("credits_charged"), charge.get("usd_cents_charged"))
        if all(type(v) is int and v >= 0 for v in actual) and not budget.entry(db, key)["settled"]:
            budget.settle(db, key, *actual)
    report = dict(job=job, reservation=budget.entry(db, key), imported=False, published=False)
    if getattr(args, "import_as", None) and status in SUCCESS:
        report["asset"] = _import(root, job, data, content, args)
        report["imported"] = True
    return report


def _connect(db):
    state = budget.status(db)
    if state["mode"] == "off":
        raise ValueError("ForgeGUI está apagado. Sigue con ui production o configura un límite explícito.")
    if os.getenv("RBX_FORGEGUI_OFFLINE") == "1":
        raise ValueError("Sin conexión por RBX_FORGEGUI_OFFLINE.")
    client = mcp.Client()
    client.discover()
    return client


def generate(root, db, args):
    state = budget.status(db)
    key, tool = args.request, mcp.GENERATORS[args.kind]
    path = _receipt(db, key)
    params = _arguments(args)
    privacy19.check(root, key, params["prompt"], params.get("type", ""), *params.get("reference_asset_ids", []))
    limits = {"credits": args.credits, "cents": args.cents}
    fits = not state["blocked"] and args.credits > 0 and all(
        0 <= n <= min(state["remaining"][k], state["limits"]["per_" + k]) for k, n in limits.items())
    covered = state["subscription_cents"] > 0 and args.cents == 0
    fits = fits and ((state["mode"] == "paid" and (args.cents > 0 or covered))
                     or (state["mode"] == "free" and args.kind != "model"))
    if not args.execute:
        return dict(preview=True, sent=False, mode=state["mode"], tool=tool, request=key,
                    reservation=limits, fits_budget=fits, already_submitted=path.exists(),
                    provider_cost=None, input_sha256=gp.digest(params))
    if args.no_extra_cost or args.private:
        raise ValueError("El modo local impide enviar solicitudes a ForgeGUI.")
    privacy19.allow(root)
    if not fits or path.exists():
        raise ValueError("Presupuesto insuficiente, modo apagado o ID utilizado. Consulta forgegui status.")
    if state["mode"] == "free":
        if not args.included or args.kind == "model":
            raise ValueError("El modo free solo admite imágenes incluidas con --included.")
    elif covered:
        if not args.included or args.allow_paid:
            raise ValueError("Confirma el uso de créditos de la suscripción con --included.")
    elif not args.allow_paid or args.cents <= 0:
        raise ValueError("El modo paid requiere --allow-paid y una reserva positiva en --cents.")
    digest = gp.digest(params)
    client = _connect(db)
    if "generation_status" not in client.tools:
        raise ValueError("Se requiere generation:read para poder recuperar el resultado.")
    params["request_id"] = str(uuid.uuid4())
    if "count" in client.tools.get(tool, {}).get("properties", {}):
        params["count"] = 1
    client.validate(tool, params)
    client.validate("generation_status", {"job_id": str(uuid.uuid4())})
    budget.reserve(db, key, **limits, expected_mode=state["mode"], included=args.included,
                   require_subscription=covered)
    # Persistir los identificadores ANTES del único envío que puede consumir créditos.
    job = dict(request=key, provider_request=params["request_id"], tool=tool,
               input_sha256=digest, job_id=None, state="outcome_unknown")
    tc.write(path, gp.encode(job).encode())
    try:
        response = client.call(tool, params)
    except ValueError as exc:
        raise ValueError(f"{exc} Reserva conservada. Consulta forgegui status --request {key}.") from None
    return _receive(root, db, job, response, args)


def run(root, db, args):
    if args.forge_action == "reconcile":
        if not args.confirmed:
            raise ValueError("Consulta el cargo real en la cuenta y confirma con --confirmed.")
        return budget.settle(db, args.request, args.credits, args.cents)
    if args.forge_action in ("generate", "poll"):
        if args.import_as:
            from . import forgeassets, forgevision
            if forgeassets.folder_for(root, args.import_as).exists():
                raise ValueError("Selecciona otro ID de importación.")
            if args.index < 0:
                raise ValueError("El índice debe ser no negativo.")
            if args.reference:
                forgevision.evaluate(args.reference)
        elif args.index or args.reference:
            raise ValueError("--index y --reference requieren --import-as.")
    if args.forge_action == "generate":
        return generate(root, db, args)
    if args.forge_action in ("poll", "probe"):
        if args.private or args.no_extra_cost:
            raise ValueError("El modo local impide consultar ForgeGUI.")
        privacy19.allow(root)
    if args.forge_action == "probe":
        client = _connect(db)
        # No entregar las instrucciones del servidor a los agentes.
        return {"generation_sent": False, "tools": {
            name: dict(required=schema.get("required", []), fields=sorted(schema.get("properties", {})),
                       types=schema.get("properties", {}).get("type", {}).get("enum", []))
            for name, schema in client.tools.items()}}
    if args.forge_action != "poll":
        raise ValueError("Acción ForgeGUI desconocida.")
    job = read_job(db, args.request)
    if not job or not job["job_id"]:
        raise ValueError("No hay job_id para consultar. No repitas el envío. Revisa el portal.")
    budget.entry(db, args.request)
    privacy19.check(root, job["job_id"])
    client = _connect(db)
    result = client.call("generation_status", {"job_id": job["job_id"]})
    return _receive(root, db, job, result, args)
