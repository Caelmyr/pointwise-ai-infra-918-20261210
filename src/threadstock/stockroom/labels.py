from ..patterns import print_pattern
from ..receiving import receipt_at, strand_record
from ..spools import integer, reel


def traced(state, strand):
    mapping = strand_record(state, strand)
    receipt = receipt_at(state, mapping['check'])
    source = reel(state, mapping['spool'])
    form = print_pattern(state, receipt['plan'])
    original = next(row for row in form['labels'] if row['strand'] == strand)
    pickup = state['pickups'].get(mapping['collection'])
    return {'strand': strand, 'source': source, 'original_label': original, 'signed_by': receipt['receiver'],
            'received_mm': mapping['mm'], 'trim_mm': mapping['trim_mm'], 'picked': pickup}


def pending(state, batch, at):
    integer(at, 'at', 0, 10080)
    items = []
    for plan in state['patterns'].values():
        if plan['batch'] != batch or plan['cut_at'] is None or plan['cut_at'] > at:
            continue
        if plan['returned_at'] is not None and plan['returned_at'] <= at:
            continue
        tags = print_pattern(state, plan['plan'])
        items.append({'plan': plan['plan'], 'awaiting_minutes': at - plan['cut_at'], 'cutter': plan['cutter'],
                      'labels': [label['strand'] for label in tags['labels']], 'planned_mm': tags['planned_mm']})
    items.sort(key=lambda row: (-row['awaiting_minutes'], row['plan']))
    return {'batch': batch, 'at': at, 'awaiting_shelf': items}


def discrepancy(state, spool, observed, at):
    source = reel(state, spool)
    integer(at, 'count time', 0, 10080)
    if not isinstance(observed, list):
        raise ValueError('rack inspection needs a list of labels')
    evidence = {}
    for cell in observed:
        if not isinstance(cell, dict) or set(cell) != {'strand', 'mm'}:
            raise ValueError('each seen item requires a label and length')
        if not isinstance(cell['strand'], str) or cell['strand'] in evidence:
            raise ValueError('seen shelf label must be unique')
        evidence[cell['strand']] = integer(cell['mm'], 'shelf length', 1)
    records = {}
    for key, row in state['offcuts'].items():
        if row['spool'] != spool or row['shelved_at'] > at:
            continue
        picked_at = state['pickups'][row['collection']]['at'] if row['collection'] else None
        if picked_at is None or picked_at > at:
            records[key] = row['mm']
    findings = [{'strand': key, 'expected': records.get(key), 'observed': evidence.get(key)}
                for key in sorted(records.keys() | evidence) if records.get(key) != evidence.get(key)]
    return {'spool': spool, 'station': source['station'], 'reported': len(evidence), 'findings': findings}
