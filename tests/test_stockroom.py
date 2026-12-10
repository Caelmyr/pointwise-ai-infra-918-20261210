from support import ShopCase


class TestRackReconciliation(ShopCase):
    def test_spool_transitions_conserve_source_length(self):
        self.clearance()
        self.demand()
        free = self.view('material-flow', spool='A')
        self.reserve()
        held = self.view('material-flow', spool='A')
        self.cut()
        cut = self.view('material-flow', spool='A')
        self.return_thread()
        stock = self.view('material-flow', spool='A')
        self.assertEqual((free['free_mm'], held['held_mm'], cut['awaiting_return_mm'], stock['shelf_now_mm']), (740, 190, 190, 190))
        for view in (free, held, cut, stock):
            self.assertEqual((view['accounted_mm'], view['difference_mm']), (1000, 0))
            self.assertTrue(view['balanced'])

    def test_trace_combines_label_source_and_pickup(self):
        self.prepare()
        receipt = self.return_thread()
        pickup = self.form('pickup', pull='T1', strand='K', order='Patch', bench='Leaves', at=15, minimum=184)
        trace = self.view('trace', strand='K')
        self.assertEqual(trace['source']['spool'], 'A')
        self.assertEqual(trace['original_label']['map'], 1)
        self.assertEqual(trace['received_mm'], 190)
        self.assertEqual(trace['picked'], pickup)
        self.assertEqual(trace['picked']['receipt'], receipt['receipt'])

    def test_historical_physical_count_preserves_disagreement_view(self):
        self.prepare()
        self.return_thread()
        observed = [{'strand': 'K', 'mm': 188}]
        saved = self.form('count', entry='First', spool='A', at=14, checker='Qiu', observed=observed)
        self.assertEqual(saved['disagreements'], [{'strand': 'K', 'expected': 190, 'observed': 188}])
        self.assertEqual(self.view('last-count', spool='A', through=13)['status'], 'awaiting_count')
        self.assertEqual(self.view('count-drift', spool='A', through=14)['pending_recount'], ['K'])
        self.form('pickup', pull='T1', strand='K', order='Patch', bench='Leaves', at=15, minimum=184)
        history = self.form('count', entry='Recount', spool='A', at=14, checker='Qiu', observed=observed)
        self.assertEqual(history['disagreements'], saved['disagreements'])
        drift = self.view('count-drift', spool='A', through=16)
        self.assertEqual(drift['moves_after_count'], ['K'])
        self.assertEqual(drift['pending_recount'], [])
        self.assertEqual(self.view('count-handoff', batch='B', through=16)['count_status'], {'moved_after_count': 1})

    def test_cycle_count_replay_and_collision(self):
        self.prepare()
        self.return_thread()
        args = dict(entry='C1', spool='A', at=15, checker='Lin', observed=[{'strand': 'K', 'mm': 190}])
        checked = self.form('count', **args)
        self.assertEqual(checked, self.form('count', **args))
        self.assertEqual(checked['disagreements'], [])
        with self.assertRaisesRegex(ValueError, 'already been recorded'):
            self.form('count', **(args | {'observed': []}))
        with self.assertRaisesRegex(ValueError, 'unique'):
            self.form('count', **(args | {'entry': 'C2', 'observed': args['observed'] * 2}))

    def test_return_window_diagnostics_have_original_cut_age(self):
        self.prepare()
        wait = self.view('pending', batch='B', at=19)['awaiting_shelf']
        self.assertEqual(wait, [{'plan': 'P', 'awaiting_minutes': 7, 'cutter': 'Song', 'labels': ['K'], 'planned_mm': 190}])
        self.return_thread()
        self.assertEqual(self.view('pending', batch='B', at=11)['awaiting_shelf'], [])
        self.assertEqual(self.view('pending', batch='B', at=12)['awaiting_shelf'][0]['awaiting_minutes'], 0)
        self.assertEqual(self.view('pending', batch='B', at=13)['awaiting_shelf'], [])

    def test_unmapped_reels_block_certification_and_isolate_groups(self):
        self.form('spool', spool='Foreign', batch='Other', length=300, fibre='Linen', station='South')
        waiting = self.view('unresolved', batch='B')
        self.assertFalse(waiting['ready_for_inventory_certification'])
        self.assertEqual(waiting['unmapped_reels'], ['A'])
        self.clearance()
        complete = self.view('unresolved', batch='B')
        self.assertTrue(complete['ready_for_inventory_certification'])
        summary = self.view('batch-balance', batch='B')
        self.assertEqual(summary['totals']['physical_mm'], 1000)
        self.assertEqual(summary['totals']['excluded_mm'], 260)
