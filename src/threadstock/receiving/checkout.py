from ..orders import job
from ..spools import integer, reference
from .checkin import receipt_at


def strand_record(state, strand):
    if strand not in state['offcuts']:
        raise LookupError('strand has not been received')
    return state['offcuts'][strand]


def withdraw(state, pull, strand, order, bench, at, minimum):
    reference(pull, 'shelf pickup')
    reference(bench, 'binding desk')
    integer(minimum, 'requested minimum', 1)
    row = strand_record(state, strand)
    integer(at, 'pickup time', row['shelved_at'], 10080)
    spec = job(state, order)
    if row['order'] != order or spec['bench'] != bench:
        raise ValueError('strand belongs to another order or binding desk')
    seal = {'pull': pull, 'strand': strand, 'order': order, 'bench': bench, 'at': at, 'minimum': minimum, 'actual_mm': row['mm'],
            'receipt': receipt_at(state, row['check'])['receipt']}
    prior = state['pickups'].get(pull)
    if prior == seal:
        return seal
    if prior is not None:
        raise ValueError('pickup identity was already used')
    if row['collection'] is not None:
        raise ValueError('strand is already picked')
    if row['mm'] < max(minimum, spec['minimum']):
        raise ValueError('shelved strand is too short for this binding job')
    row['collection'] = pull
    state['pickups'][pull] = seal
    return seal


def stock_for(state, fibre, at, minimum):
    integer(at, 'at', 0, 10080)
    integer(minimum, 'minimum length', 1)
    showing = []
    for row in state['offcuts'].values():
        if row['fibre'] != fibre or row['mm'] < minimum or row['shelved_at'] > at:
            continue
        if row['collection'] is not None and state['pickups'][row['collection']]['at'] <= at:
            continue
        showing.append({key: row[key] for key in ('strand', 'mm', 'order', 'shelved_at', 'check')})
    showing.sort(key=lambda row: (row['mm'], row['strand']))
    return {'fibre': fibre, 'at': at, 'minimum': minimum, 'pieces': showing, 'actual_mm': sum(row['mm'] for row in showing)}


def pickup_register(state, bench, first, last):
    integer(first, 'first', 0, 10080)
    integer(last, 'last', first, 10080)
    reference(bench, 'binding desk')
    rows = [row for row in state['pickups'].values() if row['bench'] == bench and first <= row['at'] <= last]
    rows.sort(key=lambda row: (row['at'], row['pull']))
    return {'bench': bench, 'first': first, 'last': last, 'delivered_mm': sum(row['actual_mm'] for row in rows), 'pickups': rows}
