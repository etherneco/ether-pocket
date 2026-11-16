"""History aggregation without sysfs or power controls."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from power import Store


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = Store(self.folder.name)

    def tearDown(self):
        self.store.db.close()
        self.folder.cleanup()

    def test_empty_history(self):
        self.assertEqual(self.store.history(24), [])

    def test_bins_preserve_missing_values_latest_profile_and_partial_tail(self):
        now = 1000000
        with self.store.db:
            self.store.db.executemany(
                'INSERT INTO samples VALUES(?,?)',
                (
                    (
                        now - 500 + i,
                        json.dumps(
                            dict(
                                capacity=i if i % 2 == 0 else None,
                                batteryPowerW=0,
                                profile=str(i),
                            )
                        ),
                    )
                    for i in range(241)
                ),
            )
            self.store.db.execute(
                'INSERT INTO samples VALUES(?,?)',
                (now - 90000, json.dumps(dict(capacity=999))),
            )
        with patch('power.time.time', return_value=now):
            rows = self.store.history(24)
        self.assertEqual(len(rows), 121)
        self.assertEqual(sum(row['samples'] for row in rows), 241)
        self.assertEqual(rows[0]['timestamp'], now - 499)
        self.assertEqual(rows[0]['capacity'], 0)
        self.assertEqual(rows[0]['batteryPowerW'], 0)
        self.assertIsNone(rows[0]['cpuTemperatureC'])
        self.assertEqual(rows[0]['profile'], '1')
        self.assertEqual(rows[-1]['capacity'], 240)
        self.assertEqual(rows[-1]['samples'], 1)
        self.assertEqual(rows[-1]['profile'], '240')
