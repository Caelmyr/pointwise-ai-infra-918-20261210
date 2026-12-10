from .registry import free_sections


def rack(state, batch):
    entries = []
    for item in sorted(state['spools'].values(), key=lambda row: row['spool']):
        if item['batch'] != batch:
            continue
        free = free_sections(state, item['spool'])
        entries.append(item | {'free_mm': free['available'], 'clearance': free['map']})
    return {'batch': batch, 'reels': entries, 'available': sum(item['free_mm'] for item in entries)}


def chart(state, spool, minimum):
    from .geometry import integer
    integer(minimum, 'minimum useful span', 1)
    free = free_sections(state, spool)
    return free | {'candidates': [span for span in free['sections'] if span[1] - span[0] >= minimum]}
