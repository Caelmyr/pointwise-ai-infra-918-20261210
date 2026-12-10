from io import BytesIO
import json
from types import SimpleNamespace
from unittest import TestCase

from threadstock.__main__ import search
from threadstock.httpgate import frontend
from threadstock.probes import bench, demo, fuzz
from support import ShopCase


class TestHTTP(ShopCase):
    def service(self, path, payload=None):
        gate = frontend(self.desk)
        messages = []
        serialized = json.dumps(payload).encode('utf-8') if payload is not None else b''
        transport = SimpleNamespace(path=path, headers={'Content-Length': str(len(serialized))},
                                    reply=lambda code, outcome: messages.append((code, outcome)), rfile=BytesIO(serialized))
        gate.route(transport, payload is not None)
        self.assertEqual(len(messages), 1)
        return messages[0]

    def test_path_parser_and_bad_requests(self):
        self.assertEqual(self.service('/healthz'), (200, {'service': 'bindery', 'spools': 1, 'returns': 0}))
        self.assertEqual(self.service('/read/free?spool=A&spool=B')[0], 400)
        self.assertEqual(self.service('/read/absent')[0], 404)
        self.assertEqual(self.service('/other')[0], 404)
        self.assertEqual(self.service('/write/order', {'only': 'this'})[0], 400)

    def test_receive_then_view_actual_stock_through_router(self):
        self.prepare()
        body = dict(check='E', plan='P', receiver='Lin', at=13, pieces=[{'strand': 'K', 'mm': 190}])
        status, received = self.service('/write/check-in', body)
        self.assertEqual(status, 200)
        self.assertEqual(received['total_mm'], 190)
        status, shelf = self.service('/read/shelf?fibre=Cotton&at=13&minimum=184')
        self.assertEqual(status, 200)
        self.assertEqual(shelf['pieces'][0]['strand'], 'K')
        self.assertEqual(self.service('/read/receipt?check=E'), (200, received))


class TestCommands(TestCase):
    def test_demo_reopened_actual_stock(self):
        actual = demo()
        self.assertTrue(actual['reopened'])
        self.assertTrue(actual['balance']['balanced'])
        self.assertEqual(actual['shelf']['actual_mm'], 190)
        self.assertEqual(len(actual['return']['pieces']), 1)

    def test_seeded_partition_checks_use_nondivisible_tail(self):
        first = bench(20, 7, 2)
        self.assertEqual(first['rows'], 20)
        self.assertGreater(first['raw_mm'], 20)
        self.assertEqual(first['width'], 7)
        whole = fuzz(20, 7, 5)
        self.assertEqual(whole, fuzz(20, 7, 5))
        self.assertEqual(whole['same'], 7)
        self.assertEqual(whole['raw_mm'], first['raw_mm'])

    def test_cli_query_requires_named_unique_parameters(self):
        self.assertEqual(search(['batch=B', 'id=X=2']), {'batch': 'B', 'id': 'X=2'})
        for missing in (['batch'], ['=bad'], ['n=x', 'n=y']):
            with self.subTest(missing=missing):
                self.assertRaisesRegex(ValueError, 'only once', search, missing)
