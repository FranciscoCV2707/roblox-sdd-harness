"""Presupuesto local por proveedor en créditos y centavos de USD, sin credenciales."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
import stat

from . import budget19


def _month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _amounts(*values):
    if any(type(v) is not int or not 0 <= v <= 2**31 - 1 for v in values):
        raise ValueError("Usa créditos y centavos enteros no negativos de hasta 2147483647.")


def _identifier(key):
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", key):
        raise ValueError("Usa un identificador local de hasta 80 caracteres sin espacios ni secretos.")


def _policy(mode, credits, cents, per_credits, per_cents):
    _amounts(credits, cents, per_credits, per_cents)
    if (mode not in ("off", "free", "paid") or (mode != "paid" and cents)
            or (mode == "off") != (credits == 0) or (credits and not per_credits)
            or per_credits > credits or per_cents > cents):
        raise ValueError("Límites incompatibles con el modo o el tope mensual.")
    return dict(credits=credits, cents=cents, per_credits=per_credits, per_cents=per_cents)


@contextmanager
def _connection(db, *, write=False, create=False):
    """Bloquear antes de consultar saldo. Nunca mantener el bloqueo durante una llamada de red."""
    path = Path(db).absolute()
    try:
        if path.resolve() != path:
            raise ValueError("Usa una ruta local sin enlaces para el presupuesto.")
        for suffix in ("", "-journal", "-wal", "-shm"):
            try:
                info = path.with_name(path.name + suffix).lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Se requiere un archivo de presupuesto local sin enlaces.")
        new = not path.exists()
        if new and not create:
            yield None, False
            return
        if new:
            path.parent.mkdir(parents=True, exist_ok=True)
        uri = path.as_uri() + ("?mode=rwc" if new else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True)) as con, con:
            con.execute("PRAGMA trusted_schema=OFF")
            con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield con, new and not con.execute("PRAGMA user_version").fetchone()[0]
    except (OSError, RuntimeError, sqlite3.Error):
        raise ValueError("No se pudo comprobar el presupuesto. Revisa el archivo local.") from None


@contextmanager
def _database(db, *, write=False, create=False):
    with _connection(db, write=write, create=create) as (con, new):
        if con is None:
            yield None
            return
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if new and not version:
            con.execute("""CREATE TABLE policy (
                id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT, credits INTEGER,
                cents INTEGER, per_credits INTEGER, per_cents INTEGER)""")
            con.execute("""CREATE TABLE requests (
                id TEXT PRIMARY KEY, month TEXT, mode TEXT, credits INTEGER, cents INTEGER,
                settled_month TEXT, actual_credits INTEGER, actual_cents INTEGER)""")
            con.execute("CREATE INDEX by_month ON requests(settled_month)")
            con.execute("PRAGMA user_version=1")
        elif version not in (1, 2):
            raise ValueError("Versión de presupuesto desconocida. Revisa el archivo.")
        yield con


def _subscription(con, month):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='subscriptions'").fetchone():
        return 0
    row = con.execute("""SELECT r.actual_cents FROM subscriptions s
        LEFT JOIN requests r ON r.id=s.request AND r.settled_month=s.month AND r.credits=0
        WHERE s.month=?""", (month,)).fetchone()
    if row is None:
        return 0
    _amounts(row[0])
    return row[0]


def _snapshot(con, month):
    mode, limits = "off", _policy("off", 0, 0, 0, 0)
    paid = fees = overrun = subscription = 0
    pending = []
    held = dict(credits=0, cents=0)
    if con is not None:
        row = con.execute("SELECT mode,credits,cents,per_credits,per_cents FROM policy WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Falta la configuración.")
        mode, limits = row[0], _policy(*row)
        subscription = _subscription(con, month)
        paid, fees, overrun, invalid = con.execute("""
            SELECT COALESCE(SUM(actual_credits),0), COALESCE(SUM(actual_cents),0),
                   MAX(actual_credits > credits OR actual_cents > cents),
                   MAX(typeof(actual_credits) != 'integer' OR typeof(actual_cents) != 'integer'
                       OR typeof(credits) != 'integer' OR typeof(cents) != 'integer'
                       OR min(credits,cents,actual_credits,actual_cents) < 0
                       OR max(credits,cents,actual_credits,actual_cents) > 2147483647)
            FROM requests WHERE settled_month=?""", (month,)).fetchone()
        if invalid:
            raise ValueError("Importes conciliados inválidos. Revisa el presupuesto local.")
        # Un corte de conexión o el cambio de mes nunca libera una reserva incierta.
        for key, credits, cents in con.execute(
                "SELECT id,credits,cents FROM requests WHERE settled_month IS NULL ORDER BY id"):
            _identifier(key)
            _amounts(credits, cents)
            pending.append(key)
            held["credits"] += credits
            held["cents"] += cents
    spent = dict(credits=paid, cents=fees)
    left = {k: limits[k] - spent[k] - held[k] for k in spent}
    over = bool(overrun) or (mode != "off" and min(left.values()) < 0)
    return dict(mode=mode, month=month, subscription_cents=subscription, limits=limits,
                spent=spent, held=held, pending=pending,
                remaining={k: max(0, v) for k, v in left.items()}, over_budget=over,
                blocked=mode == "off" or over or left["credits"] <= 0
                or (mode == "paid" and not subscription and limits["cents"] > 0 and left["cents"] <= 0))


def status(db):
    with budget19.operation(db, check=True) as cap, _database(db) as con:
        return budget19.constrain(_snapshot(con, cap["month"] if cap else _month()), cap)


def configure(db, mode, credits=0, cents=0, per_credits=None, per_cents=None):
    """Cambiar límites conserva consumos y reservas, incluso al desactivar la integración."""
    limits = _policy(mode, credits, cents, credits if per_credits is None else per_credits,
                     cents if per_cents is None else per_cents)
    create = mode != "off"
    with budget19.operation(db, write=True, create=create) as cap, _database(db, write=True, create=create) as con:
        if con is not None:
            if cap is not None:
                con.execute("PRAGMA user_version=2")
            con.execute("INSERT OR REPLACE INTO policy VALUES (1,:mode,:credits,:cents,:per_credits,:per_cents)",
                        dict(mode=mode, **limits))
        return _snapshot(con, cap["month"] if cap else _month())


def reserve(db, request_id, credits, cents, *, expected_mode=None, included=False, require_subscription=False):
    """Sólo una reserva nueva permite enviar. Un ID usado nunca puede reenviarse."""
    _identifier(request_id)
    _amounts(credits, cents)
    with budget19.operation(db, write=True, check=True) as cap, _database(db, write=True) as con:
        month = cap["month"] if cap else _month()
        state = budget19.constrain(_snapshot(con, month), cap)
        if state["mode"] == "off" or (expected_mode is not None and expected_mode != state["mode"]):
            raise ValueError("El proveedor está desactivado o cambió el modo. Revisa el presupuesto.")
        if require_subscription and (not state["subscription_cents"] or not included or cents):
            raise ValueError("Confirma la suscripción del mes antes de usar créditos incluidos.")
        # Los encargos incluidos no necesitan saldo monetario, pero respetan excesos y créditos.
        cutoff = state["over_budget"] if included is True and cents == 0 else state["blocked"]
        if cutoff or not credits or any(
                amount > min(state["remaining"][unit], state["limits"]["per_" + unit])
                for unit, amount in (("credits", credits), ("cents", cents))):
            raise ValueError("Reserva inválida o superior al presupuesto.")
        try:
            con.execute("INSERT INTO requests (id,month,mode,credits,cents) VALUES (?,?,?,?,?)",
                        (request_id, month, state["mode"], credits, cents))
        except sqlite3.IntegrityError:
            raise ValueError("Identificador ya reservado o conciliado.") from None
        if cap is not None:
            cap["available_extra_cents"] -= cents
        return budget19.constrain(_snapshot(con, month), cap)


def entry(db, request_id):
    _identifier(request_id)
    with _database(db) as con:
        row = None if con is None else con.execute("""
            SELECT month,mode,credits,cents,settled_month,actual_credits,actual_cents
            FROM requests WHERE id=?""", (request_id,)).fetchone()
        if row is None:
            raise ValueError("No existe la reserva.")
        return dict(month=row[0], mode=row[1], credits=row[2], cents=row[3], settled=row[4] is not None,
                    settled_month=row[4], actual_credits=row[5], actual_cents=row[6])


def settle(db, request_id, credits, cents):
    """Cargar el importe real al mes UTC de confirmación. Un sobrecoste bloquea el resto del mes."""
    _identifier(request_id)
    _amounts(credits, cents)
    with budget19.operation(db, write=True) as cap, _database(db, write=True) as con:
        month = cap["month"] if cap else _month()
        if con is None or con.execute("""
                UPDATE requests SET settled_month=?, actual_credits=?, actual_cents=?
                WHERE id=? AND settled_month IS NULL""", (month, credits, cents, request_id)).rowcount != 1:
            raise ValueError("La reserva no existe o ya fue conciliada.")
        return _snapshot(con, month)


def expense(db, request_id, cents, *, subscription=False, existing=False):
    """Registrar un cobro ya efectuado sin descontar encargos ni autorizar una compra."""
    _identifier(request_id)
    _amounts(cents)
    with budget19.operation(db, write=True) as cap, _database(db, write=True) as con:
        month = cap["month"] if cap else _month()
        state = _snapshot(con, month)
        if state["mode"] != "paid" or not cents:
            raise ValueError("El registro de gastos requiere modo paid y un cargo positivo.")
        if existing and (not subscription or not con.execute("""SELECT 1 FROM requests
                WHERE id=? AND credits=0 AND actual_credits=0 AND actual_cents=? AND settled_month=?""",
                (request_id, cents, month)).fetchone()):
            raise ValueError("Falta el gasto confirmado de este mes con ese ID e importe.")
        try:
            if not existing:
                # La diferencia entre importe cubierto y real bloquea el mes si se excedió el saldo.
                covered = min(cents, state["remaining"]["cents"])
                con.execute("""INSERT INTO requests
                    (id,month,mode,credits,cents,settled_month,actual_credits,actual_cents)
                    VALUES (?,?,'paid',0,?,?,0,?)""", (request_id, month, covered, month, cents))
            if subscription:
                con.execute("CREATE TABLE IF NOT EXISTS subscriptions (month TEXT PRIMARY KEY, request TEXT UNIQUE)")
                con.execute("INSERT INTO subscriptions VALUES (?,?)", (month, request_id))
        except sqlite3.IntegrityError:
            raise ValueError("ID usado o suscripción ya registrada este mes.") from None
        return _snapshot(con, month)
