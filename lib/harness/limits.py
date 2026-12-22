"""Lee ventanas de cuota. Nunca inicia un turno ni compra créditos."""
import datetime
import json
import math
import os
import select
import subprocess
import tempfile
import time


def unique_fields(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def window(minutes, percent, reset):
    if (type(minutes) is not int or not 1 <= minutes <= 525600 or
            type(percent) not in (int, float) or not math.isfinite(percent) or
            not 0 <= percent <= 100 or type(reset) is not int or not 0 < reset < 10**10):
        raise ValueError
    return [minutes, round(100 - percent, 6), reset]


def snapshot(windows, blocked):
    now = int(time.time())
    if not windows or any(row[2] <= now for row in windows):
        raise ValueError
    return dict(at=now, windows=windows, blocked=blocked or any(row[1] == 0 for row in windows))


def claude_limits(event):
    windows = []
    if 'rate_limits' in event:  # statusLine de Claude Code
        limits = event['rate_limits']
        blocked = False
        if 'spend_limit' in limits:
            raise ValueError
        for key, minutes in [('five_hour', 300), ('seven_day', 10080)]:
            if limits.get(key) is not None:
                row = limits[key]
                windows.append(window(minutes, row['used_percentage'], row['resets_at']))
    else:  # rate_limit_event del cliente sin interfaz
        info = event['rate_limit_info']
        blocked = info.get('status') != 'allowed' or info.get('isUsingOverage') is not False
        for key, minutes in [('five_hour', 300), ('seven_day', 10080)]:
            row = info['unifiedWindows'].get(key)
            if row is not None:
                used = row['utilization']
                if type(used) not in (int, float) or not 0 <= used <= 1:
                    raise ValueError
                windows.append(window(minutes, used * 100, row['resetsAt']))
                blocked |= row.get('status') != 'allowed'
    return snapshot(windows, blocked)


def codex_limits(result):
    main = result['rateLimits']
    if main.get('limitId') not in ('codex', None):
        raise ValueError
    blocked = (result.get('ordinaryUsageAllowed', True) is not True or
               main.get('rateLimitReachedType') is not None)
    rows = [main[key] for key in ('primary', 'secondary') if main.get(key) is not None]
    return snapshot([window(r['windowDurationMins'], r['usedPercent'], r['resetsAt'])
                     for r in rows], blocked)


def read_codex():
    # El protocolo por stdio responde también con notificaciones asíncronas.
    with tempfile.TemporaryDirectory() as cwd, subprocess.Popen(
            ['codex', 'app-server', '--stdio', '-c', 'forced_login_method="chatgpt"'],
            cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, bufsize=0) as cli:
        buf = bytearray()
        deadline = time.monotonic() + 12

        def send(method, params, idx=None):
            msg = dict(method=method, params=params)
            if idx is not None:
                msg['id'] = idx
            cli.stdin.write(json.dumps(msg).encode() + b'\n')

        def receive(idx):
            while time.monotonic() < deadline:
                if b'\n' not in buf:
                    if not select.select([cli.stdout], [], [], max(0, deadline-time.monotonic()))[0]:
                        break
                    data = os.read(cli.stdout.fileno(), 65536)
                    if not data or len(buf) > 1048576:
                        break
                    buf.extend(data)
                    continue
                line, _, rest = buf.partition(b'\n')
                buf[:] = rest
                event = json.loads(line, object_pairs_hook=unique_fields)
                if event.get('id') == idx:
                    return event['result']
            raise ValueError

        try:
            send('initialize', dict(clientInfo=dict(name='harness_local', title='Harness', version='1.0')), 1)
            receive(1)
            send('initialized', {})
            send('account/rateLimits/read', {}, 2)
            return codex_limits(receive(2))
        finally:
            cli.terminate()
            try:
                cli.wait(timeout=2)
            except subprocess.TimeoutExpired:
                cli.kill()


def describe(data):
    for minutes, remaining, reset in data['windows']:
        stamp = datetime.datetime.fromtimestamp(reset, datetime.timezone.utc)
        period = {300: '5 h', 10080: '7 días'}.get(minutes, f'{minutes} min')
        print(f'  {period} · disponible {remaining:g}% · reinicio {stamp:%Y-%m-%d %H:%M UTC}')
