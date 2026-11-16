"""Remove the competing Onboard keyboard, retaining the running EtherKeyboard."""
from pathlib import Path
import json
import subprocess

root=Path(__file__).resolve().parent.parent
ssh=['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
 'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
 'BatchMode=yes','-o','ConnectTimeout=5','root@10.77.0.2']
source=r'''
from pathlib import Path
import datetime,json,os,signal,shutil,socket,subprocess,time
assert Path('/etc/etherpocket/disk-identity').read_text().strip()=='GM1920-548cb338-mobian-sda21'
assert subprocess.run(['pgrep','-u','1000','-x','ethershell'],stdout=subprocess.DEVNULL).returncode==0
plan=subprocess.check_output(['apt-get','-s','remove','onboard','onboard-common'],text=True)
removed=[line.split()[1] for line in plan.splitlines() if line.startswith('Remv ')]
assert set(removed)<= {'onboard','onboard-common'},removed
backup=Path('/var/backups/etherpocket-onboard-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
backup.mkdir(mode=0o700)
(backup/'apt-plan.txt').write_text(plan)
hidden='[Desktop Entry]\nType=Application\nName=Onboard (replaced by EtherKeyboard)\nHidden=true\n'
for base in [Path('/etc/xdg/autostart'),Path('/home/mobian/.config/autostart')]:
 for name in ['etherpocket-onboard.desktop','onboard-autostart.desktop']:
    p=base/name
    if p.exists():shutil.copy2(p,backup/(('user-' if '/home/' in str(base) else 'system-')+name))
    p.write_text(hidden)
    if '/home/' in str(base):os.chown(p,1000,1000)
for p in Path('/proc').iterdir():
 if p.name.isdigit():
    try:
     if b'/usr/bin/onboard' in (p/'cmdline').read_bytes().split(b'\0'):
        os.kill(int(p.name),signal.SIGTERM)
    except (FileNotFoundError,ProcessLookupError):pass
subprocess.run(['apt-get','-y','remove','onboard','onboard-common'],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
assert not Path('/usr/bin/onboard').exists()
assert not Path('/usr/share/dbus-1/services/org.onboard.Onboard.service').exists()
def request(payload):
 with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
    s.settimeout(5);s.connect('/run/user/1000/ethershell-control-experience-0-0')
    s.sendall(json.dumps(payload).encode()+b'\n');return s.recv(16384).decode().strip()
before=json.loads(request({'command':'settings-state'}))
assert request({'command':'keyboard','visible':True})=='ok'
time.sleep(1)
shown=json.loads(request({'command':'settings-state'}))
assert shown['keyboard'] is True,shown
assert request({'command':'keyboard','visible':before['keyboard']})=='ok'
print(json.dumps(dict(removed=removed,backup=str(backup),onboard_binary_absent=True,
 dbus_activation_removed=True,etherkeyboard_open_verified=True,previous_keyboard_visibility_restored=True),indent=2))
'''
r=subprocess.run(ssh+['python3 -'],input=source,text=True,capture_output=True,timeout=90)
if r.returncode:raise RuntimeError(r.stderr+r.stdout)
receipt=json.loads(r.stdout)
(root/'evidence/onboard-removal.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(r.stdout)
