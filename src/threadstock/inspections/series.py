from collections import defaultdict

from ..spools import Range, integer, reel
from .forms import get_ticket, ticket_summary


def tickets_for(state, batch, generation):
    integer(generation, 'generation', 1)
    records = [row for row in state['readings'].values() if row['batch'] == batch and row['generation'] == generation]
    return sorted(records, key=lambda row: (row['bench'], row['ticket']))


def evidence_rollup(state, batch, generation):
    tickets = tickets_for(state, batch, generation)
    cells = defaultdict(lambda: {'rows': 0, 'marked_mm': 0, 'benches': set()})
    for ticket in tickets:
        for defect in ticket['rows']:
            tally = cells[defect['spool']]
            tally['rows'] += 1
            tally['marked_mm'] += defect['span'][1] - defect['span'][0]
            tally['benches'].add(ticket['bench'])
    return {'batch': batch, 'generation': generation, 'tickets': [ticket_summary(row) for row in tickets],
            'raw': [{'spool': key, **val, 'benches': sorted(val['benches'])} for key, val in sorted(cells.items())]}


def strip_reads(state, spool, generation, start, stop):
    source = reel(state, spool)
    wanted = Range.read([start, stop], source['length'])
    rows = []
    for ticket in tickets_for(state, source['batch'], generation):
        for row in ticket['rows']:
            if row['spool'] == spool and wanted.overlaps(Range(*row['span'])):
                rows.append(row | {'bench': ticket['bench'], 'ticket': ticket['ticket']})
    return {'spool': spool, 'span': wanted.pair(), 'generation': generation, 'references': rows}


def compare_receipts(state, left, right):
    first, second = get_ticket(state, left), get_ticket(state, right)
    if (first['batch'], first['generation']) != (second['batch'], second['generation']):
        raise ValueError('comparison requires a single inspection generation')
    one = {(row['spool'], row['point'], row['revision']): row['span'] for row in first['rows']}
    two = {(row['spool'], row['point'], row['revision']): row['span'] for row in second['rows']}
    repeated = [list(key) for key in sorted(one.keys() & two) if one[key] == two[key]]
    disputes = [list(key) for key in sorted(one.keys() & two) if one[key] != two[key]]
    return {'left': left, 'right': right, 'repeat': repeated, 'disagreement': disputes}
