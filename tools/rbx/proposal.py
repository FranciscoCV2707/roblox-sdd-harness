"""Propuestas declarativas. Solo el coordinador genera las aserciones y las líneas TAP."""
import ast
import json
import re
from pathlib import Path

from . import gameplan as gp, toolchain as tc


IDENT = r"[A-Za-z][A-Za-z0-9_]{0,31}"
MODULE = re.compile(r"src/shared/(?:" + IDENT + r"/){0,3}" + IDENT + r"\.luau")
FORBIDDEN = set(("and break do else elseif end false for function if in local nil not or repeat return "
                 "then true until while continue type export math require print warn loadstring game script "
                 "workspace getfenv setfenv shared error assert debug os io").split())
MATH = dict(min=2, max=2, floor=1, ceil=1, abs=1, round=1, clamp=3)


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _local(root, rel):
    path = Path(root).absolute()
    for part in ("", *rel.split("/")):
        path /= part
        _check(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()
               and path.resolve() == path, "Enlace no permitido · " + rel)
    _check(not path.exists() or path.is_file(), "Se esperaba un archivo · " + rel)
    return path


def _scope(root, row):
    plan = gp.read(_local(root, gp.PLAN))
    feature = next((f for f in plan["features"] if f["slug"] == row["name"]), None)
    _check(feature and feature["files"] == row["files_affected"], "La tarea no coincide con el plan.")
    ids = [key for _, key, case in gp.cases(row, feature) if case["mode"] == "luau"]
    _check(1 <= len(ids) <= 32 and all(re.fullmatch(r"RBX-[0-9]{3,6}-R[1-9][0-9]*", key)
                                       for key in ids), "Se necesitan de 1 a 32 criterios Luau del plan.")
    paths = [p for p in feature["files"] if MODULE.fullmatch(p) and gp.safe_path(p)
             and Path(p).stem.lower() != "init"]
    _check(paths, "Se requiere un módulo de cálculo de src/shared en el alcance aprobado.")
    return paths, ids


def contract(row):
    paths, ids = _scope(tc.ROOT, row)
    source = ("--!strict\nlocal M = {}\n\nfunction M.add(a: number, b: number): number\n"
              "\treturn a + b\nend\n\nreturn M\n")
    example = dict(files={paths[0]: source}, tests={ids[0]: dict(module=paths[0], fn="add", args=[1, 2], expected=3)})
    return ("Devuelve exclusivamente un objeto JSON, sin Markdown, máximo 64 KiB. "
            "Propón hasta 8 módulos completos de estas rutas: " + ", ".join(paths) +
            ". Incluye exactamente una prueba por ID: " + ", ".join(ids) +
            ". Cada módulo debe tener prueba. Sigue el formato del ejemplo, con funciones exportadas "
            "de 1 a 8 parámetros number, solo un return aritmético por función. Admite + - * / %, "
            "paréntesis, math.min/max (2 argumentos), math.clamp (3), math.floor/ceil/abs/round (1). "
            "Sin comentarios extra, imports, efectos ni acceso externo. Solo números de valor absoluto "
            "hasta 1000000000 en args y expected. Adapta al criterio este ejemplo: " +
            json.dumps(example, separators=(",", ":")))


def _number(x):
    return type(x) in (int, float) and abs(x) <= 1_000_000_000


def _expression(expr, params):
    # Léxico común de expresiones aritméticas. No se evalúa texto del proveedor.
    _check(len(expr) <= 256 and "--" not in expr and ".." not in expr
           and re.fullmatch(r"[A-Za-z0-9_., +*/%()-]+", expr), "Expresión no permitida.")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Expresión de cálculo inválida.") from exc

    def allowed(node):
        if isinstance(node, ast.Constant):
            return _number(node.value)
        if isinstance(node, ast.Name):
            return node.id in params
        if isinstance(node, ast.UnaryOp):
            return isinstance(node.op, ast.USub) and allowed(node.operand)
        if isinstance(node, ast.BinOp):
            return (isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod))
                    and allowed(node.left) and allowed(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            var = node.func.value
            return (isinstance(var, ast.Name) and var.id == "math" and not node.keywords
                    and MATH.get(node.func.attr) == len(node.args) and all(map(allowed, node.args)))
        return False

    _check(allowed(tree.body), "Solo se permiten parámetros numéricos y aritmética pura.")


def _exports(text):
    _check(isinstance(text, str) and len(text) <= 8192 and text.startswith("--!strict\n")
           and re.fullmatch(r"[\t\n -~]+", text), "Módulo Luau inválido.")
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    header = re.fullmatch(rf"local ({IDENT}) = \{{\}}", lines[1]) if len(lines) >= 6 else None
    _check(header and header[1] not in FORBIDDEN and lines[-1] == "return " + header[1]
           and (len(lines) - 3) % 3 == 0, "Usa una tabla local con funciones numéricas exportadas.")
    exports = {}
    for i in range(2, len(lines) - 1, 3):
        fn = re.fullmatch(rf"function {header[1]}\.({IDENT})\((.+)\): number", lines[i])
        _check(fn and fn[1] not in FORBIDDEN and fn[1] not in exports and lines[i+1].startswith("return ")
               and lines[i+2] == "end", "Función exportada inválida o repetida.")
        fields = [p.strip() for p in fn[2].split(",")]
        params = {p.split(":")[0] for p in fields}
        _check(1 <= len(fields) <= 8 and len(params) == len(fields) and not params & FORBIDDEN
               and all(re.fullmatch(IDENT + ": number", p) for p in fields), "Parámetros inválidos.")
        _expression(lines[i+1][7:].strip(), params)
        exports[fn[1]] = len(params)
    return exports


def _validate(root, row, data):
    paths, ids = _scope(root, row)
    _check(type(data) is dict and set(data) == {"files", "tests"}, "Se esperan files y tests.")
    files, tests = data["files"], data["tests"]
    _check(type(files) is dict and 1 <= len(files) <= 8 and files.keys() <= set(paths)
           and len({p.casefold() for p in files}) == len(files), "Módulos fuera del alcance o duplicados.")
    _check(type(tests) is dict and set(tests) == set(ids), "Cobertura Luau distinta del plan.")
    exports = {}
    for path, source in files.items():
        _local(root, path)
        exports[path] = _exports(source)
    for key in ids:
        case = tests[key]
        _check(type(case) is dict and set(case) == {"module", "fn", "args", "expected"},
               "Estructura de prueba inválida · " + key)
        module, fn, args = case["module"], case["fn"], case["args"]
        _check(type(module) is str and module in exports and type(fn) is str and type(args) is list
               and exports[module].get(fn) == len(args) and all(map(_number, args))
               and _number(case["expected"]), "Función o valores de prueba inválidos · " + key)
    _check({case["module"] for case in tests.values()} == set(files), "Hay módulos sin prueba.")
    return ids


def parse(row, text):
    _check(type(text) is str and len(text.encode()) <= 65536, "Propuesta vacía o excesiva.")

    def unique(pairs):
        result = dict(pairs)
        _check(len(result) == len(pairs), "Campo JSON duplicado.")
        return result

    try:
        data = json.loads(text, object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("JSON demasiado profundo.") from exc
    _validate(tc.ROOT, row, data)
    return data


def apply_tests(root, row, proposal):
    ids = _validate(root, row, proposal)
    config = _local(root, "rbx.json")
    script = _local(root, "tests/luau/run.luau")
    settings = gp.read(config)
    old = script.read_bytes()
    tests = settings["tests"]
    _check(isinstance(tests, list) and not set(tests).intersection(ids), "No se sustituyen pruebas previas.")
    plan = re.search(rb'(?m)^print\("1\.\.([0-9]+)"\)\r?\n?\Z', old)
    _check(plan and int(plan[1]) == len(tests), "El plan TAP previo no coincide con rbx.json.")
    added = []
    for index, key in enumerate(ids, len(tests) + 1):
        case = proposal["tests"][key]
        module = case["module"].removesuffix(".luau")
        args = ", ".join(map(str, case["args"]))
        added.extend(["", "do", f'\tlocal subject = require("../../{module}")',
                      f'\tassert(subject.{case["fn"]}({args}) == {case["expected"]}, "{key}")',
                      "end", f'print("ok {index} - {key} {case["fn"]}")'])
    tests.extend(ids)
    added.extend([f'print("1..{len(tests)}")', ""])
    content = old[:plan.start()] + "\n".join(added).encode()
    tc.write(script, content)
    try:
        tc.write(config, gp.encode(settings).encode())
    except Exception:
        tc.write(script, old)
        raise


def apply_source(root, row, proposal):
    _validate(root, row, proposal)
    for path, source in proposal["files"].items():
        tc.write(_local(root, path), source.encode())
