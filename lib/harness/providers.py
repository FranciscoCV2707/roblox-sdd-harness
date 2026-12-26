"""Solo los recibos de cargo o cobertura confirmada liquidan una reserva."""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

# Con -I Python excluye la carpeta del script. Solo se carga la biblioteca instalada.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from subscriptions import protected, record, require_ready, save_limits
from limits import claude_limits
from statements import report_statements


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def require(condition):
    if not condition:
        raise ValueError


IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_./:+-]{0,159}')


def label(value):
    require(IDENTIFIER.fullmatch(value))
    return value


def count(value):
    require(type(value) is int and 0 <= value < 10**12)
    return value


def usd(value):
    require(type(value) in (float, int, Decimal))
    number = Decimal(str(value))
    require(number.is_finite() and 0 <= number < 10**6 and number.as_tuple().exponent >= -30)
    return format(number, 'f')


def tokens(provider, model, inputs, outputs):
    return dict(provider=label(provider), model=label(model),
                input_tokens=count(inputs), output_tokens=count(outputs))


def claude(raw):
    obj = json.loads(raw, object_pairs_hook=unique_fields)
    require(obj['type'] == 'result' and obj['subtype'] == 'success' and obj['is_error'] is False)
    usage = obj['usage']
    models = obj.get('modelUsage', {})
    inputs = count(usage['input_tokens']) + count(usage.get('cache_read_input_tokens', 0))
    inputs += count(usage.get('cache_creation_input_tokens', 0))
    model = next(iter(models)) if len(models) == 1 else ('multiple' if models else 'unknown')
    sources = {m.get('provider', 'unknown') for m in models.values()}
    provider = next(iter(sources)) if len(sources) == 1 else ('multiple' if sources else 'unknown')
    data = tokens('anthropic' if provider == 'firstParty' else provider, model, inputs, usage['output_tokens'])
    data['cache_read'] = count(usage.get('cache_read_input_tokens', 0))
    data['cache_write'] = count(usage.get('cache_creation_input_tokens', 0))
    if obj.get('total_cost_usd') is not None:
        data['reported_usd'] = usd(obj['total_cost_usd'])
        data['basis'] = 'list' if models and all(
            m.get('costBasis') == 'list' for m in models.values()) else 'reported'
    return obj['result'], data


def codex(raw):
    inputs = outputs = turns = cached = 0
    active = False
    answer = None
    for line in raw.splitlines():
        event = json.loads(line, object_pairs_hook=unique_fields)
        kind = event['type']
        require(kind not in ('error', 'turn.failed'))
        if kind == 'turn.started':
            require(not active)
            active, answer = True, None
        elif kind == 'item.completed' and event['item']['type'] == 'agent_message':
            require(active)
            answer = event['item']['text']
        elif kind == 'turn.completed':
            require(active and isinstance(answer, str))
            active = False
            turns += 1
            # cached_input_tokens ya está incluido en input_tokens.
            part = count(event['usage'].get('cached_input_tokens', 0))
            require(part <= count(event['usage']['input_tokens']))
            cached += part
            inputs += count(event['usage']['input_tokens'])
            outputs += count(event['usage']['output_tokens'])
    require(turns and not active)
    return answer, dict(tokens('openai', 'unknown', inputs, outputs), cache_read=cached)


def endpoint(client, path, body=None):
    if protected():
        sys.exit('En modo de suscripción están desactivadas las consultas HTTP.')
    if client == 'omniroute':
        match = re.fullmatch(r'http://127\.0\.0\.1:([0-9]{1,5})/v1/?',
                             os.environ.get('HARNESS_OMNIROUTE_URL', ''))
        require(match and 0 < int(match[1]) <= 65535)
        conn = http.client.HTTPConnection('127.0.0.1', int(match[1]), timeout=90)
        key = os.environ.get('OMNIROUTE_API_KEY', '')
        prefix = '/v1'
    else:
        require(client == 'openrouter')
        conn = http.client.HTTPSConnection('openrouter.ai', timeout=90)
        key = os.environ.get('OPENROUTER_API_KEY', '')
        prefix = '/api/v1'
    require(key and not any(c.isspace() for c in key))
    headers = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}
    try:
        conn.request('POST' if body else 'GET', prefix + path,
                     json.dumps(body) if body else None, headers)
        response = conn.getresponse()
        require(response.status == 200)
        raw = response.read(4_194_305)
        require(len(raw) < 4_194_305)
        return json.loads(raw, parse_float=Decimal, object_pairs_hook=unique_fields)
    finally:
        conn.close()


def chat(client, obj):
    require('error' not in obj and len(obj['choices']) == 1)
    choice = obj['choices'][0]
    require(choice['finish_reason'] == 'stop')
    usage = obj['usage']
    data = tokens(client, obj['model'], usage['prompt_tokens'], usage['completion_tokens'])
    if usage.get('cost') is not None:
        amount = usd(usage['cost'])
        if client == 'openrouter':
            # Solo la respuesta HTTPS directa acredita el cargo de la cuenta.
            data.update(basis='billed', receipt_id=label(obj['id']), charged_usd=amount,
                        cost_micro_usd=count(int((Decimal(amount)*10**6).to_integral_value(ROUND_CEILING))))
        else:
            data.update(basis='reported', reported_usd=amount)
    return choice['message']['content'], data


def claude_stream(raw):
    result = None
    latest = None
    for line in raw.splitlines():
        item = json.loads(line, object_pairs_hook=unique_fields)
        if item['type'] == 'rate_limit_event':
            info = item['rate_limit_info']
            if info.get('status') == 'rejected' or info.get('isUsingOverage') is True:
                record('claude', 'exhausted')
            if 'unifiedWindows' in info:
                latest = claude_limits(item)
        if item['type'] == 'result':
            require(result is None)
            result = line
    if latest is not None:
        save_limits('claude', latest)
    require(result is not None)
    return claude(result)


def review_outbound(prompt, workspace=False):
    # Cargar la política de la instalación, nunca la de un worktree bajo revisión.
    root = Path(__file__).resolve().parents[2]
    require(0 <= len(prompt.encode("utf-8")) <= 1048576)
    sys.path.insert(0, str(root))
    try:
        from tools.rbx import privacy19
        privacy19.agent(root, prompt, workspace=workspace)
    finally:
        sys.path.pop(0)


def query(client, model, prompt):
    review_outbound(prompt)
    require_ready(client)
    if client in ('openrouter', 'omniroute'):
        body = dict(model=model, messages=[dict(role='user', content=prompt)], stream=False)
        return chat(client, endpoint(client, '/chat/completions', body))
    if client == 'claude':
        args = ['claude', '-p', '--safe-mode', '--tools', '', '--strict-mcp-config',
                '--no-session-persistence', '--output-format', 'json', '--model', model]
        parse = claude
        if protected():
            args[args.index('json')] = 'stream-json'
            args.append('--verbose')
            parse = claude_stream
    else:
        require(client == 'codex')
        args = ['codex', 'exec', '--no-subagents', '--ignore-user-config', '--sandbox',
                'read-only', '--skip-git-repo-check', '--ephemeral', '--json', '--model', model, '-']
        if protected():
            args[-1:-1] = ['-c', 'forced_login_method="chatgpt"', '-c', 'model_provider="openai"']
        parse = codex
    env = {k: v for k, v in os.environ.items() if k not in ('OPENROUTER_API_KEY', 'OMNIROUTE_API_KEY')}
    with tempfile.TemporaryDirectory() as directory:
        result = subprocess.run(args, input=prompt.encode(), env=env, cwd=directory, timeout=180,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        require(result.returncode == 0)
        return parse(result.stdout)
    except (ValueError, KeyError, TypeError):
        if protected() and re.search(rb'(?i)quota exceeded|usage limit reached|out of credits',
                                     result.stderr + result.stdout):
            record(client, 'exhausted')
        raise


def publish(path, text):
    # Nunca sustituir otro recibo, tampoco si dos informes se ejecutan a la vez.
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w') as tmp:
        tmp.write(text)
        tmp.flush()
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            require(not path.is_symlink() and path.is_file() and path.read_text() == text)


def save(path, data):
    publish(path, json.dumps(data, sort_keys=True) + '\n')


def rounds(root):
    seen = set()
    for line in (root/'rounds.tsv').read_text().splitlines():
        rid, _, _, _, client, _, _ = line.split('\t')
        require(re.fullmatch(r'round\.[A-Za-z0-9]+', rid) and rid not in seen)
        seen.add(rid)
        directory = root/rid
        require(directory.is_dir() and not directory.is_symlink())
        yield directory, label(client)


def read(path):
    require(not path.is_symlink())
    if not path.exists():
        return None
    require(path.is_file() and path.stat().st_size <= 16384)
    obj = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
    require(isinstance(obj, dict))
    return obj


def bill(obj, client, rid):
    require(obj['round_id'] == rid and obj['client'] == client and obj['basis'] in ('billed', 'included'))
    data = tokens(obj['provider'], obj['model'], obj['input_tokens'], obj['output_tokens'])
    digest = hashlib.sha256(label(obj['receipt_id']).encode()).hexdigest()
    data.update(receipt_hash=digest, cost_micro_usd=count(obj['cost_micro_usd']),
                client=client, round_id=rid, basis=obj['basis'])
    if obj['basis'] == 'included':
        require(client in ('claude', 'codex') and data['cost_micro_usd'] == 0 and 'charged_usd' not in obj)
    if 'charged_usd' in obj:
        value = Decimal(obj['charged_usd'])
        data['charged_usd'] = usd(value)
        require(int((value*10**6).to_integral_value(ROUND_CEILING)) == data['cost_micro_usd'])
    return data


def import_observation(inbox, rid, client):
    if not inbox or client not in ('claude', 'codex'):
        return None
    path = inbox/(rid + ('.claude.json' if client == 'claude' else '.codex.jsonl'))
    require(not path.is_symlink())
    if not path.exists():
        return None
    require(path.is_file() and path.stat().st_size <= 16_777_216)
    _, data = (claude if client == 'claude' else codex)(path.read_bytes())
    return data


def equivalent(directory, client, data, rates):
    # Las tarifas se expresan en USD por millón de tokens. Nunca liquidan la reserva.
    model = data['model']
    if model == 'unknown' and (directory/'route.tsv').is_file():
        requested = (directory/'route.tsv').read_text().split('\t')[0].strip()
        if requested and requested != '-':
            model = label(requested)
    if model in ('multiple', 'unknown'):
        return None
    prices = rates.get(client, {}).get(model)
    if prices is None:
        return None
    read_tokens = count(data.get('cache_read', 0))
    written = count(data.get('cache_write', 0))
    regular = count(data['input_tokens']) - read_tokens - written
    require(regular >= 0)
    amounts = {'input': regular, 'output': count(data['output_tokens']),
               'cache_read': read_tokens, 'cache_write': written}
    def compute(table):
        if not isinstance(table, dict) or any(key not in table for key, n in amounts.items() if n):
            return None
        total = sum(n*Decimal(usd(table[key])) for key, n in amounts.items() if n)
        return total / Decimal(1000000)

    amount = compute(prices)
    if amount is None:
        return None
    return model, amount, compute(rates.get('reference'))


def receipt_batch(inbox):
    """Exportación por proyecto. Validar el lote completo antes de guardar."""
    rows = {}
    if not inbox:
        return rows
    path = inbox/'receipts.jsonl'
    require(not path.is_symlink())
    if not path.exists():
        return rows
    require(path.is_file() and path.stat().st_size <= 16_777_216)
    for line in path.read_bytes().splitlines():
        require(0 < len(line) <= 16384)
        item = json.loads(line, object_pairs_hook=unique_fields)
        rid = item['round_id']
        require(re.fullmatch(r'round\.[A-Za-z0-9]+', rid) and rid not in rows)
        rows[rid] = item
    return rows


def reconcile(root, inbox, report=False, persist=True):
    if inbox:
        inbox = Path(inbox)
        require(inbox.is_absolute() and inbox.is_dir() and not inbox.is_symlink()
                and inbox.stat().st_uid == os.getuid() and not inbox.stat().st_mode & 0o077
                and Path.cwd().resolve() not in (inbox.resolve(), *inbox.resolve().parents))
    if report and inbox:
        report_statements(inbox)
    batch = receipt_batch(inbox)
    require(not root.is_symlink() and not (root/'rounds.tsv').is_symlink())
    if not (root/'rounds.tsv').exists():
        require(not batch)
        return {}
    proofs = {}
    seen = set()
    pending = []
    estimates = []
    observations = []
    rates = (read(Path('docs/team-rates.json')) or {}) if report else {}
    equivalents = defaultdict(lambda: [0, Decimal(0), Decimal(0)])
    totals = defaultdict(lambda: [0, 0, 0, Decimal(0)])
    for directory, client in rounds(root):
        rid = directory.name
        try:
            receipt = read(directory/'billed.json')
            external = read(inbox/(rid+'.json')) if inbox else None
            for source in (external, batch.pop(rid, None)):
                if source is None:
                    continue
                candidate = bill(source, client, rid)
                require(receipt is None or receipt == candidate)
                receipt = candidate
            observed = read(directory/'observed.json')
            imported = import_observation(inbox, rid, client)
            if imported is not None:
                require(observed is None or observed == imported)
                observed = imported
                observations.append((directory, observed))
            if receipt is not None:
                require(receipt['client'] == client and receipt['round_id'] == rid and
                        receipt['basis'] in ('billed', 'included') and re.fullmatch('[0-9a-f]{64}', receipt['receipt_hash']))
                if receipt['basis'] == 'included':
                    require(client in ('claude', 'codex') and receipt['cost_micro_usd'] == 0
                            and 'charged_usd' not in receipt)
                key = (receipt['provider'], receipt['receipt_hash'])
                require(key not in seen)
                seen.add(key)
                if observed is not None:
                    require(observed['provider'] in ('unknown', 'multiple', receipt['provider']))
                    require(all(receipt[k] == observed[k] for k in ('input_tokens', 'output_tokens')))
                    require(observed['model'] in ('unknown', 'multiple', receipt['model']))
                line = '{}\t{}\t{}\n'.format(*(count(receipt[k]) for k in
                                            ('input_tokens', 'output_tokens', 'cost_micro_usd')))
                path = directory/'usage.tsv'
                require(not path.is_symlink() and (not path.exists() or (
                    path.is_file() and path.stat().st_size <= 64 and path.read_text() == line)))
                proofs[rid] = receipt
                pending.append((directory, receipt, line))
            data = receipt if receipt is not None else observed
            if data is None:
                continue
            basis = data.get('basis', 'unknown')
            require(basis in (('billed', 'included') if receipt is not None else ('list', 'reported', 'unknown')))
            provider, model = label(data['provider']), label(data['model'])
            row = totals[client, provider, model, basis]
            row[0] += 1
            row[1] += count(data['input_tokens'])
            row[2] += count(data['output_tokens'])
            if observed is not None:
                estimate = equivalent(directory, client, observed, rates) if rates else None
                if estimate is not None:
                    subtotal = equivalents[client, estimate[0]]
                    subtotal[0] += 1
                    subtotal[1] += estimate[1]
                    if estimate[2] is None:
                        subtotal[2] = None
                    elif subtotal[2] is not None:
                        subtotal[2] += estimate[2]
                estimates.append((directory, count(observed['input_tokens']) + count(observed['output_tokens'])))
            if receipt is not None:
                value = Decimal(data.get('charged_usd', Decimal(data['cost_micro_usd'])/10**6))
                require(int((value*10**6).to_integral_value(ROUND_CEILING)) == data['cost_micro_usd'])
                row[3] += Decimal(usd(value))
            elif basis != 'unknown':
                row[3] += Decimal(usd(Decimal(data['reported_usd'])))
        except (KeyError, TypeError, ValueError, OSError, ArithmeticError):
            sys.exit('Revisa el recibo de ' + rid + ' y su posible duplicación')
    require(not batch)
    if not persist:
        return proofs
    for directory, data in observations:
        save(directory/'observed.json', data)
    for directory, total in estimates:
        publish(directory/'observed.tokens', f'{total}\n')
    for directory, receipt, line in pending:
        save(directory/'billed.json', receipt)
        publish(directory/'usage.tsv', line)
    if report:
        for key, (n, inp, out, amount) in sorted(totals.items()):
            client, provider, model, basis = key
            price = 'importe desconocido' if basis == 'unknown' else f'{basis} {amount:f} USD'
            if basis == 'included':
                price = 'cubierto por suscripción según recibo'
            unit = 'ronda' if n == 1 else 'rondas'
            print(f'{client} / {provider} / {model} · {n} {unit} · {inp} entrada, {out} salida · {price}')
        for (client, model), (n, amount, reference) in sorted(equivalents.items()):
            print(f'Equivalente estimado · {client} / {model} · {n} muestra(s) · {amount:f} USD')
            if reference is not None:
                print(f'  Ahorro estimado frente a la tarifa de referencia · {reference - amount:f} USD')

    return proofs


def main(action, *args):
    if action in ('privacy-prompt', 'privacy-workspace'):
        try:
            review_outbound(sys.stdin.buffer.read(1048577).decode("utf-8"), action == "privacy-workspace")
        except ValueError:
            sys.exit("Salida bloqueada por privacidad. Revisa la política del proyecto y el encargo.")
    elif action in ('models', 'gateway-check'):
        ids = (item['id'] for item in endpoint('omniroute', '/models')['data'])
        models = sorted({model for model in ids if IDENTIFIER.fullmatch(model)})
        require(models)
        if action == 'models':
            print(*models, sep='\n')
        else:
            require(args[0] in models)
    elif action in ('sync', 'report'):
        reconcile(Path(args[0]), args[1], action == 'report')
    elif action == 'observe':
        root, rid = Path(args[0]), args[1]
        directory, client = next(pair for pair in rounds(root) if pair[0].name == rid)
        _, data = {'claude': claude, 'codex': codex}[client](sys.stdin.buffer.read())
        charged = read(directory/'billed.json')
        if charged is not None:
            require(all(charged[k] == data[k] for k in ('input_tokens', 'output_tokens')))
            require(data['model'] in ('unknown', 'multiple', charged['model']))
        save(directory/'observed.json', data)
    elif action == 'query':
        client, model, path = args
        directory = Path(path)
        answer, data = query(client, label(model), sys.stdin.read())
        require(isinstance(answer, str))
        if data.get('basis') == 'billed':
            data.update(client=client, round_id=directory.name)
            save(directory/'billed.json', bill(data, client, directory.name))
            reconcile(directory.parent, '')
        else:
            save(directory/'observed.json', data)
        print(answer)
    else:
        raise ValueError


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError, IndexError, StopIteration,
            RecursionError, AttributeError, http.client.HTTPException, subprocess.SubprocessError):
        sys.exit('No se pudo validar el proveedor o el recibo. Revisa la reserva antes de reintentar.')
