from threadstock.desk import StockDesk
from support import ShopCase


class TestReadingToReturnChain(ShopCase):
    def setUp(self):
        super().setUp()
        self.marks('DeskWest', bench='West', generation=7,
                   rows=[dict(spool='A', point='EdgeA', revision=1, span=[240, 340]),
                         dict(spool='A', point='EdgeC', revision=1, span=[800, 900])])
        self.marks('DeskEast', bench='East', generation=7,
                   rows=[dict(spool='A', point='EdgeB', revision=1, span=[300, 400])])
        self.form('orders', promises=[
            dict(order='Spine', work='HardCover', fibre='Cotton', nominal=380, minimum=374, due=75, bench='Leaves'),
            dict(order='PatchA', work='Mend', fibre='Cotton', nominal=190, minimum=184, due=75, bench='Leaves'),
            dict(order='PatchB', work='Mend', fibre='Cotton', nominal=190, minimum=184, due=75, bench='Leaves')])
        self.form('derive-map', spool='A', generation=7, registrar='Lin')
        self.form('layout', plan='SheetA', batch='B', cutter='Qin', at=10)
        self.form('cut', plan='SheetA', cutter='Qin', at=11)

    def test_equal_length_chain_delivers_hardcover_and_one_mend(self):
        receipt = self.form('check-in', check='ReturnA', plan='SheetA', receiver='Lin', at=12,
                            pieces=[dict(strand='SheetA-Spine', mm=380), dict(strand='SheetA-PatchA', mm=190)])
        self.assertEqual((receipt['total_mm'], receipt['trim_mm']), (570, 0))
        spine = self.form('pickup', pull='TakeSpine', strand='SheetA-Spine', order='Spine', bench='Leaves', at=13, minimum=374)
        mend = self.form('pickup', pull='TakePatchA', strand='SheetA-PatchA', order='PatchA', bench='Leaves', at=14, minimum=184)
        self.assertEqual((spine['actual_mm'], mend['actual_mm']), (380, 190))
        opened = StockDesk(self.path)
        self.assertEqual(opened.show('receipt', {'check': 'ReturnA'}), receipt)
        self.assertEqual(opened.show('order', {'order': 'PatchB'})['stage'], 'waiting')
        self.assertEqual(opened.show('shelf', {'fibre': 'Cotton', 'at': 14, 'minimum': 1})['pieces'], [])
        log = opened.show('pickup-log', {'bench': 'Leaves', 'first': 13, 'last': 14})
        self.assertEqual(log['delivered_mm'], 570)

    def test_trimmed_chain_records_waste_without_returning_it_to_the_spool(self):
        receipt = self.form('check-in', check='ReturnA', plan='SheetA', receiver='Lin', at=12,
                            pieces=[dict(strand='SheetA-Spine', mm=375), dict(strand='SheetA-PatchA', mm=190)])
        self.assertEqual((receipt['total_mm'], receipt['trim_mm']), (565, 5))
        reopened = StockDesk(self.path)
        self.assertEqual(reopened.submit('check-in', dict(check='ReturnA', plan='SheetA', receiver='Lin', at=12,
                                                          pieces=[dict(strand='SheetA-Spine', mm=375),
                                                                  dict(strand='SheetA-PatchA', mm=190)])), receipt)
        spine = self.form('pickup', pull='TakeSpine', strand='SheetA-Spine', order='Spine', bench='Leaves', at=13, minimum=374)
        self.assertEqual(spine['actual_mm'], 375)
        balance = self.view('balance', spool='A')
        self.assertEqual((balance['trim_mm'], balance['free_mm']), (5, 170))
        self.assertTrue(balance['balanced'])
        flow = self.view('material-flow', spool='A')
        self.assertEqual((flow['accounted_mm'], flow['difference_mm']), (1000, 0))
        self.assertEqual(self.view('order', order='PatchB')['stage'], 'waiting')
        again = StockDesk(self.path)
        self.assertEqual(again.show('receipt', {'check': 'ReturnA'}), receipt)
        self.assertEqual(again.show('shift', {'first': 12, 'through': 12})['trim_mm'], 5)
