from collections import Counter

from ..spools import integer, reference, reel
from .labels import discrepancy


def mark_count(state, entry, spool, at, checker, observed):
    reference(entry, 'count number')
    reference(checker, 'stockroom clerk')
    integer(at, 'count minute', 0, 10080)
    observed_difference = discrepancy(state, spool, observed, at)
    observations = sorted(observed, key=lambda row: row['strand'])
    book = {'entry': entry, 'spool': spool, 'at': at, 'checker': checker, 'observed': observations}
    earlier = state['counts'].get(entry)
    if earlier is not None:
        if all(earlier[key] == val for key, val in book.items()):
            return earlier
        raise ValueError('physical count number has already been recorded')
    saved = book | {'station': observed_difference['station'], 'disagreements': observed_difference['findings']}
    state['counts'][entry] = saved
    return saved


def last_count(state, spool, through):
    reel(state, spool)
    integer(through, 'minute', 0, 10080)
    choices = [row for row in state['counts'].values() if row['spool'] == spool and row['at'] <= through]
    if not choices:
        return {'spool': spool, 'status': 'awaiting_count', 'record': None}
    last = max(choices, key=lambda row: (row['at'], row['entry']))
    return {'spool': spool, 'status': 'difference' if last['disagreements'] else 'balanced', 'record': last}


def check_drift(state, spool, through):
    check = last_count(state, spool, through)
    if check['record'] is None:
        return check | {'pending_recount': []}
    prior = check['record']
    changed = set()
    for strand, label in state['offcuts'].items():
        if label['spool'] != spool:
            continue
        picked_at = state['pickups'][label['collection']]['at'] if label['collection'] else None
        if prior['at'] < label['shelved_at'] <= through or picked_at is not None and prior['at'] < picked_at <= through:
            changed.add(strand)
    unstable = [row['strand'] for row in prior['disagreements'] if row['strand'] not in changed]
    return check | {'moves_after_count': sorted(changed), 'pending_recount': unstable}


def inspection_handoff(state, batch, through):
    integer(through, 'minute', 0, 10080)
    spools = [row['spool'] for row in state['spools'].values() if row['batch'] == batch]
    ready = []
    for name in sorted(spools):
        last = check_drift(state, name, through)
        disposition = last['status']
        if last.get('moves_after_count'):
            disposition = 'moved_after_count'
        ready.append({'spool': name, 'action': disposition, 'recount': last['pending_recount']})
    distribution = Counter(row['action'] for row in ready)
    return {'batch': batch, 'through': through, 'count_status': dict(sorted(distribution.items())), 'reels': ready}
