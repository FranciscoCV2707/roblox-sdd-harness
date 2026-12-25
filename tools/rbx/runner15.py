"""Pruebas de desarrollo explícitas. La validación de entrega nunca consume esta caché."""
import hashlib
import os
import re
import sys

from . import gameplan as gp, meter14, toolchain as tc


def dependencies():
    # Consolidar las dependencias compartidas una sola vez por lote. Ante la duda invalidar.
    index = hashlib.sha256()
    for text in (tc.VERSION, tc.host_key(), sys.version, os.getenv("ROBLOX_ENGINE","auto"),
                 os.getenv("RBX_ACTIVE_PROFILE",""), os.getenv("RBX_TEST_BLENDER","")):
        index.update(text.encode()+b"\0")
    paths = [tc.ROOT/name for name in ("harness.py","rbx.json","default.project.json","feature_list.json",
                                         "template-files.txt","game.plan.json","selene.toml","roblox_harness.yml")]
    for folder in ("src","tools","tests/luau","examples"):
        paths += sorted(p for p in (tc.ROOT/folder).rglob("*") if "__pycache__" not in p.parts and p.is_file())
    for path in paths:
        if path.is_file():
            rel = path.relative_to(tc.ROOT).as_posix()
            index.update(rel.encode()+b"\0"+tc.file_sha(gp.local(tc.ROOT,rel)).encode())
    return index.digest()


def checks(names, fresh):
    if not names:
        return []
    if not all(re.fullmatch("test_[A-Za-z0-9_]{1,80}", s) for s in names):
        raise ValueError("Usa nombres de módulo como test_stress.")
    from .quick14 import marker
    common = dependencies()
    results, pending = [], []
    for name in dict.fromkeys(names):
        path = gp.local(tc.ROOT, f"tests/{name}.py")
        key = hashlib.sha256(common+path.read_bytes()).hexdigest().encode()
        slot, hit = marker(name,key,fresh)
        results.append(dict(module=name,cached=hit))
        if not hit:
            pending.append((slot,key,path))
    if pending:
        # Una sola carga de Python para el lote. Un test omitido nunca se acredita en caché.
        script = """
import sys, unittest
suite = unittest.TestSuite()
for name in sys.argv[1:]:
    cases = unittest.TestLoader().discover('tests', pattern=name+'.py')
    if not cases.countTestCases():
        raise ValueError('Sin casos de prueba para '+name)
    suite.addTests(cases)
r = unittest.TextTestRunner().run(suite)
sys.exit(1 if not r.wasSuccessful() else 2 if r.skipped else 0)
"""
        job = meter14.run([sys.executable,"-X","utf8","-c",script,*(path.stem for _,_,path in pending)],
                          cwd=tc.ROOT, capture_output=True,timeout=600,
                          env={k:v for k,v in os.environ.items() if k!="RBX_MEASURE_FILE"})
        if job.returncode not in (0,2):
            raise ValueError("Fallaron las pruebas Python · "+job.stderr.decode("utf-8","replace")[-1600:])
        if job.returncode == 2:
            raise ValueError("Se omitieron pruebas Python. Completa las dependencias o ejecuta verify.")
        if dependencies()!=common or any(hashlib.sha256(common+p.read_bytes()).hexdigest().encode()!=k
                                        for _,k,p in pending):
            raise ValueError("Cambió el código durante la prueba.")
        for slot,key,_ in pending:
            tc.write(slot,key)
    return results
