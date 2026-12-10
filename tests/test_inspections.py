from pathlib import Path
from tempfile import TemporaryDirectory

from threadstock.desk import StockDesk
from support import ShopCase


def mark(point='C1', revision=1, bounds=(240, 340), spool='A'):
    return dict(spool=spool, point=point, revision=revision, span=list(bounds))


class TestBenchReports(ShopCase):
    def test_ticket_replay_and_order_independence(self):
        readings = [mark('C2', bounds=(300, 400)), mark()]
        first = self.marks(rows=readings)
        second = self.marks(rows=readings[::-1])
        self.assertEqual(first, second)
        receipt = self.view('ticket', ticket='T1')
        self.assertEqual([row['point'] for row in receipt['rows']], ['C1', 'C2'])
        self.assertEqual(first['raw_marked_mm'], 200)

    def test_unknown_spool_or_foreign_batch_rejects_full_worker_ticket(self):
        self.form('spool', spool='B2', batch='Other', length=650, fibre='Cotton', station='North')
        with self.assertRaisesRegex(ValueError, 'another return batch'):
            self.marks(rows=[mark(), mark(spool='B2')])
        with self.assertRaises(LookupError):
            self.view('ticket', ticket='T1')
        self.assertEqual(self.view('inspection', batch='B', generation=1)['raw'], [])

    def test_generation_boundaries_and_noninteger_rejected(self):
        self.marks(generation=1)
        self.marks('T2', generation=2, rows=[mark(bounds=(240, 400))])
        current = self.view('inspection', batch='B', generation=2)
        self.assertEqual(current['raw'][0]['marked_mm'], 160)
        self.assertEqual(current['raw'][0]['rows'], 1)
        with self.assertRaisesRegex(ValueError, 'span must be'):
            self.marks('T3', rows=[mark(bounds=(120, 120))])
        with self.assertRaisesRegex(ValueError, 'integer'):
            self.marks('T3', rows=[mark(revision=2.0)])

    def test_partitions_produce_equal_raw_mark_counts(self):
        data = [mark('C1'), mark('C2', bounds=(300, 400)), mark('C3', bounds=(800, 900))]
        self.marks('Whole', rows=data, generation=1)
        for index, row in enumerate(data[::-1]):
            self.marks(f'Shard{index}', rows=[row], generation=2)
        exact = self.view('inspection', batch='B', generation=1)['raw']
        shards = self.view('inspection', batch='B', generation=2)['raw']
        self.assertEqual(exact, shards)
        self.assertEqual(exact, [{'spool': 'A', 'rows': 3, 'marked_mm': 300, 'benches': ['DeskA']}])

    def test_point_adjudication_keeps_latest_and_flags_equal_revision_dispute(self):
        self.marks('Old', rows=[mark('C1'), mark('C2')])
        self.marks('New', rows=[mark('C1', 2, (150, 230)), mark('C2', 1, (120, 130))])
        self.marks('Replay', rows=[mark('C1', 2, (150, 230))])
        result = self.view('adjudication', batch='B', generation=1)
        accepted, = result['readable_points']
        self.assertEqual((accepted['point'], accepted['revision'], accepted['older']), ('C1', 2, [1]))
        self.assertEqual(accepted['variants'], [{'span': [150, 230], 'tickets': ['New', 'Replay']}])
        self.assertEqual(result['disputes'][0]['point'], 'C2')
        progress = self.view('worker-progress', generation=1, spool='A')
        self.assertEqual(progress['summed_mark_lengths'], 80)
        self.assertEqual(progress['source_tickets'], ['New', 'Old', 'Replay'])
        self.assertEqual(progress['archived_revisions'], 1)

    def test_scanned_slice_is_half_open(self):
        self.marks(rows=[mark('C1'), mark('C2', bounds=(340, 400))])
        slice_ = self.view('strip', spool='A', generation=1, start=339, stop=340)
        self.assertEqual([row['point'] for row in slice_['references']], ['C1'])
        second = self.view('strip', spool='A', generation=1, start=340, stop=341)
        self.assertEqual([row['point'] for row in second['references']], ['C2'])
        self.assertEqual({row['ticket'] for row in second['references']}, {'T1'})

    def test_comparison_and_history_retain_real_witnesses(self):
        self.marks('T1', rows=[mark('C1'), mark('C2')])
        self.marks('T2', bench='DeskB', rows=[mark('C1'), mark('C2', bounds=(250, 350))])
        compared = self.view('compare', left='T1', right='T2')
        self.assertEqual(compared['repeat'], [['A', 'C1', 1]])
        self.assertEqual(compared['disagreement'], [['A', 'C2', 1]])
        earlier = self.view('point', spool='A', generation=1, point='C2')['history'][0]
        self.assertFalse(earlier['agreement'])
        self.assertEqual([x['bench'] for x in earlier['sources']], ['DeskA', 'DeskB'])
        incoming = self.view('incoming', batch='B', generation=1)['bench_reading']
        self.assertEqual([row['raw_mm'] for row in incoming], [200, 200])


class TestDerivedClearance(ShopCase):
    def wear(self):
        self.marks('West', rows=[mark('EdgeA', bounds=(240, 340)), mark('EdgeC', bounds=(800, 900))])
        self.marks('East', bench='DeskB', rows=[mark('EdgeB', bounds=(300, 400))])

    def test_union_of_wear_derives_clear_sections(self):
        self.wear()
        derived = self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertEqual(derived['cleared'], [[0, 240], [400, 800], [900, 1000]])
        self.assertEqual((derived['mark'], derived['registrar']), (1, 'Lin'))
        self.assertEqual(self.form('derive-map', spool='A', generation=1, registrar='Lin'), derived)
        free = self.view('free', spool='A')
        self.assertEqual((free['available'], free['map']), (740, 1))
        raw, = self.view('inspection', batch='B', generation=1)['raw']
        self.assertEqual((raw['rows'], raw['marked_mm']), (3, 300))

    def test_sharded_shuffled_and_replayed_uploads_derive_the_same_map(self):
        rows = [mark('EdgeA', bounds=(240, 340)), mark('EdgeB', bounds=(300, 400)), mark('EdgeC', bounds=(800, 900))]
        whole_summary = self.marks('Whole', rows=rows)
        self.assertEqual(self.marks('Whole', rows=rows[::-1]), whole_summary)
        whole = self.form('derive-map', spool='A', generation=1, registrar='Lin')
        with TemporaryDirectory() as directory:
            other = StockDesk(Path(directory) / 'other.sqlite')
            other.submit('spool', dict(spool='A', batch='B', length=1000, fibre='Cotton', station='North'))
            for ticket, bench, group in [('Part1', 'DeskA', [rows[2], rows[0]]), ('Part2', 'DeskB', [rows[1]]),
                                         ('Part3', 'DeskC', [rows[1]])]:
                other.submit('reading', dict(ticket=ticket, batch='B', bench=bench, generation=1, rows=group))
            sharded = other.submit('derive-map', dict(spool='A', generation=1, registrar='Lin'))
            self.assertEqual(sharded['cleared'], whole['cleared'])
            self.assertEqual(other.show('free', {'spool': 'A'})['available'], 740)

    def test_disputed_highest_revision_blocks_only_that_spool(self):
        self.form('spool', spool='B2', batch='B', length=400, fibre='Cotton', station='North')
        self.marks('One', rows=[mark('EdgeA', bounds=(240, 340))])
        self.marks('Two', bench='DeskB', rows=[mark('EdgeA', bounds=(250, 350)), mark('EdgeB', bounds=(10, 20), spool='B2')])
        with self.assertRaisesRegex(ValueError, 'dispute'):
            self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertIsNone(self.view('free', spool='A')['map'])
        derived = self.form('derive-map', spool='B2', generation=1, registrar='Lin')
        self.assertEqual(derived['cleared'], [[0, 10], [20, 400]])

    def test_highest_revision_wins_and_identical_repeats_count_once(self):
        self.marks('Old', rows=[mark('EdgeA', bounds=(240, 340))])
        self.marks('New', rows=[mark('EdgeA', revision=2, bounds=(240, 300))])
        self.marks('Replay', bench='DeskB', rows=[mark('EdgeA', revision=2, bounds=(240, 300))])
        derived = self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertEqual(derived['cleared'], [[0, 240], [300, 1000]])

    def test_missing_or_other_generation_evidence_is_rejected(self):
        self.marks('T1', generation=2)
        with self.assertRaisesRegex(ValueError, 'no accepted inspection evidence'):
            self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertIsNone(self.view('free', spool='A')['map'])

    def test_new_evidence_bumps_version_but_not_under_active_sheet(self):
        self.marks('One', rows=[mark('EdgeA', bounds=(240, 340))])
        first = self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertEqual(first['cleared'], [[0, 240], [340, 1000]])
        self.demand()
        self.reserve(cuts=[self.segment(first=0, end=190)])
        self.marks('Two', rows=[mark('EdgeC', bounds=(800, 900))])
        with self.assertRaisesRegex(ValueError, 'active cut sheet'):
            self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.form('cancel', plan='P', cutter='Song', at=12, note='Evidence updated')
        second = self.form('derive-map', spool='A', generation=1, registrar='Lin')
        self.assertEqual(second['mark'], first['mark'] + 1)
        self.assertEqual(second['cleared'], [[0, 240], [340, 800], [900, 1000]])
