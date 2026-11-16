"""Set the EtherPocket wallpaper for physical outputs, all workspaces and XFCE defaults."""
from pathlib import Path
import subprocess

root=Path(__file__).resolve().parent.parent
ssh=['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
 'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
 'BatchMode=yes','root@10.77.0.2']
source=r'''
import re,subprocess
base=['runuser','-u','mobian','--','env','DISPLAY=:0','XAUTHORITY=/home/mobian/.Xauthority',
 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
outputs=subprocess.check_output(base+['xrandr','--query'],text=True)
monitors=set(re.findall(r'^(\S+) (?:dis)?connected',outputs,re.M))|{'DSI-1','DP-1','0'}
wallpaper='/usr/share/etherpocket/startup/wallpaper.png'
def setprop(prop,typ,value):
 cmd=base+['xfconf-query','-c','xfce4-desktop','-p',prop]
 exists=subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
 subprocess.run(cmd+([] if exists else ['--create','-t',typ])+['-s',str(value)],check=True)
for monitor in monitors:
 for workspace in range(8):
    prefix=f'/backdrop/screen0/monitor{monitor}/workspace{workspace}/'
    setprop(prefix+'last-image','string',wallpaper)
    setprop(prefix+'image-style','int',5)
    setprop(prefix+'backdrop-cycle-enable','bool','false')
setprop('/backdrop/single-workspace-mode','bool','true')
setprop('/backdrop/single-workspace-number','int',0)
setprop('/desktop-icons/style','int',0)
subprocess.run(base+['xfdesktop','--reload'],check=True)
print('Wallpaper applied to:',', '.join(sorted(monitors)))
'''
subprocess.run(ssh+['python3 -'],input=source.encode(),check=True,timeout=40)
