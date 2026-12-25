"""Tienda de apoyo opcional. Esta CLI no usa cuentas, Robux ni servicios de Roblox."""
from datetime import date
import json
import re

from . import gameplan as gp, toolchain as tc

TARGETS = ("src/server/ShopLedger.luau", "src/server/Shop.server.luau",
           "src/client/Shop.client.luau", "src/shared/ShopCatalog.luau")
CATALOG_SHA = "c198a1509f64ee850153229813c84d5be5d2ec53b54dd0d28de207132b076efd"
REPORT = "build/shop-test.json"
TAP = ["SHOP-R" + str(index) for index in range(1, 7)]


def local(rel):
    return gp.local(tc.ROOT, rel)


def source(rel):
    return local("tools/shop/" + rel.split("/")[-1]).read_bytes()


def conflicts():
    issues = []
    for file in sorted(local("src").rglob("*")):
        rel = file.relative_to(tc.ROOT).as_posix()
        path = local(rel)
        if path.is_file() and rel not in TARGETS and path.suffix.lower() in (".luau", ".lua"):
            code = path.read_text(encoding="utf-8")
            if re.search(r"\b(?:ProcessReceipt|BindReceiptHandler|PromptProductPurchase|PromptGamePassPurchase)\b", code):
                issues.append(f"Revisa el controlador de compras en {rel}.")
    return issues


def catalog_mode(raw):
    # Las únicas modificaciones permitidas son cuatro constantes, nunca expresiones.
    sample = source(TARGETS[3])
    if tc.sha(sample) != CATALOG_SHA:
        raise ValueError("El catálogo base no corresponde al de simulación.")
    if raw == sample:
        return "sandbox"
    pattern = re.escape(sample).replace(b"false", b"true", 1).replace(b"=\\ 0,", rb"=\ ([1-9][0-9]{0,15}),")
    match = re.fullmatch(pattern, raw)
    if match and len(match.groups()) == 3 and all(int(n) < 2 ** 53 for n in match.groups()):
        return "live"
    raise ValueError("Revisa el catálogo. Usa simulación sin IDs o los tres IDs de producción.")


def install():
    # El catálogo inactivo es obligatorio incluso si la plantilla se modificó localmente.
    entries = {rel: source(rel) for rel in TARGETS}
    if catalog_mode(entries[TARGETS[3]]) != "sandbox":
        raise ValueError("La plantilla debe tener las ventas desactivadas y los tres IDs a cero.")
    issues = conflicts()
    for rel in entries:
        path = local(rel)
        if not path.parent.is_dir() or path.exists():
            issues.append("Destino ocupado o inexistente · " + rel)
    if issues:
        raise ValueError(" ".join(issues))
    created = []
    try:
        for rel, content in entries.items():
            path = local(rel)
            with path.open("xb") as out:
                created.append(path)
                out.write(content)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def state():
    existing = {rel: local(rel).read_bytes() for rel in TARGETS if local(rel).is_file()}
    if existing and len(existing) != len(TARGETS):
        raise ValueError("Instalación parcial de la tienda. Restaura los cuatro archivos.")
    mode = "absent"
    if existing:
        for rel, data in existing.items():
            if rel != TARGETS[3] and data != source(rel):
                raise ValueError(f"Revisión específica necesaria para {rel}.")
        mode = catalog_mode(existing[TARGETS[3]])
    inputs = existing or {rel: source(rel) for rel in TARGETS}
    fingerprint = gp.digest({k: tc.sha(v) for k, v in {**inputs, "suite": source("test.luau")}.items()})
    return mode, fingerprint


def inspect():
    blockers, mode, digest = [], "unknown", ""
    try:
        mode, digest = state()
        blockers.extend(conflicts())
        if mode != "absent":
            evidence = gp.read(local(REPORT)) if local(REPORT).is_file() else None
            if evidence != dict(mode=mode, digest=digest, tests=TAP):
                blockers.append("Ejecuta shop test con la versión instalada.")
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        blockers.append(str(exc))
    technical = not blockers
    required = False
    sales_ready = False
    try:
        design = local(gp.PLAN)
        intent = gp.read(design) if design.exists() else {}
        required = intent.get("monetization") not in (None, False, "free", "none") or "store" in intent
        if mode == "live":
            evidence = local("compliance/shop.json")
            review = gp.read(evidence) if evidence.exists() else {}
            sales_ready = (technical and review.get("digest") == digest
                           and all(review.get(k) is True for k in
                                   ("ownership", "regional_prices", "receipts", "rejoin"))
                           and all(gp.meaningful(review.get(k), 5) for k in ("reviewer", "observations"))
                           and date.fromisoformat(review["reviewed_on"]) <= date.today())
            if not sales_ready:
                blockers.append("Falta la revisión humana de ventas para este catálogo en compliance/shop.json.")
        elif required:
            blockers.append("El plan requiere ventas. Una tienda ausente o simulada no admite un lanzamiento comercial.")
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        blockers.append("Comprueba el plan y la evidencia de ventas fechada.")
    return dict(installed=mode != "absent", mode=mode, digest=digest, ready=not blockers, blockers=blockers,
                required=required, technical=technical, sales_ready=sales_ready)


def simulate():
    mode, digest = state()
    report = local(REPORT)
    if report.exists():
        report.unlink()
    # Solo se carga el módulo puro. Ningún cliente, catálogo de venta ni API de Roblox.
    output = tc.run("lune", "run", "tools/shop/test.luau",
                    "template" if mode == "absent" else "installed", capture=True, timeout=20)
    lines = output.strip().splitlines()
    if (len(lines) != len(TAP) + 1 or lines[-1] != f"1..{len(TAP)}"
            or not all(line.startswith(f"ok {i} - ") for i, line in enumerate(lines[:-1], 1))):
        raise ValueError("La simulación de la tienda quedó incompleta.")
    if state() != (mode, digest):
        raise ValueError("Cambió la tienda durante la prueba.")
    record = dict(mode=mode, digest=digest, tests=TAP)
    tc.write(report, (json.dumps(record, indent=2) + "\n").encode())
    return output


def parser(sub):
    cmd = sub.add_parser("shop", help="Simular compras o instalar la tienda local desactivada")
    cmd.add_argument("action", choices=["inspect", "test", "install"], nargs="?", default="inspect")
    cmd.add_argument("--json", action="store_true")
    cmd.set_defaults(handler=run)


def run(args):
    if args.action == "install":
        install()
    elif args.action == "test":
        log = simulate()
        if not args.json:
            print(log, end="")
    report = inspect()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("Tienda ·", report["mode"], "· simulación local sin transacciones reales")
        for blocker in report["blockers"]:
            print(blocker)
    if ((args.action == "inspect" and not report["ready"])
            or (args.action == "test" and not report["technical"])):
        raise SystemExit(1)
