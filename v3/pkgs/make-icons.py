#!/usr/bin/env python3
"""make-icons.py PAPIRUS_DARK_DIR OUT_DIR - build the 'xiralinux' icon theme:
inherits Papirus-Dark and re-points every folder/home icon name (incl. aliases) to the grey variants
shipped in Debian's papirus-icon-theme. Re-run if Papirus changes."""
import os, re, sys
SRC, DST = sys.argv[1:]
os.makedirs(DST, exist_ok=True)

def grey_name(name, target):
    if target and '-blue' in target:
        return target.replace('-blue', '-grey')
    m = re.match(r'^folder(-.*)?\.svg$', name)
    if m and not name.startswith('folder-grey'):
        return 'folder-grey' + (m.group(1) or '') + '.svg'
    m = re.match(r'^user-(.*)\.svg$', name)
    if m and not name.startswith('user-grey'):
        return 'user-grey-' + m.group(1) + '.svg'
    return None

COLOURS = ('adwaita black blue bluegrey breeze brown carmine custom cyan darkcyan deeporange green grey '
           'indigo magenta nordic orange palebrown paleorange pink red teal violet white yaru yellow').split()
dirs, n = [], 0
for size in sorted(os.listdir(SRC)):
    pl = os.path.join(SRC, size, 'places')
    if '@' in size or size == 'symbolic' or not os.path.isdir(pl):
        continue
    made = False
    for name in sorted(os.listdir(pl)):
        if not name.endswith('.svg'):
            continue
        if any(name.startswith(f'folder-{c}') or name.startswith(f'user-{c}-') for c in COLOURS):
            continue  # already a coloured variant
        p = os.path.join(pl, name)
        # follow the whole link chain: aliases like inode-directory, stock_folder,
        # folder_home, network -> ... -> folder-blue*.svg must go grey too
        final = os.path.basename(os.path.realpath(p))
        if re.match(r'^(folder|user)-blue[-.]', final):
            g = final.replace('-blue', '-grey', 1)
        elif name.startswith(('folder', 'user-')):
            g = grey_name(name, os.readlink(p) if os.path.islink(p) else None)
        else:
            continue
        if not g or not os.path.exists(os.path.join(pl, g)):
            continue
        od = os.path.join(DST, size, 'places'); os.makedirs(od, exist_ok=True)
        os.symlink(f'/usr/share/icons/Papirus-Dark/{size}/places/{g}', os.path.join(od, name)); n += 1; made = True
    if made:
        dirs.append(size)
with open(os.path.join(DST, 'index.theme'), 'w') as f:
    f.write('[Icon Theme]\nName=xiralinux\nComment=Papirus-Dark with grey folders\n'
            'Inherits=Papirus-Dark,Papirus,breeze-dark,hicolor\nExample=folder\n\n')
    f.write('Directories=' + ','.join(f'{d}/places' for d in dirs) + '\n\n')
    for d in dirs:
        f.write(f'[{d}/places]\nContext=Places\nSize={d.split("x")[0]}\nType=Fixed\n\n')
print(n, 'icon links in sizes', dirs)
