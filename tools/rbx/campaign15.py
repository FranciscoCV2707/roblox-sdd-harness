"""Contrastar el encargo con el juego y ejecutar las pruebas de campaña en una copia."""
import json
import secrets
import subprocess
from types import SimpleNamespace

from . import (qa15, observe15, director, gameplan as gp, govern15, intent15, pilot13, playtest, stream15,
               studio_mcp, toolchain as tc, venue13)


def review(args):
    raw = venue13.source(args.design,args.query)
    if raw is None:
        result = director.plan(args.design,args.commercial,args.query)
    else:
        result = venue13.plan(raw,args.commercial)
    print(json.dumps(intent15.analyze(args.design,args.query,result), ensure_ascii=False, indent=2))


def register(sub):
    parser = sub.add_parser("design-review", help="Contrastar diseño, requisitos y pruebas sin compilar")
    director.source(parser)
    parser.add_argument("--commercial",action="store_true")
    parser.set_defaults(handler=review)


def check(args,result):
    scope = intent15.analyze(args.design,args.query,result)
    result["scope"] = scope
    with observe15.phase("qa"):
        result["virtual_qa"] = qa15.evaluate(result)
    if not result["virtual_qa"]["passed"]:
        result["commercial_candidate"] = False
        result["commercial_blockers"] = [*result["commercial_blockers"], *result["virtual_qa"]["blockers"]]
    if scope["tasks"] or scope["contradictions"]:
        result["commercial_candidate"] = False
        result["commercial_blockers"] = [*result["commercial_blockers"],
                                           "Resolver los requisitos del informe de cobertura."]


def trials(result,mobile):
    govern15.ready("studio")
    profiles = {}
    file = gp.local(tc.ROOT,result["controls"])
    if not file.is_relative_to(tc.ROOT/"build") or file.name!="controls.rbxlx":
        raise ValueError("Se requiere la copia de prueba de la campaña.")
    source = tc.file_sha(file)
    copy = file.with_name("ensayo-"+secrets.token_hex(12)+".rbxlx")
    stream15.copy(file,copy,source)
    try:
        if pilot13._launch(copy) is None:
            result["warnings"].append("Se preparó la copia de controles. Falta Studio con MCP local.")
            return "pending",profiles
        with studio_mcp.Studio() as client:
            session = pilot13._select(client,copy)
        for name in ["beginner","experienced","free","persistent"]+(["mobile"] if mobile else []):
            if tc.file_sha(copy)!=source or tc.file_sha(file)!=source:
                raise ValueError("Cambió la copia de controles.")
            row = playtest.run(SimpleNamespace(qa_dir=result["qa_dir"],profile=name,studio_id=session,
                execute=True,capture=True,video=False,script=None,headless=False,max_seconds=90))
            profiles[name] = row
            if (row.get("studio")!="observed" or row.get("passed") is not True
                    or row.get("copy_sha256")!=source or row.get("place_sha256")!=result["sha256"]):
                return "failed",profiles
        return "observed",profiles
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        result["warnings"].append("Falló la prueba local de campaña · "+str(exc)[:260])
        return "failed",profiles
