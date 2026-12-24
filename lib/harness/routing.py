"""Selección local y determinista. La tarea nunca suministra nombres de modelo."""
import fnmatch
import json
import os
from pathlib import Path
import re
import sys
from statistics import median

if __package__:
    from . import subscriptions
else:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import subscriptions


def select(feature, role, client, reason, profile, critical, routing=True):
    features = json.loads(Path('feature_list.json').read_text(encoding='utf8'))
    item, = [f for f in features if f['name'] == feature]
    if role not in ('implementer', 'reviewer', 'spec_author', 'query'):
        raise ValueError
    if client not in ('claude', 'codex', 'opencode', 'omniroute', 'openrouter'):
        raise ValueError
    if routing:
        policy = json.loads(Path('docs/team-models.json').read_text(encoding='utf8'))
        allowed = policy[client]
        for tier in ('light', 'standard', 'complex'):
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_./:+-]{0,159}', allowed[tier]):
                raise ValueError
    levels = ('', 'lite', 'standard', 'full')
    profile = max(profile, os.environ.get('HARNESS_PROFILE', ''), key=levels.index)
    files = item.get('files_affected', [])
    dependencies = item.get('depends_on', [])
    if any(not isinstance(group, list) or not all(isinstance(v, str) and v for v in group)
           for group in (files, dependencies)):
        raise ValueError
    if profile == 'full':
        tier, cause = 'complex', 'full'
    elif role == 'reviewer':
        tier, cause = 'complex', 'revision'
    elif reason != 'nueva':
        tier, cause = 'complex', 'reintento'
    elif critical and (not files or any(
            fnmatch.fnmatchcase((path[2:] if path.startswith('./') else path), pattern)
            for path in files for pattern in critical.split())):
        tier, cause = 'complex', 'ruta-critica'
    elif item.get('priority') in ('P0', 'P1') or len(files) >= 5 or len(dependencies) >= 2:
        tier, cause = 'complex', 'prioridad-o-alcance'
    elif len(files) == 1 and not dependencies and profile in ('', 'lite'):
        tier, cause = 'light', 'acotada'
    else:
        tier, cause = 'standard', 'normal'
    # Solo escalar con permiso explícito. Nunca bajar Full, revisión o reintento.
    if routing and tier != 'complex' and os.environ.get('TEAM_ADAPTIVE_ROUTING') == '1':
        recent = history(role, client, (allowed[tier], tier))[:3]
        if len(recent) == 3 and sum(not ok for ok, _, _ in recent) >= 2:
            tier = 'standard' if tier == 'light' else 'complex'
            cause = 'fallos-recientes'
    return allowed[tier] if routing else '-', tier, cause


def history(role, client, route, *, project=Path(".")):
    """Solo rondas cerradas del mismo rol, cliente, modelo solicitado y nivel."""
    root = project / '.agent-team' / 'usage'
    ledger = root/'rounds.tsv'
    samples = []
    if ledger.is_symlink() or root.is_symlink() or root.parent.is_symlink():
        raise ValueError("No se admite un historial enlazado")
    if not ledger.exists():
        return samples
    for line in reversed(ledger.read_text().splitlines()):
        rid, _, _, previous_role, previous_client, _, _ = line.split('\t')
        if (role, client) != (previous_role, previous_client):
            continue
        if not re.fullmatch(r'round\.[a-zA-Z0-9]+', rid):
            raise ValueError
        folder = root/rid
        if folder.is_symlink() or any((folder / filename).is_symlink() for filename in (
            "outcome.tsv", "route.tsv", "usage.tsv", "observed.json"
        )):
            raise ValueError
        try:
            status, duration = (folder/'outcome.tsv').read_text().split()
            if tuple((folder/'route.tsv').read_text().split()[:2]) != route[:2]:
                continue
        except FileNotFoundError:
            continue
        if status not in ('ok', 'failed') or not duration.isdecimal():
            raise ValueError
        tokens = None
        if (folder/'usage.tsv').is_file():
            inp, out, _ = (folder/'usage.tsv').read_text().split()
            if not inp.isdecimal() or not out.isdecimal():
                raise ValueError("Recibo de consumo inválido")
            tokens = int(inp) + int(out)
        elif (folder/'observed.json').is_file():
            obs = json.loads((folder/'observed.json').read_bytes())
            parts = obs['input_tokens'], obs['output_tokens']
            if any(type(n) is not int or n < 0 for n in parts):
                raise ValueError("Observación inválida")
            tokens = sum(parts)
        samples.append((status == 'ok', int(duration), tokens))
        if len(samples) == 30:
            break
    return samples


def rank(samples):
    # Con pocas observaciones se conserva la prioridad por carga y orden del equipo.
    if len(samples) < 3:
        return (0.5, float('-inf'), float('-inf'))
    wins = [item for item in samples if item[0]]
    costs = [item[2] for item in wins if item[2] is not None]
    return ((len(wins)+1)/(len(samples)+2),
            -median(costs) if len(costs) == len(wins) and wins else float('-inf'),
            -median(item[1] for item in wins) if wins else float('-inf'))


def priority(samples, remaining, tier):
    """Protege la calidad y evita agotar una ventana corta en una tarea larga."""
    quality, cost, elapsed = rank(samples)
    minimum = {"light": 5, "standard": 10, "complex": 20}[tier]
    constrained = remaining is not None and remaining < minimum
    return quality, not constrained, cost, elapsed, remaining if remaining is not None else -1


def choose(feature, role, reason, profile, critical, routing, pinned, excluded, pool):
    options = []
    for client in pool.split():
        if (pinned and client != pinned) or client in excluded.split() or not subscriptions.ready(client):
            continue
        try:
            route = select(feature, role, client, reason, profile, critical, routing == '1')
        except KeyError:
            if not pinned:
                continue
            raise
        samples = history(role, client, route)
        try:
            quota = subscriptions.observed(client)
            remaining = min(w[1] for w in quota['windows']) if quota else None
            if quota and (quota['blocked'] or remaining <= 0):
                continue
        except subscriptions.LIMIT_ERRORS:
            continue
        options.append((priority(samples, remaining, route[1]), client, route, len(samples)))
    if not options:
        sys.exit('Pausa sin envío. Revisa team quota, la sesión, la política de modelos y la independencia del rol.')
    _, client, route, size = max(options, key=lambda option: option[0])
    return client, *route, str(size)


if __name__ == '__main__':
    try:
        result = choose(*sys.argv[2:]) if sys.argv[1] == '--choose' else select(*sys.argv[1:])
        print(*result, sep='\t')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        sys.exit('Revisa la tarea, el historial y los modelos permitidos en docs/team-models.json')
