"""Transaction history queries and state transitions without device access."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from history import History
from security import Rejected


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.history = History(Path(self.folder.name) / 'history.sqlite')

    def tearDown(self):
        self.history.db.close()
        self.folder.cleanup()

    def test_list_returns_latest_hundred_with_one_query(self):
        with self.history.db:
            self.history.db.executemany(
                'INSERT INTO transactions VALUES(?,?,?,?)',
                (
                    (str(i), 'Available', json.dumps({'version': i}), i)
                    for i in range(105)
                ),
            )
        queries = []
        self.history.db.set_trace_callback(queries.append)
        try:
            rows = self.history.list()
        finally:
            self.history.db.set_trace_callback(None)
        self.assertEqual(len(rows), 100)
        self.assertEqual(
            [row['id'] for row in rows], [str(i) for i in range(104, 4, -1)]
        )
        self.assertEqual(
            rows[0],
            dict(id='104', state='Available', document={'version': 104}, updated=104),
        )
        self.assertEqual(len(queries), 1)

    def test_invalid_transitions_leave_history_unchanged(self):
        ident = self.history.create({'version': '1'})
        before = self.history.get(ident)
        for state in ('Unknown', 'Discovered', 'Completed'):
            with self.assertRaises(Rejected):
                self.history.transition(ident, state, {'version': '2'})
            self.assertEqual(self.history.get(ident), before)
        self.assertEqual(
            self.history.db.execute('SELECT count(*) FROM events').fetchone()[0], 0
        )

    def test_terminal_failure_cannot_restart(self):
        ident = self.history.create({})
        self.history.transition(ident, 'Available')
        self.history.transition(ident, 'Cancelled')
        with self.assertRaises(Rejected):
            self.history.transition(ident, 'Downloading')
        self.assertEqual(self.history.get(ident)['state'], 'Cancelled')
