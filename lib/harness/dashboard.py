"""Instantánea local sin preguntas a agentes ni escritura de recibos."""
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import re
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers import count, label, read, reconcile, require
from subscriptions import CLIENTS, LIMIT_ERRORS, allowance, observed

WORK = Path('.agent-team')


def usage():
    root = WORK/'usage'
    confirmed = reconcile(root, '', persist=False)
    totals = dict(rounds=0, confirmed=0, pending=0, billed_micro_usd=0,
                  confirmed_tokens=0, observed_tokens_pending=0, reserved_tokens=0,
                  reserved_micro_usd=0, included=0, by_provider={}, pending_ids=[])
    ledger = root/'rounds.tsv'
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            rid, day, _, role, client, reserve, cost = line.split('\t')
            require(date.fromisoformat(day).isoformat() == day)
            require(re.fullmatch(r'round\.[A-Za-z0-9]+', rid))
            require(role in ('implementer', 'reviewer', 'spec_author', 'query'))
            require(reserve.isdecimal() and cost.isdecimal())
            totals['rounds'] += 1
            if rid not in confirmed:
                totals['pending'] += 1
                totals['pending_ids'].append(rid)
                observed = read(root/rid/'observed.json')
                tokens = count(observed['input_tokens']) + count(observed['output_tokens']) if observed else 0
                totals['observed_tokens_pending'] += tokens
                totals['reserved_tokens'] += max(count(int(reserve)), tokens)
                totals['reserved_micro_usd'] += count(int(cost))
                continue
            data = confirmed[rid]
            require(data['client'] == client)
            row = totals['by_provider'].setdefault(label(data['provider']), {})
            item = row.setdefault(role, dict(rounds=0, tokens=0, billed_micro_usd=0))
            item['rounds'] += 1
            tokens = data['input_tokens'] + data['output_tokens']
            item['tokens'] += tokens
            item['billed_micro_usd'] += data['cost_micro_usd']
            totals['confirmed'] += 1
            totals['included'] += int(data['basis'] == 'included')
            totals['confirmed_tokens'] += tokens
            totals['billed_micro_usd'] += data['cost_micro_usd']
    totals['complete'] = totals['rounds'] > 0 and totals['pending'] == 0
    return totals


def quota(client):
    # Nunca iniciar clientes ni refrescar la cuota al mostrar el estado.
    item = dict(declared=allowance(client), observation='missing', windows=[])
    try:
        data = observed(client, auto=False)
        if data:
            item.update(observation='current', at=data['at'], blocked=data['blocked'],
                        windows=[dict(minutes=m, remaining_percent=left, reset_at=reset)
                                 for m, left, reset in data['windows']])
    except LIMIT_ERRORS + (RecursionError,):
        item['observation'] = 'unavailable'
    return item


def snapshot(args, costs):
    limit, occupied, cpus, ram, reason = args
    tasks = []
    for path in sorted((WORK/'state').glob('*')):
        require(path.is_file() and not path.is_symlink())
        fields = dict(line.split('=', 1) for line in path.read_text().splitlines() if '=' in line)
        status = ('unconfirmed' if (WORK/('launch-'+path.name)).exists() else
                  'stopped' if fields.get('stopped') else 'attention' if fields.get('attention')
                  else 'assigned')
        tasks.append(dict(task=label(path.name), role=label(fields['role']), status=status,
                          agent=label(fields['agent']) if fields.get('agent') else None,
                          round=int(fields.get('round', 0))))
    ready = Counter(f['status'] for f in json.loads(Path('feature_list.json').read_text()))
    return dict(schema=1, features=dict(ready), tasks=tasks, billing=costs,
                subscriptions={client: quota(client) for client in CLIENTS},
                retained=sum(1 for _ in (WORK/'cleanup').glob('*')),
                resources=dict(cpu_count=int(cpus) if cpus else None,
                               load_1m=round(os.getloadavg()[0], 2) if hasattr(os, 'getloadavg') else None,
                               ram_available_mib=int(ram) if ram else None,
                               project_free_mib=shutil.disk_usage('.').free // (1024**2),
                               limit=int(limit), occupied=int(occupied), free=max(0, int(limit)-int(occupied)),
                               can_start=not reason, pause_reason=reason or None))


def show(mode, *args):
    require(not WORK.is_symlink())
    costs = usage()
    if mode == 'billing':
        print(json.dumps(costs, sort_keys=True))
        if args == ('--strict',) and not costs['complete']:
            sys.exit(3)
        return
    data = snapshot(args, costs)
    if mode == 'json':
        print(json.dumps(data, sort_keys=True))
        return
    r = data['resources']
    print('CPU {cpu_count} · carga 1 min {load_1m} · RAM disponible {ram_available_mib} MiB · disco libre {project_free_mib} MiB'.format(**r))
    print('Plazas {occupied}/{limit} · libres {free}'.format(**r),
          '· admisión abierta' if r['can_start'] else '· admisión en pausa (' + r['pause_reason'] + ')',
          '· copias retenidas', data['retained'])
    for client, item in data['subscriptions'].items():
        limits = 'sin lectura vigente'
        if item['windows']:
            limits = ' · '.join('{remaining_percent}% restante en {minutes} min'.format(**w)
                                for w in item['windows'])
            if item['blocked']:
                limits += ' · bloqueada'
        print(client, '· cuota declarada', item['declared'], '·', limits)
    print('Recibos {confirmed}/{rounds} · {confirmed_tokens} tokens conciliados · {billed_micro_usd} micro-USD acreditados'.format(**costs))
    if not costs['complete']:
        print('Facturación incompleta · {pending} sin recibo · {observed_tokens_pending} tokens observados pendientes'.format(**costs))


if __name__ == '__main__':
    try:
        show(*sys.argv[1:])
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, RecursionError, AttributeError):
        sys.exit('Estado incompleto. Revisa el inventario y los recibos de las rondas.')
