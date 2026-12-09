#!/usr/bin/env python3
"""Python half of preflight.sh: package, command-coverage, must-have, file-map,
keybind and Calamares checks. Prints PASS/FAIL lines; exit code = number of FAILs.
Needs APT_CONFIG pointing at work/apt/apt.conf (private bookworm index)."""
import glob
import os
import re
import shutil
import subprocess
import sys

import yaml

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = f'{R}/live/config'
INC = f'{CFG}/includes.chroot'
SKEL = f'{INC}/etc/skel'
PK = f'{R}/pkgs'
W = f'{R}/work'
fails = 0


def ok(msg):
    print(f'  PASS  {msg}')


def bad(msg):
    global fails
    fails += 1
    print(f'  FAIL  {msg}')


def section(t):
    print(f'\n== {t}')


def read_list(path):
    out = []
    for line in open(path):
        line = line.split('#', 1)[0].strip()
        if line:
            out.append(line)
    return out


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ------------------------------------------------------------------ 1. packages
section('1. Packages exist in Debian 12 and install together')
chroot_lists = sorted(glob.glob(f'{CFG}/package-lists/*.list.chroot'))
binary_lists = sorted(glob.glob(f'{CFG}/package-lists/*.list.binary'))
xira_debs = sorted(glob.glob(f'{CFG}/packages.chroot/xira-*.deb'))
xira_names = {os.path.basename(d).split('_')[0] for d in xira_debs}
wanted = [p for l in chroot_lists for p in read_list(l)]
debian_wanted = [p for p in wanted if p not in xira_names]
binary_wanted = [p for l in binary_lists for p in read_list(l)]

pol = run(['apt-cache', 'policy'] + sorted(set(debian_wanted + binary_wanted))).stdout
cand, origin, cur, block = {}, {}, None, False
for line in pol.splitlines():
    if line and not line.startswith(' '):
        cur = line.rstrip(':'); block = False; continue
    s = line.strip()
    if s.startswith('Candidate:'):
        cand[cur] = s.split()[1]
    elif line.startswith(' *** ') or (line.startswith('     ') and s.split()[0] == cand.get(cur)):
        block = True
    elif block and re.match(r'^\s+\d+ ', line) and cur not in origin:
        origin[cur] = s.split(None, 1)[1]
missing = [p for p in sorted(set(debian_wanted + binary_wanted)) if cand.get(p) in (None, '(none)')]
if missing:
    bad('not in Debian 12: ' + ' '.join(missing))
else:
    ok(f'all {len(set(debian_wanted))} chroot + {len(binary_wanted)} pool packages exist in bookworm')
nondeb = {p: o for p, o in origin.items() if not re.search(r'(deb|security)\.debian\.org', o)}
if nondeb:
    bad('non-Debian origin: ' + ', '.join(f'{p} ({o})' for p, o in nondeb.items()))
else:
    ok('every package comes from deb.debian.org / security.debian.org')

sim = run(['apt-get', 'install', '--simulate', '-q'] + debian_wanted + xira_debs)
inst = set(re.findall(r'^Inst (\S+)', sim.stdout, re.M))
if sim.returncode != 0:
    bad('simulated install fails:\n' + '\n'.join(l for l in (sim.stdout + sim.stderr).splitlines() if l.startswith(('E:', ' ')))[:3000])
else:
    ok(f'simulated install of everything (incl. xira debs) resolves: {len(inst)} packages')
for p in ('pulseaudio', 'lightdm'):
    if p not in inst:
        bad(f'{p} would not be installed')
for p in ('lxdm', 'pipewire-pulse', 'calamares-settings-debian', 'inxi', 'raspi-firmware'):
    if p in inst:
        bad(f'{p} would be installed but must not be')
inst_all = inst | xira_names

# programs on THIS PC (the build host) must not silently disappear (e.g. pciutils went when inxi was blocked)
host_tools = []
allowed = set(read_list(f'{R}/tools/allowed-drops.txt'))
host_pkgs = run(['dpkg-query', '-W', '-f', '${binary:Package} ${db:Status-Abbrev}\n'], env={k: v for k, v in os.environ.items() if k != 'APT_CONFIG'}).stdout
for line in host_pkgs.splitlines():
    name, _, st = line.partition(' ')
    if not st.startswith('ii'):
        continue
    pk = name.split(':')[0]
    if pk in inst_all or pk in allowed:
        continue
    files = run(['dpkg', '-L', pk]).stdout.splitlines()
    progs = [f for f in files if re.match(r'^/(usr/)?s?bin/[^/]+$', f)]
    if progs:
        host_tools.append(f'{pk} ({" ".join(os.path.basename(x) for x in progs[:3])})')
if host_tools:
    bad('host programs missing from the ISO (add the package, or list it in tools/allowed-drops.txt): ' + ', '.join(host_tools))
else:
    ok('every program on the host is in the ISO or is a decided drop (tools/allowed-drops.txt)')

# ------------------------------------------------------------------ 2. command coverage
section('2. Every command the ISO configs call is provided')
sys.path.insert(0, f'{R}/tools')
import cmdlist  # noqa: E402
import gzip  # noqa: E402
cmds, desktops = cmdlist.collect(SKEL)
xira_cmds = {os.path.basename(f) for d in glob.glob(f'{PK}/xira-*/usr/bin') + glob.glob(f'{PK}/xira-*/usr/sbin')
             for f in os.listdir(d)}
# names made by update-alternatives (not in the file index) -> packages that provide them
ALTERNATIVES = {'x-terminal-emulator': {'gnome-terminal', 'xterm'}, 'x-www-browser': {'firefox-esr', 'chromium'}}
BIN_DIRS = ('usr/bin/', 'usr/sbin/', 'bin/', 'sbin/', 'usr/games/')


def index_paths(c):
    """Paths (as written in Contents) that would provide command or file c."""
    if c.startswith('/'):
        p = c.lstrip('/')
        alt = p[4:] if p.startswith('usr/') else 'usr/' + p
        return [p, alt]
    return [d + c for d in BIN_DIRS]


wanted, wanted_re = {}, []
for c, _ in cmds:
    for p in index_paths(c):
        if '*' in p:
            wanted_re.append(re.compile('^' + re.escape(p).replace('\\*', '[^/]+') + '$'))
        else:
            wanted[p] = set()
for d, _ in desktops:
    wanted[d.lstrip('/')] = set()
re_hits = {}
contents = glob.glob(f'{W}/contents/*.gz')
if not contents:
    bad('no file index in work/contents (run tools/setup-work.sh)')
for cf in contents:
    with gzip.open(cf, 'rt', errors='replace') as fh:
        for line in fh:
            if not line.startswith(('usr/', 'bin/', 'sbin/')):
                continue
            pth, _, pk = line.rstrip('\n').rpartition(' ')
            pth = pth.rstrip()
            pkgs = {x.split('/')[-1] for x in pk.split(',')}
            if pth in wanted:
                wanted[pth] |= pkgs
            elif wanted_re and pth.startswith('usr/lib/') and any(r.match(pth) for r in wanted_re):
                re_hits[pth] = pkgs


def providers(c):
    out = set()
    for p in index_paths(c):
        if '*' in p:
            r = re.compile('^' + re.escape(p).replace('\\*', '[^/]+') + '$')
            for pth, pk in re_hits.items():
                if r.match(pth):
                    out |= pk
        else:
            out |= wanted.get(p, set())
    return out


problems, checked = [], set()
for c, where in cmds:
    if (c, where) in checked:
        continue
    checked.add((c, where))
    name = os.path.basename(c)
    if c.startswith('~/'):
        if not os.path.exists(f'{SKEL}/{c[2:]}'):
            problems.append(f'{c}: not in /etc/skel (used in {where})')
        continue
    if name in xira_cmds:
        continue
    if name in ALTERNATIVES:
        if not ALTERNATIVES[name] & inst_all:
            problems.append(f'{c}: none of {"/".join(sorted(ALTERNATIVES[name]))} in the ISO (used in {where})')
        continue
    prov = providers(c)
    if prov & inst_all:
        continue
    if prov:
        problems.append(f'{c}: provided by {"/".join(sorted(prov))}, which is NOT in the ISO (used in {where})')
    else:
        problems.append(f'{c}: no Debian 12 package provides it (used in {where})')
for d, where in sorted(set(desktops)):
    prov = wanted.get(d.lstrip('/'), set())
    if prov & inst_all:
        continue
    if os.path.exists(f'{SKEL}/.local/share/applications/{os.path.basename(d)}'):
        continue
    problems.append(f'{os.path.basename(d)}: ' + (f'provided by {"/".join(sorted(prov))}, NOT in the ISO' if prov
                    else 'no Debian 12 package ships it') + f' (used in {where})')
for p in problems:
    bad(p)
if not problems:
    ok(f'{len({c for c, _ in cmds})} commands + {len({d for d, _ in desktops})} .desktop files: '
       'all provided by ISO packages, xira packages or /etc/skel')

# ------------------------------------------------------------------ 3. must-haves
section('3. Must-have checklist')
MUST = ['openbox', 'obconf', 'tint2', 'gnome-terminal', 'xterm', 'thunar', 'thunar-volman', 'thunar-archive-plugin',
        'gvfs', 'gvfs-backends', 'tumbler', 'network-manager', 'network-manager-gnome', 'lightdm',
        'lightdm-gtk-greeter', 'pulseaudio', 'pulseaudio-module-bluetooth', 'pulseaudio-utils', 'pavucontrol',
        'mate-media', 'mate-power-manager', 'lxpolkit', 'xfce4-notifyd', 'picom', 'nitrogen', 'hsetroot',
        'conky-all', 'gmrun', 'suckless-tools', 'rofi', 'blueman', 'bluez', 'file-roller', 'zip', 'unzip',
        'xz-utils', 'bzip2', 'xfce4-screenshooter', 'scrot', 'light', 'xbindkeys', 'arc-theme',
        'papirus-icon-theme', 'dmz-cursor-theme', 'fonts-liberation', 'fonts-dejavu-core',
        'calamares', 'live-boot', 'live-config', 'grub-efi-amd64-bin', 'grub-pc-bin', 'shim-signed',
        'linux-image-amd64', 'firmware-iwlwifi', 'firmware-sof-signed', 'firmware-misc-nonfree',
        'intel-microcode', 'amd64-microcode',
        'xira-exit', 'xira-tools', 'xira-theme', 'xira-branding', 'xira-calamares-settings']
miss = [p for p in MUST if p not in inst_all]
if miss:
    bad('must-haves missing: ' + ' '.join(miss))
else:
    ok(f'all {len(MUST)} must-have packages will be installed')

# snapping/tiling keybinds identical to the host's
def keybind(xml, key):
    m = re.search(r'<keybind key="%s">.*?</keybind>' % re.escape(key), xml, re.S)
    return m.group(0) if m else None

host_rc = open(os.path.expanduser('~/.config/openbox/rc.xml')).read()
iso_rc = open(f'{SKEL}/.config/openbox/rc.xml').read()
for k in ('W-Left', 'W-Right', 'W-Up', 'W-Down', 'W-l'):
    a, b = keybind(host_rc, k), keybind(iso_rc, k)
    if not a or a != b:
        bad(f'keybind {k} differs from the host rc.xml')
if all(keybind(host_rc, k) == keybind(iso_rc, k) for k in ('W-Left', 'W-Right', 'W-Up', 'W-Down', 'W-l')):
    ok('snapping keybinds W-Left/Right/Up/Down + W-l identical to the host')
hk = re.findall(r'<keybind key="([^"]+)"', host_rc)
ik = re.findall(r'<keybind key="([^"]+)"', iso_rc)
if hk != ik:
    bad(f'keybind list differs: host {len(hk)} vs ISO {len(ik)}')
else:
    ok(f'all {len(ik)} keybinds present, same order as the host')
if '<name>xiralinux</name>' not in iso_rc:
    bad('rc.xml theme is not xiralinux')

# ------------------------------------------------------------------ 4. file map
section('4. File map: every destination exists')
FILES = [f'{SKEL}/{p}' for p in (
    '.config/openbox/rc.xml', '.config/openbox/menu.xml', '.config/openbox/autostart', '.config/tint2/tint2rc',
    '.config/Thunar/uca.xml', '.config/Thunar/accels.scm', '.config/Thunar/thunarrc', '.config/xfce4/helpers.rc',
    '.config/xfce4/xfce4-screenshooter', '.config/xfce4/xfconf/xfce-perchannel-xml/thunar.xml',
    '.config/xfce4/xfconf/xfce-perchannel-xml/thunar-volman.xml',
    '.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-notifyd.xml',
    '.config/xfce4/xfconf/xfce-perchannel-xml/catfish.xml', '.config/gtk-3.0/settings.ini', '.gtkrc-2.0',
    '.config/compton.conf', '.conkyrc', '.config/nitrogen/bg-saved.cfg', '.config/nitrogen/nitrogen.cfg',
    '.config/mimeapps.list', '.config/user-dirs.dirs', '.config/user-dirs.locale', '.config/dmenu/dmenu-bind.sh',
    '.config/gsimplecal/config', '.config/pavucontrol.ini', '.config/gtk-2.0/gtkfilechooser.ini',
    '.icons/default/index.theme', '.Xresources', '.fonts.conf', '.gmrunrc', '.dircolors', '.xbindkeysrc',
    '.bashrc', '.profile')] + [f'{INC}/{p}' for p in (
    'etc/dconf/profile/user', 'etc/dconf/db/local.d/10-xiralinux-terminal', 'etc/dconf/db/local.d/11-xiralinux-mate',
    'etc/systemd/logind.conf.d/10-xiralinux.conf', 'etc/acpi/events/powerbtn', 'etc/X11/xorg.conf.d/10-quirks.conf',
    'etc/X11/xorg.conf.d/40-libinput.conf', 'etc/X11/xorg.conf.d/70-wacom.conf', 'etc/X11/Xwrapper.config',
    'etc/apt/apt.conf.d/no-bookworm-firmware.conf', 'root/.config/gtk-3.0/settings.ini', 'root/.gtkrc-2.0')] + [
    f'{PK}/{p}' for p in (
    'xira-exit/usr/bin/xira-exit', 'xira-tools/usr/bin/xira-gksudo', 'xira-tools/usr/bin/xira-conky-restart',
    'xira-tools/usr/bin/xira-tint2-restart', 'xira-tools/usr/bin/xira-firstlogin',
    'xira-theme/usr/share/themes/xiralinux/openbox-3/themerc', 'xira-theme/usr/share/icons/xiralinux/index.theme',
    'xira-branding/usr/lib/os-release', 'xira-branding/usr/share/xiralinux/issue', 'xira-branding/etc/default/grub.d/xiralinux.cfg',
    'xira-branding/etc/lightdm/lightdm.conf.d/50-xiralinux.conf',
    'xira-branding/etc/lightdm/lightdm-gtk-greeter.conf.d/50-xiralinux.conf',
    'xira-branding/usr/share/backgrounds/xiralinux/xiralinux.png', 'xira-branding/usr/share/xiralinux/grub.png',
    'xira-calamares-settings/etc/calamares/settings.conf',
    'xira-calamares-settings/etc/calamares/branding/xiralinux/branding.desc',
    'xira-calamares-settings/lib/live/config/2000-xira-installer',
    'xira-calamares-settings/usr/bin/install-xiralinux')] + [
    f'{CFG}/bootloaders/syslinux_common/splash.png', f'{CFG}/bootloaders/grub-pc/splash.png']
nofile = [f.replace(R + '/', '') for f in FILES if not os.path.exists(f)]
if nofile:
    for f in nofile:
        bad(f'missing: {f}')
else:
    ok(f'all {len(FILES)} mapped files exist')

# os-release keeps ID=debian
osr = open(f'{PK}/xira-branding/usr/lib/os-release').read()
if 'ID=debian\n' not in osr or 'PRETTY_NAME="xiralinux' not in osr:
    bad('os-release must keep ID=debian and set PRETTY_NAME to xiralinux')
else:
    ok('os-release: ID=debian kept, PRETTY_NAME = xiralinux')

# ------------------------------------------------------------------ extra: Calamares config
section('Extra: installer (Calamares) configuration')
cal_dir = f'{PK}/xira-calamares-settings/etc/calamares'
ycount = 0
for f in [f'{cal_dir}/settings.conf', f'{cal_dir}/branding/xiralinux/branding.desc'] + glob.glob(f'{cal_dir}/modules/*.conf') \
        + glob.glob(f'{PK}/xira-calamares-settings/usr/lib/calamares/modules/*/module.desc'):
    try:
        yaml.safe_load(open(f)); ycount += 1
    except yaml.YAMLError as e:
        bad(f'YAML error in {f}: {e}')
ok(f'{ycount} Calamares YAML files parse')
settings = yaml.safe_load(open(f'{cal_dir}/settings.conf'))
builtin = set(os.listdir(f'{W}/debs/cal/usr/lib/x86_64-linux-gnu/calamares/modules'))
ours = set(os.listdir(f'{PK}/xira-calamares-settings/usr/lib/calamares/modules'))
inst_ids = {i['id']: i for i in settings.get('instances', [])}
unknown = []
for step in settings['sequence']:
    for mod in list(step.values())[0]:
        base, _, inst_id = mod.partition('@')
        if base not in builtin and base not in ours:
            unknown.append(mod)
        if inst_id:
            i = inst_ids.get(inst_id)
            if not i or not os.path.exists(f'{cal_dir}/modules/{i["config"]}'):
                unknown.append(mod + ' (instance config missing)')
if unknown:
    bad('unknown Calamares modules: ' + ', '.join(unknown))
else:
    ok('every module in the install sequence exists (Calamares 3.2.61 or xira-*)')
for desc in glob.glob(f'{PK}/xira-calamares-settings/usr/lib/calamares/modules/*/module.desc'):
    cmd = yaml.safe_load(open(desc))['command'].split()[0]
    if not os.path.exists(f'{PK}/xira-calamares-settings{cmd}'):
        bad(f'{desc}: command {cmd} not in package')
pk = yaml.safe_load(open(f'{cal_dir}/modules/packages.conf'))
removes = [p for op in pk['operations'] for k, v in op.items() if 'remove' in k for p in v]
for p in ('calamares', 'xira-calamares-settings', 'live-boot', 'live-config', 'live-config-systemd'):
    if p not in removes:
        bad(f'installer does not remove {p}')
dm = yaml.safe_load(open(f'{cal_dir}/modules/displaymanager.conf'))
us = yaml.safe_load(open(f'{cal_dir}/modules/users.conf'))
if dm['displaymanagers'] != ['lightdm'] or us.get('doAutologin') is not False:
    bad('installer must use lightdm with autologin off')
else:
    ok('installer: lightdm, autologin off, removes live/installer packages')
# live-build fetches each *.list.binary with its own apt run on an EMPTY system:
# simulate exactly that, one file at a time
for bl in binary_lists:
    r = run(['apt-get', 'install', '--simulate', '-q', '-o', 'Dir::State::status=/dev/null'] + read_list(bl))
    if r.returncode != 0:
        bad(f'{os.path.basename(bl)} cannot be downloaded as live-build does it: '
            + ' '.join(l.strip() for l in (r.stdout + r.stderr).splitlines() if 'Conflicts' in l or l.startswith('E:'))[:400])
    else:
        ok(f'{os.path.basename(bl)}: resolves on its own ({len(re.findall(chr(94) + "Inst ", r.stdout, re.M))} packages incl. dependencies)')
pool = set(binary_wanted)
if not {'grub-efi-amd64', 'grub-pc'} <= pool:
    bad('ISO pool lacks grub-efi-amd64/grub-pc needed by xira-bootloader-config')
else:
    ok('ISO package pool has grub-efi-amd64 + grub-pc for offline bootloader install')

print(f'\npython checks: {fails} failure(s)')
sys.exit(min(fails, 100))
