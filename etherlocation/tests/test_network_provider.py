import io
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Rejected,disclose
from network_provider import cell_identity,query,NoRedirect,wifi_rows
from assisted_gnss import assistance_url

class NetworkTests(unittest.TestCase):
    def test_wifi_escaped_names_and_optout_filtering(self):
        rows=wifi_rows('00\\:11\\:22\\:33\\:44\\:55:Office\\:WiFi:80\n02\\:11\\:22\\:33\\:44\\:55:Mobile:90\n00\\:11\\:22\\:33\\:44\\:66:Private_nomap:90')
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['ssid'],'Office:WiFi');self.assertEqual(rows[0]['signalStrength'],-60)
    def test_only_full_serving_cell_identity_is_accepted(self):
        text="LTE Intrafrequency Info:\n PLMN: '23430'\n Tracking Area Code: '0x10'\n Global Cell ID: '123456'\n Cell [0]:\n  Physical Cell ID: '42'\n"
        row=cell_identity(text)
        self.assertEqual(row['mobileCountryCode'],234);self.assertEqual(row['mobileNetworkCode'],30)
        self.assertEqual(row['locationAreaCode'],16);self.assertEqual(row['cellId'],123456)
        for bad in (text.replace('Global Cell ID','Physical ID'),text.replace('23430','234'),text.replace('123456','4294967295')):
            with self.assertRaises((Rejected,ValueError)):cell_identity(bad)

    def test_cell_estimate_has_conservative_uncertainty_and_no_ip_fallback(self):
        requests=[]
        class Opener:
            def open(self,request,timeout):
                requests.append(json.loads(request.data));return io.BytesIO(json.dumps({'location':{'lat':51,'lng':0},'accuracy':50}).encode())
        with patch('network_provider.urllib.request.build_opener',return_value=Opener()):
            result=query({'cellTowers':[{'cellId':123}]},'cellular',time.time(),threading.Event())
        self.assertEqual(result['provider'],'cellular');self.assertEqual(result['accuracy'],1000)
        self.assertFalse(requests[0]['considerIp']);self.assertNotIn('altitude',result)
        approximate=disclose(result,'approximate',10000)
        self.assertGreater(approximate['accuracy'],result['accuracy'])

    def test_stop_prevents_upload_and_redirects_are_refused(self):
        stopped=threading.Event();stopped.set()
        with patch('network_provider.urllib.request.build_opener') as opener:
            with self.assertRaises(Rejected):query({},'wifi',time.time(),stopped)
            opener.assert_not_called()
        with self.assertRaises(Rejected):NoRedirect().redirect_request(None,None,None,None,None,None)

    def test_xtra_urls_are_limited_to_modem_https_sources(self):
        self.assertEqual(assistance_url('https://path1.xtracloud.net/xtra3Mgrcej.bin'),'https://path1.xtracloud.net/xtra3Mgrcej.bin')
        for url in ('http://path1.xtracloud.net/xtra3Mgrcej.bin','https://evil.example/xtra3Mgrcej.bin','https://path1.xtracloud.net/other','https://user@path1.xtracloud.net/xtra3Mgrcej.bin'):
            with self.assertRaises(Rejected):assistance_url(url)

if __name__=='__main__':unittest.main()
