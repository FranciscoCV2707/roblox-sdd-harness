"""Registro local de RoPilot. Las Actions y las milésimas de Credit nunca se convierten entre sí."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import stat

from . import forgebudget as ledger, gameplan as gp, toolchain as tc


UNITS = ("actions", "credits")


def database(root, unit):
    if unit not in UNITS:
        raise ValueError("Elige actions o credits.")
    return gp.local(Path(root).absolute(), ".agent-team/ropilot/" + unit + ".sqlite3")


def _key(key):
    if not isinstance(key, str) or not re.fullmatch("[a-z0-9][a-z0-9-]{0,79}", key):
        raise ValueError("Usa un ID de hasta 80 caracteres en minúsculas, números y guiones.")


def _amount(unit, raw):
    if unit not in UNITS or not isinstance(raw, str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,3})?", raw):
        raise ValueError("Usa Actions enteras o Credits con un máximo de tres decimales.")
    whole, dot, fraction = raw.partition(".")
    if unit == "actions" and dot:
        raise ValueError("Las Actions son enteras.")
    value = int(whole) if unit == "actions" else 1000 * int(whole) + int(fraction.ljust(3, "0"))
    ledger._amounts(value)
    return value


def _display(unit, value):
    if value is None or unit == "actions":
        return None if value is None else str(value)
    return f"{value // 1000}.{value % 1000:03d}".rstrip("0").rstrip(".")


def _report(unit, state):
    for name in ("remaining", "held", "spent", "limits"):
        row = state[name]
        row["amount"] = _display(unit, row.pop("credits"))
    state["limits"]["per_request"] = _display(unit, state["limits"].pop("per_credits"))
    # Se puede consumir una unidad incluida aunque la suscripción ya agotase el límite monetario.
    return dict(state, unit=unit, blocked=(state["mode"] == "off" or state["over_budget"]
                                         or state["remaining"]["amount"] == "0"))


def status(root):
    states = {u:_report(u, ledger.status(database(root,u))) for u in UNITS}
    modes = {s["mode"] for s in states.values()}
    money = {k:dict(cents=sum(s[k]["cents"] for s in states.values())) for k in ("held", "spent")}
    return dict(provider="ropilot", sent=False, account_checked=False,
                mode="paid" if "paid" in modes else "free" if "free" in modes else "off",
                pending=sorted(k for s in states.values() for k in s["pending"]),
                blocked=all(s["blocked"] for s in states.values()), **money, **states)


def configure(root, unit, mode, limit="0", per_request=None, cents=0, per_cents=None):
    if mode == "paid" and (type(cents) is not int or cents <= 0):
        raise ValueError("Para paid indica un tope mensual positivo en centavos de USD.")
    ledger.configure(database(root,unit), mode, _amount(unit, limit), cents,
                     None if per_request is None else _amount(unit,per_request), per_cents)
    return status(root)


def _used(root, key):
    for unit in UNITS:
        with ledger._database(database(root, unit)) as con:
            if con is not None and con.execute("SELECT 1 FROM requests WHERE id=?", (key,)).fetchone():
                return True
    return False


@contextmanager
def _new_request(root, unit, key):
    """Serializar la comprobación de ID y el alta entre ambas bases, incluso desde procesos distintos."""
    _key(key)
    db = database(root, unit)
    if not db.is_file():
        raise ValueError("Primero configura esta unidad de RoPilot.")
    lockfile = gp.local(db.parent, "requests.lock")
    if lockfile.exists():
        info = lockfile.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Se requiere un bloqueo de RoPilot local sin enlaces.")
    with lockfile.open("a+b") as lock:
        if not lock.tell():
            lock.write(b"1")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        if _used(root,key):
            raise ValueError("ID de RoPilot ya reservado o conciliado.")
        yield db


def quote(root, unit, key, amount, cents):
    _key(key)
    value = _amount(unit,amount)
    ledger._amounts(cents)
    if not value:
        raise ValueError("Indica una cantidad positiva para el encargo.")
    state = ledger.status(database(root,unit))
    used = _used(root,key)
    fits = (not used and state["mode"] != "off" and not state["over_budget"]
            and (not cents or state["mode"] == "paid")
            and value <= min(state["remaining"]["credits"], state["limits"]["per_credits"])
            and cents <= min(state["remaining"]["cents"], state["limits"]["per_cents"]))
    return dict(unit=unit, amount=_display(unit,value), cents=cents, fits_budget=fits,
                mode=state["mode"], already_submitted=used)


def reserve(root, unit, key, amount, cents, included=False, allow_paid=False):
    value = _amount(unit,amount)
    ledger._amounts(cents)
    if (type(included) is not bool or type(allow_paid) is not bool or included == allow_paid
            or included != (cents == 0)):
        raise ValueError("Usa --included con cero centavos o --allow-paid con un importe positivo.")
    with _new_request(root,unit,key) as db:
        ledger.reserve(db,key,value,cents,expected_mode="paid" if allow_paid else None,included=included)
    return status(root)


def entry(root, unit, key):
    _key(key)
    row = ledger.entry(database(root,unit),key)
    return dict(row, unit=unit, amount=_display(unit,row.pop("credits")),
                actual=_display(unit,row.pop("actual_credits")))


def reconcile(root, unit, key, actual, cents, confirmed=False):
    _key(key)
    if confirmed is not True:
        raise ValueError("Confirma el consumo real antes de cerrar la reserva de RoPilot.")
    ledger.settle(database(root,unit),key,_amount(unit,actual),cents)
    return status(root)


def expense(root, unit, key, cents, confirmed=False):
    if confirmed is not True:
        raise ValueError("Confirma que el cargo de RoPilot ya se pagó.")
    with _new_request(root,unit,key) as db:
        ledger.expense(db,key,cents)
    return status(root)


def _cents(raw):
    if not re.fullmatch("[0-9]{1,10}",raw):
        raise ValueError("Se requieren centavos enteros.")
    return int(raw)


def register(sub):
    group = sub.add_parser("ropilot", help="Control local de Actions, Credits y gastos de RoPilot")
    group.set_defaults(handler=cli)
    actions = group.add_subparsers(dest="ropilot_action", required=True)
    actions.add_parser("status",help="Ver ambas cuotas sin consultar la cuenta")
    cmd = actions.add_parser("configure",allow_abbrev=False,help="Límites mensuales independientes por unidad")
    cmd.add_argument("unit",choices=UNITS)
    cmd.add_argument("mode",choices=("off","free","paid"))
    cmd.add_argument("--limit",default="0",help="Actions enteras o Credits con hasta tres decimales")
    cmd.add_argument("--per-request")
    cmd.add_argument("--cents",type=_cents,default=0)
    cmd.add_argument("--per-cents",type=_cents)
    for action, title in (("reconcile","Confirmar el consumo real"),("expense","Anotar un pago ya realizado")):
        cmd = actions.add_parser(action,allow_abbrev=False,help=title)
        cmd.add_argument("unit",choices=UNITS)
        cmd.add_argument("request",metavar="ID")
        if action=="reconcile":
            cmd.add_argument("--actual",required=True)
        cmd.add_argument("--cents",type=_cents,required=True)
        cmd.add_argument("--confirmed",action="store_true")


def run(root,args):
    if args.ropilot_action == "status":
        return status(root)
    if args.ropilot_action == "configure":
        return configure(root,args.unit,args.mode,args.limit,args.per_request,args.cents,args.per_cents)
    if args.ropilot_action == "reconcile":
        return reconcile(root,args.unit,args.request,args.actual,args.cents,args.confirmed)
    if args.ropilot_action == "expense":
        return expense(root,args.unit,args.request,args.cents,args.confirmed)
    raise ValueError("Operación de RoPilot desconocida.")


def cli(args):
    print(json.dumps(run(tc.ROOT,args),ensure_ascii=False,indent=2))
