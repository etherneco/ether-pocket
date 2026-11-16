Charger-start touchscreen support, 2026-11-10
===========================================

The missing touchscreen was reproduced with the running 4.14.117-perf #6
kernel: OnePlus boot_mode.c selects charge[8] from the first
androidboot.mode=charger token, and register_common_touch_device rejects
that mode before parsing the touchscreen's device tree or creating input
devices. A normal restart restored the panel.

Implementation
--------------

kernel/patches/0008-opt-in-touch-in-charger-mode.patch adds the explicit
kernel command-line opt-in etherpocket.charger_touch=1. It permits only the
charge-mode probe; factory/RF/WLAN modes remain excluded. It does not change
the global boot mode, charging drivers, or the charge-mode restrictions on
the touchscreen's firmware-update interfaces. Images without the parameter
retain the vendor behavior.

The incremental build uses the existing pinned source, configuration and
GCC 12 toolchain. The new kernel is 4.14.117-perf #7. Its raw Image SHA256 is
de206995ffd801b3d06f76da567e5286a301b7dc4eaf6798267c7bb7e6ece1ea.

Build and package with::

    bash scripts/build-charger-touch-kernel.sh
    python3 scripts/pack-charger-touch-kernel.py
    python3 scripts/pack-charger-touch-kernel.py --simulate-charger

Run these commands in EtherPocketBuild WSL. Packing preserves the verified
native menu image's ramdisk, DTB and boot addresses. It verifies the image
size against the 96 MiB boot partition. The test image prepends
androidboot.mode=charger so the vendor's first-match parser exercises the
same gate even when Fastboot adds another mode later.

Verification
------------

The test image was booted with Fastboot boot, retaining the installed image.
The phone returned over USB with kernel #7 and reported:

* kernel normal boot_mode = charge[8]
* etherPocket: allowing touchscreen probe in charger mode
* Touch panel probe : normal end

The touchpanel input device was present in both the kernel and Xorg, and
EtherShell started. scripts/verify-charger-touch.py records those checks
and can count real contact events without grabbing input or saving finger
coordinates. The user confirmed working physical touch in this forced-charge
boot. Evidence is in evidence/charger-touch-test.json.

The production image was installed in native boot_a and read back with
SHA256 9156a8dc3b3f9b5d2de41697dda2d5309ee8f9c6937df98641fe3de49363cbe5.
Android boot_b was verified unchanged. The complete prior boot_a partition
and image identity metadata are backed up on the phone under
/var/backups/etherpocket-charger-touch-20261110T194520Z, and the complete
boot_a backup was copied to the host recovery directory. The installation
receipt is evidence/charger-touch-install.json.

A subsequent normal restart booted the installed kernel #7 with the opt-in
parameter, successful panel initialization and the touchpanel present in
Xorg. Evidence is evidence/charger-touch-installed-boot.json.

The production image is build/native-charger-touch.img; the deliberately
forced-charge image is build/native-charger-touch-test.img. Only the former
is suitable for installation. The old native image and metadata are retained
in recovery/pre-charger-touch-20261110. The build host also retains its
previous raw kernel under /opt/etherpocket/known-good/pre-charger-touch-20261110.

scripts/install-charger-touch-kernel.py requires successful charge-mode
evidence and human touch confirmation. It backs up the whole native boot
partition and image identity metadata on the phone, writes only boot_a,
verifies readback and the unchanged Android boot_b partition, updates the
OS selector's image identity, and copies the backup to the host. It restores
the old image and metadata if installation or on-device verification fails.

A cold start triggered by inserting a charging cable still needs physical
acceptance. The successful forced-charge test exercises the kernel mode
and driver gate, not every bootloader/power-on path.
