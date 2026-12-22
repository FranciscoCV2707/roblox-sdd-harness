"""Salidas desechables registradas al crearlas. El borrado requiere Linux."""
import argparse
import contextlib
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

RUN = re.compile(r'run\.[a-zA-Z0-9]+')
LABEL = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def owned(path, directory=False):
    info = path.lstat()
    require(info.st_uid == os.getuid(), 'otro propietario')
    if directory:
        require(stat.S_ISDIR(info.st_mode), 'directorio sustituido o enlazado')
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'archivo especial o enlazado')
    return info


def identity(info):
    return f'{info.st_uid}:{info.st_dev}:{info.st_ino}'


def inspect_run(directory):
    require(RUN.fullmatch(directory.name), 'id de ejecución inválido')
    work = directory.parent.parent
    require(directory.parent.name == 'runs' and work.name == '.agent-team', 'raíz inválida')
    require(directory.resolve(strict=True) == directory, 'ruta no canónica')
    for path in (work, directory.parent, directory):
        owned(path, True)
    meta = directory / 'metadata'
    owned(meta)
    feature, path, stamp, _ = meta.read_text().splitlines()
    require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', feature), 'tarea inválida')
    output = directory / 'output'
    require(str(output) == path and stamp == identity(owned(output, True)), 'identidad alterada')
    return work, feature, output


def signature(file):
    info = os.fstat(file.fileno())
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'archivo no exclusivo')
    digest = hashlib.sha256()
    for chunk in iter(lambda: file.read(1024 * 1024), b''):
        digest.update(chunk)
    return [identity(info), info.st_ctime_ns, info.st_size, digest.hexdigest()]


def active_output(label):
    require(LABEL.fullmatch(label), 'etiqueta inválida')
    output = Path(os.environ.get('HARNESS_RUN_DIR', ''))
    directory = output.parent
    work, feature, expected = inspect_run(directory)
    require(output == expected and not (directory / 'closed').exists(), 'ejecución cerrada')
    state = work / 'state' / feature
    owned(state)
    require('run=' + directory.name in state.read_text().splitlines(), 'ejecución inactiva')
    return directory, output


BUILD_ATTRIBUTE = 'user.harness.build'


def mark_build(path):
    # Linux puede reciclar el inodo inmediatamente tras rmdir. La marca
    # desaparece con el directorio y no añade archivos a la compilación.
    if sys.platform == 'linux' and hasattr(os, 'setxattr'):
        token = os.urandom(16).hex()
        try:
            os.setxattr(path, BUILD_ATTRIBUTE, token.encode(), follow_symlinks=False)
            return token
        except OSError as exc:
            if exc.errno not in (errno.ENOTSUP, errno.EPERM, errno.EACCES):
                raise
    return None


def verify_build(path, record, cleaning=False):
    owned(record)
    stamp, *marks = record.read_text().splitlines()
    message = 'cambió el directorio del adaptador ' + path.name
    require(identity(owned(path, True)) == stamp, message)
    if marks:
        try:
            token = os.getxattr(path, BUILD_ATTRIBUTE, follow_symlinks=False)
        except (OSError, AttributeError) as exc:
            raise ValueError(message) from exc
        require(len(marks) == 1 and marks[0].encode() == token, message)
    elif cleaning:
        raise ValueError('sin marca de identidad del adaptador ' + path.name)


def build_dir(label):
    """Inventario de directorios por adaptador, sin autorizar su borrado."""
    directory, output = active_output(label)
    adapters = directory / 'adapters'
    adapters.mkdir(mode=0o700, exist_ok=True)
    owned(adapters, True)
    path, record = output / label, adapters / label
    if os.path.lexists(record):
        verify_build(path, record)
    else:
        # mkdir exclusivo. Ni siquiera se adopta un directorio vacío.
        path.mkdir(mode=0o700)
        token = mark_build(path)
        with record.open('x') as stream:
            print(identity(owned(path, True)), file=stream)
            if token:
                print(token, file=stream)
    print(path)


def store(label):
    directory, output = active_output(label)
    records = directory / 'records'
    records.mkdir(mode=0o700, exist_ok=True)
    owned(records, True)
    # Nunca se adopta una ruta existente. Un corte deja un archivo sin
    # registrar, por lo que la limpieza conserva la ejecución completa.
    with tempfile.NamedTemporaryFile(dir=output, prefix=label + '.', delete=False) as file:
        shutil.copyfileobj(sys.stdin.buffer, file)
        file.flush()
        file.seek(0)
        result = signature(file)
    path = Path(file.name)
    with (records / path.name).open('x') as record:
        json.dump(result, record)
    print(path)


def closed_run(directory, cutoff):
    work, feature, output = inspect_run(directory)
    for name in ('state', 'cleanup'):
        require(not os.path.lexists(work / name / feature), 'tarea activa o retenida')
    require(not os.path.lexists(work / ('launch-' + feature)), 'arranque pendiente')
    require((directory / 'closed').is_dir(), 'sin cierre confirmado')
    closed = owned(directory / 'closed', True)
    require(max(closed.st_mtime, closed.st_ctime) <= cutoff, 'cierre reciente')
    return output


def allocated(path, seen, shared):
    """Bloques del volumen de la carpeta. Un inodo enlazado solo cuenta una vez."""
    def stop(error):
        raise error

    root_info = path.lstat()
    total = root_info.st_blocks * 512
    for root, dirs, files in os.walk(path, onerror=stop):
        for name in dirs + files:
            info = os.lstat(os.path.join(root, name))
            if info.st_dev != root_info.st_dev:
                if name in dirs:
                    dirs.remove(name)
                continue
            if info.st_nlink > 1 and not stat.S_ISDIR(info.st_mode):
                key = (info.st_dev, info.st_ino)
                if key in seen or key in shared:
                    continue
                seen.add(key)
            total += info.st_blocks * 512
    return total


def build_dirs(directory, output, seen, shared):
    """Carpetas registradas por --build-dir. Se conservan para revisión manual,
    pero no impiden retirar los archivos registrados por --store."""
    adapters = directory / 'adapters'
    if not os.path.lexists(adapters):
        return {}
    owned(adapters, True)
    found = {}
    for label in sorted(os.listdir(adapters)):
        require(LABEL.fullmatch(label), 'registro de adaptador inválido')
        record = adapters / label
        path = output / label
        require(os.path.lexists(path), 'falta el directorio del adaptador ' + label)
        verify_build(path, record)
        found[label] = allocated(path, seen, shared)
    return found


def review(directory, args, seen, shared):
    cutoff = time.time() - args.older_hours * 3600
    output = closed_run(directory, cutoff)
    builds = build_dirs(directory, output, seen, shared)
    records = directory / 'records'
    names = set(os.listdir(output)) - set(builds)
    if not names:
        return 'sin salidas desechables', 0, builds
    require(records.is_dir(), 'salidas sin registrar')
    owned(records, True)
    stored = set(os.listdir(records))
    require(not stored & set(builds), 'registro duplicado')
    require(names == stored, 'archivos ajenos o inventario incompleto')
    require(sys.platform == 'linux' and hasattr(fcntl, 'F_SETLEASE') and shutil.which('lsof'),
            'se necesitan Linux, leases y lsof para comprobar actividad')
    active = subprocess.run(['lsof', '-nP', '-w', '+D', output], capture_output=True, timeout=20)
    require(active.returncode == 1 and not active.stdout and not active.stderr, 'actividad o comprobación incierta')
    with contextlib.ExitStack() as stack:
        fd = os.open(output, os.O_DIRECTORY | os.O_NOFOLLOW)
        stack.callback(os.close, fd)
        require(identity(os.fstat(fd)) == identity(owned(output, True)), 'directorio sustituido')
        verified = {}
        size = 0
        for name in sorted(names):
            info = owned(output / name)
            require(info.st_dev == os.fstat(fd).st_dev, 'otro volumen')
            record = records / name
            owned(record)
            raw = os.open(name, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            file = stack.enter_context(os.fdopen(raw, 'r+b'))
            # Si otro proceso ya abrió el archivo, el kernel deniega el lease.
            fcntl.fcntl(file, fcntl.F_SETLEASE, fcntl.F_WRLCK)
            saved = json.loads(record.read_bytes())
            require(signature(file) == saved, 'salida modificada')
            verified[name] = (file, saved)
            size += info.st_blocks * 512
        require(size >= args.min_kib * 1024, 'por debajo del tamaño mínimo')
        for label in builds:
            verify_build(output / label, directory / 'adapters' / label, cleaning=True)
        if not args.apply:
            return 'candidata', size, builds
        closed_run(directory, cutoff)
        require(names == set(os.listdir(fd)) - set(builds), 'contenido cambiado')
        for name, (file, saved) in verified.items():
            current = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require([identity(current), current.st_ctime_ns, current.st_size] == saved[:3]
                    and fcntl.fcntl(file, fcntl.F_GETLEASE) == fcntl.F_WRLCK, 'actividad concurrente')
            os.unlink(name, dir_fd=fd)
        return 'retirada', size, builds


def verified_builds():
    """Una instantánea para inventory. Nunca se usa para autorizar el borrado."""
    base = Path.cwd() / '.agent-team' / 'runs'
    for directory in base.glob('run.*'):
        adapters = directory / 'adapters'
        try:
            if not os.path.lexists(adapters):
                continue
            _, _, output = inspect_run(directory)
            owned(adapters, True)
            labels = os.listdir(adapters)
        except (ValueError, OSError, RuntimeError):
            continue
        for label in labels:
            if not LABEL.fullmatch(label):
                continue
            try:
                verify_build(output / label, adapters / label)
            except (ValueError, OSError):
                continue
            print(directory.name, label)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    target = parser.add_mutually_exclusive_group()
    target.add_argument('--store', metavar='ETIQUETA')
    target.add_argument('--build-dir', metavar='ADAPTADOR')
    target.add_argument('--verify-build', type=Path, metavar='CARPETA')
    target.add_argument('--verified-builds', action='store_true')
    parser.add_argument('--older-hours', type=int, default=168)
    parser.add_argument('--min-kib', type=int, default=0)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.verified_builds:
        require(not args.apply, 'opciones incompatibles')
        verified_builds()
        return
    if args.verify_build is not None:
        path = args.verify_build
        require(not args.apply and LABEL.fullmatch(path.name), 'carpeta inválida')
        _, _, output = inspect_run(path.parent.parent)
        require(path.parent == output, 'carpeta ajena')
        verify_build(path, path.parent.parent / 'adapters' / path.name)
        return
    if args.build_dir is not None:
        require(not args.apply, 'opciones incompatibles')
        build_dir(args.build_dir)
        return
    if args.store is not None:
        require(not args.apply, 'opciones incompatibles')
        store(args.store)
        return
    require(args.older_hours >= 0 and args.min_kib >= 0, 'límites negativos')
    base = Path.cwd() / '.agent-team' / 'runs'
    require(not base.is_symlink() and not base.parent.is_symlink(), 'raíz enlazada')
    if hasattr(signal, 'SIGIO'):
        signal.signal(signal.SIGIO, signal.SIG_IGN)
    total = kept = 0
    shared = set()
    for directory in sorted(base.glob('run.*')):
        try:
            # Un inventario rechazado no consume los inodos de otros informes.
            seen = set()
            reason, size, builds = review(directory, args, seen, shared)
            shared.update(seen)
            total += size
            kept += sum(builds.values())
            line = f'{directory.name}: {reason}, {size} bytes'
            if builds:
                labels = ', '.join(f'{label} {n}' for label, n in builds.items())
                line += f' · compilación conservada: {sum(builds.values())} bytes ({labels})'
            print(line)
        except (ValueError, OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            print(f'{directory.name}: se conserva ({exc})')
    print(('Retirados' if args.apply else 'Candidatos') + f': {total} bytes asignados')
    if kept:
        print(f'Compilación conservada para revisión manual: {kept} bytes asignados')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
