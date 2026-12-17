#!/bin/bash
# preflight.sh - check the xiralinux build tree BEFORE the 45-minute build.
# Takes a few minutes, needs no root. Run from anywhere:
#   ~/xiralinux-v3-recipe/preflight.sh   (works from wherever the recipe folder is)
# Exit code 0 = all checks passed.
set -u
R=$(cd "$(dirname "$0")" && pwd)
CFG=$R/live/config
SKEL=$CFG/includes.chroot/etc/skel
export APT_CONFIG=$R/work/apt/apt.conf
SC=$R/work/shellcheck/root/usr/bin/shellcheck
FAILS=0
pass() { echo "  PASS  $*"; }
fail() { echo "  FAIL  $*"; FAILS=$((FAILS + 1)); }

echo "xiralinux v3 preflight  $(date '+%F %T')"
{ [ -f "$R/work/apt/apt.conf" ] && [ -d "$R/work/contents" ]; } || "$R/tools/setup-work.sh" || { echo "tools/setup-work.sh failed"; exit 1; }

echo; echo "== 0. Rebuild generated files (xira debs, art)"
if "$R/pkgs/build.sh" >/dev/null; then
	pass "pkgs/build.sh ran"
else
	fail "pkgs/build.sh failed (run it by hand to see why)"
fi

# use the build's APT pins (config/archives/*.pref.chroot) in the private index too
rm -f "$R"/work/apt/etc/preferences.d/*
for f in "$CFG"/archives/*.pref.chroot; do [ -f "$f" ] && cp "$f" "$R/work/apt/etc/preferences.d/$(basename "$f" .chroot)"; done
echo; echo "== Refresh the private Debian 13 package index"
if apt-get update -qq 2>&1 | grep -v makemkv | grep -E '^(E|W):'; then
	fail "apt index update had errors"
else
	pass "trixie index up to date (work/apt)"
fi

# 1-4 + Calamares: python
python3 -I "$R/tools/preflight_checks.py"
FAILS=$((FAILS + $?))

echo; echo "== 5. No personal paths in config/ and pkgs/"
if grep -rIlF "$HOME/" "$CFG/includes.chroot" "$R/pkgs" >/dev/null; then
	fail "home folder path found in the build tree"
else
	pass "no home folder paths"
fi

echo; echo "== 6. XML, shell scripts, desktop files, dconf"
for x in "$SKEL/.config/openbox/rc.xml" "$SKEL/.config/openbox/menu.xml" "$SKEL/.config/Thunar/uca.xml" \
	"$SKEL"/.config/xfce4/xfconf/xfce-perchannel-xml/*.xml; do
	if xmllint --noout "$x" 2>/dev/null; then :; else fail "xmllint: ${x#$R/}"; fi
done
pass "xmllint run on rc.xml, menu.xml, uca.xml, xfconf (failures listed above if any)"

SCRIPTS=$(ls "$R"/pkgs/xira-*/usr/bin/* "$R"/pkgs/xira-*/usr/sbin/* "$R"/pkgs/xira-*/lib/live/config/* "$R"/pkgs/xira-*/DEBIAN/{pre,post}{inst,rm} \
	"$R"/pkgs/*.sh "$CFG"/hooks/normal/[0-9]*-xira-* "$SKEL/.config/openbox/autostart" \
	"$R/live/auto/config" "$R/live/auto/build" "$R/live/auto/clean" "$R/preflight.sh" 2>/dev/null \
	| while read -r f; do head -1 "$f" | grep -qE '^#!.*(sh|bash)' && echo "$f"; done)
SCFAIL=0
for s in $SCRIPTS; do
	# SC1091: live-config's config.sh only exists on the live system
	# SC2034/SC2154: live-config sets LIVE_USERNAME; SC1090 dynamic source
	if ! out=$("$SC" -S warning -e SC1091,SC1090 "$s" 2>&1); then
		echo "$out" | sed 's/^/        /' | head -20
		fail "shellcheck: ${s#$R/}"; SCFAIL=1
	fi
done
# autostart has no shebang: check it as sh
"$SC" -s sh -S warning "$SKEL/.config/openbox/autostart" >/dev/null 2>&1 || { fail "shellcheck: openbox autostart"; SCFAIL=1; }
[ $SCFAIL = 0 ] && pass "shellcheck (warnings and errors) clean on $(echo "$SCRIPTS" | wc -w) scripts + autostart"
python3 -I -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$R/pkgs/xira-exit/usr/bin/xira-exit" && pass "xira-exit compiles (python)" || fail "xira-exit python syntax"

DF=0
for d in "$R"/pkgs/xira-calamares-settings/usr/share/applications/*.desktop; do
	desktop-file-validate "$d" || { fail "desktop-file-validate ${d#$R/}"; DF=1; }
done
[ $DF = 0 ] && pass "installer .desktop file valid"
DC=$(mktemp -d)
if dconf compile "$DC/db" "$CFG/includes.chroot/etc/dconf/db/local.d" 2>&1; then pass "dconf settings compile"; else fail "dconf compile"; fi
rm -rf "$DC"

echo; echo "== 7. xira .deb packages"
for d in "$CFG"/packages.chroot/xira-*.deb; do
	n=$(basename "$d")
	if dpkg-deb --info "$d" >/dev/null && dpkg-deb --contents "$d" >/dev/null; then :; else fail "$n unreadable"; continue; fi
	# every file in bin/sbin/live-config must be executable
	nonexec=$(dpkg-deb --contents "$d" | awk '$6 ~ /^\.\/(usr\/(s)?bin|lib\/live\/config)\/./ && $1 !~ /^-rwx/ && $1 !~ /^l/ {print $6}')
	[ -n "$nonexec" ] && fail "$n: not executable: $nonexec"
	owner=$(dpkg-deb --contents "$d" | awk '$2 != "root/root" {print $6}' | head -3)
	[ -n "$owner" ] && fail "$n: files not owned by root: $owner"
done
pass "$(ls "$CFG"/packages.chroot/xira-*.deb | wc -l) xira packages: info/contents OK, scripts executable, root-owned"
for h in "$CFG"/hooks/normal/*-xira-*; do [ -x "$h" ] || fail "hook not executable: ${h#$R/}"; done
pass "xira hooks executable"
# a diverted path must never also be a shipped conffile (dpkg would stop and ask)
DIVCONF=0
for d in "$R"/pkgs/xira-*/; do
	[ -f "$d/DEBIAN/conffiles" ] || continue
	for f in $(cat "$d"/DEBIAN/preinst "$d"/DEBIAN/postinst 2>/dev/null | grep -o 'dpkg-divert[^#]*' | grep -oE '/(etc|usr)/[^" ]+' | grep -v '\.debian$\|\.xira$'); do
		if grep -qx "$f" "$d/DEBIAN/conffiles"; then fail "$(basename "$d"): $f is diverted AND a conffile"; DIVCONF=1; fi
	done
done
[ $DIVCONF = 0 ] && pass "no xira conffile sits on a diverted path"

echo
if [ $FAILS = 0 ]; then
	echo "PREFLIGHT PASSED"
else
	echo "PREFLIGHT: $FAILS FAILURE(S)"
fi
exit $(( FAILS > 100 ? 100 : FAILS ))
