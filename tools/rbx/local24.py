"""Compilación secuencial con puntos de recuperación por plaza. Solo fuentes internas."""
from pathlib import Path
import re
import tempfile

from . import (audioplan, build17, gameplan as gp, govern15, jobqueue, parts16, privacy19, rebirthwork, scope27,
               toolchain as tc, triple17, variants16 as v)


def _credentials(text):
    # Los títulos y las etiquetas también se empaquetan en la configuración de Rojo.
    if privacy19._find(privacy19._norm(text)) - {"email", "user-id", "personal-data"}:
        raise ValueError("Retira las credenciales del diseño antes de generar o compartir una copia.")


def source(folder, design, query):
    """Solo se prepara la parte local. Un documento largo requiere un bloque de diseño explícito."""
    v.require(bool(design) != bool(query), "Indica un diseño o una idea breve.")
    if query:
        v.require(1 <= len(query.strip()) <= 2400, "Describe la idea en hasta 2400 caracteres o usa un diseño.")
        _credentials(query)
        return dict(query=query, sha256=tc.sha(query.encode()))
    name = design.replace(chr(92), "/")
    name = name.removeprefix("./")
    md = name.lower().endswith(".md")
    path = audioplan.local_file(name, ".md" if md else ".json", 16 * 1024**2 if md else 262144)
    raw = path.read_bytes()
    digest = tc.sha(raw)
    if len(raw) > 262144:
        blocks = re.findall(r"^\x60{3}roblox[ \t]*\n(.*?)^\x60{3}[ \t]*$",
                            raw.decode("utf-8-sig").replace("\r\n", "\n"), re.M | re.S)
        v.require(len(blocks) == 1, "En un documento largo incluye un único bloque roblox con diseño JSON.")
        raw = blocks[0].encode()
        v.require(len(raw) <= 262144, "El bloque de diseño supera 256 KiB.")
        md = False
    _credentials(raw.decode("utf-8-sig"))
    file = "design.md" if md else "design.json"
    tc.write(gp.local(folder, file), raw)
    return dict(file=file, sha256=tc.sha(raw), document_sha256=digest)


def inputs(folder, record):
    if "query" in record:
        v.require(tc.sha(record["query"].encode()) == record["sha256"], "La idea del torneo cambió.")
        return None, record["query"]
    v.require(record["file"] in ("design.json", "design.md"), "Diseño desconocido.")
    path = gp.local(folder, record["file"])
    v.require(path.is_file() and tc.file_sha(path) == record["sha256"], "La copia del diseño cambió.")
    return v.location(path), None


def readiness(record, scope):
    omitted = record.get("document_sha256", record["sha256"]) != record["sha256"]
    return scope27.readiness((scope or {}).get("readiness"), omitted=omitted)


def _compile(cache, project, slot, icon, *, expanded):
    """Reutilizar el trabajo únicamente si siguen coincidiendo todos sus insumos."""
    v.require(expanded and icon is None and slot in v.ALL_SLOTS, "Se requiere la plantilla local de nueve piezas.")
    key = gp.digest([tc.VERSION, slot, project.family, project.spec, triple17.sources_digest(project.files)])
    receipt = gp.local(cache, f"{slot}-{key}.json")
    if receipt.exists():
        doc = v.read_json(receipt)
        stamp = doc.pop("seal")
        v.require(gp.digest(doc) == stamp and key == doc["key"], "Punto de recuperación alterado.")
        raw = v.content(cache, doc["row"]["sha256"])
        files = {}
        for name, digest in doc["files"].items():
            data = rebirthwork._file(v.file(cache, digest, ".bin"), 32 * 1024**2)
            v.require(tc.sha(data) == digest, "La copia de una fuente cambió.")
            files[name] = data
        build17.inspect_sources(raw, files)
        return raw, files, doc["row"]
    govern15.ready("compile")
    raw, files, row = triple17.candidate(project, slot, icon, expanded=True)
    v.check_export(raw)
    v.require(row["sha256"] == v.store(cache, raw), "Lugar no verificable.")
    doc = dict(key=key, files={k:v.store(cache, d, ".bin") for k,d in files.items()}, row=row)
    tc.write(receipt, gp.encode(dict(doc, seal=gp.digest(doc))).encode())
    return raw, files, row


def checked(folder, plan):
    state = v.load(v.home(plan["id"]))
    v.require(state.get("tournament") == plan["run_id"] and state.get("private") is True
              and not state["providers"] and v.keys(state) == tuple(plan["jobs"])
              and triple17.can_validate(state) and triple17.local_projects(state),
              "El experimento pertenece a otro trabajo o se modificaron los originales locales.")
    for slot in v.keys(state):
        xml = v.content(v.home(plan["id"]), state["slots"][slot]["sha256"])
        index = parts16.index(xml)
        for part, spec in state["contract"]["components"].items():
            v.require(triple17.assessment(state, part, slot, index[spec["path"]]["sha256"]),
                      "La variante perdió su relación con la fuente local.")
    return state


def generate(folder, plan):
    dest = v.home(plan["id"])
    design, query = inputs(folder, plan["source"])
    with jobqueue.exclusive("variants-" + dest.name + ".lock"):
        if dest.exists():
            return checked(folder, plan)
        cache = gp.local(folder, "checkpoints")
        active = tuple(plan["jobs"])
        dest.parent.mkdir(parents=True, exist_ok=True)

        def compile_slot(*args, **kwargs):
            return _compile(cache, *args, **kwargs)

        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)
            slots, doc, report = triple17.generate(stage, design, query, active=active, expanded=True,
                                                   factory=compile_slot)
            # El título derivado de la pregunta y las tareas literales no salen en
            # Comparacion.html ni Requisitos.json. Conservar solo medidas y avisos locales.
            check = readiness(plan["source"], report.get("scope"))
            report.update(title="Torneo · " + plan["id"], provisional=check["provisional"],
                          scope=dict(coverage=check["coverage"], readiness=check),
                          pending=check["reasons"] or ([check["notice"]] if check["pending"] else []))
            clients = plan["clients"] or min(8, report["scenario"]["players"])
            if clients >= 2:
                report["test_clients"] = clients
            state = dict(schema=1, id=dest.name, tournament=plan["run_id"], base=slots["a"]["sha256"],
                         mode="eco", private=True, providers=[], title=report["title"],
                         slots=slots, contract=doc, complete=report, evidence={}, revisions=[])
            if plan["git"]:
                v.checkpoint(stage, state)
            v.save(stage, state)
            stage.rename(dest)
        return checked(folder, plan)
