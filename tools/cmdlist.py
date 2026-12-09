"""cmdlist.py - list every command the ISO's desktop configs call.
Used by preflight_checks.py (section 2). Run alone to see the list:
    python3 -I tools/cmdlist.py live/config/includes.chroot/etc/skel
Sources: openbox menu.xml/rc.xml, Thunar uca.xml, openbox autostart, .xbindkeysrc,
tint2rc (*_command, launchers), acpi powerbtn, mimeapps.list (default apps)."""
import html
import os
import re
import shlex
import sys
WRAP = {'sudo', 'pkexec', 'xira-gksudo', 'env', 'exec', 'nohup', 'setsid', 'command', 'time', 'nice'}
TERMS = {'x-terminal-emulator', 'gnome-terminal', 'xterm', 'terminator', 'lxterminal'}

def words(cmd):
    try:
        return shlex.split(cmd, posix=True)
    except ValueError:
        return cmd.split()

def first_cmds(cmd, out, where):
    cmd = html.unescape(cmd).strip()
    for seg in re.split(r'\s*(?:;|&&|\|\||\||&(?!amp)|\n)\s*', cmd):
        seg = seg.strip().lstrip('(').rstrip(')').strip()
        if not seg or seg.startswith('#'):
            continue
        w = words(seg)
        while w and (re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', w[0]) or w[0] in WRAP or w[0] == 'sleep'):
            if w[0] == 'sleep':
                w = w[2:]
            elif w[0] in ('sudo', 'pkexec', 'env', 'nice'):
                w = w[1:]
                while w and w[0].startswith('-'):
                    w = w[1:]
            else:
                w = w[1:]
        if not w:
            continue
        c = w[0]
        if c in ('sh', 'bash') and len(w) >= 3 and w[1] == '-c':
            first_cmds(w[2], out, where); continue
        out.append((c, where))
        if os.path.basename(c) in TERMS:
            for flag in ('-e', '-x', '--'):
                if flag in w and w.index(flag) + 1 < len(w):
                    rest = w[w.index(flag) + 1:]
                    first_cmds(' '.join(shlex.quote(x) for x in rest) if len(rest) > 1 else rest[0], out, where)
                    break

def collect(SKEL):
    INC = os.path.dirname(os.path.dirname(SKEL))
    out = []
    for f in ('.config/openbox/menu.xml', '.config/openbox/rc.xml', '.config/Thunar/uca.xml'):
        s = open(f'{SKEL}/{f}').read()
        s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
        for m in re.finditer(r'<(?:command|execute)>(.*?)</(?:command|execute)>', s, re.S):
            first_cmds(m.group(1), out, f)
        for m in re.finditer(r'<menu [^>]*execute="([^"]+)"', s):
            first_cmds(m.group(1), out, f)
    for line in open(f'{SKEL}/.config/openbox/autostart'):
        if line.strip() and not line.lstrip().startswith('#'):
            first_cmds(line.rstrip('\n').rstrip('&'), out, '.config/openbox/autostart')
    for m in re.finditer(r'^"(.*)"\s*$', open(f'{SKEL}/.xbindkeysrc').read(), re.M):
        first_cmds(m.group(1), out, '.xbindkeysrc')
    for m in re.finditer(r'^\s*\w*(?:_command|_cmd)\s*=\s*(.+)$', open(f'{SKEL}/.config/tint2/tint2rc').read(), re.M):
        first_cmds(m.group(1), out, '.config/tint2/tint2rc')
    for m in re.finditer(r'^action=(.+)$', open(f'{INC}/etc/acpi/events/powerbtn').read(), re.M):
        first_cmds(m.group(1), out, 'etc/acpi/events/powerbtn')
    desk = [(d, '.config/tint2/tint2rc') for d in
            re.findall(r'^\s*launcher_item_app\s*=\s*(\S+)', open(f'{SKEL}/.config/tint2/tint2rc').read(), re.M)]
    for v in re.findall(r'^[^\[#][^=]*=(.+)$', open(f'{SKEL}/.config/mimeapps.list').read(), re.M):
        for d in v.split(';'):
            if d.strip():
                desk.append(('/usr/share/applications/' + d.strip(), '.config/mimeapps.list'))
    return out, desk

if __name__ == '__main__':
    out, desk = collect(sys.argv[1])
    seen = {}
    for c, w in out:
        seen.setdefault(c, set()).add(os.path.basename(w))
    for c in sorted(seen):
        print(c, '<-', ','.join(sorted(seen[c])))
    for d, w in sorted(set(desk)):
        print(d, '<-', w)
