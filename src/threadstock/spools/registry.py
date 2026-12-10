from .geometry import Range, integer, ordered_ranges, reference, subtract


def reel(state, spool):
    if spool not in state['spools']:
        raise LookupError('no such spool')
    return state['spools'][spool]


def register(state, spool, batch, length, fibre, station):
    for key, value in [('spool', spool), ('batch', batch), ('fibre', fibre), ('station', station)]:
        reference(value, key)
    integer(length, 'length', 1)
    record = {'spool': spool, 'batch': batch, 'length': length, 'fibre': fibre, 'station': station}
    saved = state['spools'].get(spool)
    if saved is not None and saved != record:
        raise ValueError('spool identity is already registered')
    state['spools'][spool] = record
    return record


def verify_map(state, spool, mark, cleared, registrar):
    coil = reel(state, spool)
    reference(registrar, 'registrar')
    integer(mark, 'map revision', 1)
    pieces = ordered_ranges(cleared, coil['length'])
    merged = []
    for item in pieces:
        if merged and item.first == merged[-1].stop:
            merged[-1] = Range(merged[-1].first, item.stop)
        else:
            merged.append(item)
    entry = {'spool': spool, 'mark': mark, 'registrar': registrar, 'cleared': [piece.pair() for piece in merged]}
    previous = state['maps'].get(spool)
    if previous == entry:
        return entry
    if previous is not None and mark <= previous['mark']:
        raise ValueError('clearance map has a newer or conflicting revision')
    for pattern in state['patterns'].values():
        if pattern['stage'] in ('held', 'cut') and any(line['spool'] == spool for line in pattern['cuts']):
            raise ValueError('spool has an active cut sheet')
    for line in state['offcuts'].values():
        if line['spool'] != spool:
            continue
        recorded = Range(*line['planned'])
        if not any(current.covers(recorded) for current in merged):
            raise ValueError('map no longer includes a signed-off cut')
    state['maps'][spool] = entry
    return entry


def free_sections(state, spool):
    coil = reel(state, spool)
    evidence = state['maps'].get(spool)
    if evidence is None:
        return {'spool': spool, 'map': None, 'sections': [], 'available': 0}
    allowed = [Range(*row) for row in evidence['cleared']]
    reserved = sorted(Range(*cut['span']) for plan in state['patterns'].values() if plan['stage'] != 'canceled'
                      for cut in plan['cuts'] if cut['spool'] == spool)
    free = subtract(allowed, reserved)
    return {'spool': spool, 'map': evidence['mark'], 'length': coil['length'],
            'sections': [gap.pair() for gap in free], 'available': sum(gap.length for gap in free)}


def receive_reels(state, batch, station, reels):
    reference(batch, 'batch')
    reference(station, 'station')
    if not isinstance(reels, list) or not 1 <= len(reels) <= 100:
        raise ValueError('intake basket expects 1–100 spools')
    received = []
    seen = set()
    for row in reels:
        if not isinstance(row, dict) or set(row) != {'spool', 'fibre', 'length'}:
            raise ValueError('spool needs label, fibre and total length')
        spool = reference(row['spool'], 'spool')
        if spool in seen:
            raise ValueError('basket contains the same spool twice')
        seen.add(spool)
        received.append(register(state, batch=batch, station=station, **row))
    return {'batch': batch, 'station': station, 'reels': received, 'linear_mm': sum(row['length'] for row in received)}
