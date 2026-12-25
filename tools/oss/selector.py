# SPDX-License-Identifier: MIT
"""Recomienda proyectos abiertos de Roblox. Solo lee el catálogo y el diseño indicado."""
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

CATALOGO = Path(__file__).with_name("catalogo.json")


def normalizar(s):
    simple = unicodedata.normalize("NFKD", s.casefold()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", simple))


def leer_diseno(archivo):
    with Path(archivo).open("rb") as entrada:
        datos = entrada.read(1048577)
    if len(datos) > 1048576:
        raise ValueError("El diseño supera 1 MiB.")
    texto = datos.decode("utf-8-sig").strip()
    if not texto:
        raise ValueError("El diseño está vacío.")
    if Path(archivo).suffix.lower() in (".md", ".markdown"):
        bloques = re.findall(r"^[ \t]*(?:```|~~~)roblox[ \t]*\r?\n(.*?)^[ \t]*(?:```|~~~)[ \t]*\r?$",
                             texto, re.M | re.S | re.I)
        if len(bloques) > 1:
            raise ValueError("Elige un archivo con un solo bloque roblox.")
        if not bloques:
            if re.search(r"^[ \t]*(?:```|~~~)roblox", texto, re.M | re.I):
                raise ValueError("Revisa el cierre del bloque roblox.")
            return texto
        texto = bloques[0]
    obj = json.loads(texto)
    if not isinstance(obj, dict):
        raise ValueError("El diseño JSON debe ser un objeto.")
    campos = ("title", "name", "genre", "brief", "vision", "loop", "rules", "controls", "mechanics",
              "goals", "features", "description", "steps", "objectives", "tasks", "story")
    def frases(valor):
        if isinstance(valor, str):
            yield valor
        elif isinstance(valor, list):
            for v in valor:
                yield from frases(v)
        elif isinstance(valor, dict):
            for k, v in valor.items():
                if k not in ("id", "paths", "files", "url", "source", "dependencies", "tests"):
                    yield from frases(v)
    partes = [s for campo in campos for s in frases(obj.get(campo))]
    if not partes:
        raise ValueError("No encontré descripciones, objetivos ni mecánicas en el JSON.")
    return "\n".join(partes)


def seleccionar(catalogo, consulta="", tipo=None, solo_mit=False, limite=3):
    texto = " " + normalizar(consulta) + " "
    resultados = []
    prioridades = {"primero": 3, "según diseño": 2, "piloto": 1, "referencia": 0}
    for orden, h in enumerate(catalogo["herramientas"]):
        if tipo and tipo != h["tipo"]:
            continue
        if solo_mit and h["licencia"] != "MIT":
            continue
        claves = {normalizar(s) for s in [h["nombre"], *h["claves"]]}
        aciertos = [k for k in claves if k and " " + k + " " in texto]
        if consulta and not aciertos:
            continue
        aciertos.sort(key=lambda k: (-len(k.split()), -len(k), k))
        motivos = []
        for termino in aciertos:
            if not any(" " + termino + " " in " " + largo + " " for largo in motivos):
                motivos.append(termino)
        puntos = sum(min(3, len(k.split())) for k in motivos)
        if normalizar(h["nombre"]) in aciertos:
            puntos += 4
        resultados.append((puntos, prioridades[h["prioridad"]], -orden, {**h, "coincidencias": motivos}))
    if consulta:
        resultados.sort(reverse=True)
    return [item[-1] for item in resultados[:limite]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--query", help="Descripción de una mecánica en español o inglés.")
    modo.add_argument("--design", type=Path, help="Diseño JSON o Markdown, incluido un bloque roblox.")
    modo.add_argument("--list", action="store_true", help="Lista el catálogo completo.")
    p.add_argument("--tipo", choices=["juego", "desarrollo", "guía", "referencia"])
    p.add_argument("--solo-mit", action="store_true", help="Filtra por licencia raíz.")
    p.add_argument("--limit", type=int, help="Máximo de resultados. Por defecto 3 en búsquedas.")
    salida = p.add_mutually_exclusive_group()
    salida.add_argument("--json", action="store_true", help="Fichas con revisiones y referencias.")
    salida.add_argument("--brief", action="store_true", help="Una línea por sugerencia, máximo tres.")
    args = p.parse_args()
    if args.limit is not None and not 1 <= args.limit <= 20:
        p.error("--limit debe estar entre 1 y 20.")
    if args.query is not None and not normalizar(args.query):
        p.error("Indica al menos una palabra.")
    try:
        catalogo = json.loads(CATALOGO.read_text(encoding="utf-8"))
        consulta = leer_diseno(args.design) if args.design else args.query or ""
        limite = args.limit or (20 if args.list else 3)
        if args.brief:
            limite = min(limite, 3)
        filas = seleccionar(catalogo, consulta, args.tipo, args.solo_mit, limite)
    except (OSError, ValueError, RecursionError, KeyError) as exc:
        p.error(str(exc))
    if args.json:
        print(json.dumps({"alcance": catalogo["alcance"], "resultados": filas},
                         ensure_ascii=False, indent=2))
    elif not filas:
        print("Sin coincidencias. Prueba otro término o revisa --list.")
    elif args.brief:
        for h in filas:
            print(f"- {h['nombre']} ({h['licencia']}, {h['tipo']}, {h['prioridad']}) · "
                  f"{h['area']}. {h['integracion']} {h['repo']}/tree/{h['commit']}")
    else:
        for h in filas:
            print(f"{h['nombre']} · {h['licencia']} · {h['tipo']} · {h['prioridad']}\n"
                  f"  {h['uso']}\n  {h['integracion']}\n  Prueba sugerida → {h['prueba']}\n"
                  f"  {h['repo']}/tree/{h['commit']}\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
