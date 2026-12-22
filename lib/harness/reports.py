"""Validación estricta de informes estructurados sin dependencias externas."""
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import sys
import subprocess
import time
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
REPORT_ERRORS = (ET.ParseError, ValueError, KeyError, OSError, RecursionError)


def require(condition):
    if not condition:
        raise ValueError('informe incompleto o contradictorio')


def xml(raw):
    text = raw.decode('utf-8-sig')
    require('\x00' not in text and '<!DOCTYPE' not in text and '<!ENTITY' not in text)
    root = ET.fromstring(text)
    for elem in root.iter():
        elem.tag = elem.tag.split('}')[-1]
    return root


def totals(elem, **expected):
    for key, count in expected.items():
        if key in elem.attrib:
            number = elem.attrib[key]
            require(re.fullmatch('[0-9]+', number) and int(number) == count)


def junit(raw):
    def suite(node):
        require(node.tag in ('testsuite', 'testsuites'))
        passed = skipped = 0
        for child in node:
            if child.tag in ('testsuite', 'testsuites'):
                ok, omit = suite(child)
                passed += ok
                skipped += omit
            elif child.tag == 'testcase':
                require(node.tag == 'testsuite' and child.get('name', '').strip())
                require(child.get('status', 'run').lower() in
                        ('run', 'passed', 'success', 'skipped', 'disabled', 'notrun'))
                require(child.get('result', 'completed').lower() in ('completed', 'passed', 'skipped'))
                if (child.find('skipped') is not None or child.get('status', '').lower()
                        in ('skipped', 'disabled', 'notrun') or child.get('result', '').lower() == 'skipped'):
                    skipped += 1
                else:
                    passed += 1
            else:
                require(child.tag in ('properties', 'system-out', 'system-err'))
        totals(node, tests=passed + skipped, failures=0, errors=0, skipped=skipped)
        return passed, skipped

    root = xml(raw)
    require(not any(e.tag in ('failure', 'error', 'flakyFailure', 'rerunFailure')
                    for e in root.iter()))
    passed, skipped = suite(root)
    require(passed + skipped == sum(1 for _ in root.iter('testcase')))
    return passed


def trx(raw):
    root = xml(raw)
    require(root.tag == 'TestRun' and len(root.findall('ResultSummary')) == 1
            and len(root.findall('Results')) == 1)
    summary = root.find('ResultSummary')
    require(summary.get('outcome') in ('Completed', 'Passed') and len(summary.findall('Counters')) == 1)
    counters = summary.find('Counters')
    require({'total', 'passed', 'failed'} <= counters.attrib.keys())
    seen = set()
    passed = 0
    for result in root.find('Results'):
        require(result.tag == 'UnitTestResult' and result.get('testName', '').strip())
        key = result.get('executionId')
        require(key and key not in seen and result.find('InnerResults') is None)
        seen.add(key)
        require(result.get('outcome') in ('Passed', 'NotExecuted'))
        passed += result.get('outcome') == 'Passed'
    totals(counters, total=len(seen), executed=passed, passed=passed, notExecuted=len(seen)-passed,
           failed=0, error=0, timeout=0, aborted=0, inconclusive=0, disconnected=0,
           notRunnable=0, warning=0, inProgress=0, pending=0)
    return passed


def go_json(raw):
    packages, cases = {}, {}
    for line in raw.splitlines():
        event = json.loads(line)
        require(isinstance(event, dict))
        action, package, name = event.get('Action'), event.get('Package'), event.get('Test')
        require(isinstance(package, str) and package)
        require(action in ('start', 'run', 'pause', 'cont', 'output', 'bench', 'pass', 'skip'))
        if action == 'start':
            require(not name and package not in packages)
            packages[package] = 'start'
            continue
        require(packages.get(package) == 'start')
        if name is not None:
            require(isinstance(name, str) and name)
            key = (package, name)
            if action == 'run':
                require(key not in cases)
                cases[key] = 'run'
            elif action in ('pass', 'skip'):
                require(cases.get(key) == 'run')
                cases[key] = action
        elif action in ('pass', 'skip'):
            packages[package] = action
    require('start' not in packages.values() and 'run' not in cases.values())
    # Un único t.Run puede incluir varias barras sin eventos intermedios.
    parents = {(pkg, name[:pos]) for pkg, name in cases
               for pos, char in enumerate(name) if char == '/' and (pkg, name[:pos]) in cases}
    count = 0
    for key, result in cases.items():
        if result == 'pass':
            require(packages[key[0]] == 'pass')
            count += key not in parents
    return count


def cargo_junit(lines):
    """Libtest estable con --format pretty y sin color. Cada binario tiene su plan."""
    root = ET.Element('testsuites')
    suite = None
    passed = 0
    for line in lines:
        if not line.strip():
            continue
        if suite is None:
            # Rustdoc añade los tiempos de los doctests combinados desde la edición 2024.
            if len(root) and re.fullmatch(
                    r'all doctests ran in [0-9]+\.[0-9]+s; merged doctests compilation took [0-9]+\.[0-9]+s',
                    line):
                continue
            match = re.fullmatch(r'running ([0-9]+) tests?', line)
            require(match)
            plan = int(match[1])
            suite = ET.SubElement(root, 'testsuite', name=f'cargo-{len(root)+1}')
            names = set()
            ok = skipped = 0
            continue
        case = re.fullmatch(r'test (.+?) \.\.\. (ok|ignored(?:, .*)?)', line)
        if case:
            name, status = case.groups()
            require(name.strip() and name not in names and len(names) < plan)
            names.add(name)
            test = ET.SubElement(suite, 'testcase', name=name, classname=suite.get('name'))
            if status == 'ok':
                ok += 1
            else:
                ET.SubElement(test, 'skipped')
                skipped += 1
            continue
        summary = re.fullmatch(
            r'test result: ok\. ([0-9]+) passed; 0 failed; ([0-9]+) ignored; '
            r'0 measured; 0 filtered out; finished in [0-9]+(?:\.[0-9]+)?s', line)
        require(summary and (int(summary[1]), int(summary[2])) == (ok, skipped))
        require(plan == ok + skipped)
        suite.attrib.update(tests=str(plan), skipped=str(skipped), failures='0', errors='0')
        passed += ok
        suite = None
    require(suite is None and passed > 0)
    return root


def write_junit(root, limit=None):
    raw = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    if limit and len(raw) > limit:
        raise ReportOverflow('JUnit combinado')
    require(junit(raw) > 0)
    with Path(os.environ['HARNESS_TEST_REPORT']).open('xb') as target:
        target.write(raw)


def report_limit():
    value = os.environ.get('TEST_REPORT_MAX_KIB', '16384')
    if not re.fullmatch(r'[1-9][0-9]{0,5}', value):
        raise SystemExit('TEST_REPORT_MAX_KIB debe ser un entero positivo de hasta seis cifras.')
    return int(value) * 1024


def notify_failure(sender, code):
    if os.environ.get('HARNESS_SUPERVISED') == '1' and 'HARNESS_FAILURE_FD' in os.environ:
        try:
            os.write(int(os.environ['HARNESS_FAILURE_FD']), sender + bytes([code]))
        except (OSError, ValueError) as exc:
            print('No se pudo avisar al supervisor:', exc, file=sys.stderr, flush=True)


def discard_report(step, reason):
    # Se escribe ya: una interrupción posterior no puede ocultar el motivo.
    sys.stdout.flush()
    print(f'{step}: {reason}. Informe descartado.', file=sys.stderr, flush=True)
    notify_failure(b'I', 1)
    raise SystemExit(1)


class ReportOverflow(Exception):
    """Esperar la retirada del grupo de la etapa antes de avisar al supervisor."""


def cargo_lines(stream, limit, child=None):
    # Un nieto puede heredar stdout y mantener la tubería abierta tras
    # fallar Cargo. Esperar datos solo mientras el lanzador continúe.
    pending = bytearray()
    if child:
        os.set_blocking(stream.fileno(), False)
    while True:
        block = stream.readline(limit + 1)
        if not block:
            if child and child.returncode is None:
                if leader_running(child):
                    select.select([stream], [], [], PAUSE)
                else:
                    check_exit(child)
                continue  # drenar los últimos bytes recibidos al salir
            if pending:
                yield pending.decode('utf-8').rstrip('\r\n')
            return
        limit -= len(block)
        if limit < 0:
            raise ReportOverflow('Cargo')
        if child:
            sys.stdout.buffer.write(block)
        pending.extend(block)
        if block.endswith(b'\n'):
            yield pending.decode('utf-8').rstrip('\r\n')
            pending.clear()


# ── Procesos propios ──────────────────────────────────────────
# Una sesión por etapa incluso bajo supervisión. Conservar el PID del líder
# hasta retirar el grupo completo antes de empezar la siguiente etapa.
INTERRUPTIONS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
CLEANUP_ERRORS = (OSError, ValueError, subprocess.SubprocessError)
# Sin waitid (macOS antes de Python 3.13) cada consulta ejecuta ps.
PEEK = hasattr(os, 'waitid') and hasattr(os, 'WNOWAIT')
PAUSE = 0.02 if PEEK else 0.1


def interrupted(signum, frame):
    # Una segunda señal no interrumpe la retirada de los procesos.
    for sig in INTERRUPTIONS:
        signal.signal(sig, signal.SIG_IGN)
    raise SystemExit(128 + signum)


def spawn(args, **options):
    return subprocess.Popen(args, stdin=subprocess.DEVNULL, start_new_session=True, **options)


def leader_running(child):
    if child.returncode is not None:
        return False
    if PEEK:
        info = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return not (info and info.si_pid)
    from supervisor import group_state
    return group_state(child.pid)[1]


def retire(child, *, completed=False):
    if child.returncode is not None:
        return
    from supervisor import group_state, stop_group
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, INTERRUPTIONS)
    try:
        if child.pid == os.getpgrp():
            raise ValueError('grupo de procesos inesperado')
        # Al abortar no esperar consultas de ps antes de cancelar. Al salir
        # normalmente basta comprobar si quedaron procesos en la sesión.
        if not completed or group_state(child.pid)[0]:
            stop_group(child.pid, grace=0.1 if completed else 0)
        child.wait()
    except CLEANUP_ERRORS as exc:
        print('Aviso: no se pudo confirmar la retirada de la etapa:', exc, file=sys.stderr, flush=True)
        if child.pid != os.getpgrp() and child.returncode is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        child.wait()
        if completed and not child.returncode:
            raise ValueError('retirada de la etapa sin confirmar') from exc
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def check_exit(child):
    while leader_running(child):
        time.sleep(PAUSE)
    retire(child, completed=True)
    code = child.returncode
    if code:
        code = code if code > 0 else 128 - code
        sys.stdout.flush()
        notify_failure(b'C' if child.args[0] == 'cargo' else b'P', code)
        raise SystemExit(code)


def cargo_report(args, limit):
    with spawn(args, stdout=subprocess.PIPE) as child:
        try:
            lines = cargo_lines(child.stdout, limit, child)
            try:
                report = cargo_junit(lines)
            except ValueError:
                # Conservar también el diagnóstico tras el primer fallo.
                for _ in lines:
                    pass
                check_exit(child)
                raise
            check_exit(child)
            return report
        finally:
            retire(child)


def vitest_report(args, path, limit):
    # Separar el informe de la salida de pnpm sin copiar un XML al disco.
    os.mkfifo(path, 0o600)
    raw = bytearray()
    with open(path, 'rb', buffering=0, opener=lambda p, f: os.open(p, f | os.O_NONBLOCK)) as stream:
        with spawn([*args, '--outputFile=' + str(path)]) as child:
            try:
                while True:
                    done = not leader_running(child)
                    block = stream.read(min(65536, limit + 1 - len(raw)))
                    if block:
                        raw.extend(block)
                        if len(raw) > limit:
                            raise ReportOverflow('Vitest')
                    elif done:
                        break
                    else:
                        time.sleep(PAUSE)
                check_exit(child)
            finally:
                retire(child)
    require(path.is_fifo() and junit(raw) > 0)
    return xml(raw)


def mixed(directory, manifest, web_dir, limit):
    cargo = ['cargo', 'test', '--locked', '--manifest-path', manifest,
             '--color', 'never', '--', '--format', 'pretty', '--color', 'never']
    web = ['pnpm', '--dir', web_dir, 'test', '--reporter=junit']
    # Un lanzador que salió con cero también puede dejar hijos activos.
    # La validación y la publicación siguen siendo parte de la prueba.
    step = 'Cargo'
    try:
        cargo_suite = cargo_report(cargo, limit)
        step = 'Vitest'
        web_suite = vitest_report(web, Path(directory)/'vitest.xml', limit)
        step = 'JUnit combinado'
        root = ET.Element('testsuites')
        ET.SubElement(root, 'testsuites', name='cargo').append(cargo_suite)
        ET.SubElement(root, 'testsuites', name='vitest').append(web_suite)
        write_junit(root, limit)
    except REPORT_ERRORS:
        discard_report(step, 'Informe inválido, incompleto o sin casos aprobados')


def merge_junit(paths):
    require(len(paths) >= 2)
    root = ET.Element('testsuites')
    seen = set()
    for path in paths:
        source = Path(path)
        require(source.is_file() and not source.is_symlink())
        info = source.stat()
        key = (info.st_dev, info.st_ino)
        require(key not in seen)
        seen.add(key)
        raw = source.read_bytes()
        require(junit(raw) > 0)
        group = ET.SubElement(root, 'testsuites', name=source.stem)
        group.append(xml(raw))
    write_junit(root)


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'mixed':
            directory, manifest, web_dir = sys.argv[2:]
            for interruption in INTERRUPTIONS:
                signal.signal(interruption, interrupted)
            try:
                mixed(directory, manifest, web_dir, report_limit())
            finally:
                # test-cargo-vitest cede su proceso: el temporal lo retira el adaptador.
                for interruption in INTERRUPTIONS:
                    signal.signal(interruption, signal.SIG_IGN)
                if Path(directory).name.startswith('harness-mixed.'):
                    shutil.rmtree(directory, ignore_errors=True)
            sys.exit(0)
        if sys.argv[1] == 'cargo-junit':
            limit = report_limit()
            with Path(sys.argv[2]).open('rb') as stream:
                write_junit(cargo_junit(cargo_lines(stream, limit)), limit)
            sys.exit(0)
        if sys.argv[1] == 'merge-junit':
            merge_junit(sys.argv[2:])
            sys.exit(0)
        validator = {'junit': junit, 'trx': trx, 'go-json': go_json}[sys.argv[1]]
        count = validator(Path(sys.argv[2]).read_bytes())
        require(count > 0)
        print(count)
    except ReportOverflow as exc:
        discard_report(str(exc), 'se superó TEST_REPORT_MAX_KIB')
    except REPORT_ERRORS:
        sys.exit('Informe inválido, incompleto o sin casos aprobados')
