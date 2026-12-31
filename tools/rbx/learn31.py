"""Preferencias locales por versión de ficha, oficio y tema. No autorizan una entrega."""
from contextlib import contextmanager
import os
import re
import sqlite3
import stat

from . import connect24, coverage30, design27, dispatch27, forge27, gameplan as gp, recovery28, toolchain as tc

ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RuntimeError, OverflowError, sqlite3.Error)
SHA = re.compile("[0-9a-f]{64}")
WIN, LUNE, STUDIO = 1, 2, 4
WINDOW = 16


@contextmanager
def _db(*, write=False):
    folder = gp.local(tc.ROOT, ".agent-team/knowledge31")
    if write:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = gp.local(folder, "learning.sqlite3")
    for suffix in ("", "-journal", "-wal", "-shm"):
        p = gp.local(folder, path.name + suffix)
        if p.exists():
            info = p.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Base de preferencias no local.")
    if not path.exists():
        if not write:
            yield None
            return
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    uri = path.as_uri() + ("?mode=rw" if write else "?mode=ro")
    db = sqlite3.connect(uri, uri=True, timeout=0.15)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if write:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS votes (
                guide TEXT NOT NULL, origin TEXT NOT NULL, flags INTEGER NOT NULL,
                UNIQUE(guide, origin))""")
        with db:
            yield db
    finally:
        db.close()


def _key(name, role, topic, sha256):
    if not name or role not in ("author", "review") or not topic or not SHA.fullmatch(sha256):
        raise ValueError("Ficha sin versión.")
    return gp.digest([name, role, topic, sha256])


def rank(names, *, role, topic, hashes=None):
    """Solo entre sugerencias ya relacionadas. Cada ficha puede avanzar o retroceder un puesto."""
    original = list(names)
    if len(original) < 2 or not hashes:
        return original
    try:
        scores = {}
        with _db() as db:
            if db is None:
                return original
            for name in original:
                guide = _key(name, role, topic, hashes[name])
                votes = db.execute("SELECT flags FROM votes WHERE guide=? ORDER BY rowid DESC LIMIT ?",
                                   (guide, WINDOW)).fetchall()
                # Al menos dos ideas independientes. Reparar no convierte un fallo en victoria limpia.
                total = sum(1 if flags == WIN else 0 if flags & WIN else -1 for flags, in votes)
                scores[name] = total / (len(votes)+2) if len(votes) >= 2 else 0
        result = original.copy()
        pos = 0
        while pos+1 < len(result):
            if scores[result[pos+1]] > scores[result[pos]]:
                result[pos], result[pos+1] = result[pos+1], result[pos]
                pos += 1
            pos += 1
        return result
    except ERRORS:
        return original


def summary():
    """Sin nombres de proyectos, textos de juegos, rutas ni identificadores de cuentas."""
    out = dict(status="empty", samples=0, wins=0, failures=0, regressions=0, recovered=0)
    try:
        with _db() as db:
            if db is not None:
                for flags, count in db.execute("SELECT flags, COUNT(*) FROM votes GROUP BY flags"):
                    out["status"] = "ok"
                    out["samples"] += count
                    key = ("wins" if flags == WIN else "recovered" if flags & WIN else
                           "regressions" if flags & STUDIO else "failures")
                    out[key] += count
    except ERRORS:
        out["status"] = "unavailable"
    return out


def sent(state, requests, jobs, *, review):
    """Vincula las fichas congeladas al turno concreto. Una reserva sola no cuenta como uso."""
    if not state.get("knowledge"):
        return
    role = "review" if review else "author"
    try:
        for key, request in requests.items():
            slug = jobs[key][0]
            guide = state["guides"][slug]
            if isinstance(guide, dict):
                guide = guide[role]
            cards = state["knowledge"]["tasks"].get(slug, {}).get(role, [])
            blocks = {}
            for block in guide.split("\n\n"):
                title, _, body = block.partition("\n")
                if title.startswith("### auto31-"):
                    blocks[title] = tc.sha(body.encode())
            if (key in state.get("transport", ())
                    and all(blocks.get("### auto31-" + c["id"]) == c["sha256"] for c in cards)
                    and '"guides": ' + gp.encode(guide).strip() in request["prompt"]):
                turns = state.setdefault("skill_turns", {}).setdefault(slug, {})
                turns[role] = dict(key=key, prompt=tc.sha(request["prompt"].encode()),
                                   cards=gp.digest(cards), scope=state["approval"],
                                   binding=dispatch27._binding(key, request, state["cfg"]))
    except ERRORS:
        return


def _receipt(s, root, rows, slug, role, expected, agent, answer):
    cards = s["knowledge"]["tasks"].get(slug, {}).get(role, [])
    turn = s["skill_turns"][slug][role]
    receipt = rows[expected]
    if (turn["scope"] != s["approval"] or turn["cards"] != gp.digest(cards) or turn["key"] != expected
            or turn["prompt"] != receipt["prompt_sha256"] or agent != receipt["agent"]
            or receipt["status"] != "ready" or receipt["reason"] != "received"
            or turn["binding"] != receipt["binding"] or receipt["session"] != s["cfg"]["session"]
            or design27.parse(dispatch27._result(root, receipt)["output"]) != answer):
        raise ValueError("Recibo sin correspondencia con el encargo.")
    return {_key(c["id"], role, c["topic"], c["sha256"]) for c in cards
            if c["source"] in ("local", "external")}


def _commit(folder, branch, value):
    ref = gp.local(folder, "history.git/refs/heads/" + branch)
    return (re.fullmatch("[0-9a-f]{40}(?:[0-9a-f]{24})?", value)
            and ref.is_file() and connect24._read(ref, 65).strip() == value.encode())


def _studio(s, status):
    from . import game27
    qa, build = s["studio"], s["build"]
    if (qa["status"] != status or build["hashes"]["Juego.rbxlx"] != build["place_sha256"]
            or qa.get("simulated") or qa.get("mock") or not 1 <= qa.get("seconds", 0) <= 30):
        return False
    root = forge27.audit(build)
    game27.audit_qa(root, build, qa)
    for views in (qa["captures"], *qa["interactions"].values()):
        if (views["mobile"].get("restore") != "done"
                or views["mobile"]["image_sha256"] == views["desktop"]["image_sha256"]):
            return False
        for shot in views.values():
            if (shot.get("play") != "stopped" or shot["visual"]["sha256"] != shot["image_sha256"]
                    or shot["visual"]["status"] not in ("pass", "review")
                    or (status == "passed" and shot["error_signals"])):
                return False
    for case, result in qa["cases"].items():
        pair = qa["interactions"].get(case, qa["captures"])
        if result is not all(shot["cases"][case] is True for shot in pair.values()):
            return False
    # Studio solo abre copias de la entrega. Una respuesta sintética con dos capturas no basta.
    size = (root/"Juego.rbxlx").stat().st_size
    return any(re.fullmatch(r"qa-[a-f0-9]{24}\.rbxlx", p.name) and not p.is_symlink()
               and p.is_file() and p.stat().st_nlink == 1 and p.stat().st_size == size
               and tc.file_sha(p) == build["place_sha256"] for p in gp.local(root, "studio27").iterdir())


def _votes(s, target, flag, failed):
    from . import game27
    if (not s.get("skill_turns") or not s.get("approval") or s.get("sensitive")
            or not SHA.fullmatch(s["source"]) or s["approval"] != s["digest"] or s["digest"] != game27.scope(s)):
        return set()
    folder = game27.home(s["id"])
    root = gp.local(folder, "dispatch27")
    tasks = design27.tasks(s["plan"])
    if flag == WIN:
        if (s["status"] != "verified" or s["phase"] != "complete" or not _commit(folder, "main", s["integrated"])
                or not _studio(s, "passed") or not all(coverage30.evidence(s, row["name"], k, c)
                    for row, _, cases in tasks for k, c in cases.items())):
            return set()
    elif flag == STUDIO:
        if s["phase"] != "studio" or not _studio(s, "failed"):
            return set()
        target &= set(recovery28.studio_owners(s, tasks, s["studio"]))
    elif s["phase"] != "implement" or not failed:
        return set()
    rows = dispatch27._load(root)
    keys = set()
    for row, _, cases in tasks:
        slug = row["name"]
        if slug not in target or slug not in s["skill_turns"]:
            continue
        item = s["candidates" if flag == LUNE else "accepted"][slug]
        suffix = row["external_id"] + "-" + str(s["attempts"].get(slug, 0)+1)
        if s["epoch"]:
            suffix += "-v" + str(s["epoch"])
        if item.get("source_project") or not _commit(folder, "tasks/impl-" + suffix, item["commit"]):
            continue
        if flag == LUNE:
            if not any(k in failed and c["mode"] == "luau" and item["tests"].get(k) is not True
                       for k, c in cases.items()):
                continue
        else:
            verdict = item["verdict"]
            if (item["reviewer"] == item["author"] or verdict["issues"]
                    or any(verdict["cases"][k] is not True or any(verdict["coverage"][i] is not True for i in c["refs"])
                           for k, c in cases.items())
                    or any(s["build"]["hashes"][path] != tc.sha(src.encode()) for path, src in item["code"].items())):
                continue
        # Incluso si solo un rol recibió fichas, para premiarlo exigimos los dos recibos.
        try:
            sent_keys = _receipt(s, root, rows, slug, "author", "impl-" + suffix, item["author"], item["code"])
            if flag != LUNE:
                sent_keys.update(_receipt(s, root, rows, slug, "review", "review-" + suffix,
                                          item["reviewer"], item["verdict"]))
        except ERRORS:
            continue
        keys.update(sent_keys)
    return keys


def _save(state, slugs, flag, failed=()):
    try:
        guides = _votes(state, set(slugs), flag, failed)
        if not guides:
            return dict(status="ignored", saved=0)
        # Una sola muestra por idea y ficha. Reintentar, revisar, restaurar o renombrar el juego no la multiplica.
        with _db(write=True) as db:
            saved = 0
            for guide in sorted(guides):
                saved += db.execute("""INSERT INTO votes VALUES(?,?,?) ON CONFLICT(guide, origin)
                    DO UPDATE SET flags=flags|excluded.flags WHERE (flags & excluded.flags)=0""",
                                    (guide, gp.digest(state["source"]), flag)).rowcount
                db.execute("""DELETE FROM votes WHERE rowid IN
                    (SELECT rowid FROM votes WHERE guide=? ORDER BY rowid DESC LIMIT -1 OFFSET ?)""",
                           (guide, WINDOW))
        return dict(status="saved" if saved else "unchanged", saved=saved)
    except ERRORS:
        return dict(status="unavailable", saved=0)


def record(state):
    return _save(state, state.get("accepted", ()), WIN)


def failure(state, slugs, *, kind, failed=()):
    """Antes del descarte, solo con un fallo concreto de Lune o una tarea identificada por Studio."""
    if kind not in ("lune", "studio"):
        return dict(status="ignored", saved=0)
    return _save(state, slugs, LUNE if kind == "lune" else STUDIO, failed)
