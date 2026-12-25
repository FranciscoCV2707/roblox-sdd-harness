"""Paquetes portables. Nunca incluir evidencias privadas, copias de QA o sesiones de agentes."""
from html import escape
from zipfile import ZipFile

from . import audioplan as ap, create12, fix13, gameplan as gp, production, report13, stream15, toolchain as tc, workflow


LAUNCHER=b'@echo off\r\nsetlocal\r\ncd /d "%~dp0" || exit /b 1\r\nif not exist "game.rbxlx" exit /b 1\r\nstart "" "%~dp0game.rbxlx"\r\n'
STEPS=("Diseño","Misiones y equipo","Audio","Modelos, interfaz y compilación","Pruebas y correcciones","Entrega")


def progress(root,index,detail="",done=False):
    def item(i,label):
        tag="hecho" if i<index or done else ("en curso" if i==index else "esperando")
        return f'<li><b>{i+1:02}</b> {escape(label)}<em>{tag}</em></li>'
    cards="".join(item(i,label) for i,label in enumerate(STEPS))
    refresh='' if done else '<meta http-equiv="refresh" content="4">'
    html=f"""<!doctype html><html lang="es"><meta charset="utf-8">{refresh}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Producción local</title><style>body{{background:#121e2a;color:#f8f5ec;max-width:40rem;margin:6vh auto;padding:20px;font:17px system-ui}}
ol{{padding:0;list-style:none}}li{{border-top:1px solid #385065;padding:18px 0}}em{{float:right;color:#93ead0}}b{{color:#edb464;margin-right:14px}}
progress{{width:100%;accent-color:#69dac3;height:10px}}</style><small>ROBLOX SDD · {tc.VERSION}</small><h1>Producción local</h1>
<progress max="{len(STEPS)}" value="{len(STEPS) if done else index}"></progress>
<ol>{cards}</ol><p>{escape(detail)}</p></html>"""
    tc.write(gp.local(root,"Progreso.html"),html.encode())


def export(base,out,spec,report):
    checkpoint=gp.read(gp.local(base,"checkpoint.json"))
    files=workflow.inventory(base)
    if (files!=checkpoint["files"] or checkpoint["seal"]!=gp.digest([checkpoint["binding"],files,checkpoint["result"]])
            or files["game.rbxlx"]!=report["place_sha256"]):
        raise ValueError("La entrega cambió antes de crear el archivo.")
    for key,digest in files.items():
        create12.entry(key)
        stream15.copy(gp.local(base,key),out/key,digest)
    tc.write(out/"ABRIR-JUEGO.cmd",LAUNCHER)
    report13.pages(out,spec,report)
    ap.save(out/"estado.json",{k:report[k] for k in ("version","place_sha256","studio","commercial_candidate",
                "commercial_blockers","published","sales","typechecked","warnings")})
    manifest=workflow.inventory(out)
    ap.save(out/"archivos.json",manifest)
    target=out/"proyecto.zip"
    hashes={**manifest,"archivos.json":tc.file_sha(out/"archivos.json")}
    with ZipFile(target,"x") as z:
        for name,digest in sorted(hashes.items()):
            stream15.add_file(z,create12.entry(name),out/name,digest)
    return dict(package_sha256=stream15.verify(target,hashes),file_count=len(hashes))


def deliver(out,spec,result,repair):
    # Los datos de las sesiones y el diagnóstico de la máquina no forman parte de la distribución.
    public={k:result[k] for k in ("version","place_sha256","studio","commercial_candidate","commercial_blockers",
             "published","sales","typechecked","warnings","rules","scripts","audio","art","balance","store","contract")}
    inputs=[out.name,public,gp.read(out/"checkpoint.json")["seal"]]
    path,info,cached,changes=fix13.stage(gp.local(out.parent,"packages"),inputs,
        lambda dest:export(out,dest,spec,public),repair)
    result["repairs"].extend(changes)
    result.update(info,report=production.relative(path/"Informe.html"),package_cached=cached,
                  package=production.relative(path/"proyecto.zip"),launcher=production.relative(path/"ABRIR-JUEGO.cmd"))
    return result
