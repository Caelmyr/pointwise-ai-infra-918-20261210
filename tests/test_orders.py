from support import ShopCase


class TestOrders(ShopCase):
    def test_open_recipe_and_no_reregistration(self):
        original = self.demand()
        self.assertEqual(original['allowed_trim'], 6)
        self.assertEqual(self.demand(), original)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.demand(minimum=183)
        found = self.view('order', order='Patch')
        self.assertEqual((found['stage'], found['nominal']), ('waiting', 190))
        self.assertIsNone(found['strand'])

    def test_demand_rollup_sorts_and_excludes_taken_orders(self):
        self.clearance()
        self.demand()
        self.demand('Spine', nominal=380, minimum=374, due=35, work='Full')
        both = self.view('demand', fibre='Cotton')
        self.assertEqual((both['count'], both['nominal_mm'], both['minimum_mm']), (2, 570, 558))
        self.reserve()
        next_up = self.view('demand', fibre='Cotton')
        self.assertEqual(next_up['by_work'], [{'work': 'Full', 'jobs': 1}])
        self.assertEqual(next_up['longest_mm'], 380)

    def test_nominal_fit_is_contiguous_and_per_fibre(self):
        self.demand('Spine', nominal=380, minimum=374)
        self.clearance()
        self.form('spool', spool='L1', batch='B', length=1100, fibre='Linen', station='North')
        self.clearance(spool='L1', cleared=[[0, 1000]])
        options = self.view('options', order='Spine', batch='B')['fit']
        self.assertEqual(options, [{'spool': 'A', 'span': [400, 800], 'after_cut_mm': 20}])
        categories = self.view('readiness', order='Spine', batch='B')['checked_spools']
        self.assertEqual([row['result'] for row in categories], ['usable', 'different_fibre'])

    def test_contiguous_shortfall_has_reason_even_with_large_sum(self):
        self.clearance(cleared=[[0, 240], [260, 500], [510, 730]])
        self.demand('Spine', nominal=380, minimum=374)
        condition = self.view('readiness', order='Spine', batch='B')
        check, = condition['checked_spools']
        self.assertEqual((check['result'], check['total_free_mm'], check['max_contiguous_mm']), ('no_contiguous_span', 700, 240))
        self.assertEqual(self.view('missing-sizes', batch='B', fibre='Cotton')['needs_other_stock'], [{'nominal': 380, 'orders': ['Spine']}])

    def test_due_report_changes_from_missing_to_delivered(self):
        self.prepare()
        desk = self.view('queue', bench='Leaves', at=45)
        self.assertEqual(desk['overdue'], ['Patch'])
        self.assertEqual(desk['stages'], {'cut': 1})
        self.return_thread()
        manifest = self.view('bench', bench='Leaves', first=35, through=45)
        self.assertEqual(manifest['ready'], ['Patch'])
        self.assertEqual(manifest['open_nominal_mm'], 0)
        self.assertEqual(self.view('shift-map', fibre='Cotton', minute=45)['desks'][0]['overdue'], [])

    def test_grouped_order_validation_and_all_or_nothing(self):
        original = dict(order='J1', work='Mend', fibre='Cotton', nominal=190, minimum=184, due=50, bench='Leaves')
        mismatched = original | {'order': 'J2', 'minimum': 191}
        with self.assertRaisesRegex(ValueError, 'minimum length'):
            self.form('orders', promises=[original, mismatched])
        with self.assertRaises(LookupError):
            self.view('order', order='J1')
        ready = self.form('orders', promises=[original, mismatched | {'minimum': 188, 'due': 45}])
        self.assertEqual([row['order'] for row in ready['confirmed']], ['J2', 'J1'])
        self.assertEqual(ready['reserved_nominal_mm'], 380)

    def test_empty_queue_and_reports_no_fake_lengths(self):
        absent = self.view('demand', fibre='Wool')
        self.assertEqual((absent['count'], absent['longest_mm'], absent['minimum_mm']), (0, 0, 0))
        self.assertEqual(self.view('queue', bench='Leaves', at=50)['orders'], [])
        self.assertEqual(self.view('shift-map', fibre='Wool', minute=45)['desks'], [])
