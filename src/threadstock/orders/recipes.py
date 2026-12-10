from ..spools import integer, reference


def job(state, order):
    if order not in state['orders']:
        raise LookupError('no such bindery order')
    return state['orders'][order]


def open_order(state, order, work, fibre, nominal, minimum, due, bench):
    for title, key in [('order', order), ('workshop job', work), ('fibre', fibre), ('bench', bench)]:
        reference(key, title)
    integer(nominal, 'nominal length', 1)
    integer(minimum, 'minimum length', 1, nominal)
    spare = nominal - minimum
    integer(due, 'due minute', 0, 10080)
    recipe = {'order': order, 'work': work, 'fibre': fibre, 'nominal': nominal, 'minimum': minimum, 'due': due, 'bench': bench, 'allowed_trim': spare}
    old = state['orders'].get(order)
    if old is not None and old != recipe:
        raise ValueError('order recipe already exists')
    state['orders'][order] = recipe
    return recipe


def check_material(order, spool, cut_length):
    if order['fibre'] != spool['fibre']:
        raise ValueError('strand fibre does not match the order')
    if order['nominal'] != cut_length:
        raise ValueError('planned cut must match nominal length')


def available_jobs(state, fibre):
    reference(fibre, 'fibre')
    used = {line['order'] for plan in state['patterns'].values() if plan['stage'] != 'canceled' for line in plan['cuts']}
    candidates = [row for row in state['orders'].values() if row['fibre'] == fibre and row['order'] not in used]
    return sorted(candidates, key=lambda row: (row['due'], row['order']))


def stage_for(state, order):
    base = job(state, order)
    stage = 'waiting'
    work = None
    for sheet in state['patterns'].values():
        if sheet['stage'] == 'canceled' or not any(line['order'] == order for line in sheet['cuts']):
            continue
        stage = sheet['stage']
        work = sheet['plan']
        break
    strand = next((row for row in state['offcuts'].values() if row['order'] == order), None)
    if strand:
        stage = 'picked' if strand['collection'] else 'shelved'
    return base | {'stage': stage, 'sheet': work, 'strand': strand['strand'] if strand else None}


def submit_promises(state, promises):
    if not isinstance(promises, list) or not 1 <= len(promises) <= 100:
        raise ValueError('order sheet must include 1–100 binding jobs')
    if any(not isinstance(row, dict) or not isinstance(row.get('order'), str) for row in promises):
        raise ValueError('order sheet entries require an order number')
    if len({row['order'] for row in promises}) != len(promises):
        raise ValueError('order appears twice on booking sheet')
    confirmed = sorted((open_order(state, **row) for row in promises), key=lambda row: (row['due'], row['order']))
    return {'confirmed': confirmed, 'reserved_nominal_mm': sum(row['nominal'] for row in confirmed)}
