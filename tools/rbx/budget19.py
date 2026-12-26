"""Techo mensual compartido. Los movimientos solo existen en los libros de cada proveedor."""
from contextlib import contextmanager
import json
from pathlib import Path

from . import forgebudget as ledger, gameplan as gp, toolchain as tc

# Un libro por unidad. Sumar Credits con Actions o encargos de Rebirth daría un saldo ficticio.
BOOKS = {
    "forgegui": ("forgegui/budget.sqlite3", "credits"),
    "rebirth": ("rebirth/budget.sqlite3", "prompts"),
    "ropilot.actions": ("ropilot/actions.sqlite3", "actions"),
    "ropilot.credits": ("ropilot/credits.sqlite3", "credits"),
}


def _path(root, name):
    return gp.local(Path(root).absolute(), ".agent-team/" + name)


def _project(db):
    path = Path(db).absolute()
    for key, (name, _) in BOOKS.items():
        if path.parent.parent.name == ".agent-team" and path.parent.parent / name == path:
            return path.parents[2], key
    return None, None


@contextmanager
def _control(root, *, write=False, create=False):
    """El bloqueo abarca el cálculo y el COMMIT local. Nunca se conserva durante una llamada MCP."""
    path = _path(root, "budget19.sqlite3")
    with ledger._connection(path, write=write, create=create) as (con, new):
        if new or con is None:
            # No restituir saldo si se borró el control compartido de un proyecto migrado.
            for name, _ in BOOKS.values():
                with ledger._database(_path(root, name)) as db:
                    if db is not None and db.execute("PRAGMA user_version").fetchone()[0] == 2:
                        raise ValueError("Falta el presupuesto global. Restaura la copia completa de .agent-team.")
            if con is None:
                yield None
                return
            con.execute("CREATE TABLE limits (id INTEGER PRIMARY KEY CHECK(id=1), cents INTEGER, extras INTEGER)")
            con.execute("CREATE TABLE books (name TEXT PRIMARY KEY)")
            con.execute("INSERT INTO limits VALUES (1,NULL,NULL)")
            con.execute("PRAGMA user_version=19")
        if con.execute("PRAGMA user_version").fetchone()[0] != 19:
            raise ValueError("Versión del presupuesto global desconocida.")
        yield con


def _limits(con):
    if con is None:
        return None
    row = con.execute("SELECT cents,extras FROM limits WHERE id=1").fetchone()
    if row == (None, None):
        if not con.execute("SELECT 1 FROM books").fetchone():
            return None
    if row is None:
        raise ValueError("Falta el límite global.")
    ledger._amounts(*row)
    if row[1] > row[0]:
        raise ValueError("El tope de extras supera el límite mensual.")
    return row


def _quota(key, state):
    from . import ropilotbudget
    unit = BOOKS[key][1]

    def display(n):
        return ropilotbudget._display(unit, n) if key.startswith("ropilot.") else n

    return dict(unit=unit, mode=state["mode"], **{
        field: display(state[field]["credits"]) for field in ("limits", "spent", "held", "remaining")
    })


def _summary(root, con, month, limits, *, migrate=False):
    known = set() if con is None else {row[0] for row in con.execute("SELECT name FROM books")}
    if known - BOOKS.keys():
        raise ValueError("Libro de presupuesto desconocido.")
    amounts = {}
    spent = held = plans = 0
    for index, (key, (name, _)) in enumerate(BOOKS.items()):
        path = _path(root, name)
        with ledger._database(path) as db:
            if db is None and key in known:
                raise ValueError("Falta un libro de gastos. Restaura la copia completa de .agent-team.")
            if db is not None and not migrate:
                guarded = db.execute("PRAGMA user_version").fetchone()[0] == 2
                if guarded != (limits is not None) or guarded != (key in known):
                    raise ValueError("Los libros locales no coinciden con el presupuesto global.")
            state = ledger._snapshot(db, month)
            subscription = state["subscription_cents"]
            paid, pending = state["spent"]["cents"], state["held"]["cents"]
            if subscription > paid or min(paid, pending) < 0:
                raise ValueError("Movimientos de presupuesto incompatibles.")
            amounts[key] = dict(subscription_cents=subscription, extra_cents=paid-subscription,
                                held_cents=pending, quota=_quota(key, state))
            spent += paid
            held += pending
            plans += subscription
        if migrate and db is not None:
            # Todos los cambios de esquema se confirman juntos, incluso si un libro posterior falla.
            con.execute(f"ATTACH DATABASE ? AS book{index}", (path.as_uri() + "?mode=rw",))
            con.execute(f"PRAGMA book{index}.user_version=2")
            con.execute("INSERT OR IGNORE INTO books VALUES (?)", (key,))
    extras = spent - plans
    remaining = available = None
    if limits is not None:
        remaining = limits[0] - spent - held
        available = min(remaining, limits[1] - extras - held)
    return dict(scope="project", month=month, currency="USD", configured=limits is not None,
                limit_cents=limits[0] if limits else None, extra_limit_cents=limits[1] if limits else None,
                subscription_cents=plans, extra_cents=extras, spent_cents=spent, held_cents=held,
                remaining_cents=max(0, remaining) if remaining is not None else None,
                available_extra_cents=max(0, available) if available is not None else None,
                over_budget=available is not None and available < 0, providers=amounts,
                sent=False, account_checked=False)


def status(root):
    with _control(root) as con:
        return _summary(root, con, ledger._month(), _limits(con))


def configure(root, cents, extras=None):
    extras = cents if extras is None else extras
    ledger._amounts(cents, extras)
    if extras > cents:
        raise ValueError("El tope de extras supera el límite mensual.")
    with _control(root, write=True, create=True) as con:
        first_setup = _limits(con) is None
        con.execute("UPDATE limits SET cents=?,extras=? WHERE id=1", (cents, extras))
        return _summary(root, con, ledger._month(), (cents, extras), migrate=first_setup)


@contextmanager
def operation(db, *, write=False, create=False, check=False):
    """Serializar escritores de los cuatro libros antes de leer saldos pendientes."""
    root, key = _project(db)
    if root is None:
        yield None
        return
    with _control(root, write=write, create=create) as con:
        limits = _limits(con)
        if limits is None:
            yield None
            return
        month = ledger._month()
        if create:
            path = _path(root, BOOKS[key][0])
            if not path.exists() and con.execute("SELECT 1 FROM books WHERE name=?", (key,)).fetchone():
                raise ValueError("No se puede reemplazar un libro de gastos desaparecido.")
            con.execute("INSERT OR IGNORE INTO books VALUES (?)", (key,))
        yield _summary(root, con, month, limits) if check else {"month": month}


def constrain(state, report):
    if report is not None:
        left = report["available_extra_cents"]
        state["available_extra_cents"] = left
        state["remaining"]["cents"] = min(state["remaining"]["cents"], left)
        if report["over_budget"]:
            state.update(blocked=True, over_budget=True)
    return state


def record(root, provider, request, cents, *, subscription=False, unit=None, confirmed=False, existing=False):
    if confirmed is not True:
        raise ValueError("Confirma solo cobros ya realizados con --confirmed.")
    if provider == "ropilot":
        from . import ropilotbudget
        unit = unit or "credits"
        if existing:
            ropilotbudget._key(request)
            ledger.expense(ropilotbudget.database(root, unit), request, cents, subscription=subscription, existing=True)
        else:
            with ropilotbudget._new_request(root, unit, request) as db:
                ledger.expense(db, request, cents, subscription=subscription)
    elif provider in ("forgegui", "rebirth") and unit is None:
        ledger.expense(_path(root, BOOKS[provider][0]), request, cents, subscription=subscription, existing=existing)
    else:
        raise ValueError("Solo RoPilot requiere una unidad.")
    return status(root)


def register(sub):
    group = sub.add_parser("budget", help="Presupuesto compartido de ForgeGUI, Rebirth y RoPilot")
    group.set_defaults(handler=cli)
    actions = group.add_subparsers(dest="budget_action", required=True)
    actions.add_parser("status", help="Consultar el mes UTC sin entrar a las cuentas")
    cmd = actions.add_parser("configure", allow_abbrev=False, help="Fijar topes mensuales en centavos USD")
    cmd.add_argument("--cents", type=int, required=True, help="Máximo total con suscripciones")
    cmd.add_argument("--extras", type=int, help="Máximo de encargos adicionales y recargas")
    for name, title in (("subscription", "suscripción"), ("expense", "recarga o gasto adicional")):
        cmd = actions.add_parser(name, allow_abbrev=False, help="Registrar una " + title + " ya pagada")
        cmd.add_argument("provider", choices=("forgegui", "rebirth", "ropilot"))
        cmd.add_argument("request", metavar="ID")
        cmd.add_argument("--unit", choices=("credits", "actions"), help="Solo RoPilot, por defecto credits")
        cmd.add_argument("--cents", type=int, required=True)
        cmd.add_argument("--confirmed", action="store_true")
        if name == "subscription":
            cmd.add_argument("--existing", action="store_true", help="Clasificar un gasto del mes ya registrado")


def run(root, args):
    if args.budget_action == "status":
        return status(root)
    if args.budget_action == "configure":
        return configure(root, args.cents, args.extras)
    return record(root, args.provider, args.request, args.cents, subscription=args.budget_action == "subscription",
                  unit=args.unit, confirmed=args.confirmed, existing=getattr(args, "existing", False))


def cli(args):
    print(json.dumps(run(tc.ROOT, args), ensure_ascii=False, indent=2))
