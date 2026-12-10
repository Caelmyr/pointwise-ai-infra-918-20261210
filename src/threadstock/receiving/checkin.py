from hashlib import blake2s

from ..orders import job
from ..patterns import sheet
from ..spools import integer, reference


def inspect_measurement(item):
    if not isinstance(item, dict) or set(item) != {'strand', 'mm'}:
        raise ValueError('receiving needs strand and measured millimeters')
    reference(item['strand'], 'strand sticker')
    integer(item['mm'], 'measured length', 1)
    return item


def check_in(state, check, plan, receiver, at, pieces):
    reference(check, 'check-in ticket')
    reference(receiver, 'receiver')
    pattern = sheet(state, plan)
    integer(at, 'at', pattern['cut_at'] or pattern['at'], 10080)
    if not isinstance(pieces, list) or len(pieces) != len(pattern['cuts']):
        raise ValueError('every cut sticker must be measured exactly once')
    readings = sorted((inspect_measurement(piece) for piece in pieces), key=lambda row: row['strand'])
    pack = {'check': check, 'plan': plan, 'receiver': receiver, 'at': at, 'pieces': readings}
    previous = state['receipts'].get(check)
    if previous is not None:
        if any(previous[key] != value for key, value in pack.items()):
            raise ValueError('check-in ticket has different measurements or ownership')
        return previous
    if pattern['stage'] != 'cut':
        raise ValueError('sheet must have been cut and not already received')
    planned = {row['strand']: row for row in pattern['cuts']}
    if set(planned) != {row['strand'] for row in readings}:
        raise ValueError('one or more stickers belong to another sheet')
    staged = {}
    for reading in readings:
        specs = planned[reading['strand']]
        nominal = specs['span'][1] - specs['span'][0]
        material = job(state, specs['order'])
        if reading['mm'] > nominal:
            raise ValueError('measured length exceeds the planned cut')
        if reading['mm'] < material['minimum']:
            raise ValueError('measured length is below the order minimum')
        staged[reading['strand']] = {'strand': reading['strand'], 'mm': reading['mm'], 'fibre': material['fibre'],
                                      'planned': specs['span'], 'spool': specs['spool'], 'order': specs['order'],
                                      'check': check, 'collection': None, 'shelved_at': at,
                                      'trim_mm': nominal - reading['mm']}
    receipt_code = blake2s(f'{plan}/{check}'.encode(), digest_size=12).hexdigest()
    receipt = pack | {'receipt': receipt_code, 'total_mm': sum(row['mm'] for row in readings),
                      'trim_mm': sum(row['trim_mm'] for row in staged.values())}
    state['offcuts'].update(staged)
    state['receipts'][check] = receipt
    pattern['stage'] = 'returned'
    pattern['returned_at'] = at
    return receipt


def receipt_at(state, check):
    if check not in state['receipts']:
        raise LookupError('no such return ticket')
    return state['receipts'][check]


def incoming_scan(state, plan, stickers):
    pattern = sheet(state, plan)
    if not isinstance(stickers, list) or len(stickers) > 500:
        raise ValueError('shelf scanner needs a list of strand stickers')
    scanned = set()
    duplicate = set()
    for label in stickers:
        reference(label, 'strand sticker')
        if label in scanned:
            duplicate.add(label)
        scanned.add(label)
    expected = {cut['strand']: cut['order'] for cut in pattern['cuts']}
    if pattern['stage'] == 'cut':
        phase = 'open'
    elif pattern['stage'] == 'returned':
        phase = 'finished'
    else:
        phase = 'not_cut'
    return {'plan': plan, 'state': phase, 'missing': sorted(expected.keys() - scanned), 'extraneous': sorted(scanned - expected.keys()),
            'duplicate': sorted(duplicate), 'matching': [{'strand': key, 'order': expected[key]} for key in sorted(scanned & expected.keys())]}
