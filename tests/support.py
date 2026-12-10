from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from threadstock.desk import StockDesk


class ShopCase(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'drawer.sqlite'
        self.desk = StockDesk(self.path)
        self.form('spool', spool='A', batch='B', length=1000, fibre='Cotton', station='North')

    def form(self, action, /, **details):
        return self.desk.submit(action, details)

    def view(self, action, /, **query):
        return self.desk.show(action, query)

    def clearance(self, **change):
        data = dict(spool='A', mark=1, cleared=[[0, 240], [400, 800], [900, 1000]], registrar='Lin')
        return self.form('map', **(data | change))

    def demand(self, tag='Patch', **change):
        data = dict(order=tag, work='Mend', fibre='Cotton', nominal=190, minimum=184, due=40, bench='Leaves')
        return self.form('order', **(data | change))

    def marks(self, ticket='T1', **change):
        data = dict(ticket=ticket, batch='B', bench='DeskA', generation=1,
                    rows=[dict(spool='A', point='C1', revision=1, span=[240, 340])])
        return self.form('reading', **(data | change))

    def reserve(self, cuts=None, **change):
        data = dict(plan='P', batch='B', cutter='Song', at=10,
                    cuts=cuts if cuts is not None else [self.segment()])
        return self.form('reserve', **(data | change))

    def segment(self, label='K', order='Patch', first=0, end=190, **change):
        return dict(strand=label, order=order, span=[first, end], spool='A', map=1) | change

    def return_thread(self, mm=190, pieces=None, **change):
        data = dict(check='E', plan='P', receiver='Lin', at=13,
                    pieces=pieces if pieces is not None else [{'strand': 'K', 'mm': mm}])
        return self.form('check-in', **(data | change))

    def cut(self):
        return self.form('cut', plan='P', cutter='Song', at=12)

    def prepare(self):
        self.clearance()
        self.demand()
        self.reserve()
        self.cut()
