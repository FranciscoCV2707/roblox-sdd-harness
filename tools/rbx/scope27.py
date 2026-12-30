"""La correspondencia con un contrato y la jugabilidad tienen evidencias distintas."""
from . import design12

NEXT = 'game create ID --design documento.md  /  game create ID --query "idea"'
LIMIT = ("La cobertura mide casos vinculados al contrato local. Excluye los objetivos inferidos "
         "de la plantilla y no verifica la experiencia del jugador ni el texto libre completo.")
NOTICES = {
    "unsupported": "No se identificó una acción jugable para esta idea. No se inició la comparación.",
    "incomplete": "Hay requisitos sin implementar o sin verificar. La comparación solo evalúa un prototipo.",
    "provisional": "La interpretación de la idea es provisional. Confirma las reglas y las pruebas pendientes.",
    "mapped": "Los casos declarados tienen correspondencia. Falta verificar el juego en Studio.",
    "unverified": "No hay una medición verificable del alcance. Vuelve a revisar el diseño.",
}
GAPS = {
    "pets": "Falta la mecánica de mascotas. Un técnico o un dron no acredita esa interacción.",
    "clicker": "Falta comprobar el ciclo de clics, recompensas y mejoras del clicker.",
    "eggs": "Falta verificar la apertura de huevos y la entrega de mascotas.",
    "trade": "Falta verificar el intercambio entre jugadores y evitar duplicar artículos.",
    "rebirth": "Falta verificar el reinicio con recompensas permanentes.",
    "requirements": "El diseño contiene condiciones pendientes o contradictorias.",
    "interpretation": "Un objetivo genérico conserva el texto pero no acredita la mecánica solicitada.",
    "omitted": "Solo se revisó el bloque de diseño. Queda pendiente el resto del documento.",
}


def missing(context, spec):
    """Una coincidencia parcial no acredita estos sistemas. Otras ideas quedan provisionales."""
    text = design12.clean(context)
    checks = {
        "pets": r"mascotas?|pets?|companions?",
        "clicker": r"clickers?|clicking simulator|clics? por segundo|incremental",
        "eggs": r"(?:abrir|abre|incubar|eclosionar|romper) (?:los )?huevos?|hatch(?:ing)? eggs?",
        "trade": r"intercambi\w* (?:con otros|entre) jugadores|player (?:to player )?trading",
        "rebirth": r"renacimientos?|rebirths?",
    }
    if "pet" in spec.get("circuits", ()):
        checks.pop("pets")
    return [key for key, pattern in checks.items() if design12.match(text, pattern)]


def coverage(mapped, pending, inferred=0):
    total = mapped + pending
    return dict(total=total, mapped=mapped, pending=pending, inferred=inferred,
                percent=100*mapped//total if total else 0)


def readiness(data=None, *, omitted=False):
    """Recrear solo cantidades, indicadores y textos locales para el CLI y el HTML."""
    data = data if isinstance(data, dict) else {}
    counts = data.get("coverage")
    counts = counts if isinstance(counts, dict) else {}
    values = [counts.get(k) for k in ("mapped", "pending", "inferred")]
    known = all(type(n) is int and 0 <= n <= 1_000_000 for n in values)
    mapped, pending, inferred = values if known else (0, 1, 0)
    provisional = data.get("provisional") is True
    reasons = data.get("unmapped")
    codes = [k for k in GAPS if isinstance(reasons, list) and k in reasons]
    if omitted and "omitted" not in codes:
        codes.append("omitted")
        pending += 1
    if not known or data.get("status") == "unverified":
        status = "unverified"
    elif data.get("unsupported") is True:
        status = "unsupported"
        mapped = 0
    elif codes or pending and not provisional:
        status = "incomplete"
    elif provisional:
        status = "provisional"
    else:
        status = "mapped" if mapped else "unverified"
    pending = max(pending, len(codes), int(status != "mapped"))
    return dict(status=status, ready=False, approved=False, provisional=provisional,
                unsupported=status == "unsupported", coverage=coverage(mapped, pending, inferred),
                pending=pending, unmapped=codes, reasons=[GAPS[k] for k in codes],
                notice=NOTICES[status], limit=LIMIT, next_step=NEXT, studio="pending")
