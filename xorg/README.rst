Experimental native Xorg diagnostics for GM1920
===============================================

0001-skip-uninitialized-output-atoms.patch fixes the null pointer fault
observed with GDB in the Debian modesetting driver's property setter.
The patched module allowed LightDM and an XFCE X11 session to start.
It does not provide Adreno acceleration.

0002-preserve-advertised-mode-refresh.patch is an opt-in display patch.
The downstream DSI driver rejected a mode with nominal refresh zero.
The initial legacy-KMS 1080 test reached a Qualcomm 900E failure. A later
atomic-KMS test using the exact advertised 1440x3120 native timing worked.
scripts/build-xorg-driver.sh omits it from the default module; it requires
the explicit build environment ETHERPOCKET_PANEL_REFRESH_TEST=1.

0003-atomic-refresh-after-shadow-damage.patch replaces unsupported
DIRTYFB refresh with the existing atomic plane-flip helper when shadow
damage is pending. Without it the panel retained the first desktop image
even while XInput2 received real touch events. With all three patches,
atomic KMS and explicit panel brightness 300, the user confirmed visible
XFCE, working touch, menu opening and window dragging.

The verified opt-in module SHA256 is
e127c81a1b2371acd107115e79e459680ff0eed03a807fd41f67d64f139f71a9.
This module is included in the experimental persistent dual-boot root.
Patch 0003 also skips inactive CRTCs and retains damage tracking when
DIRTYFB is unsupported at initialization. Without these cold-boot guards,
the display could stop refreshing even though touch opened applications.

The standalone diagnostic module is built from Debian's matching source
against its ARM64 Xorg SDK. Its private configuration bridge is documented
in the build script; a production package should use the distribution's
complete build configuration and package integration.

The RAM diagnostic configuration explicitly disables acceleration and
uses ShadowFB. Mesa reported llvmpipe, which is a GPU acceptance blocker.
No Wayland session was used. Phone panel and touch are user-verified;
Nreal output remains unverified. Connecting the actual glasses exposed
a separate downstream-kernel Oops: DSI-only backlight scaling was applied
to a DP connector, terminating its commit worker. Kernel patch 0006
guards the DSI cast and is compiled, awaiting the next hardware boot.
See docs/dualboot-2026-10-15.rst for persistent-installation status.


Security build for the GM1920
-----------------------------

The 0004 patch applies to Debian xorg-server 2:21.1.16-1.3+deb13u4
after its quilt series. It covers the following upstream production fixes.

* CVE-2026-109091 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/d88f0f7fdb2834c24feca63c0af5f46a57f4a04c
* CVE-2026-109092 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/a4d7800f0f56469a082e3755bfa6b148c707075c
* CVE-2026-109093 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/99ce069ae814b39048543062e073320f14723ee0
* CVE-2026-109094 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/a59678e491a762e504829cac069cf37f4ccafe0d
* CVE-2026-109095 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/99e647e914d947a791e92253a071955a9703647a
* CVE-2026-109096 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/1376ac1f0edad6bd44dc6db3b4e49370a60d8e2f
* CVE-2026-109903 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/a11d070e4ea78c6c97a7e88c57277d766cd9050b
* CVE-2026-109904 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/a3899d75e180d73f2971af2a402e6fdf19c0339c
* CVE-2026-88812 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/c724006ee76fb002add50fcb4d97e8c96c279f09
* CVE-2026-93515 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/a469f98bcfab50dab607ff5ac24037632b0079a3
* CVE-2026-93516 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/9442a53c137bb9eb61336c6fd39627912d50cc8d
* CVE-2026-93517 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/3961cdca467975a7d377f1f7bcd55d52eb3f417a
* CVE-2026-93518 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/558ba8f784b0f5d4d96948051b2f04c983af20cc
* CVE-2026-93519 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/9c3880d0745acefc98ed37e79498dfbe558a0f40
* CVE-2026-93520 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/5ec0535af2bcc93381666dc110abebba8975f8ae
* CVE-2026-93521 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/00ce692c7f6ea1900888a2a24aecf6cba5544ae1
* CVE-2026-93523 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/aa56160fa213d8767e7da0c076b5c8242703313b
* CVE-2026-93524 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/927ee1282d21550807619521bee909ef62ed0571
* CVE-2026-93536 · https://gitlab.freedesktop.org/xorg/xserver/-/commit/4c9c345d2a10baf956fdefa83bb88681f7c840cf

CVE-2026-109095 carries the equivalent size checks for the older glamor
implementation. The installed revision is 2:21.1.16-1.3+deb13u4+etherpocket1.
To rebuild, obtain the exact Debian source with apt-get source, append 0004
to debian/patches/series, apply it with quilt, add the local Debian changelog
entry and run dpkg-buildpackage -b -aarm64 -us -uc with cross-build
dependencies installed. Deploy xserver-common, xserver-xorg-core,
xserver-xephyr and xvfb together. The device-specific modesetting driver
is installed separately.
