"""Supervisa solo el grupo de procesos que lanza, sin retirar archivos."""
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifacts import inspect_run, owned

MIB = 1024 * 1024
ADAPTER_EXIT_GRACE = 0.15
RESOURCE_ERRORS = (ValueError, OSError, KeyError, subprocess.SubprocessError)


def amount(name):
    value = os.environ.get(name, '0')
    if not re.fullmatch(r'0|[1-9][0-9]{0,8}', value):
        raise ValueError(name)
    return int(value)


def allocated(path):
    output = subprocess.check_output(['du', '-skx', str(path)], timeout=30)
    return int(output.split()[0]) * 1024


def peak(directory):
    path = directory / 'peak-mib'
    if not os.path.lexists(path):
        return 0
    if owned(path).st_size > 12:
        raise ValueError('pico de disco inválido')
    number = int(path.read_text())
    if not 0 <= number < 10**9:
        raise ValueError('pico de disco inválido')
    return number


def forecast():
    recent = []
    for directory in Path.cwd().joinpath('.agent-team/runs').glob('run.*'):
        if (directory / 'closed').is_dir() and (directory / 'peak-mib').exists():
            inspect_run(directory)
            recent.append((owned(directory / 'closed', True).st_mtime, peak(directory)))
    # Máximo reciente con un 25 % adicional, redondeado hacia arriba.
    return (max((n for _, n in sorted(recent)[-20:]), default=0) * 5 + 3) // 4


class Monitor:
    def __init__(self):
        self.minimum = amount('HARNESS_GUARD_MIN')
        self.tree = amount('HARNESS_GUARD_TREE')
        self.output = amount('HARNESS_GUARD_OUTPUT')
        self.learn = amount('HARNESS_GUARD_LEARN')
        self.run = Path(os.environ['HARNESS_RUN_DIR']).parent
        self.root, _, self.target = inspect_run(self.run)
        if str(self.target) != os.environ['HARNESS_RUN_DIR']:
            raise ValueError('salida ajena')
        self.volumes = [Path.cwd(), self.root, self.target, Path(os.getenv('TMPDIR') or '/tmp')]
        self.volumes += [Path(p) for p in os.getenv('HARNESS_GUARD_CACHES', '').splitlines() if p]

    def sample(self):
        inspect_run(self.run)
        for path in self.volumes:
            if self.minimum and shutil.disk_usage(path).free < self.minimum * MIB:
                raise ValueError('espacio libre por debajo del mínimo en ' + str(path))
        tree = allocated(Path.cwd()) if self.tree or self.learn else 0
        out = allocated(self.target) if self.output or self.learn else 0
        if self.learn:
            current = (tree + out + MIB - 1) // MIB
            if current > peak(self.run):
                with tempfile.NamedTemporaryFile(dir=self.run, mode='w', delete=False) as tmp:
                    tmp.write(str(current))
                os.replace(tmp.name, self.run / 'peak-mib')
        if self.tree and tree > self.tree * MIB:
            raise ValueError('se superó TEAM_WORKTREE_LIMIT_MIB')
        if self.output and out > self.output * MIB:
            raise ValueError('se superó TEAM_OUTPUT_LIMIT_MIB')


def group_state(pgid):
    """El líder sigue sin recoger. Los zombis ya no pueden escribir."""
    rows = subprocess.check_output(['/bin/ps', '-ax', '-o', 'pgid=', '-o', 'pid=', '-o', 'stat='],
                                   timeout=10).splitlines()
    if not rows:
        raise ValueError('no se pudo consultar el grupo supervisado')
    active = leader = False
    for row in rows:
        group, pid, state = row.split()
        if int(group) == pgid and not state.startswith(b'Z'):
            active = True
            leader |= int(pid) == pgid
    return active, leader


def stop_group(pid, grace=0.4):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            return
        except PermissionError:
            if not group_state(pid)[0]:
                return
            raise
        # Un ps lento no debe prolongar el plazo de los hijos que ignoran
        # TERM. El líder sigue sin recoger hasta confirmar la retirada.
        if sig == signal.SIGTERM and grace <= 0.1:
            time.sleep(grace)
            continue
        until = time.monotonic() + grace
        while group_state(pid)[0]:
            if sig == signal.SIGTERM and time.monotonic() >= until:
                break
            time.sleep(0.05)
        else:
            return


def supervise(command, adapter=False):
    # El supervisor exterior sigue midiendo los recursos del proyecto.
    monitor = None if adapter else Monitor()
    if monitor:
        monitor.sample()
    interrupted = None

    def interrupt(signum, frame):
        # No interrumpir el arranque ni abandonar la limpieza por otra señal.
        nonlocal interrupted
        interrupted = signum

    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupt)
    # El adaptador puede estar dentro de una tubería de init.sh. El líder
    # no terminará mientras un huérfano mantenga abierta la salida.
    reader, writer = os.pipe()
    with os.fdopen(reader, 'rb', buffering=0) as failures:
        try:
            os.set_blocking(reader, False)
            env = dict(os.environ, HARNESS_SUPERVISED='1', HARNESS_FAILURE_FD=str(writer))
            child = subprocess.Popen(command, env=env, start_new_session=True, pass_fds=(writer,))
        finally:
            os.close(writer)
        return watch(child, monitor, failures, lambda: interrupted)


def launcher_failure(failures):
    message = failures.read(2)
    if not message:
        return None
    if len(message) != 2 or message[:1] not in (b'C', b'P', b'I', b'R', b'V', b'D') or not message[1]:
        raise ValueError('aviso del adaptador inválido')
    kind, code = message[:1], message[1]
    if kind in (b'C', b'P'):
        name = 'cargo' if kind == b'C' else 'pnpm'
        print(f'{name} falló (exit {code}). Informe descartado.', file=sys.stderr, flush=True)
    return kind, code


def watch(child, monitor, failures, interruption):
    complete = False
    failure = None
    deadline = None

    def receive():
        nonlocal failure, deadline
        if failure:
            return
        message = launcher_failure(failures)
        if not message:
            return
        kind, failure = message
        if kind == b'D' and monitor:
            # El grupo interior se cancela por separado. Esperar el EOF,
            # el reemplazo atómico del registro y el resumen de init.sh.
            deadline = time.monotonic() + 3
        elif not monitor and 'HARNESS_FAILURE_FD' in os.environ:
            os.write(int(os.environ['HARNESS_FAILURE_FD']), b'D' + bytes([failure]))

    try:
        sample_at = time.monotonic() + 1
        can_peek = hasattr(os, 'waitid') and hasattr(os, 'WNOWAIT')
        leader_done = False
        while True:
            if interruption():
                return 128 + interruption()
            receive()
            if failure and not deadline:
                break
            if deadline and time.monotonic() >= deadline:
                print('Registro incompleto: venció la espera del diagnóstico.', file=sys.stderr, flush=True)
                break
            # WNOWAIT evita recoger al líder. Sin waitid, ps también
            # distingue su salida de la de los demás miembros del grupo.
            if can_peek and not leader_done:
                info = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                alive = not (info and info.si_pid)
                active = alive or group_state(child.pid)[0]
            else:
                active, alive = group_state(child.pid)
            if not active:
                receive()
                complete = True
                break
            if not monitor and not alive:
                # Solo --adapter tiene este contrato. El líder ya publicó
                # el informe y terminó. Su PID sigue reservado hasta wait().
                receive()
                if not failure:
                    time.sleep(ADAPTER_EXIT_GRACE)
                break
            if not alive and not leader_done:
                leader_done = True
                sample_at = 0
            if monitor and time.monotonic() >= sample_at:
                monitor.sample()
                sample_at = time.monotonic() + 1
            time.sleep(0.05 if not leader_done else 0.1)
    except RESOURCE_ERRORS as exc:
        receive()
        print('Pausa por recursos:', exc, file=sys.stderr, flush=True)
        if deadline:
            print('Registro incompleto: interrupción por recursos.', file=sys.stderr, flush=True)
        return failure or 75
    finally:
        # Hasta wait() el líder reserva su identificador. El grupo interior
        # debe terminar antes de que venza la gracia del exterior.
        try:
            if not complete:
                stop_group(child.pid, 0.1 if failure or not monitor else 0.4)
        finally:
            code = child.wait()
    if monitor:
        try:
            monitor.sample()
        except RESOURCE_ERRORS as exc:
            print('Pausa por recursos:', exc, file=sys.stderr, flush=True)
            return failure or 75
    return failure or (code if code >= 0 else 128 - code)


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['forecast']:
            print(forecast())
        elif sys.argv[1:2] == ['--adapter']:
            sys.exit(supervise(sys.argv[2:], adapter=True))
        else:
            sys.exit(supervise(sys.argv[1:]))
    except RESOURCE_ERRORS as exc:
        print('Pausa por recursos:', exc, file=sys.stderr)
        sys.exit(75)
