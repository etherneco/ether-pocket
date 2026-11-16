"""Stage the reviewed shell with a timed rollback; restart only its existing UI."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SSH = runpy.run_path(str(ROOT / 'scripts/deploy-ethermobile.py'))['SSH']
RECEIPT = ROOT / 'evidence/ethershell-x11-polling-deployment.json'

ROLLBACK = r'''
import json,os,subprocess,time
from pathlib import Path
root=Path(__file__).resolve().parent
state=json.loads((root/'state.json').read_text())
env=state['environment']
user=['/usr/sbin/runuser','-u','mobian','--','/usr/bin/python3']
subprocess.run(user+[state['previous']+'/usr/share/ethershell/current_session.py','stop'],env=env,check=True,timeout=25)
launcher=Path(state['launcher']);launcher.write_bytes((root/'launcher.before').read_bytes())
launcher.chmod(0o755);os.chown(launcher,1000,1000)
with (root/'rollback.log').open('ab') as log:
 subprocess.Popen(user+[state['previous']+'/usr/share/ethershell/current_session.py','start'],
                  env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
(root/'rolled-back').write_text('Previous launcher and shell restored\n')
'''

DEPLOY = r'''
import hashlib,json,os,shutil,socket,subprocess,time
from pathlib import Path
assert Path('/etc/etherpocket/disk-identity').read_text().strip()=='GM1920-548cb338-mobian-sda21'
incoming=Path('/var/tmp/ethershell-x11-polling.incoming')
assert hashlib.sha256(incoming.read_bytes()).hexdigest()==DIGEST
pids=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split();assert len(pids)==1
proc=Path('/proc')/pids[0];previous=(proc/'exe').resolve().parents[2]
env=dict(row.split('=',1) for row in (proc/'environ').read_bytes().decode().split('\0') if '=' in row)
assert env.get('ETHERSHELL_SOFT_BLANK')=='1','Preserve the commissioned soft-blank policy'
assert (previous/'usr/share/ethershell/current_session.py').is_file()
stage=previous.with_name('2.1.0-x11-polling-'+DIGEST[:12]);assert stage!=previous
root=Path('/var/lib/ethershell-polling-review')/DIGEST[:12]
root.mkdir(parents=True,exist_ok=True,mode=0o700)
root.chmod(0o700)
launcher=Path('/home/mobian/.local/bin/ethershell2-start')
if (root/'state.json').exists():
 prior=json.loads((root/'state.json').read_text())
 assert prior['previous']==str(previous) and (root/'launcher.before').read_bytes()==launcher.read_bytes(),'Use the existing receipt to roll back an active deployment'
(root/'launcher.before').write_bytes(launcher.read_bytes())
if not stage.exists():shutil.copytree(previous,stage,symlinks=True)
shutil.copyfile(incoming,stage/'usr/bin/ethershell');(stage/'usr/bin/ethershell').chmod(0o755)
assert 'not found' not in subprocess.check_output(['ldd',str(stage/'usr/bin/ethershell')],text=True)
state=dict(previous=str(previous),stage=str(stage),environment=env,launcher=str(launcher))
(root/'state.json').write_text(json.dumps(state));(root/'state.json').chmod(0o600)
(root/'rollback.py').write_text(ROLLBACK)
unit='ethershell-polling-rollback-'+DIGEST[:12]+'-'+str(int(time.time()))
subprocess.run(['systemd-run','--quiet','--unit='+unit,'--on-active=10m','/usr/bin/python3',str(root/'rollback.py')],check=True)
newenv=dict(env,PATH=str(stage/'usr/bin')+':'+env.get('PATH','/usr/bin:/bin'),
            ETHERSHELL_PROFILE_DEFAULT=str(stage/'usr/share/ethershell/profiles.json'))
user=['/usr/sbin/runuser','-u','mobian','--','/usr/bin/python3']
def request(data):
 endpoint='/run/user/1000/ethershell-control-experience-'+env['DISPLAY'].replace(':','').replace('.','-')
 with socket.socket(socket.AF_UNIX) as sock:
  sock.settimeout(2);sock.connect(endpoint);sock.sendall(json.dumps(data).encode()+b'\n')
  return sock.recv(32768).decode().strip()
try:
 assert request({'command':'settings-state'})!='locked','Unlock the session before deployment'
 subprocess.run(user+[str(previous/'usr/share/ethershell/current_session.py'),'stop'],env=env,check=True,timeout=25)
 launcher.write_text('#!/bin/sh\nset -eu\nexport ETHERSHELL_SOFT_BLANK=1\nexport PATH='+str(stage/'usr/bin')+':"$PATH"\nexport ETHERSHELL_PROFILE_DEFAULT='+newenv['ETHERSHELL_PROFILE_DEFAULT']+'\nexec /usr/bin/python3 '+str(stage/'usr/share/ethershell/current_session.py')+' "$@"\n')
 launcher.chmod(0o755);os.chown(launcher,1000,1000)
 with (root/'launch.log').open('ab') as log:
  subprocess.Popen(user+[str(stage/'usr/share/ethershell/current_session.py'),'start'],env=newenv,
                   stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
 for i in range(100):
  try:
   display=json.loads(request({'command':'power-display','action':'on'}))
   assert display['x11']['pollIntervalMs']==1000 and display['x11']['softBlank']
   break
  except (OSError,ValueError,KeyError,AssertionError):time.sleep(.2)
 else:raise RuntimeError('New shell did not become ready')
 pids=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split()
 assert len(pids)==1 and (Path('/proc')/pids[0]/'exe').resolve()==stage/'usr/bin/ethershell'
except BaseException:
 subprocess.run(['/usr/bin/python3',str(root/'rollback.py')],check=True,timeout=45)
 subprocess.run(['systemctl','stop',unit+'.timer'],check=True)
 raise
print(json.dumps(dict(sha256=DIGEST,stage=str(stage),previous=str(previous),rollback=str(root/'rollback.py'),
                     watchdogUnit=unit,display=display,pid=int(pids[0])),indent=2))
'''


def remote(source, timeout=90):
    result = subprocess.run(SSH + ['python3 -c ' + shlex.quote(source)],
                            capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr[-5000:] + result.stdout[-2000:])
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('deploy', 'accept', 'rollback'))
    args = parser.parse_args()
    if args.action == 'deploy':
        data = (ROOT / 'build/ethershell-x11-polling-arm64').read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        subprocess.run(SSH + ['cat > /var/tmp/ethershell-x11-polling.incoming'], input=data, check=True, timeout=45)
        result = json.loads(remote('DIGEST=' + repr(digest) + '\nROLLBACK=' + repr(ROLLBACK) + '\n' + DEPLOY))
        if RECEIPT.exists():
            prior = json.loads(RECEIPT.read_text(encoding='utf-8'))
            archive = RECEIPT.with_name('ethershell-x11-polling-deployment-' + prior['sha256'][:12] + '.json')
            if not archive.exists():
                archive.write_text(json.dumps(prior, indent=2) + '\n', encoding='utf-8')
        RECEIPT.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(result, indent=2))
    else:
        receipt = json.loads(RECEIPT.read_text(encoding='utf-8'))
        if args.action == 'rollback':
            print(remote('import subprocess\nsubprocess.run(["python3",' + repr(receipt['rollback']) + '],check=True)\nsubprocess.run(["systemctl","stop",' + repr(receipt['watchdogUnit'] + '.timer') + '],check=True)'))
        else:
            acceptance = json.loads((ROOT / 'evidence/ethershell-x11-polling-optimized.json').read_text(encoding='utf-8'))
            assert acceptance.get('passed') and acceptance['exe'] == receipt['stage'] + '/usr/bin/ethershell', 'Run acceptance for this exact staged build before accepting it'
            source = '''import subprocess
from pathlib import Path
pids=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split()
assert len(pids)==1 and (Path('/proc')/pids[0]/'exe').resolve()==Path(STAGE)/'usr/bin/ethershell'
subprocess.run(['systemctl','stop',UNIT+'.timer'],check=True)
print('Verified shell accepted; timed rollback cancelled')
'''.replace('STAGE', repr(receipt['stage'])).replace('UNIT', repr(receipt['watchdogUnit']))
            print(remote(source))


if __name__ == '__main__':
    main()
