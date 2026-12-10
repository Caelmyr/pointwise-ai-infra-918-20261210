from ..orders import available_jobs
from ..spools import Range, free_sections, integer, reference
from .release import hold


def queue_for(state, batch):
    reference(batch, 'return batch')
    fibres = sorted({row['fibre'] for row in state['spools'].values() if row['batch'] == batch})
    waiting = [row for fibre in fibres for row in available_jobs(state, fibre)]
    return sorted(waiting, key=lambda row: (-row['nominal'], row['due'], row['order']))


def layout_default(state, plan, batch, cutter, at):
    reference(plan, 'cut sheet')
    reference(cutter, 'cutter')
    integer(at, 'at', 0, 10080)
    queue = queue_for(state, batch)
    existing = state['patterns'].get(plan)
    if not queue and existing is None:
        raise ValueError('no waiting orders for this batch')
    cuts = [dict(line) for line in existing['cuts']] if existing is not None else []
    coils = {row['spool']: row for row in state['spools'].values() if row['batch'] == batch}
    sections, marks = {}, {}
    for name in coils:
        spare = free_sections(state, name)
        marks[name] = spare['map']
        sections[name] = [Range(*bounds) for bounds in spare['sections']]
    skipped = []
    for order in queue:
        choice = None
        for name in sorted(coils):
            if coils[name]['fibre'] != order['fibre'] or marks[name] is None:
                continue
            for index, section in enumerate(sections[name]):
                offer = (section.length - order['nominal'], name, section.first, index)
                if offer[0] >= 0 and (choice is None or offer < choice):
                    choice = offer
        if choice is None:
            skipped.append(order['order'])
            continue
        _, name, start, index = choice
        cuts.append({'strand': f"{plan}-{order['order']}"[:48], 'order': order['order'], 'spool': name,
                     'span': [start, start + order['nominal']], 'map': marks[name]})
        sections[name][index] = Range(start + order['nominal'], sections[name][index].stop)
    if not cuts:
        raise ValueError('no waiting order fits the cleared sections')
    record = hold(state, plan, batch, cutter, at, cuts)
    return record | {'waiting_for_stock': skipped}
