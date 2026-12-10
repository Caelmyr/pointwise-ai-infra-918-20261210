from collections import Counter

from ..spools import integer, reference
from .recipes import available_jobs, stage_for


def due_list(state, bench, at):
    reference(bench, 'bench')
    integer(at, 'at', 0, 10080)
    rows = [stage_for(state, name) for name, obj in state['orders'].items() if obj['bench'] == bench]
    rows.sort(key=lambda order: (order['due'], order['order']))
    overdue = [row['order'] for row in rows if row['due'] < at and row['stage'] not in ('shelved', 'picked')]
    return {'bench': bench, 'at': at, 'orders': rows, 'overdue': overdue,
            'stages': dict(sorted(Counter(row['stage'] for row in rows).items()))}


def demand_totals(state, fibre):
    waiting = available_jobs(state, fibre)
    if not waiting:
        return {'fibre': fibre, 'count': 0, 'nominal_mm': 0, 'minimum_mm': 0, 'longest_mm': 0, 'by_work': []}
    grouped = Counter(row['work'] for row in waiting)
    return {'fibre': fibre, 'count': len(waiting), 'nominal_mm': sum(row['nominal'] for row in waiting),
            'minimum_mm': sum(row['minimum'] for row in waiting), 'longest_mm': max(row['nominal'] for row in waiting),
            'by_work': [{'work': value, 'jobs': grouped[value]} for value in sorted(grouped)]}


def bench_manifest(state, bench, first, through):
    integer(first, 'first', 0, 10080)
    integer(through, 'through', first, 10080)
    queue = due_list(state, bench, through)['orders']
    rows = [r for r in queue if first <= r['due'] <= through]
    return {'bench': bench, 'first': first, 'through': through, 'orders': rows,
            'ready': [r['order'] for r in rows if r['stage'] == 'shelved'],
            'open_nominal_mm': sum(r['nominal'] for r in rows if r['stage'] == 'waiting')}


def shift_map(state, minute, fibre):
    from .recipes import stage_for
    integer(minute, 'minute', 0, 10080)
    reference(fibre, 'fibre')
    desks = sorted({row['bench'] for row in state['orders'].values() if row['fibre'] == fibre})
    counts = []
    for bench in desks:
        queues = [stage_for(state, row['order']) for row in state['orders'].values()
                  if (row['bench'], row['fibre']) == (bench, fibre)]
        overdue = [row for row in queues if row['due'] < minute and row['stage'] in ('waiting', 'held', 'cut')]
        waiting = [row for row in queues if row['stage'] != 'picked']
        counts.append({'bench': bench, 'awaiting_mm': sum(row['nominal'] for row in waiting if row['stage'] != 'shelved'),
                       'ready_to_pick': sorted(row['order'] for row in queues if row['stage'] == 'shelved'),
                       'overdue': sorted(row['order'] for row in overdue)})
    return {'minute': minute, 'fibre': fibre, 'desks': counts}
