"""Una oportunidad por autor. Los XML recibidos solo se inspeccionan y compilan en cuarentena."""
from types import SimpleNamespace

from . import (authors23, connect24, fusion16, gameplan as gp, native_client, parts16, privacy19,
               rebirthbudget, rebirthwork, rebirthxml, studio24, toolchain as tc, variants16 as v)


def quarantine(folder, plan, slot, raw, channel):
    info = rebirthxml.inspect(raw)
    v.require(info["scripts"] and info["scripts"] == info["exportable"],
              "Entrega sin scripts locales identificables.")
    v.check_export(raw)
    shape = gp.digest(parts16.index(raw))
    v.require(all(j.get("receipt", {}).get("shape") != shape for j in plan["jobs"].values()),
              "Estructura y código repetidos.")
    checks = fusion16.check(raw)
    record = dict(sha256=v.store(folder, raw), shape=shape, channel=channel, compiled=checks["compiled"],
                  executed=False, rights="pending", review="pending", origin_verified=False)
    plan["jobs"][slot].update(status="ready", receipt=record)


def receive(folder, plan, slot):
    """Un nombre en la bandeja no acredita procedencia. Comprobar además el recibo de la sesión."""
    job = plan["jobs"][slot]
    path = gp.local(folder, f"inbox/{slot}.rbxlx")
    if not path.exists():
        return
    v.require(path.is_file() and path.stat().st_nlink == 1, "Se necesita una entrega local exclusiva.")
    raw = rebirthwork._place(path)
    receipt = connect24.receipt(folder, job)
    channel = "mcp"
    if receipt and receipt["phase"] == "delivered":
        digest = receipt["sha256"]
    else:
        binding = studio24.binding(folder, slot)
        v.require(binding["phase"] == "delivered", "Esperando la entrega de Studio.")
        digest = binding["delivered_sha256"]
        channel = "studio"
    v.require(tc.sha(raw) == digest == tc.file_sha(path), "La entrega cambió después de recibirse.")
    quarantine(folder, plan, slot, raw, channel)


def send_once(folder, plan, slot):
    from . import tournament24 as tour
    job = plan["jobs"][slot]
    agent = job["author"]
    v.require(agent in ("codex", "claude") and job["status"] == "pending", "Turno no disponible.")
    try:
        prompt = authors23.XML_ONLY + tour.brief(plan, slot)
        authors23._authorize(plan, job, SimpleNamespace(included=True))
        gp.require(tc.ROOT)
        native_client.check(agent)
    except native_client.ERRORS:
        job.update(status="local", reason="preflight_blocked")
        return
    job.update(status="sending", sent=None, prompt_sha256=tc.sha(prompt.encode()))
    tour.save(folder, plan)
    try:
        reply = native_client.send(agent, prompt)
        job.update(sent=True, usage={k:reply[k] for k in ("input_tokens", "output_tokens", "cached_tokens")})
        quarantine(folder, plan, slot, reply["text"].strip().encode(), "native")
    except native_client.ERRORS:
        job.update(status="local", reason="response_unverified")


def manual(folder, plan, args):
    from . import tournament24 as tour
    slot = args.slot
    job = plan["jobs"].get(slot, {})
    v.require(job.get("author") == "rebirth" and job["status"] == "waiting" and not job.get("issued"),
              "El turno manual de Rebirth no está disponible.")
    v.require(args.execute and args.included and args.no_overage,
              "Se requieren --execute --included --no-overage para reservar el encargo manual.")
    text = tour.brief(plan, slot)
    authors23._authorize(plan, job, args)
    draft = studio24.prepare(folder, slot)
    v.require(draft["phase"] in ("prepared", "open"), "La copia ya se usó.")
    rebirthbudget.reserve(tc.ROOT, job["request"], 0, included=True)
    job.update(issued=True, prompt_sha256=tc.sha(text.encode()))
    tour.save(folder, plan)
    return dict(author="rebirth", brief=text, file=draft["file"], request=job["request"], sent=False,
                notice="Inicia tú el encargo en el plugin y conserva el marcador. Confirma al terminar.",
                approved=False, authorized_extra_cents=0)


def collect(folder, plan, *, enabled, fallback):
    """Solo se observan entregas atómicas. Nunca abrir Studio ni reenviar desde el vigilante."""
    from . import tournament24 as tour
    private = privacy19.policy(tc.ROOT)[0]
    for slot, job in plan["jobs"].items():
        if "turn" in job or job["status"] != "waiting":
            continue
        before = dict(job)
        if private:
            job.update(status="local", reason="confidential")
        elif enabled:
            try:
                receive(folder, plan, slot)
            except native_client.ERRORS:
                job["issue"] = "receipt_or_xml_invalid"
        if fallback and job["status"] == "waiting":
            job.update(status="local", reason=job.get("issue", "deadline_or_fallback"))
        if job["status"] == "ready":
            job.pop("issue", None)
        if job != before:
            tour.save(folder, plan)
