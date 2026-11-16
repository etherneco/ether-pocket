"""Reboot through the installed menu, select EtherPocket and verify its session."""
from pathlib import Path
import json
import struct
import subprocess
import time

root=Path(__file__).resolve().parent.parent
def ssh(command, *, mini=False, data=None, timeout=8):
    return subprocess.run(['ssh','-i',str(root/'build/etherpocket_ed25519'),
        '-o','UserKnownHostsFile='+str(root/('build/mini-known-hosts' if mini else 'build/mobian-known-hosts')),
        '-o','BatchMode=yes','-o','ConnectTimeout=2','root@10.77.0.2',command],
        input=data,capture_output=True,timeout=timeout)

r=ssh('test ! -e /etc/etherpocket/bootmenu-debug && '
      'touch /etc/etherpocket/bootmenu-debug && sync')
assert r.returncode==0,r.stderr
ssh('systemctl reboot')
deadline=time.monotonic()+180
while time.monotonic()<deadline:
    try:
        r=ssh('test -e /newroot/etc/etherpocket/disk-identity && cat /run/bootmenu.log',mini=True)
        if r.returncode==0 and b'Menu keys:' in r.stdout:
            break
    except subprocess.TimeoutExpired:
        pass
    time.sleep(2)
else:
    raise SystemExit('Menu debug SSH unavailable; temporary bootmenu-debug flag remains for recovery')
menu_log=r.stdout.decode()
r=ssh('for e in /sys/class/input/event*; do '
      '[ "$(cat "$e/device/name")" = gpio-keys ] && echo /dev/input/${e##*/}; done',mini=True)
device=r.stdout.decode().strip()
assert device.startswith('/dev/input/event') and '\n' not in device,device
events=b''.join(struct.pack('<qqHHi',0,0,t,c,v) for t,c,v in
                [(1,116,1),(0,0,0),(1,116,0),(0,0,0)])
r=ssh('cat > '+device,mini=True,data=events)
assert r.returncode==0,r.stderr
deadline=time.monotonic()+180
while time.monotonic()<deadline:
    try:
        r=ssh('test -e /etc/etherpocket/disk-identity && systemctl is-active lightdm && pgrep -x ethershell')
        if r.returncode==0:
            break
    except subprocess.TimeoutExpired:
        pass
    time.sleep(2)
else:
    raise SystemExit('EtherPocket session unavailable; debug flag retained for recovery')
command=r'''python3 - <<'PY'
from pathlib import Path
import json,subprocess
base=['runuser','-u','mobian','--','env','DISPLAY=:0','XAUTHORITY=/home/mobian/.Xauthority',
 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
def query(channel,prop):
 return subprocess.check_output(base+['xfconf-query','-c',channel,'-p',prop],text=True).strip()
assert query('xfce4-desktop','/desktop-icons/style')=='0'
assert query('xfce4-session','/general/SessionName')=='EtherPocket'
assert subprocess.run(['pgrep','-x','xfce4-panel'],stdout=subprocess.DEVNULL).returncode==1
log=Path('/var/log/lightdm/lightdm.log').read_text()
assert 'Exit status of /usr/local/bin/etherpocket-x11-backdrop /usr/share/etherpocket/startup/splash.xrgb: 0' in log
cmdline=Path('/proc/cmdline').read_text().split()
assert 'quiet' in cmdline and 'logo.nologo' in cmdline and 'etherpocket.charger_touch=1' in cmdline
assert 'touchpanel' in Path('/proc/bus/input/devices').read_text()
bootlog=Path('/run/bootmenu.log').read_text()
assert 'Boot-menu result=0' in bootlog
animated=Path('/etc/etherpocket/animated-startup').exists()
if animated:
 assert 'Animated EtherPocket startup active' in bootlog
 assert not Path('/run/etherpocket-splash.pid').exists()
 assert 'EtherPocket animation ended: handoff=1' in bootlog
 assert Path('/run/etherpocket-splash-handoff-ok').exists()
Path('/etc/etherpocket/bootmenu-debug').unlink()
print(json.dumps(dict(menu_selection_verified=True,animated_startup_verified=animated,boot_log=bootlog,icons_disabled=True,
 xfce_panel_absent=True,x11_backdrop_verified=True,ethershell_running=True,
 touchpanel_present=True,debug_flag_removed=True,boot_images=json.loads(Path('/etc/etherpocket/boot-images.json').read_text())),indent=2))
PY'''
r=ssh(command,timeout=20)
assert r.returncode==0,r.stderr.decode()
receipt=json.loads(r.stdout)
receipt['menu_log_before_selection']=menu_log
(root/'evidence/startup-splash-installed-boot.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
