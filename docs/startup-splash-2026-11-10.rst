Etherneco startup appearance, 10 November 2026
=============================================

The native boot menu draws the supplied Etherneco logo on black as soon
as EtherPocket is selected, with Uruchamianie EtherPocket and five animated
cyan points. A child retains DRM ownership for the animation until LightDM's
ExecStartPre helper signals it to release the display. A directory descriptor
for /run lets it acknowledge the handoff after that mount moves into the
real root. The framebuffer is retained for another 120 seconds, allowing
Xorg to take over without destroying the splash prematurely. The marker-based direct-start path also draws
the splash, including a return from the Android slot. No kernel change
is involved; the installed charger-touch kernel and DTB are preserved.

LightDM runs etherpocket-x11-backdrop before authentication. This sets the
root window to the same artwork before the user session starts. XFCE's
desktop backdrop also uses that image, with desktop icons disabled.
The EtherPocket failsafe session starts xfwm4, xfsettingsd, Thunar's
daemon and xfdesktop, without xfce4-panel. The existing EtherShell
autostart and supporting session services remain in use. XFCE components
and the recovery session are not uninstalled.

The native image includes quiet, loglevel=3, logo.nologo and
vt.global_cursor_default=0. The logo begins after native menu selection;
firmware screens before that selection are outside this change. The
Android boot image is unchanged. A slot switch from the Android menu
still involves a firmware reboot.

Build and deployment
--------------------

On Windows, with Pillow installed::

    python scripts/build-startup-splash.py
    python scripts/install-startup-appearance.py

In EtherPocketBuild WSL::

    bash scripts/build-bootmenu.sh
    bash scripts/pack-startup-splash.sh

The packer starts from the verified current build/native-bootmenu-test.img,
replaces the menu binary and handoff script, adds the splash, and retains
the exact kernel and DTB. It updates the Android v2 header, ramdisk size
and payload digest. The resulting image must first be tested with
Fastboot boot, using the existing test-bootmenu-kernel.py workflow.
For a noninteractive temporary test, write etherPocket to
/var/lib/etherpocket/next-system before entering Fastboot.

After a successful RAM boot::

    python scripts/install-startup-splash.py
    python scripts/verify-startup-splash.py

Install the handoff before testing an animated image::

    python scripts/install-startup-animation.py

The installer backs up the complete boot_a partition and image metadata,
verifies the existing identities, writes boot_a, verifies readback, checks
the entire Android boot_b partition against its earlier contents, and
updates the OS selector's image identities. Failure during the write or
verification restores the previous image and metadata.

The verification script temporarily enables the existing boot-menu SSH
debug path, restarts through the installed menu and injects a Power key
press through its actual input device. It checks the normal user session
and removes the temporary debug flag on success. If interrupted, remove
/etc/etherpocket/bootmenu-debug after recovery.

Recovery and evidence
---------------------

The prior whole boot_a partition is saved locally as
recovery/pre-startup-splash-20261110/boot_a-full.img and on the phone in
/var/backups/etherpocket-startup-splash-20261110T201626Z, together with
boot-images.json. The previous XFCE settings, session cache and LightDM
configuration are under
/var/backups/etherpocket-startup-20261110T201415Z.

Installation evidence is evidence/startup-splash-install.json.
The installed reboot verification is
evidence/startup-splash-installed-boot.json. The running EtherShell
screenshot is evidence/startup-session.png. Automated checks establish
the menu handoff, startup helper success, disabled icons, absent XFCE
panel and running EtherShell. They do not establish the absence of every
brief display blank during the DRM/Xorg mode transition; that requires
physical observation of the full startup sequence.


Wallpaper and keyboard
----------------------

assets/etherpocket-wallpaper.png is the generated navy, cobalt and emerald
wallpaper. deploy-startup-shell.py activates a separately staged shell
binary with a reversible launcher, sets the wallpaper, and verifies
EtherKeyboard opens. The home screen uses a dark palette over the wallpaper;
other pages retain the selected theme. Its Debian implementation footer
is replaced with EtherPocket branding. The shell fades in over 350 ms
when animations are enabled.

set-etherpocket-wallpaper.py explicitly configures DSI-1, DP-1 and legacy
monitor0 for eight workspaces, disables backdrop cycling and reloads
xfdesktop. Merely updating existing last-image properties was insufficient:
the phone had only a disconnected DP-1 property and still used the default
wallpaper on its connected DSI-1 display.

remove-onboard.py removes onboard and onboard-common, including the D-Bus
activation file shipped by onboard-common. Package removal is constrained
to those packages; unrelated automatic dependencies are retained. EtherShell
no longer calls or restores Onboard over D-Bus, which previously activated
it even with both autostart entries hidden. Future rootfs/X11 installers
no longer request Onboard. Verification and rollback paths are recorded in
evidence/onboard-removal.json and evidence/startup-shell-deployment.json.

Each additional boot image installation saves its backup in a distinct
recovery/etherpocket-startup-splash-TIMESTAMP directory and the matching
/var/backups directory on the phone. The installation receipt identifies
the exact backup for the current image.
