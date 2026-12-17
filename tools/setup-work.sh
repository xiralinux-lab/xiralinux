#!/bin/bash
# setup-work.sh - (re)create work/, the scratch data preflight.sh needs. No root.
#   work/apt/        private Debian 12 package index (an EMPTY system: nothing installed),
#                    so preflight can check the package lists without touching this PC's apt
#   work/shellcheck/ shellcheck unpacked from Debian's .deb (no install needed)
#   work/debs/cal/   calamares unpacked, for its list of built-in installer modules
#   work/contents/   Debian 12's file index (which package ships which file), for the
#                    command check
# Safe to run again; it starts work/ from scratch. Needs internet.
set -eu
R=$(cd "$(dirname "$0")/.." && pwd)
W=$R/work
A=$W/apt
rm -rf "$W"
mkdir -p "$A"/etc/preferences.d "$A"/etc/apt.conf.d "$A"/etc/trusted.gpg.d "$A"/state/lists/partial "$A"/cache/archives/partial "$W"/debs

cat > "$A/etc/sources.list" <<EOF
deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://deb.debian.org/debian bookworm main contrib non-free non-free-firmware
deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://deb.debian.org/debian bookworm-updates main contrib non-free non-free-firmware
deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://security.debian.org/debian-security bookworm-security main contrib non-free non-free-firmware
EOF
: > "$A/state/status"
cat > "$A/apt.conf" <<EOF
APT::Architecture "amd64";
APT::Architectures { "amd64"; };
Dir::Etc "$A/etc";
Dir::Etc::sourcelist "$A/etc/sources.list";
Dir::Etc::sourceparts "-";
Dir::Etc::preferencesparts "$A/etc/preferences.d";
Dir::Etc::trusted "$A/etc/trusted.gpg";
Dir::Etc::trustedparts "$A/etc/trusted.gpg.d";
Dir::State "$A/state";
Dir::State::status "$A/state/status";
Dir::Cache "$A/cache";
Debug::NoLocking "true";
Acquire::Languages "none";
EOF
export APT_CONFIG=$A/apt.conf

echo "== private bookworm index"
apt-get update -qq

echo "== shellcheck and calamares (download + unpack, not installed)"
cd "$W/debs"
apt-get download -qq shellcheck calamares
mkdir -p "$W/shellcheck/root" "$W/debs/cal"
dpkg-deb -x shellcheck_*.deb "$W/shellcheck/root"
dpkg-deb -x calamares_*.deb "$W/debs/cal"
"$W/shellcheck/root/usr/bin/shellcheck" --version | sed -n 2p
ls "$W/debs/cal/usr/lib/x86_64-linux-gnu/calamares/modules" | wc -l | sed 's/$/ calamares modules/'
echo "== Debian 12 file index (Contents)"
mkdir -p "$W/contents"
for c in main contrib non-free non-free-firmware; do
	for a in amd64 all; do
		curl -fsS -o "$W/contents/$c-$a.gz" "http://deb.debian.org/debian/dists/bookworm/$c/Contents-$a.gz" \
			|| { echo "could not download $c/Contents-$a.gz" >&2; exit 1; }
	done
done
du -sh "$W/contents" | cut -f1 | sed 's/$/ of file index/'
echo "work/ ready"
