"""Opt-in beaconDB positioning. Queries only; never submits measurements/tracks."""
import json
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from core import Rejected, position

URL='https://api.beacondb.net/v1/geolocate'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise Rejected('Location service redirect refused')

def cell_identity(text):
    # Only the serving LTE cell, not physical IDs of neighbouring cells.
    def field(name):
        match=re.search(r'^\s*'+re.escape(name)+r":\s*'?(.*?)'?\s*$",text,re.M)
        if not match:raise Rejected('Serving LTE cell identity unavailable')
        return match[1].strip("'")
    plmn=field('PLMN')
    if not re.fullmatch(r'\d{5,6}',plmn):raise Rejected('Invalid serving PLMN')
    area=int(field('Tracking Area Code'),0);cell=int(field('Global Cell ID'),0)
    if not 0<=area<=65535 or not 0<cell<2**28:raise Rejected('Invalid serving LTE cell')
    return dict(mobileCountryCode=int(plmn[:3]),mobileNetworkCode=int(plmn[3:]),locationAreaCode=area,cellId=cell,radioType='lte')

def wifi_rows(text):
    rows=[]
    for line in text.splitlines():
        fields=[''];escaped=False
        for char in line:
            if escaped:fields[-1]+=char;escaped=False
            elif char=='\\':escaped=True
            elif char==':':fields.append('')
            else:fields[-1]+=char
        if len(fields)!=3:continue
        mac,ssid,signal=fields
        if not ssid or ssid.endswith(('_nomap','_optout')):continue
        if not re.fullmatch(r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}',mac) or int(mac[:2],16)&3:continue
        try:strength=int(signal)
        except ValueError:continue
        if not 0<=strength<=100:continue
        rows.append(dict(macAddress=mac,ssid=ssid,signalStrength=round(strength/2-100)))
    return sorted(rows,key=lambda r:r['signalStrength'],reverse=True)[:50]

def wifi_observations():
    # Keep D-Bus connections in nmcli's process, away from the GLib service
    # main loop. Require a fresh scan instead of using indefinitely cached APs.
    reply=subprocess.run(['nmcli','--wait','8','-t','--escape','yes','-f','BSSID,SSID,SIGNAL','device','wifi','list','--rescan','yes'],capture_output=True,text=True,timeout=10)
    if reply.returncode:return []
    return wifi_rows(reply.stdout)

def query(payload,provider,stamp,cancelled):
    if cancelled.is_set():raise Rejected('Positioning stopped')
    # Explicitly forbid IP fallback: an internet exit is not a device position.
    request=urllib.request.Request(URL,data=json.dumps(dict(payload,considerIp=False)).encode(),
        headers={'Content-Type':'application/json','User-Agent':'EtherPocket-EtherLocation/0.1'})
    with urllib.request.build_opener(NoRedirect()).open(request,timeout=10) as response:
        raw=response.read(16385)
    if len(raw)>16384:raise Rejected('Location reply too large')
    row=json.loads(raw);location=row['location']
    accuracy=row['accuracy']
    if isinstance(accuracy,bool) or not isinstance(accuracy,(float,int)) or accuracy<=0:raise Rejected('Invalid network uncertainty')
    return position(dict(latitude=location['lat'],longitude=location['lng'],
        accuracy=max(1000 if provider=='cellular' else 50,accuracy),timestamp=stamp,
        provider=provider,fixType='LTE network estimate' if provider=='cellular' else 'Wi-Fi network estimate'))

class NetworkLocation:
    def __init__(self,callback,status):
        self.callback=callback;self.status=status;self.active=False;self.timer=0
        self.cancelled=threading.Event();self.busy=False;self.ttff=None
    def start(self,interval=15):
        from gi.repository import GLib
        if self.active:return
        self.cancelled=threading.Event()
        self.active=True;self.started=time.monotonic();self.status('Searching','')
        self.timer=GLib.timeout_add_seconds(max(15,min(20,int(interval))),self.tick)
        self.tick()
    def tick(self):
        from gi.repository import GLib
        if not self.active:return False
        if self.busy:return True
        self.busy=True;cancelled=self.cancelled
        def worker():
            result=None;error='No Wi-Fi or serving-cell match in beaconDB'
            try:
                stamp=time.time()
                try:aps=wifi_observations()
                except Exception:aps=[]
                if aps:
                    try:result=query({'wifiAccessPoints':aps},'wifi',stamp,cancelled)
                    except urllib.error.HTTPError as e:
                        if e.code!=404:raise
                if result is None and not cancelled.is_set():
                    reply=subprocess.run(['qmicli','-d','qrtr://0','--nas-get-cell-location-info'],capture_output=True,text=True,timeout=12)
                    if reply.returncode:raise Rejected('Serving-cell query unavailable')
                    tower=cell_identity(reply.stdout)
                    result=query({'cellTowers':[tower],'radioType':'lte'},'cellular',stamp,cancelled)
            except Exception:error='Network positioning unavailable or no matching observations'
            def finish():
                self.busy=False
                if not self.active or cancelled.is_set():return False
                if result:
                    if self.ttff is None:self.ttff=time.monotonic()-self.started
                    self.callback(result);self.status('Fix acquired','')
                else:self.status('Error',error)
                return False
            GLib.idle_add(finish)
        threading.Thread(target=worker,daemon=True).start();return True
    def stop(self,closed=None):
        from gi.repository import GLib
        self.active=False;self.cancelled.set()
        if self.timer:GLib.source_remove(self.timer);self.timer=0
        if closed:closed()
