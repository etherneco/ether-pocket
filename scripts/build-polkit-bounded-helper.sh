#!/bin/sh
# Build the PAM helper for Debian trixie/arm64 on the Debian multiarch host.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
apt-get source policykit-1=126-2
apt-get download libpolkit-gobject-1-dev:arm64=126-2 libpolkit-gobject-1-0:arm64=126-2 \
    libpam0g-dev:arm64 libpam0g:arm64 libaudit1:arm64 libcap-ng0:arm64
for pkg in ./*.deb; do dpkg-deb -x "$pkg" deps; done
patch --fuzz=0 -d policykit-1-126 -p1 < "$repo/config/polkit-126-bounded-cookie.patch"
export PKG_CONFIG_LIBDIR=/usr/lib/aarch64-linux-gnu/pkgconfig:/usr/share/pkgconfig
lib="$tmp/deps/usr/lib/aarch64-linux-gnu"
src=policykit-1-126/src/polkitagent
aarch64-linux-gnu-gcc -O2 -Wall -Wformat -Werror=format-security -D_FORTIFY_SOURCE=3 \
    -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now,-z,noexecstack \
    -DHAVE_CLEARENV -DHAVE_FDATASYNC -I deps/usr/include/polkit-1 -I deps/usr/include \
    $(pkg-config --cflags gio-2.0) "$src/polkitagenthelper-pam.c" "$src/polkitagenthelperprivate.c" \
    -L "$lib" -Wl,-rpath-link,"$lib" -lpolkit-gobject-1 -lpam $(pkg-config --libs gio-2.0) \
    -o polkit-agent-helper-1
aarch64-linux-gnu-strip --strip-unneeded polkit-agent-helper-1
install -D -m 0755 polkit-agent-helper-1 "$repo/build/security-audit/polkit-agent-helper-1"
