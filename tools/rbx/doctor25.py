"""Diagnóstico local de Herdr para juegos y torneos. Solo --session consulta una sesión de Herdr."""
from . import gameplan as gp, native_client, policy25, privacy19, toolchain as tc


def _installed(name):
    try:
        native_client.executable(name)
        return True
    except native_client.ERRORS:
        return False


def _path_tip(name):
    return (f"Comprueba {name} en PATH fuera del proyecto. En Windows usa {name}.exe "
            "en vez de un lanzador .cmd o .bat.")


def _client(agent):
    name = "agy" if agent == "antigravity" else agent
    installed = _installed(name)
    actions = [] if installed else [_path_tip(name)]
    included = policy25.declared(agent)
    if not included:
        actions.append(f"Consulta team quota --agent {agent}. Solo declara cuota incluida tras comprobarla.")
    return dict(executable=name, installed=installed, quota_declared=included, actions=actions)


def report(session=None, *, independent=False):
    actions = []
    installed = _installed("herdr")
    session_ok = None
    if not installed:
        actions.append(_path_tip("herdr"))
    elif session is not None:
        from .herdr25 import Herdr
        try:
            Herdr(session).check()
            session_ok = True
        except native_client.ERRORS:
            session_ok = False
            actions.append("Comprueba el nombre, la versión de Herdr y que la sesión esté abierta.")
    else:
        command = "game" if independent else "tournament"
        actions.append(f"Para comprobar una sesión abierta usa {command} doctor --session NOMBRE.")

    checks = dict(environment=policy25.env_safe(), privacy=True, plan=True)
    if not checks["environment"]:
        actions.append("Revisa HARNESS_SPEND_POLICY y retira las variables de API o de proveedor externo.")
    try:
        privacy19.agent(tc.ROOT, "", workspace=True)
    except native_client.ERRORS:
        checks["privacy"] = False
        actions.append("La privacidad impide abrir espacios de agentes. Revisa privacy.json y RBX_CONFIDENTIAL.")
    if independent:
        del checks["plan"]
    else:
        try:
            gp.require(tc.ROOT)
        except native_client.ERRORS:
            checks["plan"] = False
            actions.append("Ejecuta plan check. Si el plan es obligatorio, debe estar aplicado y aprobado.")
    try:
        capacity = policy25.capacity()
    except native_client.ERRORS:
        capacity = None
    if not capacity:
        actions.append("Revisa los recursos disponibles antes de iniciar agentes.")

    return dict(herdr=dict(installed=installed, session_ok=session_ok),
                agents={name: _client(name) for name in policy25.AGENTS},
                capacity=capacity, checks=checks, actions=actions,
                notice=["La capacidad estima cuántos agentes pueden trabajar a la vez.",
                        "Las declaraciones locales caducan. No comprueban inicios de sesión ni saldos.",
                        "Confirma el plan y desactiva recargas y consumo extra en cada proveedor.",
                        "Para OpenCode indica --opencode-model opencode-go/MODELO incluido y desactiva Use balance."],
                account_checked=False, sent=False, authorized_extra_cents=0)


def cli(args):
    print(gp.encode(report(args.session, independent=args.independent)), end="")


def register(actions, *, independent=False):
    parser = actions.add_parser("doctor", allow_abbrev=False,
                                help="Revisar Herdr, clientes y cuotas locales sin enviar encargos")
    parser.add_argument("--session", metavar="NOMBRE", help="Comprobar una sesión abierta de Herdr")
    parser.set_defaults(handler=cli, independent=independent)
