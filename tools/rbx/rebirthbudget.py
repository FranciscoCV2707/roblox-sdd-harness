"""Cuenta local de encargos manuales de Rebirth. No conoce ni modifica el saldo remoto."""
from pathlib import Path

from . import forgebudget as ledger, gameplan


def database(root):
    return gameplan.local(Path(root).absolute(), ".agent-team/rebirth/budget.sqlite3")


def _prompts(state):
    # Con la suscripción ya pagada todavía se pueden preparar encargos incluidos.
    state["blocked"] = state["mode"] == "off" or state["over_budget"] or not state["remaining"]["credits"]
    return state


def status(root):
    return _prompts(ledger.status(database(root)))


def configure(root, mode, credits=0, cents=0, per_cents=None):
    if mode == "paid" and (type(cents) is not int or cents <= 0):
        raise ValueError("Elige un límite de dinero positivo para paid o usa free para encargos incluidos.")
    return _prompts(ledger.configure(database(root), mode, credits, cents, 0 if mode == "off" else 1, per_cents))


def reserve(root, key, cents, included=False, allow_paid=False):
    """Cada instrucción usa una unidad local, incluso en un plan Unlimited."""
    if type(included) is not bool or type(allow_paid) is not bool or included == allow_paid:
        raise ValueError("Elige exactamente una autorización para Rebirth, --included o --allow-paid.")
    if type(cents) is not int or (included and cents != 0) or (allow_paid and cents <= 0):
        raise ValueError("Usa cero centavos para --included o un importe positivo para --allow-paid.")
    return _prompts(ledger.reserve(database(root), key, 1, cents, included=included,
                                   expected_mode="paid" if allow_paid else None))


def entry(root, key):
    return ledger.entry(database(root), key)


def reconcile(root, key, credits, cents, confirmed=False):
    if confirmed is not True:
        raise ValueError("Confirma el uso real de Rebirth antes de conciliar el encargo.")
    return _prompts(ledger.settle(database(root), key, credits, cents))


def expense(root, key, cents, confirmed=False):
    if confirmed is not True:
        raise ValueError("Confirma que la suscripción o recarga de Rebirth ya se pagó.")
    return _prompts(ledger.expense(database(root), key, cents))
