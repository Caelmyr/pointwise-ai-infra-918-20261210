from ..spools import free_sections, reel


def material_balance(state, spool):
    coil = reel(state, spool)
    current = state['maps'].get(spool)
    safe = sum(right - left for left, right in current['cleared']) if current else 0
    remaining = free_sections(state, spool)['available']
    active = {'held': 0, 'cut': 0, 'returned': 0}
    for row in state['patterns'].values():
        if row['stage'] == 'canceled':
            continue
        active[row['stage']] += sum(cut['span'][1] - cut['span'][0] for cut in row['cuts'] if cut['spool'] == spool)
    measured, trim = 0, 0
    for label in state['offcuts'].values():
        if label['spool'] == spool:
            measured += label['mm']
            trim += label['trim_mm']
    return {'spool': spool, 'physical_mm': coil['length'], 'approved_mm': safe, 'excluded_mm': coil['length'] - safe,
            'free_mm': remaining, 'held_mm': active['held'], 'awaiting_return_mm': active['cut'], 'shelved_ever_mm': measured,
            'trim_mm': trim, 'balanced': (remaining + sum(active.values()) == safe and active['returned'] == measured + trim)}


def batch_balance(state, batch):
    rows = [material_balance(state, row['spool']) for row in state['spools'].values() if row['batch'] == batch]
    rows.sort(key=lambda row: row['spool'])
    keys = ('physical_mm', 'approved_mm', 'excluded_mm', 'free_mm', 'held_mm', 'awaiting_return_mm', 'shelved_ever_mm', 'trim_mm')
    return {'batch': batch, 'reels': rows, 'all_balanced': all(row['balanced'] for row in rows),
            'totals': {key: sum(row[key] for row in rows) for key in keys}}


def material_flow(state, spool):
    totals = material_balance(state, spool)
    on_shelf = sum(row['mm'] for row in state['offcuts'].values() if row['spool'] == spool and not row['collection'])
    sold = sum(row['mm'] for row in state['offcuts'].values() if row['spool'] == spool and row['collection'])
    physical = totals['excluded_mm'] + totals['held_mm'] + totals['awaiting_return_mm'] + totals['free_mm'] + totals['trim_mm'] + on_shelf + sold
    return totals | {'shelf_now_mm': on_shelf, 'picked_mm': sold, 'accounted_mm': physical,
                     'difference_mm': totals['physical_mm'] - physical}


def unresolved_stock(state, batch):
    grouped = batch_balance(state, batch)
    uncovered = [row['spool'] for row in grouped['reels'] if row['spool'] not in state['maps']]
    discrepancies = [row['spool'] for row in grouped['reels'] if not row['balanced']]
    counts = {key: material_flow(state, key)['difference_mm'] for key in discrepancies}
    return {'batch': batch, 'unmapped_reels': uncovered, 'unbalanced': counts,
            'ready_for_inventory_certification': not (uncovered or discrepancies)}
