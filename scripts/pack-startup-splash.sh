#!/bin/bash
# Replace only native menu/graphics and cmdline in the currently installed image.
set -euo pipefail
w=/mnt/c/projects.local/mobiam
stage=/opt/etherpocket/startup-splash
mkdir -p "$stage/root"
python3 - "$w" "$stage" <<'PY'
import gzip, hashlib, json, struct, sys
from pathlib import Path
w, stage = map(Path,sys.argv[1:])
data=(w/'build/native-bootmenu-test.img').read_bytes()
record=json.loads((w/'build/dualboot-installed.json').read_text())
assert hashlib.sha256(data).hexdigest()==record['boot_a_sha256']
ks,ka,rs,ra,ss,sa,ta,page,version,osv=struct.unpack_from('<10I',data,8)
assert page==4096 and version==2 and ss==0
align=lambda n:(n+page-1)//page*page
ro=page+align(ks)
ds,da=struct.unpack_from('<IQ',data,1648)
(stage/'kernel').write_bytes(data[page:page+ks])
(stage/'dtb').write_bytes(data[ro+align(rs):ro+align(rs)+ds])
(stage/'root.cpio').write_bytes(gzip.decompress(data[ro:ro+rs]))
(stage/'header').write_bytes(data[:page])
PY
cd "$stage/root"
cpio -idmu --quiet < "$stage/root.cpio"
cp "$w/build/etherpocket-bootmenu" usr/bin/
cp "$w/build/bootmenu/splash.xrgb" usr/share/etherpocket/bootmenu/
cp "$w/build/bootmenu/startup-frames.xrgb" usr/share/etherpocket/bootmenu/
cp "$w/scripts/etherpocket-boot-handoff.sh" usr/local/sbin/
find . -print0 | cpio --null -o --format=newc --quiet | gzip -1 > "$stage/ramdisk.gz"
python3 - "$w" "$stage" <<'PY'
import hashlib,json,struct,sys
from pathlib import Path
w,stage=map(Path,sys.argv[1:])
header=bytearray((stage/'header').read_bytes())
ramdisk=(stage/'ramdisk.gz').read_bytes()
struct.pack_into('<I',header,16,len(ramdisk))
cmd=(header[64:576].split(b'\0')[0]+header[608:1632].split(b'\0')[0]).decode()
cmd+=' quiet loglevel=3 logo.nologo vt.global_cursor_default=0'
assert len(cmd.encode())<1536
raw=cmd.encode().ljust(1536,b'\0')
header[64:576]=raw[:512]; header[608:1632]=raw[512:]
kernel=(stage/'kernel').read_bytes(); dtb=(stage/'dtb').read_bytes()
# Android boot v2 ID covers kernel, ramdisk, second stage, recovery DTBO and DTB.
digest=hashlib.sha1()
for data in (kernel,ramdisk,b'',b'',dtb):
    digest.update(data); digest.update(struct.pack('<I',len(data)))
header[576:608]=digest.digest().ljust(32,b'\0')
pad=lambda b:b+b'\0'*((-len(b))%4096)
image=bytes(header)+pad(kernel)+pad(ramdisk)+pad(dtb)
assert len(image)<=0x6000000
out=w/'build/native-startup-splash.img';out.write_bytes(image)
out.with_suffix('.json').write_text(json.dumps(dict(image_sha256=hashlib.sha256(image).hexdigest(),
 image_size=len(image), kernel_sha256=hashlib.sha256(kernel).hexdigest(),
 base_sha256=hashlib.sha256((w/'build/native-bootmenu-test.img').read_bytes()).hexdigest(),
 cmdline=cmd,kernel_unchanged=True,dtb_unchanged=True),indent=2)+'\n')
print(out)
PY
