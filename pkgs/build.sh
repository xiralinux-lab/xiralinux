#!/bin/sh
# build.sh - rebuild all xira-* .deb packages into the live-build tree.
# Usage: pkgs/build.sh      (from the recipe folder; no root needed)
# Steps: regenerate art -> fix permissions -> dpkg-deb --build each package.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/../live/config/packages.chroot
mkdir -p "$OUT"
rm -f "$OUT"/xira-*.deb

"$HERE/make-art.sh"
cp "$HERE/bootloader-art/splash.png" "$HERE/../live/config/bootloaders/syslinux_common/splash.png" 2>/dev/null || true
cp "$HERE/bootloader-art/splash.png" "$HERE/../live/config/bootloaders/grub-pc/splash.png" 2>/dev/null || true

for d in "$HERE"/xira-*/; do
	d=${d%/}
	[ -f "$d/DEBIAN/control" ] || continue
	name=$(basename "$d")
	find "$d" -name __pycache__ -type d -prune -exec rm -rf {} +
	# permissions: dirs 755, files 644, scripts 755
	find "$d" -type d -exec chmod 755 {} +
	find "$d" -type f -exec chmod 644 {} +
	for s in preinst postinst prerm postrm config; do
		[ -f "$d/DEBIAN/$s" ] && chmod 755 "$d/DEBIAN/$s"
	done
	for bindir in usr/bin usr/sbin lib/live/config; do
		[ -d "$d/$bindir" ] && find "$d/$bindir" -type f -exec chmod 755 {} +
	done
	ver=$(sed -n 's/^Version: //p' "$d/DEBIAN/control")
	dpkg-deb --root-owner-group -Zxz --build "$d" "$OUT/${name}_${ver}_all.deb" >/dev/null
	echo "built $OUT/${name}_${ver}_all.deb"
done
