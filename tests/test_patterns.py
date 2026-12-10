from support import ShopCase


class TestCutSheets(ShopCase):
    def setUp(self):
        super().setUp()
        self.clearance()
        self.demand()
        self.demand('PatchB')

    def test_two_adjacent_cuts_do_not_overlap(self):
        one = self.segment(first=400, end=590)
        two = self.segment('Next', 'PatchB', 590, 780)
        held = self.reserve([two, one])
        replay = self.reserve([one, two])
        self.assertEqual(replay, held)
        row = self.view('bench-map', plan='P')['stockroom_copy'][0]
        join = next(point for point in row['cut_marks'] if point['edge'] == 590)
        self.assertEqual((join['ending'], join['starting']), (['K'], ['Next']))
        self.assertEqual(row['unreserved'], [[0, 240], [780, 800], [900, 1000]])

    def test_short_gap_cannot_be_pieced_across_damage(self):
        with self.assertRaisesRegex(ValueError, 'unreserved approved'):
            self.reserve([self.segment(first=210, end=400)])
        with self.assertRaises(LookupError):
            self.view('sheet', plan='P')
        self.assertEqual(self.view('order', order='Patch')['stage'], 'waiting')
        self.assertEqual(self.view('free', spool='A')['available'], 740)

    def test_preflight_reports_candidate_conflict_and_old_map(self):
        first = self.segment(first=400, end=590)
        second = self.segment('Next', 'PatchB', 589, 779)
        trial = self.form('review-pattern', batch='B', cuts=[first, second])
        self.assertEqual([r['reason'] for r in trial['checks']], [None, 'overlap_with_candidate'])
        outdated = self.form('review-pattern', batch='B', cuts=[first | {'map': 2}])
        self.assertEqual(outdated['checks'][0]['reason'], 'clearance_revision')
        self.assertEqual(self.view('free', spool='A')['available'], 740)
        self.assertEqual(self.view('floor', batch='B')['cut_sheets'], [])

    def test_same_piece_cannot_be_reserved_by_another_order(self):
        self.reserve()
        second = self.segment('N', 'PatchB')
        with self.assertRaisesRegex(ValueError, 'unreserved approved'):
            self.reserve([second], plan='Other')
        with self.assertRaisesRegex(ValueError, 'sticker already'):
            self.reserve([second | {'strand': 'K', 'span': [400, 590]}], plan='Other')
        self.assertEqual(self.view('floor', batch='B')['held_mm'], 190)
        self.assertEqual(self.view('free', spool='A')['available'], 550)

    def test_only_assigned_cutter_can_mark_or_cancel(self):
        held = self.reserve()
        with self.assertRaisesRegex(ValueError, 'another cutter'):
            self.form('cut', plan='P', cutter='Wei', at=12)
        self.assertEqual(self.view('sheet', plan='P'), held)
        cancel = dict(plan='P', cutter='Song', at=12, note='Not needed this shift')
        closed = self.form('cancel', **cancel)
        self.assertEqual(self.form('cancel', **cancel), closed)
        self.assertEqual(self.view('free', spool='A')['available'], 740)
        self.assertEqual(self.view('order', order='Patch')['stage'], 'waiting')

    def test_cut_sheet_remains_serialized_after_start(self):
        self.reserve()
        out = self.cut()
        self.assertEqual(self.cut(), out)
        self.assertEqual(self.view('print', plan='P')['labels'][0]['label'], 'K / Patch / A@1')
        self.assertEqual(self.view('floor', batch='B')['cut_waiting_mm'], 190)
        with self.assertRaisesRegex(ValueError, 'held draft'):
            self.form('cancel', plan='P', cutter='Song', at=13, note='already cut')

    def test_reels_stay_in_the_same_return_batch(self):
        self.form('spool', spool='A2', batch='Other', length=400, fibre='Cotton', station='North')
        self.clearance(spool='A2', cleared=[[0, 400]])
        with self.assertRaisesRegex(ValueError, 'own batch'):
            self.reserve([self.segment(spool='A2')])
        self.assertEqual(self.view('free', spool='A2')['available'], 400)
        self.assertFalse(self.view('floor', batch='Other')['cut_sheets'])

    def test_parallel_conflicting_reservations_preserve_one_cut(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        barrier = Barrier(2)

        def submit(item):
            name, line = item
            barrier.wait(timeout=2)
            try:
                return self.reserve([line], plan=name)['plan']
            except ValueError as issue:
                self.assertIn('unreserved approved', str(issue))
                return None

        work = [('P', self.segment()), ('Q', self.segment('Next', 'PatchB'))]
        with ThreadPoolExecutor(max_workers=2) as threads:
            planned = list(threads.map(submit, work))
        self.assertEqual(planned.count(None), 1)
        self.assertEqual(self.view('floor', batch='B')['held_mm'], 190)
        self.assertEqual(self.view('free', spool='A')['available'], 550)


class TestDefaultLayout(ShopCase):
    def setUp(self):
        super().setUp()
        self.clearance()

    def book(self):
        self.demand('Spine', work='HardCover', nominal=380, minimum=374, due=75)
        self.demand('PatchA', due=75)
        self.demand('PatchB', due=75)

    def test_longest_first_layout_keeps_hardcover_and_one_mend(self):
        self.book()
        sheet = self.form('layout', plan='P', batch='B', cutter='Song', at=10)
        self.assertEqual(sheet['waiting_for_stock'], ['PatchB'])
        spans = {cut['order']: (cut['strand'], cut['span']) for cut in sheet['cuts']}
        self.assertEqual(spans['Spine'], ('P-Spine', [400, 780]))
        self.assertEqual(spans['PatchA'], ('P-PatchA', [0, 190]))
        self.assertEqual(self.form('layout', plan='P', batch='B', cutter='Song', at=10), sheet)
        self.assertEqual(self.view('free', spool='A')['available'], 170)
        self.assertEqual(self.view('order', order='PatchB')['stage'], 'waiting')
        self.cut()
        pieces = [{'strand': cut['strand'], 'mm': cut['span'][1] - cut['span'][0]} for cut in sheet['cuts']]
        receipt = self.return_thread(pieces=pieces)
        self.assertEqual((receipt['total_mm'], receipt['trim_mm']), (570, 0))
        self.assertTrue(self.view('balance', spool='A')['balanced'])

    def test_layout_never_reuses_a_section_or_strand(self):
        self.book()
        self.form('layout', plan='P', batch='B', cutter='Song', at=10)
        with self.assertRaisesRegex(ValueError, 'unreserved approved'):
            self.reserve(cuts=[self.segment('S', 'PatchB', 590, 780)], plan='Q')
        with self.assertRaisesRegex(ValueError, 'sticker already'):
            self.reserve(cuts=[self.segment('P-Spine', 'PatchB', 780, 970)], plan='Q')
        self.assertEqual(self.view('floor', batch='B')['held_mm'], 570)

    def test_layout_reports_orders_that_do_not_fit(self):
        self.clearance(mark=2, cleared=[[0, 240], [260, 500], [510, 730]])
        self.demand('Spine', work='HardCover', nominal=380, minimum=374, due=75)
        with self.assertRaisesRegex(ValueError, 'fits'):
            self.form('layout', plan='P', batch='B', cutter='Song', at=10)
        with self.assertRaises(LookupError):
            self.view('sheet', plan='P')
        self.assertEqual(self.view('order', order='Spine')['stage'], 'waiting')

    def test_layout_needs_waiting_orders_and_matching_fibre(self):
        with self.assertRaisesRegex(ValueError, 'no waiting orders'):
            self.form('layout', plan='P', batch='B', cutter='Song', at=10)
        self.demand('LinenMend', fibre='Linen')
        with self.assertRaisesRegex(ValueError, 'no waiting orders'):
            self.form('layout', plan='P', batch='B', cutter='Song', at=10)
