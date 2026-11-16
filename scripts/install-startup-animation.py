"""Install the bounded DRM-to-Xorg handoff before enabling animated startup."""
from pathlib import Path
import subprocess

root=Path(__file__).resolve().parent.parent
ssh=['ssh','-i',str(root/'build/etherpocket_ed25519'),'-o',
 'UserKnownHostsFile='+str(root/'build/mobian-known-hosts'),'-o',
 'BatchMode=yes','root@10.77.0.2']
subprocess.run(ssh+['cat > /usr/local/sbin/etherpocket-splash-handoff && chmod 755 /usr/local/sbin/etherpocket-splash-handoff'],
 input=(root/'scripts/etherpocket-splash-handoff.py').read_bytes(),check=True)
source='''from pathlib import Path
import subprocess
p=Path('/etc/systemd/system/lightdm.service.d/etherpocket-splash.conf')
p.parent.mkdir(exist_ok=True)
p.write_text('[Service]\\nExecStartPre=/usr/local/sbin/etherpocket-splash-handoff\\n')
subprocess.run(['systemctl','daemon-reload'],check=True)
Path('/etc/etherpocket/animated-startup').touch()
'''
subprocess.run(ssh+['python3 -'],input=source.encode(),check=True)
