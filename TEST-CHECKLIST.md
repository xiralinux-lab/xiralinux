# xiralinux test checklist (real hardware)

ISO: `live/xiralinux-amd64.hybrid.iso` (in the recipe folder) (2.85 GB)
sha256: `c47713f74f6edcf6c64a022b9652555fe08bb9f396ffa552c5c84b92b0b19fe7`

Mark each line ✅ / ❌ and note what you saw. Tell Claude the ❌ lines.
Live user: `xira`, password `live`.

## A. Boot the USB stick
| # | Test | Result |
|---|---|---|
| A1 | UEFI boot: menu says **xiralinux live**, dark splash | |
| A2 | Reaches the desktop **without a login screen** (live autologin) | |
| A3 | (If the PC can) Legacy/BIOS boot also reaches the desktop | |

## B. Live desktop
| # | Test | Result |
|---|---|---|
| B1 | Wallpaper is the xiralinux one; tint2 panel at the bottom | |
| B2 | Tray shows: network (nm-applet), volume, Bluetooth, battery (laptop) | |
| B3 | Right-click desktop → menu titled **xiralinux**, first item **Install xiralinux** | |
| B4 | Menu items open: Terminal, Firefox, Chromium, File Manager, Geany, Writer | |
| B5 | Settings → Openbox → GUI Config Tool (obconf) opens | |
| B6 | System → XTerm (backup terminal) opens | |
| B7 | System → GParted / Synaptic ask for password (`live`) and open | |
| B8 | Keys: `Super+T` terminal, `Super+F` Thunar, `Super+W` Chromium, `Super+E` Geany, `Alt+F2` gmrun, `Alt+F3` dmenu, `Super+Space` menu | |
| B9 | **Snapping:** `Super+Left/Right` = half screen left/right, `Super+Up/Down` = top/bottom half, `Super+L` = maximise toggle | |
| B10 | `Ctrl+Alt+Left/Right` switches desktops; `Super+D` shows desktop | |
| B11 | Volume keys change volume; brightness keys change brightness | |
| B12 | `Print` opens the screenshot tool | |
| B13 | Wi-Fi: connect to your network, a web page loads | |
| B14 | Sound plays (e.g. a YouTube video); Bluetooth speaker pairs (optional) | |
| B15 | Thunar: right-click a folder → "Open terminal here" works | |
| B16 | `Super+X` → xira-exit dialog: Cancel / Log out / Suspend / Reboot / Shut down | |
| B17 | Conky shows on the desktop; notifications appear (e.g. Wi-Fi connected) | |

## C. Install (on a spare disk or a PC you can wipe)
| # | Test | Result |
|---|---|---|
| C1 | **Install xiralinux** opens the installer (asks for `live` password) | |
| C2 | Installer shows xiralinux branding; finishes without an error | |
| C3 | Reboot: GRUB menu says **xiralinux**, boots | |
| C4 | **Login screen appears** (no autologin); your new user logs in | |
| C5 | Same desktop as live: wallpaper, panel, menu, keybinds, terminal colours | |
| C6 | No "Install xiralinux" in the menu; no user `xira` (`id xira` → no such user) | |
| C7 | `cat /etc/os-release` → PRETTY_NAME xiralinux, ID=debian | |
| C8 | `sudo apt update` works (Debian 12 sources only) | |
| C9 | `dpkg -l | grep -E 'calamares|live-boot|live-config'` shows nothing installed (`ii`) | |
| C10 | `sudo apt upgrade` (incl. any kernel update) finishes without errors | |
