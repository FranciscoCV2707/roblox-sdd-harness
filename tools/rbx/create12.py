"""Producción integrada sin publicar. Conserva entregas reproducibles y separa el ensayo de Studio."""
import json
import re
from html import escape
from pathlib import PurePosixPath
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import (audioplan as ap, audiotake, director, gameplan as gp, gameproduction, jobqueue,
               liveops, playtest, production, productionaudit, toolchain as tc, workflow)


def register(sub):
    cmd=sub.add_parser("create",help="Crear el lugar, perfiles de prueba y paquete editable local")
    gameproduction.options(cmd)
    cmd.add_argument("--professional",dest="quality",action="store_const",const="professional",
                     default="professional",help="Validar tipos y comparar interfaces (predeterminado)")
    cmd.add_argument("--audience",choices=("16+","all"),default="16+",help="Comprobar requisitos de alcance")
    cmd.set_defaults(handler=cli,autonomous=True,auto_repair=True,no_extra_cost=True)


def entry(name):
    path=PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name
            or path.as_posix()!=name or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./-]*",name)):
        raise ValueError("Entrada de entrega no permitida.")
    return name


def plans(game):
    profiles={}
    for profile in playtest.PROFILES:
        if profile=="collector" and "inventory" not in game["mechanics"]["available"]:
            continue
        pilot=playtest.run(SimpleNamespace(qa_dir=game["qa_dir"],profile=profile,studio_id=None,
            execute=False,capture=False,video=False,script=None,headless=False,max_seconds=90))
        profiles[profile]=dict(purpose=pilot["purpose"],steps=pilot["steps"],studio="pending")
    return pilot["copy"],profiles


def page(spec, game, profiles):
    palette=spec["palette"]
    names="".join("<li>"+escape(g["label"])+"<b>"+str(g["reward"])+" pts</b></li>" for g in spec["goals"])
    header="Ensayo sin IDs" if game["audio"]["silent"] else "Audio revisado"
    variants='<a href="interfaces.zip">Interfaces</a>' if game["ui"]["alternatives"] else ""
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(spec['title'])}</title>
<style>body{{background:#101924;color:#f4f6f6;margin:6vw auto;padding:0 6vw;max-width:850px;font:17px/1.6 system-ui}}
h1{{font-size:clamp(32px,7vw,67px);line-height:1.05;letter-spacing:-.04em}}h2{{margin-top:2em}}
small,b{{color:#9cdbcb;letter-spacing:.05em}}nav{{display:flex;gap:10px;flex-wrap:wrap}}a{{color:white;text-decoration:none;
padding:9px 16px;border:1px solid #6d8599;border-radius:12px}}a:hover,a:first-child{{background:white;color:#122035}}
li{{border-bottom:1px solid #374859;padding:9px 0;overflow-wrap:anywhere}}b{{float:right}}p{{color:#c4d4dc}}
hr{{height:7px;border:0;background:linear-gradient(90deg,#{palette["accent"]},#{palette["secondary"]})}}</style>
<small>ROBLOX SDD · {tc.VERSION} &nbsp; / &nbsp; {len(profiles)} PERFILES PREPARADOS</small><hr>
<h1>{escape(spec['title'])}</h1><p>{escape(spec['genre'])} · {spec["players"]} jugador(es) · {header}</p>
<nav><a href="world/game.rbxlx">Lugar de Studio</a><a href="world/direction.html">Plano</a>
<a href="audio/preview.wav">Escuchar mezcla</a>{variants}<a href="LEEME.md">Guía</a></nav>
<h2>Ruta de la partida</h2><ol>{names}</ol><p>Extrae el ZIP completo. Abre world/game.rbxlx desde Roblox Studio
y pulsa Jugar. Visita los portales junto al inicio y regresa para registrar cada misión.</p>
<h2>Antes de publicar</h2><p>Las pruebas de reglas son locales. Revisa los controles y la experiencia en Studio,
los derechos de los recursos y los datos guardados. Las ventas están desactivadas. Consulta las pruebas
preparadas en perfiles.json y los requisitos en contrato.json.</p></html>"""


def export(folder, game, spec, contract, profiles):
    # Únicamente entradas verificadas. No incluir fichas privadas, capturas, sesiones, ni herramientas de QA.
    target=folder/"proyecto.zip"
    manifest={}
    def put(key,raw):
        if entry(key) in manifest:
            raise ValueError("Nombre repetido en el proyecto.")
        manifest[key]=tc.sha(raw)
        z.writestr(ZipInfo(key),raw,compress_type=ZIP_DEFLATED)
    with ZipFile(target,"x") as z:
        archive=gp.local(tc.ROOT,game["archive"])
        if tc.sha(archive.read_bytes())!=game["archive_sha256"]:
            raise ValueError("Cambió el ZIP del lugar.")
        with ZipFile(archive) as compiled:
            for key in compiled.namelist():
                put(key,compiled.read(key))
        if game["ui"]["alternatives"]:
            raw=gp.local(tc.ROOT,game["ui"]["archive"]).read_bytes()
            if tc.sha(raw)!=game["ui"]["sha256"]:
                raise ValueError("Cambió el ZIP de interfaces.")
            put("interfaces.zip",raw)
        root,doc=audiotake.load(game["audio"]["id"],game["audio"]["take"])
        if gp.digest(doc)!=game["audio"]["sha256"]:
            raise ValueError("Cambió la toma de audio.")
        for key,digest in sorted(doc["files"].items()):
            raw=gp.local(root,entry(key)).read_bytes()
            if tc.sha(raw)!=digest:
                raise ValueError("Cambió una pista o la partitura.")
            put("audio/"+key,raw)
        put("INICIO.html",page(spec,game,profiles).encode())
        put("perfiles.json",gp.encode(profiles).encode())
        put("contrato.json",gp.encode(contract).encode())
        put("archivos.json",gp.encode(manifest).encode())
    with ZipFile(target) as check:
        if check.testzip() or any(tc.sha(check.read(k))!=sha for k,sha in manifest.items()):
            raise ValueError("El paquete final difiere de los componentes verificados.")
    return dict(files=len(manifest),sha256=tc.sha(target.read_bytes()))


def create(args):
    game=gameproduction.run(args)
    base=gp.local(tc.ROOT,game["base"])
    with jobqueue.exclusive("production.lock"):
        audit=productionaudit.audit(base,False,args.commercial)
        if not audit["technical"] or audit["place_sha256"]!=game["sha256"]:
            raise ValueError("Fallo técnico de la entrega. Ejecuta production audit "+game["base"])
        spec=gp.read(gp.local(base,"design.json"))
        copy,profiles=plans(game)
        contract=gp.read(gp.local(base,"contract.json"))
        inputs=[game["identity"],game["archive_sha256"],game["ui"].get("sha256"),profiles,contract]
        folder,summary,cached=workflow.stage(base,"project",inputs,
            lambda path:export(path,game,spec,contract,profiles))
        result=dict(game,package=production.relative(folder/"proyecto.zip"),package_sha256=summary["sha256"],
            package_cached=cached,profile_steps={k:len(v["steps"]) for k,v in profiles.items()},controls=copy,
            contract=contract,audit=audit,reach=liveops.reach(args.audience),status="review",
            commercial_candidate=audit["commercial_candidate"],commercial_blockers=audit["commercial_blockers"])
        ap.save(base/"create.json",result)
        return result


def cli(args):
    print(json.dumps(create(args),ensure_ascii=False,indent=2,allow_nan=False))
