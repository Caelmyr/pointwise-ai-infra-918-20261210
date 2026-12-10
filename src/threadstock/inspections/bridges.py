from collections import defaultdict

from ..spools import Range, integer, reference, reel, subtract, verify_map
from .series import tickets_for


def point_history(state, spool, generation, point):
    source = reel(state, spool)
    grouped = defaultdict(list)
    for receipt in tickets_for(state, source['batch'], generation):
        for fact in receipt['rows']:
            if fact['spool'] == spool and fact['point'] == point:
                grouped[fact['revision']].append({'ticket': receipt['ticket'], 'bench': receipt['bench'], 'span': fact['span']})
    series = []
    for revision, rows in sorted(grouped.items()):
        variants = sorted({tuple(row['span']) for row in rows})
        series.append({'revision': revision, 'reported': [list(span) for span in variants],
                       'agreement': len(variants) == 1, 'sources': rows})
    return {'spool': spool, 'generation': generation, 'point': point, 'history': series}


def bench_receiving(state, batch, generation):
    delivered = defaultdict(list)
    for row in tickets_for(state, batch, generation):
        delivered[row['bench']].append(row)
    summary = []
    for bench, envelopes in sorted(delivered.items()):
        sizes = [mark['span'][1] - mark['span'][0] for envelope in envelopes for mark in envelope['rows']]
        summary.append({'bench': bench, 'receipts': [row['ticket'] for row in envelopes], 'raw_mm': sum(sizes),
                        'longest_mark_mm': max(sizes), 'points': len(sizes)})
    return {'batch': batch, 'generation': generation, 'bench_reading': summary}


def adjudication(state, batch, generation):
    observations = defaultdict(dict)
    for entry in tickets_for(state, batch, generation):
        for row in entry['rows']:
            identity = row['spool'], row['point']
            editions = observations[identity]
            revisions = editions.setdefault(row['revision'], defaultdict(list))
            revisions[tuple(row['span'])].append(entry['ticket'])
    accepted, disjoint = [], []
    for (spool, point), editions in sorted(observations.items()):
        revision = max(editions)
        origin = [{'span': list(span), 'tickets': sorted(tickets)} for span, tickets in sorted(editions[revision].items())]
        entry = {'spool': spool, 'point': point, 'revision': revision, 'variants': origin, 'older': sorted(editions.keys() - {revision})}
        if len(origin) == 1:
            accepted.append(entry)
        else:
            disjoint.append(entry)
    return {'batch': batch, 'generation': generation, 'readable_points': accepted, 'disputes': disjoint}


def worker_progress(state, spool, generation):
    coil = reel(state, spool)
    status = adjudication(state, coil['batch'], generation)
    points = [row for row in status['readable_points'] if row['spool'] == spool]
    disputed = [row for row in status['disputes'] if row['spool'] == spool]
    unresolved = [row['point'] for row in disputed]
    archived_revisions = sum(len(row['older']) for row in points + disputed)
    source_tickets = sorted({ticket for row in points + disputed for each in row['variants'] for ticket in each['tickets']})
    totals = sum(row['variants'][0]['span'][1] - row['variants'][0]['span'][0] for row in points)
    return {'spool': spool, 'generation': generation, 'accepted_points': len(points),
            'summed_mark_lengths': totals, 'ambiguous_points': unresolved,
            'archived_revisions': archived_revisions, 'source_tickets': source_tickets}


def derive_clearance(state, spool, generation, registrar):
    source = reel(state, spool)
    reference(registrar, 'registrar')
    integer(generation, 'generation', 1)
    status = adjudication(state, source['batch'], generation)
    blocked = sorted(row['point'] for row in status['disputes'] if row['spool'] == spool)
    if blocked:
        raise ValueError('unresolved inspection dispute at: ' + ', '.join(blocked))
    defects = sorted(Range(*row['variants'][0]['span']) for row in status['readable_points'] if row['spool'] == spool)
    if not defects:
        raise ValueError('no accepted inspection evidence for this spool')
    wear = []
    for defect in defects:
        if wear and defect.first <= wear[-1].stop:
            wear[-1] = Range(wear[-1].first, max(wear[-1].stop, defect.stop))
        else:
            wear.append(defect)
    cleared = [piece.pair() for piece in subtract([Range(0, source['length'])], wear)]
    previous = state['maps'].get(spool)
    if previous is not None and previous['cleared'] == cleared:
        return previous
    mark = previous['mark'] + 1 if previous is not None else 1
    return verify_map(state, spool, mark, cleared, registrar)
