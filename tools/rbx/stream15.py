"""Transferencias con memoria acotada y comprobación de contenido antes de publicar."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import gameplan as gp, toolchain as tc

BLOCK = 192 * 1024  # Múltiplo de tres para Base64 sin relleno entre bloques.


def transfer(source, output=None, expected=None, encode=None):
    digest = hashlib.sha256()
    for part in iter(lambda: source.read(BLOCK), b""):
        digest.update(part)
        if output is not None:
            output.write(encode(part) if encode else part)
    actual = digest.hexdigest()
    if expected is not None and expected != actual:
        raise ValueError("El contenido cambió durante la transferencia.")
    return actual


@contextmanager
def atomic(path):
    path = gp.local(path.parent, path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with handle:
            yield handle
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def copy(source, target, expected=None):
    with gp.local(source.parent, source.name).open("rb") as src, atomic(target) as dest:
        return transfer(src, dest, expected)


def add(archive, name, source, size, expected=None):
    if name in archive.NameToInfo:
        raise ValueError("Nombre repetido en el proyecto.")
    member = ZipInfo(name)
    member.file_size = size
    member.compress_type = ZIP_DEFLATED
    with archive.open(member, "w") as output:
        digest = transfer(source, output, expected)
    if member.file_size != size:
        raise ValueError("El tamaño cambió durante la compresión.")
    return digest


def add_file(archive, name, path, expected):
    with gp.local(path.parent, path.name).open("rb") as source:
        return add(archive, name, source, os.fstat(source.fileno()).st_size, expected)


def verify(path, hashes):
    # Leer cada entrada hasta EOF también verifica su CRC mediante ZipExtFile.
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(hashes) or set(names) != set(hashes):
            raise ValueError("El inventario del ZIP difiere de la entrega.")
        for name in names:
            with archive.open(name) as source:
                transfer(source, expected=hashes[name])
    return tc.file_sha(path)
