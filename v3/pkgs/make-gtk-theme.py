#!/usr/bin/env python3
"""make-gtk-theme.py - build the xiralinux GTK theme from Debian's Arc-Dark.

Arc-Dark's blue accent (#5294e2 and its lighter/darker shades) becomes the
xiralinux logo green (#64D4B8). Everything else (dark greys, red/orange
warnings, the cyan "info" colour) is left exactly as Arc-Dark has it.

  pkgs/make-gtk-theme.py            (needs: arc-theme, python3-pil,
                                     libglib2.0-bin, libglib2.0-dev-bin)

Writes gtk-2.0, gtk-3.0, gtk-4.0 and index.theme into
pkgs/xira-theme/usr/share/themes/xiralinux/ (next to the existing openbox-3).
Re-run after an arc-theme upgrade to pick up its fixes.
"""
import colorsys, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

SRC = "/usr/share/themes/Arc-Dark"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "xira-theme/usr/share/themes/xiralinux")
OLD_PREFIX, NEW_PREFIX = "/org/gnome/arc-theme", "/org/xiralinux/theme"

BLUE = (0x52, 0x94, 0xE2)   # Arc accent
GREEN = (0x64, 0xD4, 0xB8)  # xiralinux logo
HUE_LO, HUE_HI = 200 / 360, 225 / 360   # Arc's blue family (info cyan is 197: left alone)

def hls(rgb): return colorsys.rgb_to_hls(*(c / 255 for c in rgb))
BH, BL, BS = hls(BLUE)
GH, GL, GS = hls(GREEN)

def shift(r, g, b, weight=1.0):
    """Move a blue-family colour to the matching green. weight 0..1 blends."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    nl = min(1.0, max(0.0, l + (GL - BL)))
    ns = min(1.0, s * GS / BS)
    nr, ng, nb = colorsys.hls_to_rgb(GH, nl, ns)
    out = (nr * 255, ng * 255, nb * 255)
    return tuple(round(o * weight + c * (1 - weight)) for o, c in zip(out, (r, g, b)))

def is_accent(r, g, b, min_sat):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return HUE_LO <= h <= HUE_HI and s >= min_sat and 0.08 < l < 0.97

# --- text (css / gtkrc) ------------------------------------------------------

def recolor_text(s):
    def hexsub(m):
        v = m.group(1)
        r, g, b = int(v[:2], 16), int(v[2:4], 16), int(v[4:], 16)
        if not is_accent(r, g, b, 0.5): return m.group(0)
        return "#%02x%02x%02x" % shift(r, g, b)
    def rgbsub(m):
        r, g, b = int(m.group(2)), int(m.group(3)), int(m.group(4))
        if not is_accent(r, g, b, 0.5): return m.group(0)
        nr, ng, nb = shift(r, g, b)
        return f"{m.group(1)}({nr}, {ng}, {nb}"
    s = re.sub(r"#([0-9a-fA-F]{6})\b", hexsub, s)
    s = re.sub(r"(rgba?)\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", rgbsub, s)
    return s.replace(OLD_PREFIX, NEW_PREFIX)

# --- images ------------------------------------------------------------------

def recolor_png(path):
    im = Image.open(path).convert("RGBA")
    px = im.load()
    changed = False
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a == 0: continue
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if not (HUE_LO <= h <= HUE_HI) or s < 0.15: continue
            # Arc's dark greys are slightly blue (sat <= 0.15): fade in above that
            w = min(1.0, (s - 0.15) / 0.30)
            nr, ng, nb = shift(r, g, b, w)
            px[x, y] = (nr, ng, nb, a)
            changed = True
    if changed: im.save(path)
    return changed

# --- build -------------------------------------------------------------------

def tree(dst_dir, rel):
    """Copy SRC/rel to dst, recolouring text files and PNGs."""
    n_png = 0
    for root, dirs, files in os.walk(os.path.join(SRC, rel)):
        for f in files:
            src = os.path.join(root, f)
            dst = os.path.join(dst_dir, os.path.relpath(src, SRC))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if f.endswith(".png"):
                shutil.copy2(src, dst); n_png += recolor_png(dst)
            elif f.endswith((".css", ".rc", "gtkrc")):
                with open(src, errors="surrogateescape") as fh: t = fh.read()
                with open(dst, "w", errors="surrogateescape") as fh: fh.write(recolor_text(t))
            elif f.endswith(".gresource"):
                pass   # rebuilt below
            else:
                shutil.copy2(src, dst)
    return n_png

def gresource(gtkdir):
    """Unpack Arc's gtk.gresource, recolour, repack under our own prefix."""
    res = os.path.join(SRC, gtkdir, "gtk.gresource")
    names = subprocess.run(["gresource", "list", res], capture_output=True,
                           text=True, check=True).stdout.split()
    n_png = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            data = subprocess.run(["gresource", "extract", res, name],
                                  capture_output=True, check=True).stdout
            rel = name[len(OLD_PREFIX) + 1:]
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if rel.endswith(".css"):
                data = recolor_text(data.decode()).encode()
            with open(p, "wb") as fh: fh.write(data)
            if rel.endswith(".png"): n_png += recolor_png(p)
        xml = os.path.join(tmp, "theme.gresource.xml")
        with open(xml, "w") as fh:
            fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<gresources>\n'
                     f'  <gresource prefix="{NEW_PREFIX}">\n')
            for name in names:
                fh.write(f"    <file>{name[len(OLD_PREFIX) + 1:]}</file>\n")
            fh.write("  </gresource>\n</gresources>\n")
        subprocess.run(["glib-compile-resources", f"--sourcedir={tmp}",
                        f"--target={os.path.join(OUT, gtkdir, 'gtk.gresource')}", xml],
                       check=True)
    return n_png, len(names)

def main():
    for d in ("gtk-2.0", "gtk-3.0", "gtk-4.0", "index.theme"):
        p = os.path.join(OUT, d)
        if os.path.isdir(p): shutil.rmtree(p)
        elif os.path.exists(p): os.remove(p)
    os.makedirs(OUT, exist_ok=True)
    n2 = tree(OUT, "gtk-2.0")
    print(f"gtk-2.0: {n2} images recoloured")
    for g in ("gtk-3.0", "gtk-4.0"):
        tree(OUT, g)
        n, total = gresource(g)
        print(f"{g}: {n} of {total} resources' images recoloured")
    with open(os.path.join(OUT, "index.theme"), "w") as fh:
        fh.write("[Desktop Entry]\nType=X-GNOME-Metatheme\nName=xiralinux\n"
                 "Comment=xiralinux: Arc-Dark with the xiralinux green accent\n"
                 "Encoding=UTF-8\n\n[X-GNOME-Metatheme]\nGtkTheme=xiralinux\n"
                 "IconTheme=xiralinux\nCursorTheme=DMZ-White\n"
                 "ButtonLayout=menu:minimize,maximize,close\n")
    left = subprocess.run(["grep", "-rIlic", "5294e2", OUT], capture_output=True, text=True).stdout
    print("files still containing #5294e2:", left.strip() or "none")

if __name__ == "__main__":
    sys.exit(main())
