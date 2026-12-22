# xiralinux

**xiralinux is a lightweight Debian 12 + Openbox live ISO made by Ben Santora.**
It is built for speed and tested on real, older machines: give an old PC a fast, clean desktop and keep it out of the landfill.

- Website: https://xiralinux.pages.dev
- Download V2 ISO (2.85 GB): [SourceForge](https://sourceforge.net/projects/xiralinux/files/xiralinux-v2-amd64.hybrid.iso/download) · see [Releases](../../releases) for the checksum
- Needs about 8 GB of disk once installed; 20 GB or more recommended.

![xiralinux desktop](screenshots/desktop.png)

Debian 12 (bookworm), Openbox, a custom green theme, the Calamares graphical installer, one hybrid ISO for UEFI and BIOS.
Built on Debian 12, which is supported until 2028. The Debian 13 edition is V3, below.
Tested on a Dell OptiPlex 3040, HP 17m, Sony Vaio PCG-3131L and Toshiba L305.
Live login: `xira` / `live`.

This repository is the full build recipe: anyone can rebuild the ISO from it.

**Contact:** questions, problems, or anything about xiralinux: [open an issue](https://github.com/xiralinux-lab/xiralinux/issues)

> **Want Debian 13?** xiralinux V3 is the same Openbox + tint2 desktop on Debian 13 "trixie". Build recipe: [`v3/`](v3/). Download V3 ISO (3.09 GB): [SourceForge](https://sourceforge.net/projects/xiralinux/files/xiralinux-v3-amd64.hybrid.iso/download) · checksum and USB steps on the [V3 page](https://xiralinux.pages.dev/v3).

## Folders

| Path | What |
|---|---|
| `live/` | live-build tree. Settings in `live/auto/config` |
| `live/config/package-lists/` | packages to install (`xiralinux.list.chroot`), live/installer packages (`live.list.chroot`), the small GRUB pool on the ISO (`installer.list.binary`) |
| `live/config/includes.chroot/` | files copied into the system: `/etc/skel` (every new user's configs) etc. Edit these files directly. |
| `live/config/hooks/normal/` | scripts run inside the system during the build (`0100-xira-*` … `9900-xira-*`) |
| `live/config/bootloaders/` | ISO boot menus (BIOS + UEFI) |
| `pkgs/` | source of the xira packages: xira-exit, xira-tools, xira-theme, xira-branding, xira-calamares-settings |
| `tools/` | helper scripts (preflight checks, chroot check, svg→png) |
| `branding/` | logo files and the script that draws them |
| `screenshots/` | screenshots of the live system |

## Rebuild the ISO: step 1 to the last step

Everything needed is in this repository. Nothing else is required.

**1. Build PC.** Any PC running Debian 12 (or xiralinux) with internet and about 30 GB free.
The build pulls ~1 GB of packages from Debian.

**2. Install the build tools** (once):
```
sudo apt install live-build debootstrap squashfs-tools xorriso imagemagick fonts-dejavu-core \
  python3-yaml libxml2-utils desktop-file-utils dconf-cli curl gpg xz-utils
```

**3. Get the recipe.** Clone or download this repository anywhere in your home folder;
the scripts find their own location.
```
git clone https://github.com/xiralinux-lab/xiralinux.git
cd xiralinux
chmod +x preflight.sh pkgs/*.sh pkgs/*.py tools/*.sh tools/*.py live/auto/* live/config/hooks/normal/*
```

**4. Download the check data** (once, or to refresh; ~250 MB into `work/`):
```
tools/setup-work.sh
```

**5. Build the xira packages and art:**
```
pkgs/build.sh
```

**6. Run the checks** (a few minutes). It must end with `PREFLIGHT PASSED`.
If it reports a problem, fix that first.
```
./preflight.sh
```

**7. Build the ISO** (~40 min). Run it at the build PC itself, not over SSH,
so a dropped connection can't stop it. It asks for your password once.
```
cd live
sudo lb clean
lb config
sudo lb build
```
It must end with `P: Build completed successfully`. The log is `live/build.log`.

**8. Make the checksum** for the new ISO:
```
sha256sum xiralinux-amd64.hybrid.iso | tee xiralinux-amd64.hybrid.iso.sha256
```

**9. Write it to a USB stick** (everything on the stick is erased). Find the stick's name:
```
ls -l /dev/disk/by-id/ | grep usb
```
Use the name without `-part1`, e.g. `usb-SanDisk_Cruzer_Blade_<serial>-0:0`. This writes the
stick, then reads it back and compares (prints nothing for a while at the end; wait):
```
S=/dev/disk/by-id/usb-<your stick>-0:0
sudo wipefs -a $S && sudo dd if=xiralinux-amd64.hybrid.iso of=$S bs=4M status=progress oflag=sync conv=fsync && sudo cmp -n $(stat -c %s xiralinux-amd64.hybrid.iso) xiralinux-amd64.hybrid.iso $S && echo "USB matches the ISO"
```
It must end with `USB matches the ISO`.

**10. Test it live.** Boot the stick (Dell: F12 at the logo). Use the `UEFI: <stick>` entry
on newer PCs, the plain USB entry on old ones. It logs in as `xira`, password `live`.
Check against `TEST-CHECKLIST.md`. In a terminal, `ls /sys/firmware/efi` lists files if it
booted UEFI. `speaker-test -t wav -c 2 -l 1` tests sound.

**11. Test an install** on a spare PC (erases that PC's disk): right-click the desktop,
choose the installer, follow it, reboot without the stick.

Faster repeat builds: install `apt-cacher-ng` once, then use `XIRA_CACHE=1 lb config` in step 7.
Optional, only if you change the GTK theme (`pkgs/make-gtk-theme.py`): also install
`arc-theme python3-pil libglib2.0-bin libglib2.0-dev-bin`.

## Swap the art

All images are made by `pkgs/make-art.sh` (background `#0D0D0A`, mint `#64D4B8`,
DejaVu Sans Mono Bold, the word `xiralinux`). Either edit the colours/text at the
top of that script, or replace the PNGs with your own, **same names and sizes**:

| File (under `pkgs/`) | Size | Used for |
|---|---|---|
| `xira-branding/usr/share/backgrounds/xiralinux/xiralinux.png` | 1920×1080 | wallpaper + login screen |
| `xira-branding/usr/share/xiralinux/grub.png` | 1920×1080 | GRUB menu on the installed system |
| `bootloader-art/splash.png` | 640×480 | ISO boot menu |
| `xira-calamares-settings/etc/calamares/branding/xiralinux/logo.png` | 256×256 | installer logo + menu icon |
| `…/branding/xiralinux/welcome.png` | 800×300 | installer welcome page |
| `…/branding/xiralinux/slide1.png` | 800×440 | installer slideshow |

If you replace PNGs by hand, remove the `"$HERE/make-art.sh"` line from `pkgs/build.sh`
so it doesn't overwrite them. Then run `pkgs/build.sh` and rebuild.

## Add or remove packages

1. Add/remove the package name in `live/config/package-lists/xiralinux.list.chroot`
   (one per line, Debian 12 names only).
2. Run `./preflight.sh`. It checks that every package exists in Debian 12 and that
   the whole list still installs together.
3. Rebuild.

Programs you only want on your own PC (Chrome, Discord, yt-dlp …) are easier to
install after setup than to put in the ISO.

## Change your desktop configs

Edit the files under `live/config/includes.chroot/etc/skel/` directly, then rebuild.

## Support

Problems and fixes: see the help section on https://xiralinux.pages.dev.

xiralinux is not an official Debian product. Debian is a trademark of Software in the Public Interest, Inc.
Packages are under their own licenses.

**Contact:** questions, problems, or anything about xiralinux: [open an issue](https://github.com/xiralinux-lab/xiralinux/issues)
