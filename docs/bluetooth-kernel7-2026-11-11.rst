Bluetooth recovery after the charger-touch kernel update
=======================================================

The USB-connected EtherPocket was running kernel
``#7 SMP PREEMPT Tue Nov 10 19:20:14 GMT 2026``. The UART service rejected it
because its exact-build guard only accepted kernel #6. BlueZ was running,
but no HCI controller existed and Bluetooth remained software blocked.

The matching WSL build output identifies the same #7 kernel. Its Image SHA-256
is ``de206995ffd801b3d06f76da567e5286a301b7dc4eaf6798267c7bb7e6ece1ea``,
matching the installed charger-touch image manifest. The build configuration
and running /proc/config.gz both retain SHA-256
``7f2a8e023daf9912f45086a00b699d7cefaf7746718c24d952c2a4329868a01b``.

Rebuilt and signed the external UART module against that build output. Added
the exact #7 build to the initializer's allowlist, retaining the release and
configuration checks and rejecting other builds. Installed driver package
0.1.1; service startup and module signature acceptance succeeded. Previous
module and initializer are saved on the phone under
``/var/backups/etherbluetooth-kernel7-20261111``.

Validation: seven UART tests (including kernel guard rejection checks) and
seven Doctor tests passed. A 15-second real discovery as the normal mobian
user found 18 devices. The timed bluetoothctl process released its discovery
session on exit, and Discovering was verified false. A separate subsequent
``scan off`` returned Failed because that process owned no discovery session.
No nearby device was paired or connected. Package installation also exercised
transport stop, module unload/reload and controller reinitialization.
A second ten-second scan after package installation found 16 devices, with
Powered true and Discovering false afterward. Both services remained active;
the UART service reported zero automatic restarts.

Kernel logging still includes an HCI hardware-error 0x40 during controller
reinitialization, a frame-send failure during the preceding transport stop,
and advertising-data-length corrections during scanning. Successful subsequent
discovery does not establish that those lower-level diagnostics are resolved.

The service remains enabled for boot. A full phone reboot and pairing/audio
acceptance have not been performed. Wi-Fi was disconnected during verification,
so Wi-Fi connectivity/coexistence is not claimed. USB SSH remained available.
No boot image, partition or firmware was changed by this repair.
