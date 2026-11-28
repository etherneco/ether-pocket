#!/bin/sh
# Run on the Debian build host with ARM64 build dependencies installed.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
case "${1:-}" in
    xorg-server)
        source_package=xorg-server
        version=2:21.1.16-1.3+deb13u4
        patch_file=$repo/xorg/patches/0004-backport-2026-Xorg-security-fixes.patch
        binaries='xserver-common xserver-xorg-core xserver-xephyr xvfb'
        ;;
    bluez)
        source_package=bluez
        version=5.82-1.1
        patch_file=$repo/config/bluez-5.82-sdp-xml.patch
        binaries=bluez
        ;;
    *) echo "Usage: $0 xorg-server|bluez" >&2; exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
apt-get source "$source_package=$version"
cd "$source_package"-*/
patch_name=$(basename "$patch_file")
cp "$patch_file" "debian/patches/$patch_name"
printf '%s\n' "$patch_name" >> debian/patches/series
QUILT_PATCHES=debian/patches quilt push --fuzz=0
local_version=${version}+etherpocket1
{
    printf '%s (%s) trixie; urgency=medium\n\n' "$source_package" "$local_version"
    printf '  * Backport upstream security fixes to the GM1920 build.\n\n'
    printf ' -- EtherPocket <build@localhost>  Sat, 28 Nov 2026 08:00:00 +0000\n\n'
    cat debian/changelog
} > debian/changelog.local
mv debian/changelog.local debian/changelog
DEB_BUILD_OPTIONS="nocheck parallel=6" dpkg-buildpackage -b -aarm64 -us -uc -j6
out=$repo/build/security-audit/$source_package
mkdir -p "$out"
for binary in $binaries; do
    cp "../${binary}_${local_version#*:}_"*.deb "$out/"
done
