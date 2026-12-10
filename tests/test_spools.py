from threadstock.spools import Range, ordered_ranges, subtract
from support import ShopCase


class TestReels(ShopCase):
    def test_spool_key_does_not_rebind(self):
        previous = self.view('reel', spool='A')
        self.assertEqual(self.form('spool', **previous), previous)
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.form('spool', **(previous | {'length': 999}))
        self.assertEqual(self.view('reel', spool='A')['length'], 1000)
        self.assertEqual(len(self.view('activity')), 1)

    def test_half_open_adjacent_legal_merge(self):
        accepted = self.clearance(cleared=[[40, 90], [0, 40], [90, 200]])
        self.assertEqual(accepted['cleared'], [[0, 200]])
        self.assertFalse(Range(0, 2).overlaps(Range(2, 5)))
        with self.assertRaisesRegex(ValueError, 'overlap'):
            self.clearance(mark=2, cleared=[[0, 191], [190, 240]])
        self.assertEqual(self.view('free', spool='A')['map'], 1)

    def test_subtract_across_reserved_gaps(self):
        material = ordered_ranges([[0, 100], [150, 300]], 400)
        interruptions = [Range(0, 5), Range(90, 160), Range(200, 218), Range(250, 280)]
        usable = subtract(material, interruptions)
        self.assertEqual([r.pair() for r in usable], [[5, 90], [160, 200], [218, 250], [280, 300]])
        self.assertEqual(sum(x.length for x in usable), 177)
        self.assertEqual(subtract([], interruptions), [])

    def test_forbid_out_of_range_or_nonintegers(self):
        for bad in [[-1, 120], [10, 1010], [6, 6], [False, 7], [2.0, 6]]:
            with self.subTest(bad=bad):
                self.assertRaises(ValueError, Range.read, bad, 1000)
        with self.assertRaisesRegex(ValueError, 'length'):
            self.form('spool', spool='New', batch='B', fibre='Cotton', station='North', length=0)

    def test_no_clearance_distinct_from_approved_empty_stock(self):
        self.assertEqual(self.view('free', spool='A')['map'], None)
        self.clearance(cleared=[])
        now = self.view('free', spool='A')
        self.assertEqual(now['sections'], [])
        self.assertEqual(now['map'], 1)
        self.assertEqual(self.view('chart', spool='A', minimum=8)['candidates'], [])

    def test_map_cannot_change_under_active_cutter(self):
        self.clearance()
        self.demand()
        self.reserve()
        with self.assertRaisesRegex(ValueError, 'active cut sheet'):
            self.clearance(mark=2)
        self.cut()
        self.return_thread()
        with self.assertRaisesRegex(ValueError, 'no longer includes'):
            self.clearance(mark=2, cleared=[[5, 250]])
        self.assertEqual(self.clearance(mark=2)['mark'], 2)
        self.assertEqual(self.view('free', spool='A')['available'], 550)

    def test_intake_multiple_spools_rollback_on_duplicate(self):
        first = dict(spool='B12', fibre='Linen', length=1500)
        with self.assertRaisesRegex(ValueError, 'same spool twice'):
            self.form('reel-basket', batch='B', station='North', reels=[first, first])
        with self.assertRaises(LookupError):
            self.view('reel', spool='B12')
        ready = self.form('reel-basket', batch='B', station='North', reels=[first, first | {'spool': 'B13', 'length': 200}])
        self.assertEqual(ready['linear_mm'], 1700)
        totals = self.view('rack', batch='B')
        self.assertEqual(len(totals['reels']), 3)
        self.assertEqual(totals['available'], 0)
