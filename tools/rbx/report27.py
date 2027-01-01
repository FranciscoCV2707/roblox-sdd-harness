"""Informe local legible sin servicios de red. Separa trazabilidad y evidencias."""
from html import escape

from . import design27, recovery28, report30, review29, skill_router, stages29, gameplan as gp, toolchain as tc, variants16 as v

NEXT = {
    "planning": "Continúa con game resume.",
    "quota_required": "Confirma cuota incluida y excedentes desactivados antes de game resume.",
    "waiting": "Usa game resume para recoger el turno pendiente.",
    "blocked": "Revisa los avisos, las cuotas y los recibos antes de reanudar.",
    "needs_revision": "Corrige proposal.json en una copia y usa game revise.",
    "questions": "Resuelve las preguntas en una copia del plan y usa game revise.",
    "approval_required": "Contrasta el plan con tu texto y comprueba los supuestos antes de game approve.",
    "approved": "Continúa con game resume.",
    "studio_pending": "Revisa la copia del juego y ejecuta game resume con --studio-qa.",
    "evidence_pending": "Prueba en Studio los casos manuales pendientes y registra cada observación con game attest.",
    "repair_limit": "Se agotaron las correcciones. Usa game repair con una indicación o game resume --rounds N.",
    "stalled": "La corrección no aporta cambios. Indica una solución distinta con game repair --task SLUG --note TEXTO.",
    "diagnosis_required": "Se conserva el candidato. Comprueba el diagnóstico y usa game repair o repite la QA local.",
    "models_pending": "Revisa el taller 3D local y continúa con game resume. No se reenviaron tareas.",
    "turn_limit": "Presupuesto de turnos insuficiente. Para ampliarlo usa game resume --max-turns N.",
    "workshop_pending": "Revisa el taller local y los archivos autorizados. Reanuda sin regenerar código.",
    "vision_pending": "Comprueba Ollama local y usa game resume. Para aplazar esta revisión usa --defer-vision.",
    "visual_review": "Inspecciona las capturas. Corrige la tarea o confirma la revisión con game resume --accept-visual SHA.",
    "verified": "Pruebas del contrato superadas. Revisa diversión, licencias, dispositivos físicos y publicación.",
}
STYLE = """
body{font:16px/1.55 system-ui;background:#f2f6f5;color:#163443;max-width:1050px;margin:auto;padding:4vw}
h1,h2{line-height:1.2}header,article,details{background:white;padding:1.2rem;margin:1rem auto;border-radius:12px}
article{border-left:5px solid #b96216}.ok{border-color:#07805b}summary{cursor:pointer;font-weight:600}
p,code,pre,li,summary{overflow-wrap:anywhere;white-space:pre-wrap}small{color:#485f69}h3{margin:0}
"""


def render(folder, state, refs):
    s = state
    plan = s.get("plan") or {}
    cases, links, owners = {}, {}, {}
    for row, _, tests in design27.tasks(plan or {"features": []}):
        slug = row["name"]
        accepted = s["accepted"].get(slug, {})
        owners[slug] = {k: accepted.get(k) for k in ("author", "reviewer", "commit")}
        for key, c in tests.items():
            for ref in c["refs"]:
                links.setdefault(ref, []).append(key)
            proof = ("manual" if key in s["manual"] else c["mode"] if s["checks"].get(key) is True else "pending")
            cases[key] = dict(task=slug, refs=c["refs"], accept=c["accept"], test=c["test"], evidence=proof,
                              reviewed=bool(accepted), manual=s["manual"].get(key))
    pending = [key for key, case in cases.items() if case["evidence"] == "pending"]
    matrix = None
    if s.get("matrix"):
        from . import coverage30
        matrix = coverage30.report(s)
    open_points = matrix["summary"]["pendientes"] if matrix else 0
    ready = bool(cases and not pending and not open_points and s["integrated"] and s["status"] == "verified")
    info = s["build"] or {}
    qa = s["studio"] or {}
    report = dict(id=s["id"], status=s["status"], phase=s["phase"], next=NEXT[s["status"]], ready=ready,
                  source_sha256=s["source"], source_blocks=s["blocks"], fragments=len(refs), mapped=len(links),
                  approved=bool(s["approval"]), digest=s["digest"], agents=s["cfg"]["agents"],
                  assumptions=plan.get("assumptions", []), questions=plan.get("questions", []),
                  summary=v.location(folder/"Resumen.html"), plan=v.location(folder/gp.PLAN) if plan else None,
                  audit=v.location(folder/"audit.json"), included_only=True, authorized_extra_cents=0,
                  published=False, studio=qa.get("status", "pending"), studio_executed=qa.get("executed", False),
                  build=info.get("root"), place_sha256=info.get("place_sha256"), commit=s["integrated"],
                  waiting=s["waiting"], notices=s["notices"], corrections=len(s["events"]),
                  reviewed=len(s["accepted"]), tasks=len(owners), criteria=len(cases),
                  verified=len(cases)-len(pending), pending=pending)
    checkpoints = [row for row in s["checkpoints"] if row["scope"] == s["approval"]]
    report.update(budget=recovery28.budget(s), stalled=sorted(s["paused"]),
                  exhausted=sorted(k for k,n in s["attempts"].items() if n > s["round_cap"] and k not in s["accepted"]),
                  attempts=s["attempts"], checkpoints=checkpoints, blender=s["blender"],
                  models=info.get("models"), locations=qa.get("locations", []),
                  suggested_tasks=s.get("suggested", []))
    totals = {"author": 0, "review": 0}
    used = {}
    for slug, guides in s.get("guides", {}).items():
        used[slug] = {}
        for role in totals:
            value = guides[role] if isinstance(guides, dict) else guides
            keys = [line[4:] for line in value.splitlines() if line.startswith("### ")]
            used[slug][role] = dict(guides=keys, estimate=skill_router.tokens(value))
            totals[role] += used[slug][role]["estimate"]
    report.update(guide_estimates=totals, requested_workshops=stages29.active(plan) if s["schema"] >= 3 else [],
                  workshops=info.get("workshops", {}), vision_model=s.get("vision_model"),
                  vision_deferred=s.get("vision_deferred", False), visuals=review29.summary(qa),
                  critique=qa.get("critique"), visual_repair_used=bool(s.get("visual_baseline")))
    report.update(coverage=matrix["summary"] if matrix else None,
                  guide_budget=s.get("production", {}).get("budget", 300),
                  agent_turns=s["cfg"].get("agent_turns", {}), agent_usage=s.get("agent_usage", {}),
                  reuse_source=(s.get("reuse") or {}).get("project"), reused=s.get("reused", []))
    if s.get("knowledge") and s["schema"] >= 5:
        from . import knowledge31
        report["knowledge"] = knowledge31.describe(s)
    inventory = s.get("art_inventory") or {}
    if s["schema"] >= 6:
        report.update(gameplay=s.get("focus"), art_inventory=inventory)
        if inventory.get("pending"):
            report["ready"] = False
            if s["status"] == "models_pending":
                report["next"] = "Consulta game models y presenta el kit con game revise --kit."
    if s["schema"] >= 7:
        from . import session33
        report.update(session33.monitor(s))
        report["media_cache"] = {k: info.get("media_cache", {}).get(k, [])
                                 for k in ("reused", "generated", "rechecked")}
    if open_points and s["status"] == "verified":
        report["next"] = "Quedan puntos pendientes. Comprueba los vínculos y las evidencias antes de dar por válido el juego."
    visual = report30.visual_audit(s) if plan and s["schema"] >= 3 else None
    if visual:
        report["visual_audit"] = dict(views=len(visual["views"]), scene_alerts=len(visual["alerts"]),
                                      view_alerts=sum(len(row["findings"]) for row in visual["views"].values()),
                                      models_inspected=visual["models_inspected"])
    coverage = {k: entry["verdict"]["coverage"] for k, entry in s["accepted"].items()}
    full = dict(**report, guide_usage=used, cases=cases, owners=owners, source_review=coverage, repairs=s["events"], ui=s.get("ui"), qa=qa,
                assets=s["assets"], config=s["cfg"], rounds=s["round_cap"], files=info.get("hashes"),
                matrix=matrix, visual_detail=visual, guide_registry=s.get("knowledge"))
    tc.write(gp.local(folder, "audit.json"), gp.encode(full).encode())
    e = escape
    html = ['<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width, initial-scale=1"><title>Verificación del juego</title>'
            + report30.CSP + '<style>'+STYLE+report30.STYLE+'</style><header><small>ROBLOX SDD · 33</small>',
            f'<h1>{e(plan.get("name", s["id"]))}</h1><b>{e(report["status"])}</b> · {e(report["next"])}',
            f'<p>{len(links)}/{len(refs)} fragmentos con criterio · {len(s["accepted"])}/{len(owners)} tareas '
            f'revisadas · {report["verified"]}/{len(cases)} pruebas acreditadas · Studio {e(report["studio"])}</p>',
            '<p>Vincular un fragmento no demuestra que se cumpla. Revisa el texto y los criterios juntos.</p>',
            '<a href="audit.json">Evidencias y rutas</a> · <a href="original.txt">Diseño original</a>']
    if plan:
        html.append(' · <a href="game.plan.json">Plan completo</a>')
    if s.get("ui"):
        html.append(' · <a href="UI.html">Interfaz estimada</a>')
    if matrix:
        html.append(' · <a href="#puntos">Requisitos del proyecto</a>')
    html += ["<p>Huella para aprobar</p><code>" + e(report["digest"] or "pendiente") + "</code></header>"]
    if "queue" in report:
        q, timing = report["queue"], report["timing"]
        html.append(f'<h2>Trabajo en paralelo</h2><p>Máximo observado de encargos simultáneos '
                    f'{timing["peak_observed"]} · Límite solicitado {q["requested_workers"]} · '
                    f'Por implementar {len(q["implementation"])} · Por revisar {len(q["review"])} · '
                    f'En espera {len(q["blocked"])}</p>')
        if q["estimated_coding_seconds"] is not None:
            html.append(f'<p>Estimación de programación pendiente según sesiones previas · '
                        f'{q["estimated_coding_seconds"]} s. Excluye la validación final.</p>')
        for agent, counts in timing["agents"].items():
            html.append(f'<p>{e(agent)} · {int(counts["ready"])} respuestas · {int(counts["refused"])} relevos · '
                        f'{int(counts["prompt_bytes"])} bytes de instrucciones · {round(counts["seconds"])} s acumulados</p>')
        for item in timing["last_sessions"]:
            html.append(f'<p>Sesión de {round(item["elapsed"],1)} s · {e(item["status"])} · '
                        + ' · '.join(e(k)+' '+str(round(v,1))+' s' for k, v in item["seconds"].items())+'</p>')
        if report["media_cache"]["reused"]:
            html.append('<p>Recursos reutilizados · ' + e(", ".join(report["media_cache"]["reused"])) + '</p>')
    if s.get("focus"):
        html.append('<h2>Mecánica central</h2><p>' + e(s["focus"]["note"]) + '</p>')
    if inventory:
        style = inventory["direction"]
        kit = inventory["kit"]
        html.append(f'<h2>Modelos 3D · {e(inventory["profile"])}</h2>'
                    f'<p>{inventory["pieces"]} piezas · {e(style["motif"])} · {e(style["base"])} y {e(style["accent"])}'
                    f' · {len(inventory["pending"])} mallas pendientes</p>')
        if kit:
            html.append(f'<p>Kit · {kit["placed"]} colocaciones, {kit["triangles"]} triángulos estáticos. '
                        f'Licencias {e(str(kit["licenses"]))}. Verifica las texturas y créditos en Studio.</p>')
        if inventory["wanted"]:
            html.append('<p>Los candidatos del índice requieren comprobar su procedencia y su permiso. '
                        'Usa game models para preparar el lote y game revise --kit para proponer la sustitución.</p>')
        for row in inventory["wanted"]:
            status = {"pending": "pendiente", "kit": "kit incorporado", "prototype": "prototipo provisional"}
            candidates = ", ".join(item["id"] for item in row["candidates"])
            html.append(f'<article><b>{e(row["id"])} · {status[row["status"]]}</b>'
                        f'<p>{e(row["search"])} · {e(str(row["size"]))} studs</p>'
                        f'<small>{e(candidates or "Sin candidatos adicionales")}</small></article>')
    for label, items in (("Revisión 3D", inventory.get("warnings")), ("Avisos", s["notices"]), ("Turnos pendientes", [f"{k} · {x}" for k, x in s["waiting"].items()]),
                         ("Preguntas", report["questions"]), ("Supuestos", report["assumptions"])):
        if items:
            html.append("<h2>" + label + "</h2><ul>" + "".join("<li>"+e(x)+"</li>" for x in items) + "</ul>")
    if plan:
        html.append("<details><summary>Diseño, alcance y archivos</summary>")
        html.extend(f"<p><b>{label}</b> · {e(plan[k])}</p>" for k, label in gp.FIELDS.items())
        for f in plan["features"]:
            html.append("<p>"+e(f["slug"]+" · "+f["goal"]+"\n"+", ".join(f["files"]))+"</p>")
        html.append("</details>")
    budget = report["budget"]
    html.append(f'<article><h3>Herdr · {budget["reserved"]} de {budget["limit"]} turnos reservados</h3>'
                f'<p>Quedan {budget["remaining"]}. Máximo de {budget["rounds"]} correcciones por tarea.</p>'
                '<small>Los turnos incluyen reservas inciertas. El contador no mide tokens ni cargos.</small>')
    if report["agent_turns"]:
        limits = ", ".join(f"{k} · {n}" for k, n in report["agent_turns"].items())
        html.append("<p>Topes de turnos por agente · " + e(limits) + "</p>")
    if report["agent_usage"]:
        html.append("<ul>")
        for agent, usage in report["agent_usage"].items():
            spent, pending_count = usage["reserved"], usage["pending"]
            html.append("<li>" + e(f"{agent} · {spent} turnos reservados · {pending_count} sin confirmar") + "</li>")
        html.append("</ul>")
    if report["reuse_source"]:
        html.append("<p>Proyecto fuente autorizado · " + e(report["reuse_source"]) +
                    "<br>Tareas reutilizadas · " + e(", ".join(report["reused"]) or "ninguna") + "</p>")
    if s["schema"] >= 3:
        html.append(f'<p>Límite de guías para autores · {report["guide_budget"]} tokens estimados por tarea.</p>')
    html.append("</article>")
    if matrix:
        html.append(report30.matrix_html(matrix))
    if "knowledge" in report:
        data = report["knowledge"]
        html.append(f'<p>Fichas propias disponibles · {data["registered"]}. Asignaciones por rol · '
                    f'{data["local"]} propias y {data["external"]} con referencia externa. '
                    'La selección local consume cero turnos de Herdr.</p>')
    if used:
        html.append(f'<details><summary>Guías por tarea · {totals["author"]} tokens de autor y '
                    f'{totals["review"]} de revisión, estimados para una pasada</summary>')
        for slug, roles in used.items():
            html.append("<p><b>"+e(slug)+"</b></p>")
            for role, name in (("author", "Autor"), ("review", "Revisor")):
                html.append(f'<p>{name} · {roles[role]["estimate"]} · {e(", ".join(roles[role]["guides"]))}</p>')
        html.append("</details>")
    if report["requested_workshops"]:
        html.append("<h2>Talleres del plan</h2>")
        for name in report["requested_workshops"]:
            result = report["workshops"].get(name)
            html.append("<details><summary>"+e(name)+" · "+("generado" if result else "pendiente")+
                        "</summary><pre>"+e(gp.encode(result or plan[name]))+"</pre></details>")
        html.append("<p>Los archivos locales de arte y audio no se publican. Verifica en Studio los alias autorizados.</p>")
    if visual:
        html.append(report30.visual_html(visual))
    for name, row in report["visuals"].items():
        html.append("<article><h3>Captura · "+e(name)+"</h3>")
        shot = qa["captures"][name]["image"]
        html.append("<code>"+e(str(info.get("root"))+"/"+shot)+"</code>")
        for note in row["findings"] + row["performance"].get("warnings", []):
            html.append("<p>"+e(note)+"</p>")
        m = row["performance"]
        if m["status"] == "sampled":
            html.append(f'<p>{m["frames"]} cuadros · p95 {m["p95_ms"]} ms · {m["memory_mb"]} MB · '
                        f'{m["instances"]} instancias · Variación {m["change_mb"]} MB</p>')
        html.append("</article>")
    critique = report["critique"]
    if critique:
        html.append(f'<h2>Opinión visual local · {critique["score"]}/100</h2>')
        if critique.get("comparison"):
            html.append(f'<p>Cambio frente a la primera toma · {critique["comparison"]["change"]:+} puntos</p>')
        for note in critique["observations"] + critique["fixes"] + critique["blockers"]:
            html.append("<p>"+e(note)+"</p>")
        html.append("<p>Huella del lugar · <code>"+e(str(report["place_sha256"]))+"</code></p>")
    if report["vision_deferred"]:
        html.append("<p>Crítica visual local aplazada por el usuario.</p>")
    if checkpoints:
        html.append("<details><summary>Versiones recuperables del plan aprobado</summary>")
        for point in reversed(checkpoints):
            html.append(f'<p>{point["tasks"]} tareas · {e(point["stage"])}<br><code>{point["id"]}</code></p>')
        html.append("</details>")
    html.append("<h2>Pruebas por requisito</h2>")
    for k, c in sorted(cases.items(), key=lambda pair: pair[1]["evidence"] != "pending"):
        status = c["evidence"]
        html.append('<article id="test-' + e(k) + '" class="' + ('ok' if status != "pending" else 'pending') + '"><h3>'
                    + e(k+" · "+status+" · "+c["task"])+"</h3><p>"+e(c["accept"])+"</p><p>"
                    + e(c["test"])+"</p><small>"+e(", ".join(c["refs"]))+"</small>")
        if c["manual"]:
            html.append("<p>Observación humana · " + e(c["manual"]["observation"]) + "</p>")
        html.append("</article>")
    html.append("<h2>Diseño y requisitos añadidos</h2>" if matrix else "<h2>Documento original</h2>")
    html.extend('<p id="ref-'+e(k)+'"><b>'+e(k)+" · "+e(", ".join(links.get(k, ["sin vínculo"])))+"</b><br>"+e(x)+"</p>"
                for k, x in refs.items())
    html.append("</html>")
    tc.write(gp.local(folder, "Resumen.html"), "\n".join(html).encode())
    return report
