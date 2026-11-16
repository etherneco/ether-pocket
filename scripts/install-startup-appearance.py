"""Install the Etherneco X11 backdrop and icon-free XFCE startup, with backups."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
ssh = ['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
       'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
       'BatchMode=yes','-o','ConnectTimeout=5','root@10.77.0.2']
def remote(cmd, **kwargs):
    return subprocess.run(ssh+[cmd],check=True,**kwargs)
remote('mkdir -p /usr/share/etherpocket/startup')
for source, dest in [('build/bootmenu/splash.png','splash.png'),
                     ('build/bootmenu/splash.xrgb','splash.xrgb'),
                     ('scripts/etherpocket-x11-backdrop.c','backdrop.c')]:
    remote('cat > /usr/share/etherpocket/startup/'+dest,input=(root/source).read_bytes())
remote('gcc -O2 -Wall -Wextra /usr/share/etherpocket/startup/backdrop.c -lX11 -o /usr/local/bin/etherpocket-x11-backdrop')
remote('python3 -',input=r'''
from pathlib import Path
import datetime, shutil, subprocess
assert Path('/etc/etherpocket/disk-identity').read_text().strip()=='GM1920-548cb338-mobian-sda21'
backup=Path('/var/backups/etherpocket-startup-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
backup.mkdir(mode=0o700)
shutil.copytree('/home/mobian/.config/xfce4',backup/'xfce4')
shutil.copytree('/etc/lightdm',backup/'lightdm')
shutil.copytree('/home/mobian/.cache/sessions',backup/'sessions')
base=['runuser','-u','mobian','--','env','DISPLAY=:0',
 'XAUTHORITY=/home/mobian/.Xauthority','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
def setprop(channel,prop,typ,value):
    cmd=base+['xfconf-query','-c',channel,'-p',prop]
    subprocess.run(cmd+['--reset'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(cmd+['--create','-t',typ,'-s',str(value)],check=True)
setprop('xfce4-desktop','/desktop-icons/style','int',0)
props=subprocess.check_output(base+['xfconf-query','-c','xfce4-desktop','-l'],text=True)
for prop in props.splitlines():
    if prop.endswith('/last-image'):
        setprop('xfce4-desktop',prop,'string','/usr/share/etherpocket/startup/splash.png')
        setprop('xfce4-desktop',prop.rsplit('/',1)[0]+'/image-style','int',3)
setprop('xfce4-session','/general/FailsafeSessionName','string','EtherPocket')
setprop('xfce4-session','/general/SessionName','string','EtherPocket')
setprop('xfce4-session','/general/SaveOnExit','bool','false')
setprop('xfce4-session','/general/AutoSave','bool','false')
prefix='/sessions/EtherPocket/'
setprop('xfce4-session',prefix+'IsFailsafe','bool','true')
setprop('xfce4-session',prefix+'Count','int',4)
for i,(command,priority) in enumerate([(['xfwm4'],15),(['xfsettingsd'],20),(['Thunar','--daemon'],30),(['xfdesktop'],35)]):
    p=prefix+f'Client{i}_'
    subprocess.run(base+['xfconf-query','-c','xfce4-session','-p',p+'Command','--create','--force-array']+
        sum((['-t','string','-s',v] for v in command),[]),check=True)
    setprop('xfce4-session',p+'Priority','int',priority)
    setprop('xfce4-session',p+'PerScreen','bool','false')
Path('/etc/lightdm/lightdm.conf.d/99-etherpocket-startup.conf').write_text(
 '[Seat:*]\nxserver-command=X -nolisten tcp -background none\n'
 'display-setup-script=/usr/local/bin/etherpocket-x11-backdrop /usr/share/etherpocket/startup/splash.xrgb\n')
subprocess.run(base+['xfce4-panel','--quit'],check=True)
print('Backup:',backup)
'''.encode())
