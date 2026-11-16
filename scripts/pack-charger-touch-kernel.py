#!/usr/bin/env python3
"""Replace the kernel in the verified native menu image, preserving its payloads."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--simulate-charger', action='store_true')
a = p.parse_args()
workspace = Path(__file__).resolve().parent.parent
base = workspace / 'build/native-bootmenu-test.img'
kernel = Path('/opt/etherpocket/out/arch/arm64/boot/Image')
expected = json.loads((workspace / 'build/dualboot-installed.json').read_text())
data = base.read_bytes()
assert hashlib.sha256(data).hexdigest() == expected['boot_a_sha256']

def unpack(image):
    assert image[:8] == b'ANDROID!'
    fields = struct.unpack_from('<10I', image, 8)
    ks, ka, rs, ra, ss, sa, ta, page, version, osv = fields
    assert page == 4096 and version == 2 and ss == 0
    assert struct.unpack_from('<I', image, 1632)[0] == 0
    ds, da = struct.unpack_from('<IQ', image, 1648)
    align = lambda n: (n + page - 1) // page * page
    ro = page + align(ks)
    do = ro + align(rs)
    return fields, da, image[page:page+ks], image[ro:ro+rs], image[do:do+ds]

fields, dtb_address, old_kernel, ramdisk, dtb = unpack(data)
ks, ka, rs, ra, ss, sa, ta, page, version, osv = fields
new_kernel = kernel.read_bytes()
assert new_kernel[56:60] == b'ARM\x64'
assert b'etherPocket: allowing touchscreen probe in charger mode' in new_kernel
cmdline = (data[64:576].split(b'\0')[0] + data[608:1632].split(b'\0')[0]).decode()
assert 'etherpocket.ramboot=1' in cmdline.split()
if 'etherpocket.charger_touch=1' not in cmdline.split():
    cmdline += ' etherpocket.charger_touch=1'
if a.simulate_charger:
    cmdline = 'androidboot.mode=charger ' + cmdline
name = 'native-charger-touch' + ('-test' if a.simulate_charger else '')
output = workspace / 'build' / (name + '.img')
stage = workspace / 'build/charger-touch-payloads'
stage.mkdir(exist_ok=True)
(stage / 'ramdisk').write_bytes(ramdisk)
(stage / 'dtb').write_bytes(dtb)
os_version, patch = osv >> 11, osv & 2047
subprocess.run(['mkbootimg', '--kernel', str(kernel), '--ramdisk', str(stage/'ramdisk'),
    '--dtb', str(stage/'dtb'), '--base', '0', '--kernel_offset', hex(ka),
    '--ramdisk_offset', hex(ra), '--second_offset', hex(sa), '--tags_offset', hex(ta),
    '--dtb_offset', hex(dtb_address), '--pagesize', str(page), '--header_version', '2',
    '--os_version', f'{os_version >> 14}.{(os_version >> 7) & 127}.{os_version & 127}',
    '--os_patch_level', f'{2000 + (patch >> 4)}-{patch & 15:02d}',
    '--cmdline', cmdline, '--output', str(output)], check=True)
packed = output.read_bytes()
new_fields, new_da, actual_kernel, actual_ramdisk, actual_dtb = unpack(packed)
assert new_fields[1:] == fields[1:] and new_da == dtb_address
assert actual_kernel == new_kernel and actual_ramdisk == ramdisk and actual_dtb == dtb
assert len(packed) <= 0x6000000
manifest = {'base_sha256': hashlib.sha256(data).hexdigest(),
    'image_sha256': hashlib.sha256(packed).hexdigest(), 'image_size': len(packed),
    'kernel_sha256': hashlib.sha256(new_kernel).hexdigest(),
    'ramdisk_unchanged': True, 'dtb_unchanged': True,
    'simulated_charger': a.simulate_charger, 'cmdline': cmdline}
output.with_suffix('.json').write_text(json.dumps(manifest, indent=2) + '\n')
print(output, manifest['image_sha256'])
