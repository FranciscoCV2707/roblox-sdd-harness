"""Construye un proyecto Rojo separado y ejecuta reglas puras sin dar acceso al host."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import (cache33, crew, fusion16, gameplan as gp, gameproduction, kit32, meter14, stages29,
               toolchain as tc, variants16 as v)

RUNNER = r'''
local fs, serde, luau = require("@lune/fs"), require("@lune/serde"), require("@lune/luau")
local data = serde.decode("json", fs.readFile("input.json"))
local function test(case)
    local env = {math=math, string=string, table=table, utf8=utf8, bit32=bit32, assert=assert,
        error=error, pairs=pairs, ipairs=ipairs, next=next, select=select, type=type, typeof=typeof,
        tonumber=tonumber, tostring=tostring, unpack=table.unpack}
    local chunk = luau.load(data.modules[case.file], {environment=env, injectGlobals=false})
    local result = chunk()[case["function"]](table.unpack(case.args))
    return result == case.equals
end
for _, row in data.rows do
    local ok, passed = pcall(test, row.check)
    print(row.id, if ok and passed then "ok" else "fail")
end
'''


def sources(text, feature):
    return inspect_sources(crew.validate(text, feature))


def inspect_sources(proposal):
    for path, src in proposal.items():
        v.require(src.lstrip().startswith("--!strict") and not re.search(
            r"://|rbxasset|MarketplaceService|TeleportService|AssetService|Prompt\w*Purchase|"
            r"GetObjects|HttpGet|HttpPost|require\s*[\x22'0-9]|require\s*\(\s*[\x22']|"
            r"require\s*\(\s*[^a-zA-Z_(\s]|@lune|\bshared\s*\[|\b_G\b", src, re.I),
            "Usa --!strict, módulos locales y recursos declarados · " + path)
    return proposal


def tests(cases, code):
    rows = [dict(id=k, check=c["check"]) for k, c in cases.items() if c["mode"] == "luau"]
    if not rows:
        return {}
    payload = {"rows": rows, "modules": {r["check"]["file"]: code[r["check"]["file"]] for r in rows}}
    with tempfile.TemporaryDirectory(prefix="rbx-cases-") as tmp:
        root = Path(tmp)
        (root/"input.json").write_bytes(json.dumps(payload, ensure_ascii=False).encode())
        (root/"checks.luau").write_bytes(RUNNER.encode())
        try:
            run = meter14.run([tc.need("lune"), "run", "checks.luau"], cwd=root, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=10)
        except subprocess.TimeoutExpired:
            raise ValueError("El módulo superó 10 segundos en Lune.") from None
        result = run.stdout.decode("utf-8", "replace").splitlines()
        v.require(run.returncode == 0 and len(result) == len(rows), "No se pudieron ejecutar las reglas en Lune.")
        return {row["id"]: line.split() == [row["id"], "ok"] for row, line in zip(rows, result)}


def branch(folder, name, files, parents=()):
    """Git privado sin checkout, filtros, hooks ni herencia del índice del repositorio padre."""
    history = gp.local(folder, "history.git")
    env = {k: x for k, x in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    with tempfile.TemporaryDirectory(prefix="rbx-index-") as temp:
        env["GIT_INDEX_FILE"] = str(Path(temp)/"index")

        def git(*args, data=b""):
            result = meter14.run(["git", "-c", "core.hooksPath=" + temp, "-c", "user.name=Roblox SDD",
                                  "-c", "user.email=sdd@localhost.invalid", *args],
                                 cwd=folder, env=env, input=data, capture_output=True, timeout=45)
            v.require(result.returncode == 0, "Git local no pudo guardar la rama " + name)
            return result.stdout.decode().strip()
        if not history.exists():
            git("init", "--bare", "--initial-branch=main", "--template=", str(history))
        env["GIT_DIR"] = str(history)
        records = []
        for path, text in sorted(files.items()):
            sha = git("hash-object", "-w", "--stdin", data=text.encode())
            records.append(f"100644 {sha}\t{path}\n")
        git("update-index", "--index-info", data="".join(records).encode())
        ancestry = [arg for parent in dict.fromkeys(parents) for arg in ("-p", parent)]
        commit = git("commit-tree", git("write-tree"), *ancestry, "-m", "SDD · " + name)
        git("update-ref", "refs/heads/" + name, commit)
        return commit


def project(name, marker, kit=()):
    tree = {"$className": "DataModel",
            "ReplicatedStorage": {"Shared": {"$path": "src/shared"},
                                  "SDD23_"+marker: {"$className": "Folder"}},
            "ServerScriptService": {"Server": {"$path": "src/server"}},
            "StarterPlayer": {"StarterPlayerScripts": {"$className": "StarterPlayerScripts",
                                                       "Client": {"$path": "src/client"}}},
            "Workspace": {"$className": "Workspace", "Spawn": {"$className": "SpawnLocation",
                          "$properties": {"Anchored": True, "Size": [12, 1, 12], "Neutral": True}}}}
    if kit:
        tree["ReplicatedStorage"][kit32.FOLDER] = {"$path": kit32.XML}
    return {"name": name, "tree": tree}


class ModelError(ValueError):
    """Un problema del taller local nunca debe reenviar código a los agentes."""


class WorkshopError(ValueError):
    """Fallo de producción local que no debe provocar un turno de agente."""


def _work(fn, *args):
    try:
        return fn(*args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise WorkshopError("Revisa los talleres locales · " + str(exc)[:500]) from exc


def package(state, ui, *, media=None):
    files = {}
    for row in state["accepted"].values():
        files.update(row["code"])
    if ui:
        files["src/client/GameUI.client.luau"] = ui["source"]
    assets = [f'    ["{k}"] = "rbxassetid://{x["id"]}",' for k, x in state["assets"].items()
              if x["kind"] != "model"]
    files["src/shared/Assets.luau"] = "--!strict\nreturn {\n" + "\n".join(assets) + "\n}\n"
    if not state.get("legacy") and state.get("plan", {}).get("models"):
        from . import models28
        generated = models28.sources(state["plan"])
        v.require(not files.keys() & generated.keys(), "Conflicto con el generador de modelos.")
        files.update(generated)
    if state.get("schema", 0) >= 3:
        generated = _work(stages29.sources, state)
        if files.keys() & generated.keys():
            raise WorkshopError("Hay archivos que colisionan con los talleres locales.")
        files.update(generated)
    kit = _work(kit32.files, state)
    files.update(kit)
    media = media or cache33.Media(state)
    try:
        media.prepare(state)
    except (OSError, ValueError) as exc:
        raise ModelError("Revisa el motor de producción local · " + str(exc)[:400]) from exc
    identity = [state["id"], state["approval"], files]
    if media.keys:
        identity.append(media.keys)
    marker = gp.digest(identity)
    files["default.project.json"] = gp.encode(project(state["id"], marker, kit))
    return marker, files


def build(state, ui):
    media = cache33.Media(state)
    marker, files = package(state, ui, media=media)
    target = gp.local(tc.ROOT, f"build/games/{state['id']}/{marker[:16]}")
    target.parent.mkdir(parents=True, exist_ok=True)
    result = state.get("builds", {}).get(marker)
    if result:
        v.require(result["marker"] == marker
                  and result["root"] == v.location(target) and result["place_sha256"] == result["hashes"]["Juego.rbxlx"]
                  and all(result["hashes"].get(k) == tc.sha(x.encode()) for k,x in files.items()),
                  "La compilación guardada cambió.")
        audit(result)
        if not (media.fresh and media.keys):
            return result
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="trial-") as temp:
        root = Path(temp).resolve()
        for kind in ("server", "client", "shared"):
            (root/"src"/kind).mkdir(parents=True, exist_ok=True)
        for path, text in files.items():
            tc.write(root/path, text.encode())
        report = None
        if not state.get("legacy") and state.get("plan", {}).get("models"):
            from . import models28
            try:
                report = models28.produce(root, state["plan"], blender=state.get("blender", False), cache=media)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                raise ModelError("Revisa la producción 3D local · " + str(exc)[:400]) from exc
        workshops = _work(stages29.produce, root, state, media) if state.get("schema", 0) >= 3 else {}
        gameproduction.analyze(root)
        out = root/"Juego.rbxlx"
        try:
            tc.run("rojo", "build", str(root/"default.project.json"), "-o", str(out),
                   capture=True, capture_errors=True)
        except subprocess.CalledProcessError as exc:
            raise ValueError("Rojo · " + (exc.stderr or "")[-1500:]) from None
        evidence = fusion16.check(out.read_bytes())
        if ui:
            tc.write(root/"UI.html", ui["preview"].encode())
        hashes = {p.relative_to(root).as_posix(): tc.sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
        build_info = dict(marker=marker, root=v.location(target), hashes=hashes, **evidence)
        if workshops:
            build_info["workshops"] = workshops
        if report:
            build_info["models"] = report
        media.record(build_info)
        if not target.exists():
            root.rename(target)
    audit(build_info)
    return build_info


def audit(info):
    root = gp.local(tc.ROOT, info["root"])
    v.require(root.is_relative_to(tc.ROOT/"build/games") and root.is_dir(), "Falta la compilación.")
    paths = {p.relative_to(root).as_posix() for p in (root/"src").rglob("*") if p.is_file() or p.is_symlink()}
    v.require(paths == {name for name in info["hashes"] if name.startswith("src/")},
              "El árbol de fuentes cambió.")
    for path, expected in info["hashes"].items():
        p = gp.local(root, path)
        v.require(p.is_relative_to(root) and p.is_file() and tc.sha(p.read_bytes()) == expected,
                  "Compilación modificada · " + path)
    return root
