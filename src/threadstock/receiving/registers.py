from collections import Counter

from ..spools import integer
from .checkin import receipt_at


def slip(state, check):
    result = receipt_at(state, check)
    lines = [f"SHELF RECEIPT {result['receipt']}", f"SHEET {result['plan']}"]
    lines += [f"{piece['strand']} {piece['mm']} mm" for piece in result['pieces']]
    lines.append(f"TOTAL {result['total_mm']} mm")
    lines.append(f"TRIM {result['trim_mm']} mm")
    return {'check': check, 'lines': lines}


def shift(state, first, through):
    integer(first, 'first', 0, 10080)
    integer(through, 'through', first, 10080)
    receipts = [row for row in state['receipts'].values() if first <= row['at'] <= through]
    count = Counter(row['receiver'] for row in receipts)
    return {'first': first, 'through': through, 'checks': sorted(row['check'] for row in receipts),
            'pieces': sum(len(row['pieces']) for row in receipts), 'measured_mm': sum(row['total_mm'] for row in receipts),
            'trim_mm': sum(row['trim_mm'] for row in receipts), 'by_receiver': dict(sorted(count.items()))}
