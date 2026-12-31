#!/usr/bin/env python3
"""Busca modelos 3D con permiso, guarda la prueba y arma el kit para un juego de Roblox.

Solo usa la biblioteca estándar. No sube archivos, no compra, no publica y no pide claves.
"""
import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
import unicodedata
from urllib import error, parse, request
import xml.etree.ElementTree as ET
import zlib

VERSION = "2.0"
RAIZ = Path(".agent-team/modelos32")
LIMITE_XML = 16 * 1024 * 1024
MAX_MODELOS = 64

METRO = 1 / 0.28  # studs por metro
# Lista de Mint (MIT) con casi 2,000 modelos CC0 de Kenney, Quaternius, KayKit, Poly Haven y el Smithsonian.
LISTA = ("https://raw.githubusercontent.com/mintdotgg/mint-threejs-skills/"
         "8154839b302eb3cc1ede5417785c5761d847e2df/plugins/mint-game-models/skills/"
         "3d-models-for-games/references/models.md")
LISTA_SHA = "ac43f8e7a6a19bc2b357f40f6cbacca690cab23208cb0db53f8cd36770eaa266"
COPIAS = "https://mint.gg/paper-files/dec3512/"
SKETCHFAB = "https://api.sketchfab.com/v3/"
HOSTS = {"raw.githubusercontent.com", "mint.gg", "api.sketchfab.com"}
MAX_GLB = 20 * 1024 * 1024
MAX_TRIANGULOS = 20_000
CC0_TEXTO = "https://creativecommons.org/publicdomain/zero/1.0/"

VERDE = {"CC0-1.0", "own"}
AMARILLO = {"CC-BY-3.0", "CC-BY-4.0", "MIT", "contract", "AI"}
# Avisa de casos evidentes. No sustituye mirar el modelo.
MARCAS = re.compile(r"\b(?:pokemon|pikachu|charizard|mario bros|super mario|luigi|bowser|zelda|kirby|"
                    r"sonic the hedgehog|naruto|sasuke|goku|vegeta|dragon ball|one piece|luffy|demon slayer|"
                    r"tanjiro|nezuko|jujutsu|gojo|hello kitty|sanrio|disney|mickey mouse|marvel|avengers|"
                    r"spider ?man|batman|superman|iron man|star wars|lightsaber|darth vader|yoda|minecraft|"
                    r"fortnite|among us|five nights|fnaf|fazbear|skibidi|harry potter|hogwarts|lego|barbie|"
                    r"transformers|optimus prime|godzilla|pac ?man|nintendo|playstation|xbox|nike|adidas|gucci|"
                    r"ferrari|lamborghini|porsche|bugatti|tesla|bmw|mercedes|coca ?cola|pepsi|mcdonald s?|"
                    r"starbucks|rolex|iphone)\b")
# Escaneo de una cabaña de personas esclavizadas. Mint pide no usarla de adorno y aquí no se ofrece.
NO_ES_ADORNO = {"historic-timber-log-cabin"}
CLASES = {"Folder", "Model", "MeshPart", "Part", "SurfaceAppearance", "Decal", "Texture", "Attachment",
          "WeldConstraint"}


class Problema(ValueError):
    """Algo que la persona o la IA puede corregir."""


class SinConexion(Problema):
    """No intentes descargar el resto del lote si el proveedor no responde."""


def exige(ok, mensaje):
    if not ok:
        raise Problema(mensaje)


def huella(datos):
    return hashlib.sha256(datos).hexdigest()


def plano(texto):
    texto = unicodedata.normalize("NFKD", str(texto).casefold()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", texto))


def local(ruta):
    ruta = Path(ruta).absolute()
    exige(ruta.resolve() == ruta, "Usa rutas locales sin enlaces ni saltos de carpeta.")
    return ruta


def lee_archivo(ruta, limite):
    ruta = local(ruta)
    exige(ruta.is_file() and 0 < ruta.stat().st_size <= limite, "Archivo ausente, vacío o demasiado grande.")
    with ruta.open("rb") as f:
        datos = f.read(limite + 1)
    exige(0 < len(datos) <= limite, "Archivo inválido.")
    return datos


def guarda(ruta, datos):
    ruta = local(ruta)
    ruta.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if isinstance(datos, (dict, list)):
        datos = json.dumps(datos, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
        f.write(datos.encode("utf-8") if isinstance(datos, str) else datos)
    try:
        os.replace(f.name, ruta)
    finally:
        Path(f.name).unlink(missing_ok=True)


# --- Licencias -------------------------------------------------------------------------------

ENLACES = {"CC0-1.0": CC0_TEXTO, **{"CC-BY-" + v: "https://creativecommons.org/licenses/by/" + v + "/"
                                      for v in ("3.0", "4.0")}}


def licencia(texto):
    """Solo etiquetas completas. Una mención de CC0 no autoriza su uso."""
    if not isinstance(texto, str) or not texto.isascii() or not texto.isprintable():
        return ""
    t = texto.strip().lower()
    for clave, enlace in ENLACES.items():
        if t.rstrip("/") == enlace.rstrip("/"):
            return clave
    nombres = {
        "own": ("own", "propio", "propia", "mio", "hecho por mi"),
        "contract": ("contract", "contrato", "compra", "comprado"),
        "AI": ("ai", "ia"),
        "CC0-1.0": ("cc0", "cc0-1.0", "cc0 1.0", "cc0 1.0 universal", "creative commons zero", "cc0 public domain"),
        "CC-BY-3.0": ("cc-by-3.0", "cc by 3.0", "attribution 3.0"),
        "CC-BY-4.0": ("cc-by-4.0", "cc by 4.0", "attribution 4.0", "cc attribution"),
        "MIT": ("mit", "mit license"),
    }
    return next((k for k, etiquetas in nombres.items() if t in etiquetas), "")


def enlace_publico(url):
    return (isinstance(url, str) and len(url) <= 600 and url.isprintable() and
            bool(re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}/[^\s<>?#()\\]*", url)))


def semaforo(clave, titulo=""):
    """verde se usa sin más, amarillo pide que una persona confirme y rojo no entra."""
    if MARCAS.search(plano(titulo)) and clave not in ("own", "contract"):
        return "rojo", "parece un personaje o una marca. La licencia de quien lo subió no cubre eso"
    if clave in VERDE:
        return "verde", "revisa la procedencia y los derechos del modelo"
    if clave in AMARILLO:
        return "amarillo", "falta que una persona confirme el permiso"
    return "rojo", "sin permiso claro para un juego que gana dinero"


# --- Red ---------------------------------------------------------------------------------------

class SinRedireccion(request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        raise Problema("La página intentó mandar a otro sitio. No la sigo.")


def autoriza_red(root=None):
    """Funciona también fuera del repositorio. Todo perfil privado desactiva la red de modelos."""
    exige(all(os.getenv(k, "").strip().lower() in ("", "0", "false", "no")
              for k in ("RBX_CONFIDENTIAL", "RBX_ASSETS_OFFLINE", "RBX_SKILLS_OFFLINE")),
          "Modo sin conexión o confidencial.")
    for base in {Path.cwd(), Path(root or ".").resolve()}:
        for rel in ("privacy.json", ".agent-team/privacy.json"):
            ruta = local(base / rel)
            if ruta.exists():
                try:
                    raw = lee_archivo(ruta, 65536).decode("utf-8-sig")
                    # Este cliente independiente no intenta interpretar políticas con restricciones.
                    permitido = re.fullmatch(r'\s*\{\s*"confidential"\s*:\s*false\s*\}\s*', raw)
                except (ValueError, OSError):
                    permitido = False
                exige(permitido, "La política local desactiva las consultas de modelos.")


def bajar(url, limite, *, root=None):
    autoriza_red(root)
    partes = parse.urlsplit(url)
    exige(partes.scheme == "https" and partes.netloc in HOSTS and not partes.fragment and
          (url == LISTA or re.fullmatch(re.escape(COPIAS) + r"[a-zA-Z0-9_-]+\.(?:json|glb)", url)
           or url.startswith(SKETCHFAB + "search?")
           or re.fullmatch(re.escape(SKETCHFAB) + r"models/[0-9a-f]{32}", url)),
          "Origen o ruta de modelo fuera de la lista.")
    pedido = request.Request(url, headers={"User-Agent": f"modelos-3d-con-permiso/{VERSION}"})
    try:
        with request.build_opener(request.ProxyHandler({}), SinRedireccion).open(pedido, timeout=12) as respuesta:
            datos = respuesta.read(limite + 1)
    except (error.URLError, TimeoutError, OSError) as exc:
        if isinstance(exc, error.HTTPError) and exc.code in (400, 403, 404, 410):
            raise Problema("El recurso solicitado no está disponible.") from exc
        raise SinConexion(f"No se pudo conectar con {partes.hostname}.") from exc
    exige(0 < len(datos) <= limite, "Descarga vacía o demasiado grande.")
    return datos


def catalogo(*, offline=False, root=None):
    """Índice fijado. El nombre y el diseño del juego nunca intervienen en la descarga."""
    base = Path(root or ".").resolve()
    copia = base / RAIZ / "modelos-mint.md"
    for ruta in (base / "tools/rbx/models-mint32.md", copia):
        if local(ruta).is_file():
            datos = lee_archivo(ruta, 2_000_000).replace(b"\r\n", b"\n")
            if huella(datos) == LISTA_SHA:
                break
    else:
        exige(not offline, "Catálogo local no disponible.")
        datos = bajar(LISTA, 2_000_000, root=base)
        exige(huella(datos) == LISTA_SHA, "El índice no coincide con la versión revisada.")
        guarda(copia, datos)
    filas, packs, seccion, dentro = {}, {}, 0, False
    for linea in datos.decode("utf-8").splitlines():
        if linea.startswith("## "):
            seccion += 1
        elif linea.startswith("```"):
            dentro = not dentro
        elif dentro and seccion in (1, 2):
            slug, *campos = linea.split()
            propio = seccion == 2
            filas[slug] = dict(id="mint:" + slug, slug=slug, titulo=slug.replace("-", " "),
                               medidas_m=[float(x) for x in campos[:3]], triangulos=int(campos[3]),
                               estilo="low-poly" if propio or campos[4] == "L" else "realista",
                               pack=int(campos[4]) if propio else None,
                               otras=" ".join(x for x in campos[5:] if not x.startswith("root=") and x != "e"),
                               foto=COPIAS + slug + ".webp" if propio else "")
        elif seccion == 3 and (m := re.match(r"(\d+)\. ([^,]+), (.+): (https://\S+)$", linea)):
            packs[int(m[1])] = dict(autor=m[2], pack=m[3], fuente=m[4])
    for slug in NO_ES_ADORNO:
        filas.pop(slug, None)
    for fila in filas.values():
        fila.update(packs.get(fila.pop("pack"), dict(
            autor="Poly Haven, Kenney, Quaternius o Smithsonian", pack="", fuente=COPIAS + fila["slug"] + ".json")))
        fila["licencia"] = "CC0-1.0"
    return filas


# --- Buscar ------------------------------------------------------------------------------------

CORTES = {"with", "of", "in", "on", "for", "full", "and", "from", "at", "to"}


def misma(a, b):
    """Singular y plural en inglés."""
    return a == b or any(x + "s" == y or x + "es" == y or x.endswith("y") and x[:-1] + "ies" == y
                         for x, y in ((a, b), (b, a)))


def puntaje(terminos, fila):
    """Puntos y si es el objeto pedido. En inglés manda la última palabra, un car wheel es una rueda."""
    titulo, otras = plano(fila["titulo"]).split(), plano(fila["otras"]).split()
    corte = next((i for i, x in enumerate(titulo) if x in CORTES and i), len(titulo))
    nucleo, junto = titulo[:corte], "".join(terminos)
    if any("".join(nucleo[i:]) == junto for i in range(len(nucleo))):
        return 9 * len(terminos) + 3 - len(titulo) * .1, True
    total, completo = 0, True
    for t in terminos:
        if any(misma(t, x) for x in titulo):
            total += 6
        elif any(misma(t, x) for x in otras):
            total += 4
        else:
            total, completo = total - 3, False
    ultimo = misma(terminos[-1], nucleo[-1]) or any(misma(terminos[-1], x) for x in otras)
    return total - len(titulo) * .1, completo and ultimo


def en_sketchfab(texto, maximo):
    filas = []
    for clave in ("cc0", "by"):
        datos = json.loads(bajar(SKETCHFAB + "search?" + parse.urlencode(dict(
            type="models", q=texto, downloadable="true", license=clave, count=min(maximo, 24))), 5_000_000))
        for r in datos.get("results", []):
            filas.append(dict(id="sketchfab:" + r["uid"], titulo=r["name"], triangulos=r.get("faceCount") or 0,
                              estilo="", medidas_m=None, autor=(r.get("user") or {}).get("displayName", ""),
                              licencia=licencia((r.get("license") or {}).get("label", "")), fuente=r["viewerUrl"]))
    return filas


def cmd_buscar(a):
    texto = " ".join(a.palabras)
    terminos = plano(texto).split()
    exige(terminos, "Escribe qué objeto buscas, en inglés y con una o dos palabras.")
    exige(1 <= a.max <= 24 and 1 <= a.max_triangulos <= MAX_TRIANGULOS, "Revisa los límites de búsqueda.")
    try:
        indice = catalogo()
    except (OSError, ValueError) as exc:
        if not a.sketchfab:
            raise
        indice = {}
        print("Mint no disponible ·", str(exc)[:120], file=sys.stderr)
    filas = [(*puntaje(terminos, f), f) for f in indice.values()
             if (not a.estilo or f["estilo"] == a.estilo) and f["triangulos"] <= a.max_triangulos]
    hallados = [dict(f, coincide=todo) for p, todo, f in sorted(filas, key=lambda x: (not x[1], -x[0], x[2]["triangulos"]))
                if p > 1][:a.max]
    if a.sketchfab:
        exige(re.fullmatch(r"[A-Za-z]{2,24}(?: [A-Za-z]{2,24}){0,2}", texto),
              "Usa como máximo tres palabras públicas en inglés. No envíes el diseño.")
        try:
            extras = en_sketchfab(texto, a.max)
            hallados += [dict(f, coincide=True) for f in extras
                         if f["licencia"] in ENLACES and 0 < f["triangulos"] <= a.max_triangulos
                         and enlace_publico(f["fuente"]) and f["titulo"].isprintable() and f["autor"].isprintable()
                         and re.fullmatch("sketchfab:[0-9a-f]{32}", f["id"])]
        except (ValueError, TypeError, AttributeError, KeyError, OSError):
            print("Sketchfab no disponible. Se conservan los resultados locales.", file=sys.stderr)
    for f in hallados:
        f["semaforo"], f["motivo"] = semaforo(f["licencia"], f["titulo"])
    if a.json:
        print(json.dumps(hallados, ensure_ascii=False, indent=2))
        return
    for f in hallados:
        medida = " × ".join(f"{x:g}" for x in f["medidas_m"]) + " m" if f["medidas_m"] else "sin medida"
        print(f'{f["semaforo"]:8} {f["id"]}{"" if f["coincide"] else " (solo se parece, míralo antes)"}\n         {f["titulo"]} · {medida} · {f["triangulos"]} triángulos · '
              f'{f["licencia"]} · {f["autor"]}\n         {f["fuente"]}' + (f'\n         foto {f["foto"]}' if f.get("foto") else ""))
    if not hallados:
        print("Sin resultados. Prueba otra palabra en inglés o añade --sketchfab.")


# --- GLB ---------------------------------------------------------------------------------------

TIPOS = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
CANTIDAD = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def abre_glb(datos):
    exige(28 < len(datos) <= MAX_GLB and struct.unpack_from("<4sII", datos) == (b"glTF", 2, len(datos)), "Se necesita un archivo .glb.")
    largo, tipo = struct.unpack_from("<I4s", datos, 12)
    exige(tipo == b"JSON" and 20 + largo <= len(datos), "GLB dañado.")
    doc = json.loads(datos[20:20 + largo])
    resto = datos[20 + largo:]
    exige(len(resto) > 8 and struct.unpack_from("<I4s", resto) == (len(resto)-8, b"BIN\0"),
          "El GLB no contiene un búfer binario válido.")
    binario = resto[8:]
    exige(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0]
          and len(binario)-3 <= doc["buffers"][0]["byteLength"] <= len(binario), "Búfer GLB inválido.")
    extras = set(doc.get("extensionsRequired", []))
    exige(not extras & {"KHR_draco_mesh_compression", "EXT_meshopt_compression"},
          "El GLB está comprimido. Ábrelo en Blender y expórtalo sin compresión.")
    exige(not any("uri" in x and not x["uri"].startswith("data:") for k in ("buffers", "images")
                  for x in doc.get(k, [])), "Al GLB le faltan archivos externos.")
    return doc, binario


def lee(doc, binario, indice):
    acc = doc["accessors"][indice]
    exige("sparse" not in acc and "bufferView" in acc, "GLB con datos que no sé leer.")
    vista = doc["bufferViews"][acc["bufferView"]]
    letra, n = TIPOS[acc["componentType"]], CANTIDAD[acc["type"]]
    paso = vista.get("byteStride") or struct.calcsize("<" + letra) * n
    base = vista.get("byteOffset", 0) + acc.get("byteOffset", 0)
    formato = struct.Struct("<" + letra * n)
    inicio = vista.get("byteOffset", 0)
    fin = inicio + vista["byteLength"]
    exige(type(acc["count"]) is int and 0 < acc["count"] <= 300_000 and paso >= formato.size
          and 0 <= inicio <= base and base + (acc["count"]-1)*paso + formato.size <= fin <= len(binario),
          "El GLB solicita datos fuera de sus límites.")
    filas = [formato.unpack_from(binario, base + i * paso) for i in range(acc["count"])]
    if acc.get("normalized") and letra in "BHbh":
        tope = {"B": 255, "H": 65535, "b": 127, "h": 32767}[letra]
        filas = [tuple(x / tope for x in f) for f in filas]
    return filas


def multiplica(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


IDENTIDAD = [[float(i == j) for j in range(4)] for i in range(4)]


def matriz(nodo):
    if "matrix" in nodo:
        m = nodo["matrix"]
        return [[m[c * 4 + f] for c in range(4)] for f in range(4)]
    x, y, z, w = nodo.get("rotation", (0, 0, 0, 1))
    s, t = nodo.get("scale", (1, 1, 1)), nodo.get("translation", (0, 0, 0))
    r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
         (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
         (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    return [[r[f][c] * s[c] for c in range(3)] + [t[f]] for f in range(3)] + [[0, 0, 0, 1]]


def imagenes(doc, binario):
    """Pillow es opcional y solo da color a la imagen de comparación."""
    try:
        import io
        from PIL import Image
    except ImportError:
        return {}
    abiertas = {}
    for i, img in enumerate(doc.get("images", [])):
        if "bufferView" in img:
            v = doc["bufferViews"][img["bufferView"]]
            inicio = v.get("byteOffset", 0)
            try:
                abiertas[i] = Image.open(io.BytesIO(binario[inicio:inicio + v["byteLength"]])).convert("RGB")
            except OSError:
                pass
    return abiertas


def triangulos(doc, binario, color=False):
    """Lista de (a, b, c, rgb) en las coordenadas de la escena y el tamaño de la malla mayor."""
    fotos = imagenes(doc, binario) if color else {}
    salida, mayor = [], 0

    def tono(prim, uvs, cara):
        mat = doc["materials"][prim["material"]] if "material" in prim else {}
        pbr = mat.get("pbrMetallicRoughness", {})
        base = [max(0, min(1, c)) ** (1 / 2.2) for c in pbr.get("baseColorFactor", (.8, .8, .8, 1))[:3]]
        tex = pbr.get("baseColorTexture")
        foto = fotos.get(doc["textures"][tex["index"]].get("source")) if tex else None
        if foto and uvs:
            u, v = (sum(uvs[i][k] for i in cara) / 3 % 1 for k in (0, 1))
            pixel = foto.getpixel((min(foto.width - 1, int(u * foto.width)), min(foto.height - 1, int(v * foto.height))))
            return tuple(int(p * f) for p, f in zip(pixel, base)) if "baseColorFactor" in pbr else pixel
        return tuple(round(255 * c) for c in base)

    visitados = set()

    def recorre(indice, arriba, nivel=0):
        nonlocal mayor
        exige(nivel < 64 and indice not in visitados and len(visitados) < 4096,
              "GLB con nodos repetidos o demasiados niveles.")
        visitados.add(indice)
        nodo = doc["nodes"][indice]
        m = multiplica(arriba, matriz(nodo))
        for prim in doc["meshes"][nodo["mesh"]]["primitives"] if "mesh" in nodo else ():
            if prim.get("mode", 4) != 4:
                continue
            puntos = [tuple(m[f][0] * x + m[f][1] * y + m[f][2] * z + m[f][3] for f in range(3))
                      for x, y, z in lee(doc, binario, prim["attributes"]["POSITION"])]
            orden = [f[0] for f in lee(doc, binario, prim["indices"])] if "indices" in prim else range(len(puntos))
            uvs = lee(doc, binario, prim["attributes"]["TEXCOORD_0"]) if color and "TEXCOORD_0" in prim["attributes"] else None
            exige(all(math.isfinite(v) for p in puntos for v in p) and len(orden) % 3 == 0
                  and len(salida) + len(orden)//3 <= 200_000 and all(type(x) is int and 0 <= x < len(puntos) for x in orden),
                  "Geometría o cantidad de triángulos incompatible.")
            mayor = max(mayor, len(orden) // 3)
            for i in range(0, len(orden) - 2, 3):
                cara = orden[i], orden[i + 1], orden[i + 2]
                salida.append((*(puntos[k] for k in cara), tono(prim, uvs, cara) if color else None))
        for hijo in nodo.get("children", ()):
            recorre(hijo, m, nivel + 1)

    escena = doc.get("scenes", [{}])[doc.get("scene", 0)]
    for raiz in escena.get("nodes", range(len(doc.get("nodes", [])))):
        recorre(raiz, IDENTIDAD)
    exige(salida, "El GLB no tiene triángulos.")
    return salida, mayor


def caja(caras):
    ejes = [[p[k] for t in caras for p in t[:3]] for k in range(3)]
    return [min(e) for e in ejes], [max(e) for e in ejes]


def caja_de_studio(doc, binario):
    """Caja que mide Studio. Cada malla guarda su propia caja y la gira con su nodo, así que puede sobrar."""
    bajo, alto = [math.inf] * 3, [-math.inf] * 3

    def recorre(indice, arriba):
        nodo = doc["nodes"][indice]
        m = multiplica(arriba, matriz(nodo))
        for prim in doc["meshes"][nodo["mesh"]]["primitives"] if "mesh" in nodo else ():
            if prim.get("mode", 4) != 4:
                continue
            puntos = lee(doc, binario, prim["attributes"]["POSITION"])
            chico, grande = ([f(p[k] for p in puntos) for k in range(3)] for f in (min, max))
            for f in range(3):
                medio = sum(m[f][k] * (chico[k] + grande[k]) / 2 for k in range(3)) + m[f][3]
                largo = sum(abs(m[f][k]) * (grande[k] - chico[k]) / 2 for k in range(3))
                bajo[f], alto[f] = min(bajo[f], medio - largo), max(alto[f], medio + largo)
        for hijo in nodo.get("children", ()):
            recorre(hijo, m)

    escena = doc.get("scenes", [{}])[doc.get("scene", 0)]
    for raiz in escena.get("nodes", range(len(doc.get("nodes", [])))):
        recorre(raiz, IDENTIDAD)
    return bajo, alto


def mide_glb(datos):
    doc, binario = abre_glb(datos)
    caras, mayor = triangulos(doc, binario)
    bajo, alto = caja(caras)
    texturas = {img.get("mimeType", "") for img in doc.get("images", [])}
    fallas, avisos = [], []
    if len(datos) > MAX_GLB:
        fallas.append("pesa más de 20 MB")
    if mayor > MAX_TRIANGULOS:
        fallas.append(f"una malla tiene {mayor} triángulos y el límite es {MAX_TRIANGULOS}")
    if texturas - {"image/png", "image/jpeg"}:
        fallas.append("trae texturas que Roblox no lee. Conviértelas a PNG")
    if len(caras) > 5000:
        avisos.append(f"{len(caras)} triángulos es mucho para repetirlo en celular")
    if not all(0 < b - a < 10000 for a, b in zip(bajo, alto)):
        fallas.append("la geometría debe tener volumen con escala válida")
    if doc.get("skins"):
        avisos.append("trae esqueleto. El kit lo coloca quieto")
    return dict(triangles=len(caras), meshes=sum(len(m["primitives"]) for m in doc["meshes"]),
                size_m=[round(b - a, 4) for a, b in zip(bajo, alto)]), fallas, avisos


# --- Fichas ------------------------------------------------------------------------------------

def sello(ficha):
    campos = {k: v for k, v in ficha.items() if k != "receipt"}
    return huella(json.dumps(campos, sort_keys=True, separators=(",", ":")).encode())


def identificador(nombre):
    return plano(nombre).replace(" ", "")


def alias(nombre, carpeta):
    exige(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", nombre), "Usa un nombre sin espacios ni acentos, por ejemplo Farola.")
    exige(not re.fullmatch(r"(?i:con|nul|aux|prn|com\d|lpt\d)", nombre), "Nombre reservado por Windows.")
    exige(not any(identificador(x.name) == identificador(nombre) for x in local(carpeta).glob("*")),
          "Ya existe un alias que se confunde con " + nombre)
    return nombre


def credito(ficha):
    if ficha["license"].startswith("CC-BY"):
        version = ficha["license"].rsplit("-", 1)[1]
        cambios = "" if ficha["change"] == "ninguno" else f' Cambios: {ficha["change"]}.'
        return (f'"{ficha["title"]}" de {ficha["author"]} ({ficha["source"]}), con licencia CC BY {version} '
                f'(https://creativecommons.org/licenses/by/{version}/).{cambios}')
    return f'"{ficha["title"]}" de {ficha["author"]}. {ficha["license"]}. {ficha["source"]}'


def permiso(ficha):
    clave = ficha["license"]
    for k in ("author", "title", "about", "evidence", "change"):
        texto = ficha[k]
        exige(isinstance(texto, str) and 1 <= len(texto.strip()) <= 600 and texto.isprintable(),
              "Dato de permiso incompleto · " + k)
    color, motivo = semaforo(clave, ficha["title"])
    exige(color != "rojo", "Licencia incompatible o sin confirmar · " + motivo)
    if clave != "own":
        exige(enlace_publico(ficha["source"]), "Falta el enlace HTTPS público del modelo.")
    if clave in ENLACES:
        exige(ficha["evidence"] == ENLACES[clave], "La prueba no coincide con la licencia declarada.")
    if clave == "MIT":
        aviso = ficha.get("notice", "")
        partes = aviso.strip().casefold().partition("permission is hereby granted")
        prefijo = [line.strip() for line in partes[0].splitlines() if line.strip()]
        if prefijo and prefijo[0] in ("mit license", "the mit license", "mit license (mit)", "the mit license (mit)"):
            prefijo.pop(0)
        exige(len(aviso) <= 5000 and prefijo and all(re.fullmatch(r"(?:copyright|©) .{2,200}", x) for x in prefijo)
              and huella(" ".join((partes[1] + partes[2]).split()).encode()) ==
              "56959050891f7b737ac4e803051170c7197f02df73d80bd9a78d968e305bf558", "Falta el aviso MIT completo.")
    if clave in {"AI", "contract", "MIT"}:
        exige(re.fullmatch("sha256 [a-f0-9]{64}", ficha["evidence"])
              and ficha["evidence"] == "sha256 " + ficha.get("provenance_sha256", ""), "Falta el comprobante local.")
    if clave == "own":
        exige(re.fullmatch("sha256 [0-9a-f]{64}", ficha["evidence"]), "Falta evidencia de autoría propia.")
        exige(not ficha["source"] or enlace_publico(ficha["source"]), "Origen propio inválido.")
    elif not (clave == "CC0-1.0" and ficha["id"].startswith("mint:") and
              ficha["download"] == COPIAS + ficha["id"][5:] + ".glb" and
              re.fullmatch("[a-f0-9]{64}", ficha.get("provenance_sha256", ""))):
        nombre = ficha["reviewed_by"]
        exige(isinstance(nombre, str) and nombre.isprintable() and 2 <= len(nombre.strip()) <= 80,
              "Falta --confirmado-por de la persona que comprobó el permiso de este archivo.")
    return color


def archiva(a, datos, ficha, prueba=None):
    medidas, fallas, avisos = mide_glb(datos)
    exige(not fallas, "No sirve para Roblox · " + ", ".join(fallas))
    if prueba:
        ficha["provenance_sha256"] = huella(prueba)
    color = permiso(ficha)
    ficha = dict(schema=1, name=a.como, **ficha, sha256=huella(datos), bytes=len(datos), **medidas, warnings=avisos,
                 retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    ficha["credit"] = credito(ficha)
    exige(len(ficha["credit"]) <= 600, "El crédito excede el espacio del kit.")
    ficha["receipt"] = sello(ficha)
    destino = a.carpeta / a.como
    exige(not local(destino).exists(), "Ese alias ya existe.")
    destino.mkdir(mode=0o700, parents=True)
    if prueba:
        guarda(destino / "evidencia.bin", prueba)
    guarda(destino / "modelo.glb", datos)
    guarda(destino / "ficha.json", ficha)
    if getattr(a, "quiet", False):
        return
    print(f'{color} · {a.como} · {ficha["title"]} · {ficha["author"]} · {ficha["license"]} · '
          f'{ficha["triangles"]} triángulos · {" × ".join(f"{x:g}" for x in ficha["size_m"])} m')
    for aviso in avisos:
        print("  aviso ·", aviso)


def verifica_mint(meta, datos, fila):
    exige(meta.get("slug") == fila["slug"] and licencia(meta.get("license")) == "CC0-1.0",
          "No hay licencia CC0 inequívoca para esta versión de Mint.")
    exige(meta.get("bytes", len(datos)) == len(datos) and meta.get("sha256", huella(datos)) == huella(datos),
          "El modelo no coincide con su documentación.")
    medidas, fallas, _ = mide_glb(datos)
    exige(not fallas and medidas["triangles"] == fila["triangulos"] and all(
        abs(x - y) <= max(.0006, .02 * max(fila["medidas_m"])) for x, y in zip(medidas["size_m"], fila["medidas_m"])),
          "El modelo no coincide con la geometría del catálogo fijado.")


def cmd_traer(a, *, root=None, offline=False, indice=None):
    alias(a.como, a.carpeta)
    slug = a.id.removeprefix("mint:")
    indice = catalogo(root=root, offline=offline) if indice is None else indice
    fila = indice.get(slug)
    exige(a.id.startswith("mint:") and fila and re.fullmatch("[a-zA-Z0-9_-]+", slug),
          "Solo puedo descargar una referencia válida de Mint.")
    cache = Path(root or ".") / RAIZ / "mint" / LISTA_SHA[:12] / slug
    doc, archivo, sello_local = (local(cache / n) for n in ("aviso.json", "modelo.glb", "recibo.json"))
    if sello_local.exists():
        raw, datos = lee_archivo(doc, 1_000_000), lee_archivo(archivo, MAX_GLB)
        exige(json.loads(lee_archivo(sello_local, 1024)) == [huella(raw), huella(datos)],
              "La caché del modelo cambió. Revisa su origen antes de descargar de nuevo.")
    else:
        exige(not offline, "No hay copia local del modelo en la caché.")
        raw = bajar(COPIAS + slug + ".json", 1_000_000, root=root)
        meta = json.loads(raw)
        exige(meta.get("slug") == slug and licencia(meta.get("license")) == "CC0-1.0"
              and semaforo("CC0-1.0", meta.get("name") or fila["titulo"])[0] == "verde",
              "El modelo de Mint se ha apartado por licencia o identidad.")
        datos = bajar(COPIAS + slug + ".glb", MAX_GLB, root=root)
    meta = json.loads(raw)
    verifica_mint(meta, datos, fila)
    if not sello_local.exists():
        guarda(doc, raw)
        guarda(archivo, datos)
        guarda(sello_local, [huella(raw), huella(datos)])
    archiva(a, datos, dict(id=a.id, title=meta.get("name") or fila["titulo"], about=fila["titulo"],
                           author=meta.get("madeBy") or fila["autor"], license="CC0-1.0",
                           source=meta.get("pageUrl") or fila["fuente"], evidence=CC0_TEXTO,
                           download=COPIAS + slug + ".glb", change="ninguno", reviewed_by=""), raw)


def cmd_registrar(a):
    alias(a.como, a.carpeta)
    datos = lee_archivo(a.archivo, MAX_GLB)
    clave = licencia(a.licencia or "")
    base = dict(id=a.id or "local:" + a.como, title=a.titulo or a.como, about=a.para or a.titulo or a.como,
                author=a.autor or "", license=clave, source=a.fuente or "", evidence=a.prueba or "",
                download="", change=a.cambios, reviewed_by=a.confirmado_por or "")
    prueba = None
    if a.id and a.id.startswith("mint:"):
        fila = catalogo().get(a.id[5:])
        exige(fila and clave == "CC0-1.0" and a.fuente, "Para un GLB manual verifica su origen y su licencia.")
        verifica_mint({"license": clave, "slug": fila["slug"]}, datos, fila)
    elif m := re.fullmatch(r"https://sketchfab\.com/3d-models/(?:[\w-]*-)?([0-9a-f]{32})/?", base["source"]):
        prueba = bajar(SKETCHFAB + "models/" + m[1], 2_000_000)
        ficha = json.loads(prueba)
        real = licencia((ficha.get("license") or {}).get("label", ""))
        exige(ficha.get("uid") == m[1] and real in ENLACES and (not a.licencia or clave == real)
              and (not a.prueba or a.prueba == ENLACES[real]), "La licencia de Sketchfab no está confirmada.")
        base.update(id="sketchfab:" + m[1], title=ficha["name"], about=a.para or ficha["name"], license=real,
                    author=(ficha.get("user") or {}).get("displayName", ""), evidence=ENLACES[real])
    elif clave in {"MIT", "AI", "contract"}:
        exige(a.prueba and not a.prueba.startswith("https://"), "Indica un archivo de evidencia con --prueba.")
        prueba = lee_archivo(Path(a.prueba), 16_384 if clave == "MIT" else 2_000_000)
        base["evidence"] = "sha256 " + huella(prueba)
        if clave == "MIT":
            base["notice"] = prueba.decode("utf-8-sig")
    elif clave == "own":
        exige(a.prueba, "Indica el archivo de trabajo propio con --prueba.")
        base["evidence"] = "sha256 " + huella(lee_archivo(Path(a.prueba), 64 * 1024**2))
    archiva(a, datos, base, prueba)


def fichas(carpeta, *, aliases=None):
    """Todas las fichas con sus fallas. Es el candado del kit."""
    salida = {}
    for ruta in sorted(local(carpeta).glob("*/ficha.json")):
        nombre, fallas = ruta.parent.name, []
        if aliases is not None and nombre not in aliases:
            continue
        try:
            f = json.loads(lee_archivo(ruta, 256_000))
            if f.get("receipt") != sello(f) or f["name"] != nombre:
                fallas.append("la ficha cambió después de guardarse")
            color = permiso(f)
            prueba = b""
            if f.get("provenance_sha256"):
                prueba = lee_archivo(ruta.parent / "evidencia.bin", 64 * 1024**2)
                exige(huella(prueba) == f["provenance_sha256"], "El comprobante ha cambiado.")
            datos = lee_archivo(ruta.parent / "modelo.glb", MAX_GLB)
            if huella(datos) != f["sha256"]:
                fallas.append("el archivo no es el que se revisó")
            else:
                fallas += mide_glb(datos)[1]
            if f["license"] == "CC0-1.0" and not f["reviewed_by"]:
                meta = json.loads(prueba)
                exige(meta["slug"] == f["id"][5:] and licencia(meta["license"]) == "CC0-1.0",
                      "La evidencia guardada no corresponde al modelo.")
            exige(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", nombre), "Alias inválido.")
        except (OSError, KeyError, ValueError, TypeError, AttributeError, RecursionError, IndexError, OverflowError, struct.error) as exc:
            f, color = dict(name=nombre), "rojo"
            fallas.append("ficha incompleta · " + str(exc)[:120])
        salida[nombre] = (f, color, fallas)
    return salida


def aprobadas(carpeta, aliases=None):
    todas = fichas(carpeta, aliases=aliases)
    if aliases is not None:
        exige(len(aliases) == len(todas) and set(aliases) == todas.keys(), "Falta un alias o hay alias repetidos.")
    exige(todas, "Todavía no hay modelos en " + str(carpeta))
    malas = [f"{n} · {', '.join(fallas)}" for n, (_, _, fallas) in todas.items() if fallas]
    exige(not malas, "No armo nada hasta corregir esto\n  " + "\n  ".join(malas))
    exige(1 <= len(todas) <= MAX_MODELOS and len({identificador(k) for k in todas}) == len(todas),
          "Utiliza entre 1 y 64 alias que no se confundan.")
    return {n: f for n, (f, _, _) in todas.items()}


def cmd_revisar(a):
    todas = fichas(a.carpeta)
    for n, (f, color, fallas) in todas.items():
        print(f'{"FALLA" if fallas else color:8} {n} · {f.get("license", "?")} · {f.get("author", "?")}'
              + "".join("\n         " + x for x in fallas))
    malas = sum(bool(x[2]) for x in todas.values())
    print(f"Revisados {len(todas)} · con falla {malas}")
    if malas or not todas:
        raise SystemExit(1)


# --- Comparar ----------------------------------------------------------------------------------

def de_piezas(modelo):
    """Convierte las piezas del harness en triángulos."""
    caras = []
    for p in modelo["parts"]:
        sx, sy, sz = p["size"]
        if p["shape"] == "block":
            v = [((i & 1) - .5, (i >> 1 & 1) - .5, (i >> 2 & 1) - .5) for i in range(8)]
            quads = ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))
        elif p["shape"] == "wedge":
            v = [(x, y, z) for y, z in ((-.5, -.5), (-.5, .5), (.5, .5)) for x in (-.5, .5)]
            quads = [(0, 1, 3, 2), (2, 3, 5, 4), (1, 0, 4, 5), (0, 2, 4, 4), (1, 5, 3, 3)]
        elif p["shape"] == "ball":
            v = [(.5 * math.sin(math.pi * i / 10) * math.cos(math.tau * j / 16), .5 * math.cos(math.pi * i / 10),
                  .5 * math.sin(math.pi * i / 10) * math.sin(math.tau * j / 16)) for i in range(11) for j in range(16)]
            quads = [(i * 16 + j, i * 16 + (j + 1) % 16, (i + 1) * 16 + (j + 1) % 16, (i + 1) * 16 + j)
                     for i in range(10) for j in range(16)]
        else:
            v = [(.5 * math.cos(math.tau * j / 24), y, .5 * math.sin(math.tau * j / 24)) for y in (-.5, .5) for j in range(24)]
            quads = [(j, j + 24, (j + 1) % 24 + 24, (j + 1) % 24) for j in range(24)]
            quads += [(base, base + j, base + j + 1, base + j + 1) for base in (0, 24) for j in range(1, 23)]
        ax, ay, az = (math.radians(x) for x in p.get("rotate", (0, 0, 0)))
        rgb = tuple(bytes.fromhex(p["color"][1:]))
        listos = []
        for x, y, z in v:
            x, y, z = x * sx, y * sy, z * sz
            y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
            x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
            x, y = x * math.cos(az) - y * math.sin(az), x * math.sin(az) + y * math.cos(az)
            listos.append((x + p["at"][0], y + p["at"][1], z + p["at"][2]))
        for i, j, k, m in quads:
            caras.append((listos[i], listos[j], listos[k], rgb))
            if k != m:
                caras.append((listos[i], listos[k], listos[m], rgb))
    return caras


def abre_modelo(texto):
    ruta, _, nombre = texto.partition("#")
    ruta = Path(ruta)
    exige(ruta.is_file(), "No encuentro " + str(ruta))
    if ruta.suffix.lower() == ".json":
        datos = json.loads(lee_archivo(ruta, LIMITE_XML))
        modelos = datos.get("models", [datos]) if isinstance(datos, dict) else datos
        elegido = [m for m in modelos if not nombre or m.get("id") == nombre]
        exige(len(elegido) == 1, "Indica cuál modelo con archivo.json#Nombre.")
        return de_piezas(elegido[0])
    return triangulos(*abre_glb(lee_archivo(ruta, MAX_GLB)), color=True)[0]


def acomoda(caras):
    """Centro en X y Z, base en Y=0 y altura del lado mayor igual a uno."""
    (x0, y0, z0), (x1, y1, z1) = caja(caras)
    lado = max(x1 - x0, y1 - y0, z1 - z0)
    exige(lado > 0, "El modelo no tiene volumen.")
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    return ([(*(((x - cx) / lado, (y - y0) / lado, (z - cz) / lado) for x, y, z in t[:3]), t[3]) for t in caras],
            [(x1 - x0) / lado, (y1 - y0) / lado, (z1 - z0) / lado])


def silueta(caras, h, v, n):
    """Máscara de n × n filas. El eje h va de -0.5 a 0.5 y el v de 0 a 1 o centrado."""
    margen, filas = n * .04, [bytearray(n) for _ in range(n)]
    util = n - 2 * margen
    for t in caras:
        pts = [(margen + (p[h] + .5) * util, margen + (p[v] if v == 1 else p[v] + .5) * util) for p in t[:3]]
        for x, y in pts:
            filas[min(n - 1, max(0, int(y)))][min(n - 1, max(0, int(x)))] = 1
        for fila in range(max(0, math.ceil(min(p[1] for p in pts) - .5)), min(n - 1, math.floor(max(p[1] for p in pts) - .5)) + 1):
            y, cruces = fila + .5, []
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                if (ya <= y) != (yb <= y):
                    cruces.append(xa + (y - ya) * (xb - xa) / (yb - ya))
            if len(cruces) == 2:
                a, b = max(0, math.ceil(min(cruces) - .5)), min(n - 1, math.floor(max(cruces) - .5))
                if a <= b:
                    filas[fila][a:b + 1] = b"\1" * (b - a + 1)
    return filas


def espejo(m):
    return [bytearray(reversed(f)) for f in m]


def gira(m):
    return [bytearray(f) for f in reversed(list(zip(*m)))]


def parecido(a, b):
    y = o = 0
    for fa, fb in zip(a, b):
        ia, ib = int.from_bytes(fa, "big"), int.from_bytes(fb, "big")
        y += (ia & ib).bit_count()
        o += (ia | ib).bit_count()
    return y / o if o else 0


def compara(original, copia, n=192):
    (a, prop_a), (b, prop_b) = acomoda(original), acomoda(copia)
    va = [silueta(a, 0, 1, n), silueta(a, 2, 1, n), silueta(a, 0, 2, n)]
    frente, lado, techo = silueta(b, 0, 1, n), silueta(b, 2, 1, n), silueta(b, 0, 2, n)
    mejor = None
    for giro in range(4):
        iou = [parecido(x, y) for x, y in zip(va, (frente, lado, techo))]
        if mejor is None or min(iou) > min(mejor[1]) + 1e-9:
            mejor = (giro * 90, iou, (frente, lado, techo), prop_b if giro % 2 == 0 else prop_b[::-1])
        frente, lado, techo = lado, espejo(frente), gira(techo)
    giro, iou, vb, prop = mejor
    desvio = max(abs(x - y) for x, y in zip(prop_a, prop))
    return dict(frente=iou[0], lado=iou[1], arriba=iou[2], minimo=min(iou), proporcion=desvio, giro=giro), a, b, va, vb


def dibuja(caras, giro, n):
    """Vista de tres cuartos con sombreado plano."""
    g = math.radians(giro + 35)
    luz = (-.35, .8, .49)
    lienzo, fondo = bytearray(b"\xf4\xf4\xf2" * n * n), [-9e9] * (n * n)
    caras2 = []
    for t in caras:
        pts = []
        for x, y, z in t[:3]:
            x, z = x * math.cos(g) + z * math.sin(g), -x * math.sin(g) + z * math.cos(g)
            y -= .5
            y, z = y * .9 - z * .436, y * .436 + z * .9
            pts.append((x, y, z))
        caras2.append((pts, t[3] or (200, 200, 200)))
    ancho = max(max(abs(p[0]), abs(p[1])) for pts, _ in caras2 for p in pts) * 2.15
    for pts, rgb in caras2:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts
        nx, ny, nz = ((by - ay) * (cz - az) - (bz - az) * (cy - ay), (bz - az) * (cx - ax) - (bx - ax) * (cz - az),
                      (bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
        largo = math.sqrt(nx * nx + ny * ny + nz * nz)
        if not largo:
            continue
        signo = 1 if nz >= 0 else -1
        brillo = .55 + .5 * max(0, signo * (nx * luz[0] + ny * luz[1] + nz * luz[2]) / largo)
        color = bytes(min(255, int(c * brillo)) for c in rgb)
        q = [(n * (.5 + x / ancho), n * (.5 - y / ancho), z) for x, y, z in pts]
        det = (q[1][1] - q[2][1]) * (q[0][0] - q[2][0]) + (q[2][0] - q[1][0]) * (q[0][1] - q[2][1])
        if abs(det) < 1e-9:
            continue
        for y in range(max(0, int(min(p[1] for p in q))), min(n - 1, int(max(p[1] for p in q))) + 1):
            for x in range(max(0, int(min(p[0] for p in q))), min(n - 1, int(max(p[0] for p in q))) + 1):
                u = ((q[1][1] - q[2][1]) * (x + .5 - q[2][0]) + (q[2][0] - q[1][0]) * (y + .5 - q[2][1])) / det
                w = ((q[2][1] - q[0][1]) * (x + .5 - q[2][0]) + (q[0][0] - q[2][0]) * (y + .5 - q[2][1])) / det
                if u < 0 or w < 0 or u + w > 1:
                    continue
                z, i = u * q[0][2] + w * q[1][2] + (1 - u - w) * q[2][2], y * n + x
                if z > fondo[i]:
                    fondo[i] = z
                    lienzo[i * 3:i * 3 + 3] = color
    return lienzo


def hoja(a, b, va, vb, giro):
    """Original, copia y las tres siluetas. Verde coincide, rojo falta y azul sobra."""
    n = len(va[0])
    # Misma rotación en la vista de tres cuartos y en las máscaras.
    cuadros = [dibuja(a, 0, n), dibuja(b, giro, n)]
    for ma, mb, arriba in zip(va, vb, (False, False, True)):
        tela = bytearray()
        for fila in range(n):
            k = fila if arriba else n - 1 - fila
            for x, y in zip(ma[k], mb[k]):
                tela += b"\x5a\xb0\x6e" if x and y else b"\xd9\x4c\x4c" if x else b"\x4c\x7c\xd9" if y else b"\xf4\xf4\xf2"
        cuadros.append(tela)
    filas = b"".join(b"\0" + b"".join(bytes(c[f * n * 3:(f + 1) * n * 3]) for c in cuadros) for f in range(n))

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    return (b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", n * len(cuadros), n, 8, 2, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(filas, 9)) + bloque(b"IEND", b""))


def cmd_comparar(a):
    r, ma, mb, va, vb = compara(abre_modelo(a.original), abre_modelo(a.copia))
    pasa = r["minimo"] >= a.minimo and r["proporcion"] <= .05
    if a.json:
        print(json.dumps(dict(r, pasa=pasa), ensure_ascii=False))
    else:
        print(f'{"PASA" if pasa else "NO PASA"} · frente {r["frente"]:.2f} · lado {r["lado"]:.2f} · arriba {r["arriba"]:.2f} · '
              f'proporciones a {r["proporcion"]:.1%} · mínimo pedido {a.minimo:.2f}'
              + (f' · la copia está girada {r["giro"]}°' if r["giro"] else ""))
    if a.imagen:
        guarda(a.imagen, hoja(ma, mb, va, vb, r["giro"]))
    if not pasa:
        raise SystemExit(1)


# --- Lote y kit --------------------------------------------------------------------------------

PASOS = """# Importar los modelos en Studio

1. Abre una copia de prueba y selecciona **File > Import**.
2. Selecciona los archivos GLB y desactiva **Upload to Roblox** para probar el diseño localmente.
3. Para crear un kit con ID persistentes, revisa cada recurso, sus permisos y el propietario de destino. Solo con tu autorización habilita la subida. Evita volver a subir recursos ya importados.
4. Selecciona los modelos en Explorer, agrúpalos y usa **Save to File**. Guarda el grupo como XML en una carpeta de trabajo fuera del lote, por ejemplo .agent-team/modelos32/studio.rbxmx.
5. Comprueba los ID de mallas y texturas del kit antes de aprobar el plan. Los nombres y las medidas no certifican la identidad del recurso.

Archivos ({n}) · {nombres}
"""


def creditos(modelos):
    lineas = ["# Créditos de los modelos 3D", ""]
    for n, f in modelos.items():
        lineas.append(f'- {n}. {f["credit"]}{" (crédito obligatorio)" if f["license"].startswith("CC-BY") else ""}')
        if f["license"] == "MIT":
            lineas.extend(["", *("    " + x for x in f["notice"].splitlines()), ""])
    return "\n".join(lineas) + "\n"


def con_nombre(datos, nombre):
    """Copia del GLB con el nombre del juego arriba de todo. La geometría queda igual."""
    doc, binario = abre_glb(datos)
    escena = doc.setdefault("scenes", [{}])[doc.get("scene", 0)]
    doc.setdefault("nodes", []).append(dict(name=nombre, children=escena.get("nodes", [])))
    escena.update(name=nombre, nodes=[len(doc["nodes"]) - 1])
    texto = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    texto += b" " * (-len(texto) % 4)
    binario += bytes(-len(binario) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(texto) + len(binario), len(texto), b"JSON") + texto
            + struct.pack("<I4s", len(binario), b"BIN\0") + binario)


def preparar_mint(solicitudes, *, root=None, biblioteca=None, salida=None, offline=False):
    """Una copia verificable por modelo para todos los clientes, sin búsquedas por diseño."""
    root = Path(root or ".").resolve()
    carpeta = local(biblioteca or root / RAIZ / "library")
    exige(isinstance(solicitudes, dict) and 1 <= len(solicitudes) <= MAX_MODELOS
          and all(isinstance(k, str) and isinstance(v, str) for k, v in solicitudes.items())
          and len(set(map(identificador, solicitudes))) == len(solicitudes), "Selecciona de 1 a 64 alias distintos.")
    existentes = fichas(carpeta, aliases=solicitudes)
    fallos, listos, omitidos = {}, {}, set()
    indice = None
    for n, clave in solicitudes.items():
        try:
            if n in existentes:
                ficha, _, errores = existentes[n]
                exige(not errores and ficha["id"] == clave, "El alias no coincide con la ficha revisada.")
            else:
                exige(clave.startswith("mint:") and clave not in omitidos, "No hay una ficha local válida.")
                if indice is None:
                    indice = catalogo(root=root, offline=offline)
                cmd_traer(argparse.Namespace(como=n, carpeta=carpeta, id=clave, quiet=True), root=root,
                          offline=offline, indice=indice)
                ficha, _, errores = fichas(carpeta, aliases=[n])[n]
                exige(not errores, "No se pudo validar la ficha creada.")
            listos[n] = ficha
        except (ValueError, OSError, IndexError, AttributeError, KeyError, TypeError, struct.error,
                OverflowError, RecursionError) as exc:
            if isinstance(exc, SinConexion):
                offline = True
            omitidos.add(clave)
            fallos[n] = str(exc)[:180] if isinstance(exc, Problema) else "Modelo no disponible."
    lote = None
    if listos:
        nombre = sello({n: f["receipt"] for n, f in listos.items()})[:20]
        lote = local(salida or root / RAIZ / "lote" / nombre)
        escribe_lote(carpeta, lote, listos)
    return dict(ready=list(listos), pending=list(fallos), reasons=fallos, batch=str(lote) if lote else None)


def escribe_lote(carpeta, salida, buenas):
    nuevo = not local(salida).exists() or not any(salida.iterdir())
    destino = {n + ".glb" for n in buenas} | {"IMPORTAR.md", "CREDITOS.md"}
    exige(nuevo or {p.name for p in salida.iterdir()} == destino, "Usa un destino vacío para el lote.")
    for n, f in buenas.items():
        datos = lee_archivo(carpeta / n / "modelo.glb", MAX_GLB)
        exige(huella(datos) == f["sha256"], "El modelo cambió antes de exportarlo.")
        glb = con_nombre(datos, n)
        ruta = salida / (n + ".glb")
        if nuevo:
            guarda(ruta, glb)
        else:
            exige(lee_archivo(ruta, MAX_GLB * 2) == glb, "El lote anterior cambió. Elige otra carpeta.")
    guarda(salida / "IMPORTAR.md", PASOS.format(n=len(buenas), nombres=", ".join(n + ".glb" for n in buenas)))
    guarda(salida / "CREDITOS.md", creditos(buenas))


def cmd_lote(a):
    buenas = aprobadas(a.carpeta)
    escribe_lote(a.carpeta, a.salida, buenas)
    print(f"Lote listo en {a.salida} · modelos {len(buenas)} · sigue IMPORTAR.md")


def propiedad(item, *nombres):
    caja_xml = item.find("Properties")
    return next((p for p in (caja_xml if caja_xml is not None else ()) if p.get("name") in nombres), None)


def nombre_de(item):
    p = propiedad(item, "Name")
    return (p.text or "") if p is not None else ""


def numero_xml(nodo, *claves):
    return [float(nodo.findtext(k)) for k in claves]


def activos(item):
    mallas, texturas = [], []
    for sub in item.iter("Item"):
        for p in sub.find("Properties") if sub.find("Properties") is not None else ():
            texto = "".join(p.itertext()).strip()
            if p.tag not in ("Content", "ContentId") or not texto:
                continue
            m = re.fullmatch(r"(?:rbxassetid://|https?://www\.roblox\.com/asset/?\?id=)([1-9]\d{0,19})", texto)
            exige(m, f"{nombre_de(item)} apunta a algo que no es un recurso de Roblox · {texto[:60]}")
            exige(int(m[1]) < 2**63, "ID de recurso inválido.")
            (mallas if p.get("name") in {"MeshId", "MeshContent"} else texturas).append(int(m[1]))
    return sorted(set(mallas)), sorted(set(texturas))


def medidas(item):
    puntos = []
    for sub in item.iter("Item"):
        if sub.get("class") not in ("MeshPart", "Part"):
            continue
        talla, marco = propiedad(sub, "size", "Size"), propiedad(sub, "CFrame")
        exige(talla is not None and marco is not None, "A una malla le falta tamaño o posición.")
        s = numero_xml(talla, "X", "Y", "Z")
        t = numero_xml(marco, "X", "Y", "Z")
        r = numero_xml(marco, "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")
        medio = [sum(abs(r[f * 3 + c]) * s[c] / 2 for c in range(3)) for f in range(3)]
        puntos += [[t[k] - medio[k] for k in range(3)], [t[k] + medio[k] for k in range(3)]]
    exige(puntos, "No hay mallas dentro de " + nombre_de(item))
    return [max(p[k] for p in puntos) - min(p[k] for p in puntos) for k in range(3)]


def corta(texto):
    """Descripción que lee quien planea el juego. Sin símbolos raros ni frases largas."""
    return " ".join(re.sub(r"[^\w ,.()&'+-]+", " ", texto).split())[:80].strip() or "modelo"


def limpia(item, nombre):
    """Quita huesos, animadores y otros extras de la importación. El código no se limpia, se rechaza."""
    codigo = {x.get("class") for x in item.iter("Item") if "Script" in x.get("class", "")}
    exige(not codigo and not any(x.tag == "ProtectedString" for x in item.iter()),
          f"{nombre} trae código ({', '.join(sorted(codigo)) or 'oculto'}). Un modelo de adorno no lleva eso.")
    quitadas = []
    for padre in list(item.iter("Item")):
        for hijo in padre.findall("Item"):
            if hijo.get("class") not in CLASES:
                padre.remove(hijo)
                quitadas.append(hijo.get("class"))
    return quitadas


def construir_kit(archivo, aliases, *, root, salida):
    """Construye un kit únicamente con los alias que seleccionó el proyecto."""
    return cmd_kit(argparse.Namespace(archivo=Path(archivo), carpeta=Path(root)/RAIZ/"library",
                                      salida=Path(salida), quiet=True), aliases=aliases)


def cmd_kit(a, *, aliases=None):
    buenas = aprobadas(a.carpeta, aliases)
    datos = lee_archivo(a.archivo, LIMITE_XML)
    datos.decode("utf-8-sig")
    exige(not datos.startswith(b"<roblox!"), "Ese archivo es .rbxm. Guárdalo otra vez en Studio como .rbxmx.")
    exige(b"\0" not in datos and b"<!DOCTYPE" not in datos and b"<!ENTITY" not in datos, "Archivo de Studio inválido.")
    try:
        raiz = ET.fromstring(datos)
    except ET.ParseError as exc:
        raise Problema("Ese archivo no es un .rbxmx de Studio.") from exc
    exige(raiz.tag == "roblox", "Ese archivo no es un .rbxmx de Studio.")
    exige(sum(1 for _ in raiz.iter("Item")) <= 4096, "El lote excede 4,096 elementos.")
    exige(not any("Script" in p.get("class", "") or p.tag == "ProtectedString"
                  or p.get("name") in ("Source", "LinkedSource") for p in raiz.iter()), "El lote no admite código.")
    niveles, por_nombre = [(x, 0) for x in raiz.findall("Item")], {}
    for item, nivel in niveles:  # la lista crece mientras se recorre, así salen primero los de arriba
        niveles += [(x, nivel + 1) for x in item.findall("Item")]
        if item.get("class") in ("Model", "MeshPart", "Folder"):
            por_nombre.setdefault(identificador(nombre_de(item)), []).append((nivel, item))
    carpeta = ET.Element("Item", {"class": "Folder", "referent": "KIT"})
    ET.SubElement(ET.SubElement(carpeta, "Properties"), "string", {"name": "Name"}).text = "HarnessKit"
    registro, faltan = {}, []
    for n, f in buenas.items():
        iguales = por_nombre.get(identificador(n), [])
        if not iguales:
            faltan.append(n)
            continue
        exige(len([1 for nivel, _ in iguales if nivel == iguales[0][0]]) == 1, f"Hay dos modelos llamados {n}. Borra el viejo.")
        item = iguales[0][1]
        extras = limpia(item, n)
        if extras and not getattr(a, "quiet", False):
            print(f"  aviso · quité de {n} {', '.join(sorted(set(extras)))}")
        mallas, texturas = activos(item)
        exige(mallas, f"{n} no tiene MeshId. Impórtalo en Studio antes de guardarlo.")
        real, ideal = medidas(item), f["size_m"]
        exige(all(math.isfinite(x) and x > 0 for x in real), "Dimensiones del lote inválidas.")
        glb = lee_archivo(a.carpeta / n / "modelo.glb", MAX_GLB)
        exige(huella(glb) == f["sha256"], "Cambió el GLB antes de crear el kit.")
        doc, binario = abre_glb(glb)
        bajo, alto = caja_de_studio(doc, binario)
        suelo = caja(triangulos(doc, binario)[0])[0][1]
        # Studio puede traer una malla por pieza o todas unidas. Se queda la que mejor encaja.
        opciones = []
        for medida, hueco in (([y - x for x, y in zip(bajo, alto)], suelo - bajo[1]), (ideal, 0)):
            lado = max(real) / max(medida)
            desvio = min(max(abs(x / lado - y) for x, y in zip(real, orden)) for orden in (medida, medida[::-1]))
            opciones.append((desvio / max(medida), max(medida), max(0, hueco)))
        desvio, extremo, hueco = min(opciones)
        exige(desvio <= .06, f"{n} no tiene las proporciones del archivo revisado. ¿Se importó otro?")
        if item.get("class") != "Model":
            sobre = ET.Element("Item", {"class": "Model", "referent": "KIT-" + n})
            ET.SubElement(ET.SubElement(sobre, "Properties"), "string", {"name": "Name"}).text = n
            sobre.append(item)
            item = sobre
        propiedad(item, "Name").text = n
        carpeta.append(item)
        extent = round(extremo * METRO, 4)
        size = [round(x * extent / max(real), 4) for x in real]
        exige(.1 <= extent <= 2048 and min(size) >= .01, "El modelo no cabe en los límites del kit.")
        registro[n] = dict(about=corta(f["about"]), size=size,
                           extent=extent, gap=round(hueco * METRO, 4),
                           parts=sum(x.get("class") == "MeshPart" for x in item.iter("Item")), triangles=f["triangles"],
                           meshes=mallas, textures=texturas, glb_sha256=f["sha256"],
                           **{k: f[k] for k in ("id", "provenance_sha256", "notice", "download") if f.get(k)},
                           **{k: f[k] for k in ("title", "author", "license", "source", "evidence", "change", "credit",
                                                "reviewed_by", "retrieved")})
    exige(not faltan, "En el archivo de Studio no están " + ", ".join(faltan))
    nuevo = ET.Element("roblox", raiz.attrib)
    nuevo.append(carpeta)
    nuevo.extend(raiz.findall("SharedStrings"))
    xml = ET.tostring(nuevo, encoding="utf-8")
    record = dict(schema=1, tool="modelos-3d-con-permiso " + VERSION, file="kit.rbxmx",
                  sha256=huella(xml), models=registro)
    exige(all(0 <= x["gap"] < x["size"][1] and x["triangles"] <= x["parts"] * MAX_TRIANGULOS
              for x in registro.values()), "Revisa la altura de colocación y los triángulos por malla.")
    exige(len(xml) <= LIMITE_XML and len(json.dumps(record, indent=2).encode()) <= LIMITE_XML,
          "El kit excede 16 MiB. Divide el lote.")
    exige(sum(1 for _ in nuevo.iter("Item")) <= 4096, "El kit excede 4,096 elementos.")
    guarda(a.salida / "kit.rbxmx", xml)
    guarda(a.salida / "kit.json", record)
    guarda(a.salida / "CREDITOS.md", creditos(buenas))
    if getattr(a, "quiet", False):
        return record
    print(f"Kit listo en {a.salida} · modelos {len(registro)}")
    for n, r in registro.items():
        print(f'  {n} · {" × ".join(f"{x:g}" for x in r["size"])} studs · {r["triangles"]} triángulos · {r["license"]}')

    return record


# --- Entrada -----------------------------------------------------------------------------------

def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--carpeta", type=Path, default=RAIZ / "library", help="Dónde guardar modelos y fichas.")
    sub = cli.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("buscar", help="Buscar un objeto, en inglés y con una o dos palabras.")
    p.add_argument("palabras", nargs="+")
    p.add_argument("--estilo", choices=("low-poly", "realista"))
    p.add_argument("--max", type=int, default=6)
    p.add_argument("--max-triangulos", type=int, default=MAX_TRIANGULOS)
    p.add_argument("--sketchfab", action="store_true", help="Buscar también en Sketchfab, solo CC0 y CC BY.")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_buscar)
    p = sub.add_parser("traer", help="Bajar un modelo mint:NOMBRE con su ficha.")
    p.add_argument("id")
    p.add_argument("--como", required=True, help="Nombre en el juego, por ejemplo Farola.")
    p.set_defaults(fn=cmd_traer)
    p = sub.add_parser("registrar", help="Dar de alta un GLB bajado a mano, propio o comprado.")
    p.add_argument("archivo", type=Path)
    p.add_argument("--como", required=True)
    p.add_argument("--id")
    p.add_argument("--titulo")
    p.add_argument("--para", help="Qué es, en pocas palabras, para quien planea el juego.")
    p.add_argument("--autor")
    p.add_argument("--licencia", help="CC0, CC BY 4.0, MIT, own (propio), contract (comprado) o AI.")
    p.add_argument("--fuente", help="Página del modelo.")
    p.add_argument("--prueba", help="Página de la licencia, recibo o archivo propio.")
    p.add_argument("--cambios", default="ninguno")
    p.add_argument("--confirmado-por", help="Persona que leyó el permiso. No lo llena la IA.")
    p.set_defaults(fn=cmd_registrar)
    p = sub.add_parser("revisar", help="Comprobar todas las fichas. Falla si a una le falta permiso.")
    p.set_defaults(fn=cmd_revisar)
    p = sub.add_parser("comparar", help="Medir qué tanto se parece una copia al original.")
    p.add_argument("original")
    p.add_argument("copia", help="Otro GLB o un plan.json#Nombre con piezas del harness.")
    p.add_argument("--minimo", type=float, default=.85)
    p.add_argument("--imagen", type=Path)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_comparar)
    p = sub.add_parser("lote", help="Preparar los GLB y los pasos para importarlos en Studio.")
    p.add_argument("--salida", type=Path, default=RAIZ / "lote")
    p.set_defaults(fn=cmd_lote)
    p = sub.add_parser("kit", help="Unir lo importado en Studio con sus permisos.")
    p.add_argument("archivo", type=Path)
    p.add_argument("--salida", type=Path, default=RAIZ / "kit")
    p.set_defaults(fn=cmd_kit)
    a = cli.parse_args(argv)
    try:
        a.fn(a)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError, IndexError, RecursionError, struct.error) as exc:
        print(exc if isinstance(exc, Problema) else "Datos de modelo no válidos. Revisa los archivos.", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
