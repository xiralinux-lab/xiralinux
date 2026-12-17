#!/bin/bash
# chroot-check.sh - read-only checks on live/chroot after `lb bootstrap && lb chroot`.
# Runs as a normal user (no sudo). Exit code = number of failures.
set -u
R=$(cd "$(dirname "$0")/.." && pwd)
C=$R/live/chroot
CFG=$R/live/config
F=0
pass() { echo "  PASS  $*"; }
fail() { echo "  FAIL  $*"; F=$((F + 1)); }
# After a full build, live-build's boot step removes some packages from the build
# directory (after the squashfs was made). The ISO's manifest is then the truth.
MAN=$R/live/xiralinux-amd64.packages
q() {
	if [ -f "$MAN" ]; then
		awk -v p="$1" '{sub(/:amd64$/, "", $1)} $1 == p {f=1} END {print (f ? "ii" : "--")}' "$MAN"
	else
		dpkg-query --admindir="$C/var/lib/dpkg" -W -f='${db:Status-Abbrev}' "$1" 2>/dev/null | cut -c1-2
	fi
}

[ -d "$C/usr" ] || { echo "no chroot at $C"; exit 1; }
echo "chroot check  $(date '+%F %T')"

echo; echo "== Packages"
miss=""
for p in $(sed 's/#.*//' "$CFG"/package-lists/*.list.chroot); do
	[ "$(q "$p")" = "ii" ] || miss="$miss $p"
done
[ -z "$miss" ] && pass "all $(sed 's/#.*//' "$CFG"/package-lists/*.list.chroot | grep -c .) listed packages installed" || fail "not installed:$miss"
for p in pipewire-pulse lxdm calamares-settings-debian raspi-firmware inxi; do
	[ "$(q "$p")" = "ii" ] && fail "$p is installed but must not be"
done
for p in pulseaudio lightdm gnome-terminal xterm mate-power-manager; do
	[ "$(q "$p")" = "ii" ] || fail "$p missing"
done
echo "  info  $(dpkg-query --admindir="$C/var/lib/dpkg" -W -f='${db:Status-Abbrev}\n' | grep -c '^ii') packages installed in total"
bad=$(dpkg-query --admindir="$C/var/lib/dpkg" -W -f='${db:Status-Abbrev} ${Package}\n' | grep -v '^ii' | head)
[ -n "$bad" ] && fail "packages not fully installed: $bad" || pass "no half-installed packages"

echo; echo "== /etc/skel matches the build tree"
# extra files are fine if a Debian package owns them (.bash_logout: bash, .face: desktop-base)
extra=$(diff -rq "$CFG/includes.chroot/etc/skel" "$C/etc/skel" | sed -n 's#^Only in '"$C"'/etc/skel: ##p' | while read -r f; do
	dpkg-query --admindir="$C/var/lib/dpkg" -S "/etc/skel/$f" >/dev/null 2>&1 || echo "$f"; done)
if diff -rq "$CFG/includes.chroot/etc/skel" "$C/etc/skel" | grep -v '^Only in '"$C"'/etc/skel: ' | grep . || [ -n "$extra" ]; then
	echo "  extra, not from a package: $extra"
	fail "/etc/skel differs (listed above)"
else
	pass "/etc/skel = includes.chroot/etc/skel (+ files owned by Debian packages)"
fi

echo; echo "== xira commands"
for c in xira-exit xira-gksudo xira-conky-restart xira-tint2-restart xira-firstlogin install-xiralinux; do
	[ -x "$C/usr/bin/$c" ] || fail "$c missing or not executable"
done
for c in xira-bootloader-config xira-sources-media xira-sources-final xira-dpkg-unsafe-io xira-calamares-target; do
	[ -x "$C/usr/sbin/$c" ] || fail "$c missing or not executable"
done
[ -x "$C/lib/live/config/2000-xira-installer" ] || fail "live-config installer component missing"
pass "xira commands present and executable (failures listed above if any)"

echo; echo "== Services"
en() { ls "$C"/etc/systemd/system/*.wants/"$1" >/dev/null 2>&1; }
for u in NetworkManager.service bluetooth.service cups.service avahi-daemon.service acpid.service cron.service anacron.timer udisks2.service wpa_supplicant.service ModemManager.service fstrim.timer; do
	en "$u" || fail "$u not enabled"
done
dm=$(readlink "$C/etc/systemd/system/display-manager.service")
case "$dm" in */lightdm.service) pass "display-manager = lightdm";; *) fail "display-manager.service -> '$dm'";; esac
[ "$(cat "$C/etc/X11/default-display-manager")" = /usr/sbin/lightdm ] && pass "/etc/X11/default-display-manager = lightdm" || fail "default-display-manager wrong"
en ssh.service && fail "ssh is enabled (must be off)" || pass "ssh server off"
ls "$C"/etc/ssh/ssh_host_* >/dev/null 2>&1 && fail "ssh host keys are in the image" || pass "no ssh host keys in the image"
pass "services checked (failures listed above if any)"

echo; echo "== Default programs (alternatives)"
alt() { [ "$(readlink "$C/etc/alternatives/$1")" = "$2" ] && echo "  PASS  $1 -> $2" || fail "$1 -> $(readlink "$C/etc/alternatives/$1") (want $2)"; }
alt x-terminal-emulator /usr/bin/gnome-terminal.wrapper
alt x-session-manager /usr/bin/openbox-session
alt x-window-manager /usr/bin/openbox
alt x-www-browser /usr/bin/firefox-esr
alt editor /usr/bin/geany

echo; echo "== Branding and settings"
grep -q '^PRETTY_NAME="xiralinux' "$C/usr/lib/os-release" && grep -q '^ID=debian$' "$C/usr/lib/os-release" \
	&& pass "os-release: PRETTY_NAME xiralinux, ID=debian" || fail "os-release wrong"
grep -q '^xiralinux' "$C/etc/issue" && pass "/etc/issue says xiralinux" || fail "/etc/issue: $(head -1 "$C/etc/issue")"
[ -f "$C/etc/dconf/db/local" ] && pass "dconf system database compiled" || fail "dconf db not compiled"
for t in Papirus Papirus-Dark xiralinux hicolor; do
	[ -f "$C/usr/share/icons/$t/icon-theme.cache" ] || fail "no icon cache for $t"
done
pass "icon caches (failures listed above if any)"
[ -f "$C/usr/share/themes/xiralinux/openbox-3/themerc" ] && [ -d "$C/usr/share/themes/Arc-Dark" ] && pass "themes installed" || fail "themes missing"
[ -L "$C/usr/share/icons/xiralinux/48x48/places/folder.svg" ] && [ -e "$C$(readlink "$C/usr/share/icons/xiralinux/48x48/places/folder.svg")" ] \
	&& pass "grey folder icons resolve" || fail "grey folder icon link broken"
grep -q 'user-session=openbox' "$C/etc/lightdm/lightdm.conf.d/50-xiralinux.conf" && pass "lightdm session = openbox" || fail "lightdm session"
grep -q '^#autologin-user=' "$C/etc/lightdm/lightdm.conf" && pass "lightdm.conf has no autologin (live-config sets it only at live boot)" || fail "lightdm.conf autologin line unexpected"

echo; echo "== No forbidden names (Rule #1; the [p]/[b] brackets keep the name out of this file)"
hits=$(grep -rIilE 'cb[p]p|crunch[b]ang' "$C/etc" "$C/usr/bin" "$C/usr/sbin" "$C"/usr/share/xira* "$C/usr/share/themes/xiralinux" "$C/usr/share/icons/xiralinux" 2>/dev/null)
names=$(find "$C" -xdev \( -iname '*cb[p]p*' -o -iname '*crunch[b]ang*' \) 2>/dev/null | head)
[ -z "$hits$names" ] && pass "no forbidden name in etc, usr/bin, usr/sbin, xira files or file names" || fail "forbidden name found: $hits $names"

echo
[ $F = 0 ] && echo "CHROOT CHECK PASSED" || echo "CHROOT CHECK: $F FAILURE(S)"
exit $F
