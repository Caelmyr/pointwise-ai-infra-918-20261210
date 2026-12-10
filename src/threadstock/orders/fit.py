from collections import defaultdict

from ..spools import Range, chart, reel
from .recipes import available_jobs, job


def fits_for(state, order, batch):
    treatment = job(state, order)
    output = []
    for coil in sorted(state['spools'].values(), key=lambda x: x['spool']):
        if (coil['batch'], coil['fibre']) != (batch, treatment['fibre']):
            continue
        possible = chart(state, coil['spool'], treatment['nominal'])['candidates']
        for bounds in possible:
            gap = Range(*bounds)
            output.append({'spool': coil['spool'], 'span': gap.pair(), 'after_cut_mm': gap.length - treatment['nominal']})
    output.sort(key=lambda x: (x['after_cut_mm'], x['spool'], x['span']))
    return {'order': order, 'batch': batch, 'fit': output}


def missing_sizes(state, batch, fibre):
    absent = defaultdict(list)
    for order in available_jobs(state, fibre):
        if not fits_for(state, order['order'], batch)['fit']:
            absent[order['nominal']].append(order['order'])
    return {'batch': batch, 'fibre': fibre,
            'needs_other_stock': [{'nominal': span, 'orders': names} for span, names in sorted(absent.items())]}


def readiness(state, order, batch):
    from .recipes import stage_for
    target = stage_for(state, order)
    if target['stage'] != 'waiting':
        return {'order': order, 'batch': batch, 'stage': target['stage'], 'checked_spools': [], 'usable_spools': []}
    checked, usable = [], []
    for entry in sorted(state['spools'].values(), key=lambda row: row['spool']):
        if entry['batch'] != batch:
            continue
        candidates = chart(state, entry['spool'], target['nominal'])
        if entry['fibre'] != target['fibre']:
            result = 'different_fibre'
        elif candidates['map'] is None:
            result = 'unmapped'
        elif not candidates['candidates']:
            result = 'no_contiguous_span'
        else:
            result = 'usable'
            usable.append(entry['spool'])
        checked.append({'spool': entry['spool'], 'result': result, 'total_free_mm': candidates['available'],
                        'max_contiguous_mm': max((end - start for start, end in candidates['sections']), default=0)})
    return {'order': order, 'batch': batch, 'stage': target['stage'], 'checked_spools': checked, 'usable_spools': usable}
