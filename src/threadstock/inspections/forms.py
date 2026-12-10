from hashlib import blake2s
import json

from ..spools import Range, integer, reel, reference


def post_worker(state, ticket, batch, bench, generation, rows):
    reference(ticket, 'ticket')
    reference(batch, 'batch')
    reference(bench, 'inspection bench')
    integer(generation, 'generation', 1)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12000:
        raise ValueError('reading ticket needs 1–12000 marks')
    normalized = []
    used = set()
    for value in rows:
        row = check_row(state, batch, value)
        key = row['spool'], row['point'], row['revision']
        if key in used:
            raise ValueError('repeated inspection point revision within one ticket')
        used.add(key)
        normalized.append(row)
    normalized.sort(key=lambda row: (row['spool'], row['point'], row['revision']))
    body = {'ticket': ticket, 'bench': bench, 'batch': batch, 'generation': generation, 'rows': normalized}
    fingerprint = blake2s(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    candidate = body | {'digest': fingerprint}
    current = state['readings'].get(ticket)
    if current is not None and current != candidate:
        raise ValueError('inspection ticket has already been submitted')
    state['readings'][ticket] = candidate
    return ticket_summary(candidate)


def check_row(state, batch, row):
    fields = {'spool', 'point', 'revision', 'span'}
    if not isinstance(row, dict) or set(row) != fields:
        raise ValueError('reading must contain spool, point, revision and span')
    coil = reel(state, row['spool'])
    if coil['batch'] != batch:
        raise ValueError('inspection names another return batch')
    reference(row['point'], 'inspection point')
    integer(row['revision'], 'reading revision', 1)
    return row | {'span': Range.read(row['span'], coil['length']).pair()}


def ticket_summary(ticket):
    measured = sum(row['span'][1] - row['span'][0] for row in ticket['rows'])
    return {key: ticket[key] for key in ('ticket', 'bench', 'batch', 'generation', 'digest')} | {
        'points': len(ticket['rows']), 'raw_marked_mm': measured}


def get_ticket(state, ticket):
    if ticket not in state['readings']:
        raise LookupError('no such bench ticket')
    return state['readings'][ticket]
