"""Activate the branded home and EtherKeyboard-only build beside the prior shell."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

root=Path(__file__).resolve().parent.parent
ssh=['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
 'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
 'BatchMode=yes','-o','ConnectTimeout=5','root@10.77.0.2']
binary=(root/'build/ethershell-startup-arm64').read_bytes()
digest=hashlib.sha256(binary).hexdigest()
for data,dest in [(binary,'/var/tmp/ethershell-startup'),
 ((root/'assets/etherpocket-wallpaper.png').read_bytes(),'/usr/share/etherpocket/startup/wallpaper.png'),
 ((root/'build/bootmenu/splash.png').read_bytes(),'/usr/share/etherpocket/startup/splash.png'),
 ((root/'build/bootmenu/splash.xrgb').read_bytes(),'/usr/share/etherpocket/startup/splash.xrgb')]:
    subprocess.run(ssh+['cat > '+dest],input=data,check=True,timeout=30)
source=r'''
from pathlib import Path
import hashlib,json,os,shutil,socket,subprocess,time
digest=DIGEST
incoming=Path('/var/tmp/ethershell-startup')
assert hashlib.sha256(incoming.read_bytes()).hexdigest()==digest
pids=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split()
assert len(pids)==1,pids
proc=Path('/proc')/pids[0]
oldexe=(proc/'exe').resolve();old=oldexe.parent.parent.parent
env=dict(item.split('=',1) for item in (proc/'environ').read_bytes().decode().split('\0') if '=' in item)
stage=old.with_name('2.1.0-startup-'+digest[:12])
assert stage!=old
if not stage.exists():shutil.copytree(old,stage,symlinks=True)
shutil.copyfile(incoming,stage/'usr/bin/ethershell')
(stage/'usr/bin/ethershell').chmod(0o755)
assert 'not found' not in subprocess.check_output(['ldd',str(stage/'usr/bin/ethershell')],text=True)
launcher=Path('/home/mobian/.local/bin/ethershell2-start');previous=launcher.read_bytes()
backup=launcher.with_name('ethershell2-start.before-'+stage.name)
if not backup.exists():backup.write_bytes(previous);backup.chmod(0o755);os.chown(backup,1000,1000)
newenv=dict(env,PATH=str(stage/'usr/bin')+':'+env.get('PATH','/usr/bin:/bin'),
 ETHERSHELL_PROFILE_DEFAULT=str(stage/'usr/share/ethershell/profiles.json'))
def run(action,directory,environment):
 cmd=['/usr/sbin/runuser','-u','mobian','--','/usr/bin/python3',str(directory/'usr/share/ethershell/current_session.py'),action]
 if action=='stop':subprocess.run(cmd,env=environment,check=True,timeout=20)
 else:
    with open('/var/tmp/ethershell-startup-launch.log','ab') as log:
     subprocess.Popen(cmd,env=environment,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
def request(payload):
 with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
    s.settimeout(5);s.connect('/run/user/1000/ethershell-control-experience-0-0')
    s.sendall(json.dumps(payload).encode()+b'\n');return s.recv(16384).decode().strip()
try:
 run('stop',old,env)
 launcher.write_text('#!/bin/sh\nset -eu\nexport ETHERSHELL_SOFT_BLANK=1\nexport PATH='+str(stage/'usr/bin')+':"$PATH"\nexport ETHERSHELL_PROFILE_DEFAULT='+newenv['ETHERSHELL_PROFILE_DEFAULT']+'\nexec /usr/bin/python3 '+str(stage/'usr/share/ethershell/current_session.py')+' "$@"\n')
 launcher.chmod(0o755);os.chown(launcher,1000,1000)
 run('start',stage,newenv)
 for _ in range(50):
    try:
     if json.loads(request({'command':'settings-state'})):break
    except (OSError,ValueError):pass
    time.sleep(.2)
 else:raise RuntimeError('New shell did not become ready')
 found=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split()
 assert len(found)==1 and (Path('/proc')/found[0]/'exe').resolve()==stage/'usr/bin/ethershell'
 assert request({'command':'setting','name':'wallpaper','value':'/usr/share/etherpocket/startup/wallpaper.png'})=='ok'
 assert request({'command':'keyboard','visible':True})=='ok'
 time.sleep(.5)
 assert json.loads(request({'command':'settings-state'}))['keyboard'] is True
 request({'command':'keyboard','visible':False})
except BaseException:
 launcher.write_bytes(previous);launcher.chmod(0o755);os.chown(launcher,1000,1000)
 run('stop',stage,newenv);run('start',old,env);raise
base=['runuser','-u','mobian','--','env','DISPLAY=:0','XAUTHORITY=/home/mobian/.Xauthority',
 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
props=subprocess.check_output(base+['xfconf-query','-c','xfce4-desktop','-l'],text=True)
for p in props.splitlines():
 if p.endswith('/last-image'):
    subprocess.run(base+['xfconf-query','-c','xfce4-desktop','-p',p,'-s','/usr/share/etherpocket/startup/wallpaper.png'],check=True)
assert not Path('/usr/bin/onboard').exists()
print(json.dumps(dict(stage=str(stage),previous=str(old),rollback_launcher=str(backup),
 wallpaper='/usr/share/etherpocket/startup/wallpaper.png',etherkeyboard_verified=True,onboard_absent=True),indent=2))
'''.replace('DIGEST',repr(digest))
r=subprocess.run(ssh+['python3 -'],input=source,text=True,capture_output=True,timeout=75)
if r.returncode:raise RuntimeError(r.stderr+r.stdout)
receipt=json.loads(r.stdout)
(root/'evidence/startup-shell-deployment.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(r.stdout)
subprocess.run([sys.executable,str(root/'scripts/set-etherpocket-wallpaper.py')],check=True)
