from pathlib import Path

from . import inspections, orders, patterns, receiving, spools, stockroom, workfile


INPUTS = {
    'spool': spools.register, 'map': spools.verify_map, 'reading': inspections.post_worker,
    'order': orders.open_order, 'reserve': patterns.hold, 'cut': patterns.cut_sheet, 'cancel': patterns.cancel,
    'check-in': receiving.check_in, 'pickup': receiving.withdraw, 'reel-basket': spools.receive_reels,
    'orders': orders.submit_promises, 'count': stockroom.mark_count,
    'scan-sheet': receiving.incoming_scan, 'review-pattern': patterns.review,
    'derive-map': inspections.derive_clearance, 'layout': patterns.layout_default,
}
OUTPUTS = {
    'reel': (spools.reel, ''), 'free': (spools.free_sections, ''), 'rack': (spools.rack, ''),
    'chart': (spools.chart, 'minimum'), 'ticket': (inspections.get_ticket, ''),
    'inspection': (inspections.evidence_rollup, 'generation'), 'strip': (inspections.strip_reads, 'generation start stop'),
    'compare': (inspections.compare_receipts, ''), 'point': (inspections.point_history, 'generation'),
    'incoming': (inspections.bench_receiving, 'generation'), 'order': (orders.stage_for, ''),
    'queue': (orders.due_list, 'at'), 'demand': (orders.demand_totals, ''), 'bench': (orders.bench_manifest, 'first through'),
    'options': (orders.fits_for, ''), 'missing-sizes': (orders.missing_sizes, ''), 'sheet': (patterns.sheet, ''),
    'print': (patterns.print_pattern, ''), 'floor': (patterns.floor, ''), 'receipt': (receiving.receipt_at, ''),
    'strand': (receiving.strand_record, ''), 'shelf': (receiving.stock_for, 'minimum at'), 'slip': (receiving.slip, ''),
    'shift': (receiving.shift, 'first through'), 'balance': (stockroom.material_balance, ''),
    'batch-balance': (stockroom.batch_balance, ''), 'material-flow': (stockroom.material_flow, ''),
    'unresolved': (stockroom.unresolved_stock, ''),
    'last-count': (stockroom.last_count, 'through'), 'count-drift': (stockroom.check_drift, 'through'),
    'count-handoff': (stockroom.inspection_handoff, 'through'), 'pickup-log': (receiving.pickup_register, 'first last'),
    'bench-map': (patterns.bench_map, ''), 'shift-map': (orders.shift_map, 'minute'), 'readiness': (orders.readiness, ''),
    'adjudication': (inspections.adjudication, 'generation'), 'worker-progress': (inspections.worker_progress, 'generation'), 'trace': (stockroom.traced, ''), 'pending': (stockroom.pending, 'at'),
}


class StockDesk:
    def __init__(self, path):
        self.path = Path(path)

    def submit(self, name, form):
        if not isinstance(form, dict):
            raise ValueError('stockroom forms need an object')
        operation = INPUTS[name]
        with workfile.deskfile(self.path, action=name) as state:
            return operation(state, **form)

    def show(self, name, form):
        if name == 'activity-totals':
            return workfile.activity_totals(self.path)
        if name == 'entry-history':
            return workfile.entries_for(self.path, **form)
        if name == 'activity':
            return workfile.ledger(self.path, **{key: int(value) for key, value in form.items()})
        with workfile.deskfile(self.path) as state:
            if name == 'healthz' and not form:
                return {'service': 'bindery', 'spools': len(state['spools']), 'returns': len(state['receipts'])}
            reader, numeric = OUTPUTS[name]
            keys = numeric.split()
            payload = {key: int(value) if key in keys and isinstance(value, str) else value for key, value in form.items()}
            return reader(state, **payload)
