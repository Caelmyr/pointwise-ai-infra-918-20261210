from ..spools import integer, reference
from .release import sheet


def cut_sheet(state, plan, cutter, at):
    draft = sheet(state, plan)
    integer(at, 'at', draft['at'], 10080)
    if cutter != draft['cutter']:
        raise ValueError('cut sheet is assigned to another cutter')
    if draft['cut_at'] == at and draft['stage'] in ('cut', 'returned'):
        return draft
    if draft['stage'] != 'held':
        raise ValueError('only a held draft can be cut')
    draft['stage'] = 'cut'
    draft['cut_at'] = at
    return draft


def cancel(state, plan, cutter, at, note):
    draft = sheet(state, plan)
    integer(at, 'at', draft['at'], 10080)
    reference(cutter, 'cutter')
    if not isinstance(note, str) or not note.strip() or len(note) > 100:
        raise ValueError('canceling a cut needs a short reason')
    evidence = {'at': at, 'note': note.strip(), 'cutter': cutter}
    if draft['stage'] == 'canceled' and draft['cancellation'] == evidence:
        return draft
    if draft['stage'] != 'held' or draft['cutter'] != cutter:
        raise ValueError('only the assigned cutter may cancel a held draft')
    draft['stage'] = 'canceled'
    draft['cancellation'] = evidence
    return draft


def print_pattern(state, plan):
    draft = sheet(state, plan)
    rows = [{**item, 'nominal': item['span'][1] - item['span'][0],
             'label': f"{item['strand']} / {item['order']} / {item['spool']}@{item['map']}"} for item in draft['cuts']]
    return {'plan': plan, 'cutter': draft['cutter'], 'stage': draft['stage'], 'labels': rows,
            'planned_mm': sum(item['nominal'] for item in rows)}


def floor(state, batch):
    shown = [print_pattern(state, row['plan']) for row in state['patterns'].values() if row['batch'] == batch]
    shown.sort(key=lambda row: row['plan'])
    return {'batch': batch, 'cut_sheets': shown, 'held_mm': sum(row['planned_mm'] for row in shown if row['stage'] == 'held'),
            'cut_waiting_mm': sum(row['planned_mm'] for row in shown if row['stage'] == 'cut')}


def bench_map(state, plan):
    from ..spools import free_sections, reel
    draft = sheet(state, plan)
    guides = []
    names = sorted({line['spool'] for line in draft['cuts']})
    for name in names:
        coil = reel(state, name)
        pieces = [line for line in draft['cuts'] if line['spool'] == name]
        scale = sorted({edge for line in pieces for edge in line['span']})
        marks = []
        for edge in scale:
            ending = [line['strand'] for line in pieces if line['span'][1] == edge]
            starting = [line['strand'] for line in pieces if line['span'][0] == edge]
            marks.append({'edge': edge, 'ending': ending, 'starting': starting})
        guides.append({'spool': name, 'from_station': coil['station'], 'physical_mm': coil['length'],
                       'cut_marks': marks, 'unreserved': free_sections(state, name)['sections']})
    return {'plan': plan, 'stage': draft['stage'], 'stockroom_copy': guides}
