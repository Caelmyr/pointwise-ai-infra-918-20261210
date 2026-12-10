from ..orders import check_material, job, stage_for
from ..spools import Range, free_sections, integer, reel, reference


def sheet(state, plan):
    if plan not in state['patterns']:
        raise LookupError('no such cut sheet')
    return state['patterns'][plan]


def hold(state, plan, batch, cutter, at, cuts):
    reference(plan, 'cut sheet')
    reference(cutter, 'cutter')
    reference(batch, 'return batch')
    integer(at, 'at', 0, 10080)
    if not isinstance(cuts, list) or not 1 <= len(cuts) <= 250:
        raise ValueError('cut sheet needs 1–250 cuts')
    existing = state['patterns'].get(plan)
    specs, used_strands, used_orders, claims = [], set(), set(), {}
    for line in cuts:
        spec = normalize(state, batch, line)
        if spec['strand'] in used_strands or spec['order'] in used_orders:
            raise ValueError('repeated strand or order in cut sheet')
        used_strands.add(spec['strand'])
        used_orders.add(spec['order'])
        section = Range(*spec['span'])
        own = claims.setdefault(spec['spool'], [])
        if any(section.overlaps(staged) for staged in own):
            raise ValueError('same sheet overlaps itself on a spool')
        own.append(section)
        specs.append(spec)
    specs.sort(key=lambda row: (row['spool'], row['span'], row['strand']))
    expected = {'plan': plan, 'batch': batch, 'cutter': cutter, 'at': at, 'cuts': specs}
    if existing is not None:
        if all(existing[key] == value for key, value in expected.items()):
            return existing
        raise ValueError('cut sheet identity is already used')
    other_strands = {row['strand'] for draft in state['patterns'].values() for row in draft['cuts']}
    if other_strands & used_strands:
        raise ValueError('strand sticker already allocated')
    for row in specs:
        status = stage_for(state, row['order'])
        if status['stage'] != 'waiting':
            raise ValueError('order already has a cut sheet')
        spare = free_sections(state, row['spool'])
        if spare['map'] != row['map'] or not any(Range(*part).covers(Range(*row['span'])) for part in spare['sections']):
            raise ValueError('cut is not inside unreserved approved thread')
    record = expected | {'stage': 'held', 'cut_at': None, 'returned_at': None, 'cancellation': None}
    state['patterns'][plan] = record
    return record


def normalize(state, batch, line):
    if not isinstance(line, dict) or set(line) != {'strand', 'order', 'spool', 'span', 'map'}:
        raise ValueError('cut needs strand, order, spool, span and map')
    reference(line['strand'], 'strand')
    integer(line['map'], 'clearance map', 1)
    coil = reel(state, line['spool'])
    if coil['batch'] != batch:
        raise ValueError('cut sheet may only use spools from its own batch')
    section = Range.read(line['span'], coil['length'])
    check_material(job(state, line['order']), coil, section.length)
    return line | {'span': section.pair()}


def review(state, batch, cuts):
    if not isinstance(cuts, list) or len(cuts) > 250:
        raise ValueError('invalid candidate cut sheet')
    collected = []
    for line in cuts:
        try:
            spec = normalize(state, batch, line)
        except (TypeError, ValueError, LookupError) as reason:
            collected.append({'accepted': False, 'reason': str(reason)})
            continue
        highlights = free_sections(state, spec['spool'])
        span = Range(*spec['span'])
        region = next((part for part in highlights['sections'] if Range(*part).covers(span)), None)
        issue = None
        if highlights['map'] != spec['map']:
            issue = 'clearance_revision'
        elif stage_for(state, spec['order'])['stage'] != 'waiting':
            issue = 'order_reserved'
        elif not region:
            issue = 'missing_contiguous_thread'
        else:
            for prior in collected:
                if prior['accepted'] and (prior['cut']['strand'] == spec['strand'] or prior['cut']['order'] == spec['order']):
                    issue = 'duplicated_assignment'
                    break
                if prior['accepted'] and prior['cut']['spool'] == spec['spool'] and span.overlaps(Range(*prior['cut']['span'])):
                    issue = 'overlap_with_candidate'
                    break
        collected.append({'accepted': issue is None, 'reason': issue, 'cut': spec, 'region': region})
    return {'batch': batch, 'all_clear': bool(collected) and all(row['accepted'] for row in collected), 'checks': collected}
