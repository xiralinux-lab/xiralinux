#!/usr/bin/env python3
"""svg2png.py SIZE IN OUT - render an SVG (or PNG) to a square PNG with GdkPixbuf."""
import sys, gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf
n = int(sys.argv[1])
GdkPixbuf.Pixbuf.new_from_file_at_scale(sys.argv[2], n, n, True).savev(sys.argv[3], 'png', [], [])
