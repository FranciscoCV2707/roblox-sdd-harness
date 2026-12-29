"""Diagnóstico MCP de OpenGame y ensayo de HUD sin datos del juego."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
from urllib.parse import quote

from . import gameplan as gp, mcpserver, privacy19, studio_mcp, toolchain as tc

TIMEOUT = 15
MAX_BYTES = 2 * 1024 * 1024
GUIDES = ("brief", "controls", "craft", "gates", "review", "design")
# Copias de referencia verificadas con nexu-io/opengame@8b497f8fa76efedcfa763bd20bb793b12366e5a9.
PINS = {
    "brief": "7ac20034e6276345a0629a51a9e16a34295039b5339f9690f5baedc360774d79",
    "controls": "076af723e29b5c065dd0d1aac9801c30b65d67b80bc5d488921a29abdeb538c0",
    "craft": "d1b11fa6ccff90151c24b185f850a91fde4785b0b62f4f89de627a25bfdbdd0e",
    "gates": "682370465762926df0c80e6c1bb4de742e2c3a63c540fd923521bf906d7ed566",
    "review": "ef66a72e64df45e1e4d4e0fdfc3036592c71d09f96af40f2e86d6c432247fb20",
    "design": "9c78d2994c72ac7c9dcaf5b6b9700b08466fee3c7b683c5f1d9043a78d3d90ff",
}
# El informe nunca repite descripciones, argumentos, nombres desconocidos ni textos remotos.
KNOWN = {
    "opendesign": {"opendesign_discover", "opendesign_catalog", "opendesign_project_read",
                   "opendesign_file_read", "opendesign_asset_read", "opendesign_verify"},
    "openmotion": {"openmotion_game_get", "openmotion_game_read_file", "openmotion_game_validate",
                   "openmotion_game_simulate", "openmotion_game_playtest"},
}


def add_arguments(parser):
    actions = parser.add_subparsers(dest="opengame_action", required=True)
    actions.add_parser("status", help="Mostrar alcance local sin arrancar OpenGame")
    probe = actions.add_parser("probe", allow_abbrev=False, help="Consultar el catálogo MCP local")
    probe.add_argument("--checkout", required=True, help="Carpeta absoluta de OpenGame revisada")
    probe.add_argument("--node", required=True, help="Ruta absoluta al ejecutable de Node 25 o posterior")
    probe.add_argument("--allow-start", action="store_true", help="Permitir el proceso local sin red")
    probe.add_argument("--guide", choices=GUIDES, help="Verificar además una guía local de juego por huella")
    probe.add_argument("--save-guide", action="store_true", help="Guardar una referencia verificada en build/opengame")
    prototype = actions.add_parser("prototype", allow_abbrev=False, help="Generar un ensayo HTML local de reacción")
    prototype.add_argument("--window-ms", type=int, default=900, help="Tiempo para acertar, de 250 a 5000 ms")
    prototype.add_argument("--rounds", type=int, default=8, help="Intentos por partida, de 3 a 30")


def _decode(raw):
    return json.loads(raw, object_pairs_hook=mcpserver._unique, parse_int=mcpserver._integer,
                      parse_float=mcpserver._finite, parse_constant=mcpserver._finite)


def _conversation(proc, guide, save=False):
    # Una solicitud en vuelo. El máximo de salida cubre toda la sesión, incluidas notificaciones.
    remaining = MAX_BYTES
    serial = 0

    def request(method, params):
        nonlocal remaining, serial
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if method != "notifications/initialized":
            serial += 1
            msg["id"] = serial
        proc.stdin.write(json.dumps(msg).encode() + b"\n")
        proc.stdin.flush()
        if "id" not in msg:
            return
        for _ in range(16):
            raw = proc.stdout.readline(remaining + 1)
            remaining -= len(raw)
            if remaining < 0 or not raw.endswith(b"\n"):
                raise ValueError
            reply = _decode(raw.decode("utf-8"))
            if reply["jsonrpc"] != "2.0" or "error" in reply:
                raise ValueError
            if "method" in reply and "id" not in reply and "result" not in reply:
                continue
            if ("method" in reply or type(reply["id"]) is not int or reply["id"] != serial
                    or not isinstance(reply["result"], dict)):
                raise ValueError
            return reply["result"]
        raise ValueError

    hello = request("initialize", dict(protocolVersion=studio_mcp.VERSIONS[0], capabilities={},
                                     clientInfo={"name": "roblox-sdd-harness", "version": tc.VERSION}))
    brand = hello["serverInfo"]["name"]
    if (brand not in KNOWN or hello["protocolVersion"] not in studio_mcp.VERSIONS
            or not isinstance(hello["capabilities"]["tools"], dict)):
        raise ValueError
    request("notifications/initialized", {})
    params, names, cursors = {}, set(), set()
    for _ in range(8):
        page = request("tools/list", params)
        if not isinstance(page["tools"], list) or len(names) + len(page["tools"]) > 256:
            raise ValueError
        for item in page["tools"]:
            name = item["name"]
            if (not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", name) or name in names
                    or not isinstance(item["inputSchema"], dict)):
                raise ValueError
            names.add(name)
        cursor = page.get("nextCursor")
        if cursor is None:
            break
        if not re.fullmatch(r"[!-~]{1,256}", cursor) or cursor in cursors:
            raise ValueError
        cursors.add(cursor)
        params = {"cursor": cursor}
    else:
        raise ValueError
    known = sorted(names & KNOWN[brand])
    if not known:
        raise ValueError
    result = dict(connected=True, server=brand, identity_verified=False, protocol=hello["protocolVersion"],
                  tools=known, tool_count=len(names))
    if guide:
        if guide not in GUIDES or not isinstance(hello["capabilities"]["resources"], dict):
            raise ValueError
        uri = f"{brand}://workflow/game/{guide}"
        item, = request("resources/read", {"uri": uri})["contents"]
        if item["uri"] != uri or item["mimeType"] != "application/json":
            raise ValueError
        doc = _decode(item["text"])
        data = doc["content"].encode("utf-8")
        if (doc["workflow"] != "game" or doc["section"] != guide or doc["status"] != "ready"
                or not data or tc.sha(data) != doc["contentHash"]):
            raise ValueError
        pinned = tc.sha(data) == PINS[guide]
        result["guide"] = dict(uri=uri, sha256=tc.sha(data), bytes=len(data), pinned=pinned)
        if save:
            if not pinned:
                raise ValueError
            path = gp.local(tc.ROOT, f"build/opengame/{guide}-{tc.sha(data)[:12]}.txt")
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with path.open("xb") as stream:
                    stream.write(data)
            except FileExistsError:
                if not path.is_file() or path.stat().st_size != len(data) or tc.file_sha(path) != tc.sha(data):
                    raise ValueError
            result["guide"]["local_reference"] = path.relative_to(tc.ROOT).as_posix()
    return result


def _path(raw):
    path = Path(raw)
    if (str(raw).startswith(("//", "\\\\")) or not path.is_absolute() or not str(raw).isprintable()
            or "*" in str(raw) or "," in str(raw) or path.resolve(strict=True) != path
            or tc.ROOT.is_relative_to(path) or path.is_relative_to(tc.ROOT)):
        raise ValueError
    return path


def _probe(args):
    if args.save_guide and not args.guide:
        raise ValueError("Indica --guide para guardar una referencia.")
    if args.allow_start is not True:
        raise ValueError("El diagnóstico de OpenGame necesita --allow-start.")
    privacy19.allow(tc.ROOT)
    try:
        node, checkout = _path(args.node), _path(args.checkout)
        script = gp.local(checkout, "mcp.ts")
        manifest = gp.local(checkout, "package.json")
        if (node.name.lower() != tc.executable("node") or not node.is_file() or not os.access(node, os.X_OK)
                or not script.is_file() or not manifest.is_file() or manifest.stat().st_size > 262144
                or gp.read(manifest)["name"] != "openmotion"):
            raise ValueError
        with tempfile.TemporaryDirectory(prefix="opengame-") as tmp:
            path = _path(Path(tmp).resolve())
            env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if os.name == "nt" and k in os.environ}
            env.update({k: str(path) for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "TMPDIR",
                                              "TEMP", "TMP", "APP_DATA_DIR")})
            env.update(APP_AUTO_UPDATE="0", APP_TELEMETRY="0")
            # Las versiones anteriores a Node 25 admiten --permission pero no restringen la red.
            check = "if(parseInt(process.versions.node)<25||!process.permission||process.permission.has('net'))process.exit(72)"
            argv = [str(node), "--permission", f"--allow-fs-read={checkout}", f"--allow-fs-read={path}",
                    f"--allow-fs-write={path}", "--import=data:text/javascript," + quote(check),
                    "--experimental-strip-types", str(script)]
            with subprocess.Popen(argv, cwd=path, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as proc:
                timer = threading.Timer(TIMEOUT, proc.kill)
                timer.start()
                try:
                    return _conversation(proc, args.guide, args.save_guide)
                finally:
                    timer.cancel()
                    proc.kill()
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RuntimeError, OverflowError):
        raise ValueError("No se verificó OpenGame. Revisa Node 25+, la instalación local y la guía solicitada.") from None


def _prototype(rounds, window):
    if type(rounds) is not int or type(window) is not int or not 3 <= rounds <= 30 or not 250 <= window <= 5000:
        raise ValueError("Usa de 3 a 30 intentos y de 250 a 5000 ms por señal.")
    raw = HTML.replace("@rounds@", str(rounds)).replace("@window@", str(window)).encode()
    path = gp.local(tc.ROOT, f"build/opengame/pulso-{rounds}-{window}.html")
    path.parent.mkdir(exist_ok=True, parents=True)
    try:
        with path.open("xb") as output:
            output.write(raw)
    except FileExistsError:
        if not path.is_file() or path.stat().st_size != len(raw) or tc.file_sha(path) != tc.sha(raw):
            raise ValueError("La copia local cambió. Conserva tus cambios y usa otros parámetros.") from None
    return dict(html=path.relative_to(tc.ROOT).as_posix(), sha256=tc.sha(raw), rounds=rounds, window_ms=window,
                connected=False, browser_started=False, playtested=False)


def run(args):
    base = dict(provider="opengame", tools_called=False, published=False, studio_verified=False)
    if args.opengame_action == "status":
        return dict(base, connected=False, started=False, transport="stdio", node_minimum=25, guides=list(GUIDES))
    if args.opengame_action == "prototype":
        return dict(base, **_prototype(args.rounds, args.window_ms))
    if args.opengame_action == "probe":
        return dict(base, **_probe(args))
    raise ValueError("Operación de OpenGame desconocida.")


HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>Pulso · Ensayo de reacción</title>
<style>
*{box-sizing:border-box}body{margin:0;padding:18px;min-height:100svh;display:grid;place-items:center;
background:#0b1820;color:#eaf5fa;font:1rem/1.45 system-ui,sans-serif}
main{width:min(100%,32rem);min-width:0}header,footer{display:flex;justify-content:space-between;gap:8px;
font:600 .86rem/1.5 monospace;color:#a0c1cb}h1{font-size:clamp(2.4rem,9vw,4rem);line-height:1;margin:.42em 0}
button{border:2px solid #527888;background:#17323e;color:inherit;display:block;width:100%;cursor:pointer;
height:clamp(100px,29svh,245px);font:bold clamp(1.5rem,6vw,2.2rem) system-ui;border-radius:22px;touch-action:manipulation}
button:focus-visible{outline:3px solid white;outline-offset:4px}
button.signal{background:#9cf5bd;color:#092e20;border-color:#9cf5bd}
footer{margin-top:1.2rem}output{display:block;min-height:3.8rem;margin:.9rem 0;color:#b4f4de}
ol{display:flex;gap:4px;padding:0;list-style:none}li{height:8px;flex:1;background:#305260;border-radius:5px}
.hit{background:#9cf5bd}.miss{background:#ff9d70}p{color:#bad0db}
</style>
<main><header><span>ENSAYO DE HUD</span><span>@window@ ms</span></header>
<h1>Pulso</h1><p>Toca el panel o pulsa espacio cuando aparezca «¡Ya!». Si te adelantas, pierdes el intento.</p>
<ol aria-hidden="true"></ol><button type="button">Empezar</button>
<footer><span id="round">Intento 0 de @rounds@</span><span id="score">0 aciertos</span></footer>
<output aria-live="polite">Prueba con teclado y pantalla táctil. Compara los tiempos.</output></main>
<script>
const button=document.querySelector('button'), log=document.querySelector('output'),
      count=document.querySelector('#round'), score=document.querySelector('#score'),
      steps=document.querySelector('ol'), total=@rounds@, limit=@window@;
let waiting=false, start=0, index=0, times=[], timer;
function stage(){
  waiting=true; start=0; button.textContent='Espera…';
  count.textContent='Intento '+(index+1)+' de '+total;
  timer=setTimeout(()=>{
    button.textContent='¡Ya!'; button.className='signal'; start=performance.now();
    timer=setTimeout(()=>finish(null),limit);
  },650+(index*373+127)%1129);
}
function finish(ms){
  clearTimeout(timer); button.className=''; waiting=false;
  let hit=ms!==null && ms<limit;
  if(hit) times.push(ms);
  steps.children[index++].className=hit?'hit':'miss';
  score.textContent=times.length+(times.length===1?' acierto':' aciertos');
  log.textContent=hit?'Respuesta en '+Math.round(ms)+' ms.':start?'Tiempo agotado.':'Te adelantaste.';
  if(index===total){
    button.textContent='Repetir';
    let sum=times.reduce((a,b)=>a+b,0);
    log.textContent+=' '+(times.length?'Promedio de los aciertos · '+Math.round(sum/times.length)+' ms.':'Sin aciertos.');
    return;
  }
  button.textContent='Siguiente';
  timer=setTimeout(stage,550);
}
function press(){
  if(waiting) return finish(start?performance.now()-start:null);
  if(index>0 && index<total) return;
  steps.replaceChildren(...Array.from({length:total},()=>document.createElement('li')));
  times=[]; index=0; log.textContent=''; score.textContent='0 aciertos'; stage();
}
button.onclick=press;
document.addEventListener('keydown',e=>{
  if(e.code==='Space'){e.preventDefault();if(!e.repeat) press();}
});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden && (waiting || index>0 && index<total)){
    clearTimeout(timer); waiting=false; index=0; button.className='';
    button.textContent='Reiniciar'; log.textContent='Ensayo interrumpido al cambiar de pestaña.';
  }
});
</script></html>"""
