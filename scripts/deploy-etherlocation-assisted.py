"""Install the user-requested assisted GPS + beaconDB configuration on EtherPocket."""
from pathlib import Path
import base64
import hashlib
import json
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SSH=runpy.run_path(str(ROOT/'scripts/deploy-ethermobile.py'))['SSH']
FILES={
    **{str(ROOT/'etherlocation'/name):'/usr/share/etherlocation/'+name for name in
       ('core.py','service.py','gnss.py','providers.py','network_provider.py','assisted_gnss.py','client.py')},
    str(ROOT/'build/etherlocation-assistance'):'/usr/libexec/etherlocation-assistance',
    str(ROOT/'etherlocation/LocationPage.qml'):'/usr/share/etherlocation/integration/LocationPage.qml',
    str(ROOT/'config/49-etherpocket-wifi.rules'):'/etc/polkit-1/rules.d/49-etherpocket-wifi.rules',
    str(ROOT/'config/geoclue-etherpocket.conf'):'/etc/geoclue/conf.d/90-etherpocket.conf',
    str(ROOT/'build/ethermap-assisted'):'/usr/bin/ethermap',
    str(ROOT/'ethermap/backend.py'):'/usr/share/ethermap/backend.py',
}

if __name__=='__main__':
    payload={target:dict(data=base64.b64encode(Path(source).read_bytes()).decode(),sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest()) for source,target in FILES.items()}
    source=r'''
import base64,hashlib,json,os,pathlib,subprocess
assert pathlib.Path('/etc/etherpocket/disk-identity').read_text().strip()=='GM1920-548cb338-mobian-sda21'
payload=PAYLOAD
backup=pathlib.Path('/var/backups/etherlocation-assisted-20261111');backup.mkdir(mode=0o700,exist_ok=True)
user=['/usr/sbin/runuser','-u','mobian','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
subprocess.run(user+['systemctl','--user','stop','etherlocation'],check=True)
config=pathlib.Path('/home/mobian/.local/share/etherlocation/settings.json')
old=backup/'settings.json'
if not old.exists():old.write_bytes(config.read_bytes())
for name,row in payload.items():
 path=pathlib.Path(name);saved=backup/name.lstrip('/');path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists() and not saved.exists():saved.parent.mkdir(parents=True,exist_ok=True);saved.write_bytes(path.read_bytes())
 raw=base64.b64decode(row['data']);assert hashlib.sha256(raw).hexdigest()==row['sha256']
 if path.suffix=='.py':compile(raw,name,'exec')
 temp=path.with_name(path.name+'.assisted-new');temp.write_bytes(raw);temp.chmod(0o755 if '/libexec/' in name or '/bin/' in name else 0o644);temp.replace(path)
settings=json.loads(config.read_text());settings.update(networkAuthorized=True,networkBackend='beacondb')
config.write_text(json.dumps(settings)+'\n');config.chmod(0o600);os.chown(config,1000,1000)
subprocess.run(user+['systemctl','--user','start','etherlocation'],check=True)
print(json.dumps(dict(installed={k:v['sha256'] for k,v in payload.items()},backup=str(backup),config=settings)))
'''.replace('PAYLOAD',repr(payload))
    result=subprocess.run(SSH+['python3 -'],input=source.encode(),capture_output=True,timeout=60,check=True)
    data=json.loads(result.stdout)
    (ROOT/'evidence/etherlocation-assisted-install-2026-11-11.json').write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(data,indent=2))
