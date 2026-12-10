from threadstock.desk import StockDesk
from support import ShopCase


class TestShelfDesk(ShopCase):
    def setUp(self):
        super().setUp()
        self.prepare()

    def test_check_in_returns_real_stock_and_persistent_receipt(self):
        receipt = self.return_thread()
        opened = StockDesk(self.path)
        self.assertEqual(opened.show('receipt', {'check': 'E'}), receipt)
        self.assertEqual(receipt, self.return_thread())
        inventory = opened.show('shelf', {'fibre': 'Cotton', 'at': 13, 'minimum': 184})
        self.assertEqual((inventory['actual_mm'], inventory['pieces'][0]['strand']), (190, 'K'))
        self.assertEqual(self.view('order', order='Patch')['stage'], 'shelved')
        self.assertEqual(self.view('shift', first=13, through=13)['pieces'], 1)

    def test_legal_shortage_stays_above_order_minimum(self):
        with self.assertRaisesRegex(ValueError, 'below the order minimum'):
            self.return_thread(mm=183)
        with self.assertRaisesRegex(ValueError, 'exceeds the planned cut'):
            self.return_thread(mm=191)
        self.assertEqual(self.view('sheet', plan='P')['stage'], 'cut')
        self.assertEqual(self.view('shelf', fibre='Cotton', at=13, minimum=1)['pieces'], [])
        with self.assertRaises(LookupError):
            self.view('receipt', check='E')
        balance = self.view('balance', spool='A')
        self.assertEqual(balance['awaiting_return_mm'], 190)
        self.assertEqual(balance['trim_mm'], 0)

    def test_trimmed_check_in_records_waste_and_ships_by_actual_length(self):
        receipt = self.return_thread(mm=185)
        self.assertEqual((receipt['total_mm'], receipt['trim_mm']), (185, 5))
        self.assertEqual(self.return_thread(mm=185), receipt)
        opened = StockDesk(self.path)
        self.assertEqual(opened.show('receipt', {'check': 'E'}), receipt)
        self.assertEqual(opened.show('shelf', {'fibre': 'Cotton', 'at': 13, 'minimum': 184})['actual_mm'], 185)
        balance = self.view('balance', spool='A')
        self.assertEqual((balance['trim_mm'], balance['free_mm']), (5, 550))
        self.assertTrue(balance['balanced'])
        self.assertEqual(self.view('material-flow', spool='A')['difference_mm'], 0)
        self.assertIn('TRIM 5 mm', self.view('slip', check='E')['lines'])
        form = dict(pull='Take1', strand='K', order='Patch', bench='Leaves', at=15, minimum=186)
        with self.assertRaisesRegex(ValueError, 'too short'):
            self.form('pickup', **form)
        taken = self.form('pickup', **(form | {'minimum': 184}))
        self.assertEqual(taken['actual_mm'], 185)
        self.assertEqual(self.view('shift', first=13, through=13)['trim_mm'], 5)

    def test_scanner_surfaces_bad_stickers_before_writing(self):
        scan = self.form('scan-sheet', plan='P', stickers=['K', 'Another', 'Another'])
        self.assertEqual(scan['state'], 'open')
        self.assertEqual(scan['extraneous'], ['Another'])
        self.assertEqual(scan['duplicate'], ['Another'])
        self.assertEqual(scan['matching'], [{'strand': 'K', 'order': 'Patch'}])
        self.assertEqual(self.form('scan-sheet', plan='P', stickers=[])['missing'], ['K'])
        self.assertEqual(self.view('pending', batch='B', at=13)['awaiting_shelf'][0]['labels'], ['K'])

    def test_wrong_return_label_or_conflict_keeps_original(self):
        with self.assertRaisesRegex(ValueError, 'another sheet'):
            self.return_thread(pieces=[{'strand': 'Other', 'mm': 190}])
        normal = self.return_thread()
        with self.assertRaisesRegex(ValueError, 'different measurements'):
            self.return_thread(mm=189)
        with self.assertRaisesRegex(ValueError, 'not already received'):
            self.return_thread(check='Other')
        self.assertEqual(self.view('receipt', check='E'), normal)
        self.assertEqual(self.view('pending', batch='B', at=20)['awaiting_shelf'], [])

    def test_picker_writes_measured_quantity_only_once(self):
        receipt = self.return_thread()
        form = dict(pull='Take1', strand='K', order='Patch', bench='Leaves', at=15, minimum=185)
        taken = self.form('pickup', **form)
        self.assertEqual((taken['actual_mm'], taken['receipt']), (190, receipt['receipt']))
        self.assertEqual(self.form('pickup', **form), taken)
        self.assertEqual(self.view('shelf', fibre='Cotton', at=14, minimum=190)['actual_mm'], 190)
        self.assertEqual(self.view('shelf', fibre='Cotton', at=15, minimum=1)['actual_mm'], 0)
        self.assertEqual(self.view('pickup-log', bench='Leaves', first=14, last=15)['pickups'], [taken])
        with self.assertRaisesRegex(ValueError, 'already picked'):
            self.form('pickup', **(form | {'pull': 'Take2'}))

    def test_wrong_desk_and_increased_minimum_are_refused(self):
        self.return_thread()
        form = dict(pull='Take1', strand='K', order='Patch', bench='Leaves', at=15, minimum=191)
        with self.assertRaisesRegex(ValueError, 'too short'):
            self.form('pickup', **form)
        with self.assertRaisesRegex(ValueError, 'another order or binding desk'):
            self.form('pickup', **(form | {'bench': 'Office', 'minimum': 190}))
        self.assertEqual(self.view('shelf', fibre='Cotton', at=15, minimum=1)['actual_mm'], 190)
        self.assertIn('TOTAL 190 mm', self.view('slip', check='E')['lines'])

    def test_check_in_race_does_not_double_receive(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        gate = Barrier(2)

        def arrive(check):
            gate.wait(timeout=2)
            try:
                return self.return_thread(check=check)['check']
            except ValueError as issue:
                self.assertIn('not already received', str(issue))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(arrive, ['E', 'Check2']))
        self.assertEqual(results.count(None), 1)
        self.assertEqual(self.view('shift', first=0, through=100)['measured_mm'], 190)
        self.assertEqual(self.view('shelf', fibre='Cotton', at=20, minimum=1)['actual_mm'], 190)
