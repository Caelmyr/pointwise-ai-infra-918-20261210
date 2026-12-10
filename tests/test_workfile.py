import sqlite3

from threadstock.desk import StockDesk
from threadstock.workfile import deskfile, export_copy
from support import ShopCase


class TestWorkfile(ShopCase):
    def test_no_activity_on_replay_or_report(self):
        current = self.view('reel', spool='A')
        self.form('spool', **current)
        self.view('free', spool='A')
        activities = self.view('activity')
        self.assertEqual(activities, [{'sequence': 1, 'action': 'spool', 'changed': {'spools': ['A']}}])
        self.assertEqual(self.view('activity-totals')['commits'], 1)

    def test_transaction_failure_rejects_partial_nested_edits(self):
        self.clearance()
        before = self.view('activity')
        with self.assertRaises(RuntimeError):
            with deskfile(self.path, 'fault') as state:
                state['maps']['A']['cleared'][0][1] = 100
                state['spools']['A']['length'] = 1200
                raise RuntimeError('failed to seal drawer record')
        self.assertEqual(self.view('activity'), before)
        self.assertEqual(self.view('free', spool='A')['available'], 740)
        self.assertEqual(self.view('reel', spool='A')['length'], 1000)

    def test_delete_policy_rolls_back_preceding_writes(self):
        self.clearance()
        with self.assertRaisesRegex(OSError, 'retained'):
            with deskfile(self.path, 'mistake') as state:
                state['spools'].pop('A')
                state['maps']['A']['cleared'].clear()
        self.assertEqual(self.view('free', spool='A')['available'], 740)
        self.assertEqual(self.view('activity-totals')['commits'], 2)

    def test_latest_activity_filters_updating_same_record(self):
        self.prepare()
        self.return_thread()
        history = self.view('entry-history', area='patterns', name='P')
        self.assertEqual([row['action'] for row in history['entries']], ['reserve', 'cut', 'check-in'])
        self.assertEqual(history['checked_through'], len(self.view('activity')))
        self.assertEqual(self.view('activity', after=3, limit=2)[0]['sequence'], 4)
        self.assertEqual(self.view('activity-totals')['writes_by_area']['patterns'], 3)
        self.assertEqual(self.view('entry-history', area='maps', name='Nonexistent')['entries'], [])

    def test_tampered_activity_does_not_pass_checksum(self):
        self.clearance()
        with sqlite3.connect(self.path) as con:
            con.execute("UPDATE activity SET changes='{}' WHERE sequence=2")
        with self.assertRaisesRegex(OSError, 'entry 2 checksum'):
            self.view('activity')
        with self.assertRaisesRegex(OSError, 'entry 2 checksum'):
            self.view('activity-totals')

    def test_export_workfile_contains_real_shelf_receipt(self):
        self.prepare()
        original = self.return_thread()
        target = self.path.parent / 'backup.sqlite'
        recorded = export_copy(self.path, target)
        self.assertEqual(recorded['areas']['receipts'], 1)
        self.assertEqual(StockDesk(target).show('receipt', {'check': 'E'}), original)
        self.form('pickup', pull='Take1', strand='K', order='Patch', bench='Leaves', at=15, minimum=184)
        self.assertEqual(StockDesk(target).show('shelf', {'fibre': 'Cotton', 'minimum': 1, 'at': 16})['actual_mm'], 190)
        with self.assertRaises(FileExistsError):
            export_copy(self.path, target)

    def test_invalid_disk_record_is_not_treated_as_empty_stock(self):
        with sqlite3.connect(self.path) as con:
            con.execute("UPDATE entries SET value='null' WHERE area='spools'")
        with self.assertRaisesRegex(OSError, 'named fields'):
            self.view('healthz')
        with sqlite3.connect(self.path) as con:
            con.execute("UPDATE entries SET value='{' WHERE area='spools'")
        with self.assertRaisesRegex(OSError, 'could not read'):
            self.view('healthz')
