#!/usr/bin/env python3
"""Record boot/probe/X11 evidence and optionally count physical input events."""
from pathlib import Path
import argparse
import json
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--seconds', type=int, default=20)
p.add_argument('--output', default='charger-touch-test.json')
a = p.parse_args()
assert 0 <= a.seconds <= 60
root = Path(__file__).resolve().parent.parent
ssh = ['ssh', '-i', str(root/'build/etherpocket_ed25519'), '-o',
       'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'), '-o',
       'BatchMode=yes', '-o', 'ConnectTimeout=5', 'root@10.77.0.2']
remote = r'''
from pathlib import Path
import collections, json, select, subprocess, time
from evdev import InputDevice, list_devices, ecodes
cmdline = Path('/proc/cmdline').read_text().split()
log = subprocess.check_output(['journalctl','-k','-b','--no-pager'], text=True)
xinput = subprocess.check_output(['runuser','-u','mobian','--','env','DISPLAY=:0',
    'XAUTHORITY=/home/mobian/.Xauthority','xinput','list'], text=True)
devices = [InputDevice(path) for path in list_devices()]
touch = next(d for d in devices if d.name == 'touchpanel')
counts = collections.Counter()
end = time.monotonic() + SECONDS
while time.monotonic() < end:
    if select.select([touch.fd], [], [], min(.5, end-time.monotonic()))[0]:
        for event in touch.read():
            counts['events'] += 1
            if event.type == ecodes.EV_ABS and event.code == ecodes.ABS_MT_TRACKING_ID and event.value >= 0:
                counts['contacts'] += 1
for device in devices:
    device.close()
print(json.dumps({'kernel': subprocess.check_output(['uname','-a'],text=True).strip(),
    'charger_boot': 'kernel normal boot_mode = charge[8]' in log,
    'opt_in': 'etherpocket.charger_touch=1' in cmdline,
    'probe_allowed': 'etherPocket: allowing touchscreen probe in charger mode' in log,
    'probe_completed': 'Touch panel probe : normal end' in log,
    'x11_touchpanel': 'touchpanel' in xinput, 'xinput': xinput,
    'observed_seconds': SECONDS, 'physical_input': dict(counts)}, indent=2))
'''.replace('SECONDS', str(a.seconds))
result = subprocess.run(ssh+['python3 -'], input=remote, text=True,
                        capture_output=True, timeout=a.seconds+30, check=True)
data = json.loads(result.stdout)
(root/'evidence'/a.output).write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
print(result.stdout)
assert data['opt_in'] and data['probe_completed'] and data['x11_touchpanel']
if data['charger_boot']:
    assert data['probe_allowed']
