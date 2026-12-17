#!/bin/sh
# make-art.sh - generate every xiralinux image (wallpaper, GRUB, ISO boot menu,
# Calamares) in one style (V3): background #161616, light grey #dbdbdb text,
# DejaVu Sans Mono Bold, the word "xiralinux" with a short grey (#848484) bar under it.
#
# To use your own art instead: replace the PNGs this script writes (same names
# and sizes) and run ./build.sh. To change colours/text: edit the variables.
#
# Needs on the build PC: imagemagick (convert), fonts-dejavu-core.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
BG='#0D0D0A'
MINT='#64D4B8'
BAR='#64D4B8'
NAME='xiralinux'
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf

[ -r "$FONT" ] || { echo "missing font $FONT (apt install fonts-dejavu-core)" >&2; exit 1; }
command -v convert >/dev/null || { echo "missing convert (apt install imagemagick)" >&2; exit 1; }

# logo W H OUT [BACKGROUND] : name centred, mint bar below, on a plain background
logo() {
	w=$1 h=$2 out=$3 bg=${4:-$BG}
	pt=$((w / 14))                   # text size relative to width
	barw=$((w * 15 / 100)) barh=$((h * 3 / 100))
	[ "$barh" -lt 3 ] && barh=3
	x0=$(((w - barw) / 2)) y0=$((h / 2 + pt * 6 / 10))
	mkdir -p "$(dirname "$out")"
	convert -size "${w}x${h}" "xc:$bg" \
		-font "$FONT" -pointsize "$pt" -fill "$MINT" -gravity center \
		-annotate "+0-$((pt / 3))" "$NAME" \
		-fill "$BAR" -draw "rectangle $x0,$y0 $((x0 + barw)),$((y0 + barh))" \
		"$out"
}

B=$HERE/xira-branding
C=$HERE/xira-calamares-settings
BOOT=$HERE/bootloader-art

# Desktop wallpaper + plain variant, LightDM greeter and GRUB backgrounds
logo 1920 1080 "$B/usr/share/backgrounds/xiralinux/xiralinux.png"
mkdir -p "$B/usr/share/backgrounds/xiralinux"
convert -size 1920x1080 "xc:$BG" "$B/usr/share/backgrounds/xiralinux/xiralinux-plain.png"
logo 1920 1080 "$B/usr/share/xiralinux/grub.png"

# ISO boot menus (syslinux 640x480; GRUB uses the same picture)
# Name kept in the top third so the menu below stays readable.
mkdir -p "$BOOT"
convert -size 640x480 "xc:$BG" -font "$FONT" -pointsize 44 -fill "$MINT" \
	-gravity north -annotate +0+70 "$NAME" \
	-fill "$BAR" -draw "rectangle 272,135 368,141" "$BOOT/splash.png"

# Installer: logo (square), welcome picture, one slide, menu/launcher icon
mkdir -p "$C/etc/calamares/branding/xiralinux" "$C/usr/share/pixmaps"
convert -size 256x256 "xc:$BG" -font "$FONT" -pointsize 120 -fill "$MINT" \
	-gravity center -annotate +0-14 "x" \
	-fill "$BAR" -draw "rectangle 98,190 158,200" \
	"$C/etc/calamares/branding/xiralinux/logo.png"
logo 800 300 "$C/etc/calamares/branding/xiralinux/welcome.png"
logo 800 440 "$C/etc/calamares/branding/xiralinux/slide1.png"
cp "$C/etc/calamares/branding/xiralinux/logo.png" "$C/usr/share/pixmaps/install-xiralinux.png"

echo "art written"
