import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'etherlocation'),str(ROOT/'ethermap')]
from backend import Application
from domain import Tracks
from maps import Maps


class SnapshotTests(unittest.TestCase):
    def test_foreground_tracking_does_not_require_background_grant(self):
        app=object.__new__(Application)
        app.settings=dict(precise=True,background=True);app.interval=10
        app.focused=True;app.locked=False
        self.assertFalse(app.opts()['background'])
        self.assertTrue(app.opts(request_background=True)['background'])
        app.focused=False
        self.assertTrue(app.opts()['background'])
        app.focused=True;app.locked=True
        self.assertTrue(app.opts()['background'])

    def test_permission_and_acquisition_errors_remain_distinct(self):
        app=object.__new__(Application)
        permission=app.location_error(Exception('com.etherneco.EtherLocation1.Rejected: Location permission required'))
        self.assertIn('approve EtherMAP',permission)
        self.assertNotIn('unavailable',permission)
        searching=app.location_error(Exception('No acceptable real fix; use StartUpdates to request positioning'))
        self.assertIn('Searching for a GPS fix',searching)
        self.assertNotIn('permission',searching)

    def harness(self,root):
        app=object.__new__(Application)
        app.tracks=Tracks(root/'tracks.sqlite');app.maps=Maps(root/'maps')
        app.fix=app.ip=app.last=None
        app.manual=dict(latitude=51,longitude=0,kind='manual',provider='manual',timestamp=time.time())
        app.settings={};app.mode='Off';app.message='';app.location={};app.locked=False;app.interval=10;app.started=0
        app.view=[];app.results=[];app.route={};app.busy=False;app.progress={}
        return app
    def test_manual_point_never_serialized_as_device_position(self):
        with tempfile.TemporaryDirectory() as directory:
            app=self.harness(Path(directory));output=io.StringIO()
            with contextlib.redirect_stdout(output):app.emit()
            s=json.loads(output.getvalue());self.assertIsNone(s['position']);self.assertEqual(s['manual']['kind'],'manual')
            self.assertEqual(s['trail'],[]);self.assertFalse(s['recording']);self.assertFalse(app.tracks.path.exists())
    def test_locked_snapshot_does_not_expose_locations(self):
        with tempfile.TemporaryDirectory() as directory:
            app=self.harness(Path(directory));app.locked=True;app.last=dict(app.manual,provider='gpsd',kind='last-known',accuracy=5)
            app.view=[app.manual];app.results=[app.manual];app.route={'line':[app.manual]}
            output=io.StringIO()
            with contextlib.redirect_stdout(output):app.emit()
            s=json.loads(output.getvalue())
            for field in ('position','manual'):self.assertIsNone(s[field])
            for field in ('trail','results','tracks','places'):self.assertEqual(s[field],[])
            self.assertEqual(s['route'],{})

    def test_visible_trail_is_bounded_but_summary_covers_entire_track(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.harness(Path(directory))
            track = app.tracks.start(True)
            now = time.time()
            for delta in range(5):
                point = dict(latitude=51, longitude=delta / 100000,
                             timestamp=now + delta, accuracy=5, provider='gpsd',
                             kind='live', precision='precise')
                app.tracks.sample(point, now + delta)
            expected = app.tracks.points(track)[-2:]
            output = io.StringIO()
            with patch('backend.MAX_VISIBLE_POINTS', 2):
                with contextlib.redirect_stdout(output):
                    app.emit()
                snapshot = json.loads(output.getvalue())
                self.assertEqual(snapshot['trail'], expected)
                self.assertEqual(snapshot['summary']['samples'], 5)
                self.assertEqual(snapshot['summary']['duration'], 4)
                app.view = []
                app.command({'op': 'viewTrack', 'args': {'id': track}})
                self.assertEqual(app.view, expected)
