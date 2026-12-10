from pathlib import Path
from random import Random
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from .desk import StockDesk
from .inspections import evidence_rollup, post_worker
from .spools import register


def make_marks(amount):
    return [{'spool': 'ReelA', 'point': f'M{index}', 'revision': 1, 'span': [3 * index, 3 * index + index % 7 + 1]}
            for index in range(amount)]


def visit(groups, count):
    parts = {'spools': {}, 'readings': {}}
    register(parts, 'ReelA', 'Return', count * 3 + 10, 'Cotton', 'Drawer')
    for index, group in enumerate(groups):
        post_worker(parts, f'T{index}', 'Return', 'Gauge', 1, group)
    sums = evidence_rollup(parts, 'Return', 1)
    return {'rows': sum(row['rows'] for row in sums['raw']), 'raw_mm': sum(row['marked_mm'] for row in sums['raw'])}


def bench(amount, width, loops):
    inputs = make_marks(amount)
    durations = []
    for _ in range(loops):
        tic = perf_counter_ns()
        totals = visit([inputs[start:start + width] for start in range(0, amount, width)], amount)
        durations.append((perf_counter_ns() - tic) / 1e6)
    return {'width': width, 'median_ms': median(durations), **totals}


def fuzz(amount, loops, seed):
    source = make_marks(amount)
    full = visit([source], amount)
    rng = Random(seed)
    same = 0
    for _ in range(loops):
        arranged = list(source)
        rng.shuffle(arranged)
        step = rng.randint(1, amount)
        groups = (arranged[first:first + step] for first in range(0, amount, step))
        same += visit(groups, amount) == full
    return full | {'seed': seed, 'loops': loops, 'same': same}


def demo():
    with TemporaryDirectory() as directory:
        file = Path(directory) / 'bench.sqlite'
        desk = StockDesk(file)
        desk.submit('spool', dict(spool='ReelA', batch='Return', fibre='Cotton', length=600, station='Drawer'))
        desk.submit('reading', dict(ticket='ReadA', batch='Return', bench='Gauge', generation=1,
                                    rows=[dict(spool='ReelA', point='MarkA', revision=1, span=[240, 600])]))
        desk.submit('map', dict(spool='ReelA', mark=1, cleared=[[0, 240]], registrar='Lin'))
        desk.submit('order', dict(order='Patch', work='Splice', fibre='Cotton', nominal=190, minimum=184, due=50, bench='Pages'))
        desk.submit('reserve', dict(plan='SheetA', batch='Return', cutter='Qin', at=10,
                                    cuts=[dict(strand='StrandA', order='Patch', spool='ReelA', span=[0, 190], map=1)]))
        desk.submit('cut', dict(plan='SheetA', cutter='Qin', at=11))
        receipt = desk.submit('check-in', dict(check='ReturnA', plan='SheetA', receiver='Lin', at=12, pieces=[dict(strand='StrandA', mm=190)]))
        opened = StockDesk(file)
        return {'return': receipt, 'reopened': receipt == opened.show('receipt', {'check': 'ReturnA'}),
                'shelf': opened.show('shelf', {'fibre': 'Cotton', 'at': 12, 'minimum': 180}),
                'balance': opened.show('balance', {'spool': 'ReelA'})}
