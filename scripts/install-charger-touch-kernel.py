#!/usr/bin/env python3
"""Install the RAM-tested native kernel, backing up and verifying boot_a."""
from pathlib import Path
import hashlib
import json
import subprocess

root = Path(__file__).resolve().parent.parent
image = root/'build/native-charger-touch.img'
candidate = json.loads(image.with_suffix('.json').read_text())
installed = json.loads((root/'build/dualboot-installed.json').read_text())
assert not candidate['simulated_charger']
assert candidate['base_sha256'] == installed['boot_a_sha256']
assert hashlib.sha256(image.read_bytes()).hexdigest() == candidate['image_sha256']
test = json.loads((root/'evidence/charger-touch-test.json').read_text())
assert all(test[k] for k in ['charger_boot','opt_in','probe_allowed','probe_completed','x11_touchpanel'])
assert test.get('human_touch_confirmed') is True
ssh = ['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
       'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
       'BatchMode=yes','-o','ConnectTimeout=5','root@10.77.0.2']
with image.open('rb') as source:
    subprocess.run(ssh+['cat > /run/etherpocket-charger-touch.img'], stdin=source, check=True, timeout=30)
remote = r'''
from pathlib import Path
import datetime, hashlib, json, os, struct, subprocess
candidate = CANDIDATE
expected = EXPECTED
cmdline = Path('/proc/cmdline').read_text().split()
assert 'androidboot.serialno=548cb338' in cmdline
assert 'etherpocket.charger_touch=1' in cmdline
assert Path('/etc/etherpocket/disk-identity').read_text().strip() == 'GM1920-548cb338-mobian-sda21'
assert Path('/dev/disk/by-partlabel/boot_a').resolve() == Path('/dev/sde11')
image = Path('/run/etherpocket-charger-touch.img').read_bytes()
assert hashlib.sha256(image).hexdigest() == candidate['image_sha256']
assert image[:8] == b'ANDROID!'
ks = struct.unpack_from('<I', image, 8)[0]
page = struct.unpack_from('<I', image, 36)[0]
assert hashlib.sha256(image[page:page+ks]).hexdigest() == candidate['kernel_sha256']
record_path = Path('/etc/etherpocket/boot-images.json')
record_bytes = record_path.read_bytes()
record = json.loads(record_bytes)
assert record['serial'] == '548cb338'
assert record['boot_a']['sha256'] == expected['boot_a_sha256']
assert record['boot_b']['sha256'] == expected['boot_b_sha256']
with open('/dev/sde11','rb') as f:
    original = f.read()
assert len(original) == 0x6000000 and len(image) <= len(original)
assert hashlib.sha256(original[:record['boot_a']['size']]).hexdigest() == record['boot_a']['sha256']
with open('/dev/sde39','rb') as f:
    original_b = f.read()
assert hashlib.sha256(original_b[:record['boot_b']['size']]).hexdigest() == record['boot_b']['sha256']
backup = Path('/var/backups/etherpocket-charger-touch-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
backup.mkdir(mode=0o700)
for name, data in [('boot_a.img',original),('boot-images.json',record_bytes)]:
    with (backup/name).open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
fd = os.open('/dev/sde11', os.O_RDWR | os.O_SYNC)
try:
    assert os.pread(fd,len(original),0) == original
    try:
        assert os.pwrite(fd,image,0) == len(image)
        os.fsync(fd)
        assert os.pread(fd,len(image),0) == image
        with open('/dev/sde39','rb') as f:
            assert f.read() == original_b
        record['boot_a'] = {'size':len(image),'sha256':candidate['image_sha256']}
        temp = record_path.with_suffix('.json.charger-new')
        with temp.open('w') as f:
            os.chmod(temp,0o600)
            f.write(json.dumps(record,indent=2)+'\n')
            f.flush()
            os.fsync(f.fileno())
        temp.replace(record_path)
        os.sync()
    except BaseException:
        assert os.pwrite(fd,original,0) == len(original)
        os.fsync(fd)
        assert os.pread(fd,len(original),0) == original
        record_path.write_bytes(record_bytes)
        os.chmod(record_path,0o600)
        os.sync()
        raise
finally:
    os.close(fd)
print(json.dumps({'backup':str(backup),'boot_a':record['boot_a'],
    'boot_b_unchanged':True,'readback_verified':True},indent=2))
'''.replace('CANDIDATE', repr(candidate)).replace('EXPECTED', repr(installed))
result = subprocess.run(ssh+['python3 -'],input=remote,text=True,capture_output=True,timeout=90)
if result.returncode:
    raise RuntimeError(result.stderr)
receipt = json.loads(result.stdout)
recovery = root/'recovery/pre-charger-touch-20261110'
recovery.mkdir(exist_ok=True)
full_backup = recovery/'boot_a-full.img'
if not full_backup.exists():
    with full_backup.open('xb') as output:
        subprocess.run(ssh+['cat '+receipt['backup']+'/boot_a.img'],stdout=output,check=True,timeout=45)
assert hashlib.sha256(full_backup.read_bytes()[:installed['boot_a_size']]).hexdigest() == installed['boot_a_sha256']
(root/'build/native-bootmenu-test.img').write_bytes(image.read_bytes())
installed.update(boot_a_sha256=candidate['image_sha256'],boot_a_size=candidate['image_size'])
installed['charger_touch'] = {'kernel_sha256':candidate['kernel_sha256'],
    'simulated_charger_boot_verified':True,'human_touch_verified':True,'backup':receipt['backup']}
(root/'build/dualboot-installed.json').write_text(json.dumps(installed,indent=2)+'\n')
identities = {'serial':'548cb338','boot_a':receipt['boot_a'],
    'boot_b':{'size':installed['boot_b_size'],'sha256':installed['boot_b_sha256']}}
(root/'build/bootmenu/installed-images.json').write_text(json.dumps(identities,indent=2)+'\n')
(root/'evidence/charger-touch-install.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(result.stdout)
