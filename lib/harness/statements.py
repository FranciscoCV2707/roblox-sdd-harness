"""Totales administrativos ya exportados. No se asignan a una ronda."""
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import json
import re

from limits import unique_fields


def stamp(value, provider):
    if provider == 'openai':
        if type(value) is not int or not 0 < value < 10**10:
            raise ValueError
        return datetime.fromtimestamp(value, timezone.utc)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z', value):
        raise ValueError
    return datetime.fromisoformat(value[:-1] + '+00:00')


def charge(row, provider):
    if provider == 'openai':
        if row['object'] != 'organization.costs.result' or row['amount']['currency'] != 'usd':
            raise ValueError
        value = row['amount']['value']
        if type(value) not in (Decimal, int):
            raise ValueError
        value = Decimal(value)
    else:
        # /v1/organizations/cost_report expresa USD en centavos decimales.
        if row['currency'] != 'USD' or not re.fullmatch(r'-?\d{1,15}(?:\.\d{1,15})?', row['amount']):
            raise ValueError
        value = Decimal(row['amount']) / 100
    if not value.is_finite() or abs(value) >= 10**15 or value.as_tuple().exponent < -20:
        raise ValueError
    return value


def report_statements(folder):
    for provider in ('openai', 'anthropic'):
        path = folder/(provider + '-costs.json')
        try:
            if path.is_symlink():
                raise ValueError
            if not path.exists():
                continue
            if not path.is_file() or path.stat().st_size > 16_777_216:
                raise ValueError
            data = json.loads(path.read_bytes(), object_pairs_hook=unique_fields, parse_float=Decimal)
            if data['has_more'] is not False or data.get('next_page') or not isinstance(data['data'], list):
                raise ValueError
            start = end = None
            total = Decimal(0)
            with localcontext() as context:
                context.prec = 48
                for item in data['data']:
                    keys = ('start_time', 'end_time') if provider == 'openai' else ('starting_at', 'ending_at')
                    a, b = (stamp(item[k], provider) for k in keys)
                    if a >= b or (end and a != end) or not isinstance(item['results'], list):
                        raise ValueError
                    start = start or a
                    end = b
                    for row in item['results']:
                        total += charge(row, provider)
            if not end:
                raise ValueError
            print(f'Coste de organización según exportación · {provider} · {total:f} USD · '
                  f'{start.isoformat()} a {end.isoformat()} · sin asignar a rondas')
        except (ValueError, TypeError, OSError, KeyError, ArithmeticError, RecursionError):
            raise SystemExit(f'Revisa {path.name}. Se requiere un informe completo y periodos consecutivos en USD.')
