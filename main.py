#!/usr/bin/env python3
"""The Owl on the Night Console.

A flat-vector retro-futuristic mission patch: one huge owl head fills a
round deep-navy patch with a thick cream stitched border. Its two
enormous eyes are glowing amber control-console screens -- the left eye
is a clock face at 3:00, the right eye shows three rising signal bars.
An orange beak sits between them, a retro operator headset arcs over
the head with a round ear cup and a microphone boom ending in a dot by
the beak, and a crescent moon forms the left brow feather sweep.
Curved cream lettering reads NIGHT SHIFT over OPERATOR - 03:00,
separated by two orange stars.

Pure standard library: a small scanline rasterizer at 2x supersampling,
box-downsampled to exactly 1024x1024, written as a PNG with zlib.
Deterministic: no randomness, no clock, no network.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
SW = W * SS
SH = H * SS

# palette: deep navy / cream / teal / amber / orange, bold dark outlines
INK = (10, 18, 38)
NAVY = (16, 32, 72)
NAVY_D = (10, 22, 52)
CREAM = (252, 240, 214)
TEAL = (28, 140, 148)
TEAL_D = (16, 96, 110)
TEAL_L = (96, 196, 196)
AMBER = (255, 176, 32)
AMBER_L = (255, 214, 110)
ORANGE = (245, 110, 30)

canvas = [bytearray(SW * 3) for _ in range(SH)]


def _span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0))
    x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    row = canvas[y]
    row[x0 * 3:(x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def poly(pts, col):
    """Filled polygon, points in final-image coordinates."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(SH - 1, int(math.ceil(max(ys))))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            ax, ay = p[i]
            bx, by = p[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, math.ceil(xs[i] - 0.5), math.floor(xs[i + 1] - 0.5), col)


def ellipse(cx, cy, rx, ry, col, rot=0.0, a0=0.0, a1=2 * math.pi, steps=96):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    if abs((a1 - a0) - 2 * math.pi) > 1e-9:
        pts.append((cx, cy))
    poly(pts, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col, steps=72)


def line(x0, y0, x1, y1, width, col):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(dist / max(1.0, width * 0.3)))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, col)


def polyline(pts, width, col):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, col)


def arc(cx, cy, rx, ry, a0, a1, width, col, steps=64):
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    polyline(pts, width, col)


def star(cx, cy, r, col):
    pts = []
    for i in range(10):
        t = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(t), cy + rad * math.sin(t)))
    poly(pts, col)


# ------------------------------------------------------------- lettering
# Bold stroke glyphs on a 4 x 6 grid (x right, y down), each a list of
# polylines. Only the characters the patch needs.
def _oval(cx, cy, rx, ry):
    return [[(cx + rx * math.cos(t), cy + ry * math.sin(t))
             for t in [i * math.pi / 10 for i in range(21)]]]


GLYPHS = {
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "I": [[(0.6, 0), (3.4, 0)], [(2, 0), (2, 6)], [(0.6, 6), (3.4, 6)]],
    "G": [[(3.9, 1.1), (2.9, 0.1), (1.2, 0.1), (0.2, 1.3), (0.2, 4.7),
           (1.2, 5.9), (3.0, 5.9), (3.9, 4.9), (3.9, 3.5), (2.3, 3.5)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "S": [[(3.9, 1.0), (2.9, 0.0), (1.2, 0.0), (0.3, 1.1), (0.5, 2.5),
           (3.4, 3.6), (3.8, 4.9), (2.8, 6.0), (1.0, 6.0), (0.1, 5.0)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.2, 3)]],
    "O": _oval(2, 3, 1.9, 3.0),
    "P": [[(0, 6), (0, 0), (2.9, 0), (3.9, 1.0), (3.9, 2.4), (2.9, 3.4),
           (0, 3.4)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    "R": [[(0, 6), (0, 0), (2.9, 0), (3.9, 1.0), (3.9, 2.4), (2.9, 3.4),
           (0, 3.4)], [(2.2, 3.4), (4, 6)]],
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.95, 4.1), (3.05, 4.1)]],
    "-": [[(0.5, 3), (3.5, 3)]],
    "0": _oval(2, 3, 1.7, 3.0),
    "3": [[(0.4, 0.9), (1.6, 0.0), (3.0, 0.2), (3.8, 1.3), (3.0, 2.7),
           (1.7, 3.0)],
          [(1.7, 3.0), (3.0, 3.3), (3.8, 4.7), (3.0, 5.9), (1.4, 6.0),
           (0.4, 5.1)]],
    ":": [[(2, 1.4), (2, 1.5)], [(2, 4.5), (2, 4.6)]],
    " ": [],
}


def curved_text(text, radius, centre_angle, flip, col=CREAM):
    """Bold capital lettering along a rim arc.

    flip=False: top rim, letter tops point outward, text reads left to
    right as the angle increases through centre_angle (-90 deg).
    flip=True: bottom rim, letter tops point inward, text reads left
    to right as the angle decreases through centre_angle (+90 deg).
    """
    advance = 58.0          # arc length per character, px
    sx, sy = 11.0, 11.5     # glyph grid scale: 44 x 69 px letters
    step = advance / radius
    start = centre_angle - step * (len(text) - 1) / 2 * (-1 if flip else 1)
    for i, ch in enumerate(text):
        ang = start + (-step if flip else step) * i
        cx = 512 + radius * math.cos(ang)
        cy = 512 + radius * math.sin(ang)
        # local +x = reading direction, local +y = letter down
        if flip:
            # bottom rim: reading direction runs against increasing angle,
            # letter down points outward (letter tops toward the centre)
            ux, uy = math.sin(ang), -math.cos(ang)
            vx, vy = math.cos(ang), math.sin(ang)
        else:
            # top rim: reading direction runs with increasing angle,
            # letter down points toward the centre (tops outward)
            ux, uy = -math.sin(ang), math.cos(ang)
            vx, vy = -math.cos(ang), -math.sin(ang)
        for stroke in GLYPHS[ch]:
            pts = []
            for gx, gy in stroke:
                lx = (gx - 2) * sx
                ly = (gy - 3) * sy
                pts.append((cx + lx * ux + ly * vx, cy + lx * uy + ly * vy))
            if len(pts) == 1:
                circle(pts[0][0], pts[0][1], 7, col)
            else:
                polyline(pts, 14, col)


# ----------------------------------------------------------------- scene
def patch_base():
    for y in range(SH):
        canvas[y][:] = bytes(NAVY_D) * SW
    circle(512, 512, 500, INK)
    circle(512, 512, 492, CREAM)          # thick cream border
    circle(512, 512, 438, NAVY)           # deep-navy field
    # stitched dashes around the cream border
    for i in range(72):
        a0 = i * 2 * math.pi / 72
        a1 = a0 + math.pi / 72 * 1.15
        arc(512, 512, 465, 465, a0, a1, 9, NAVY, steps=4)
    # thin inner pinstripe
    arc(512, 512, 428, 428, 0, 2 * math.pi, 5, TEAL, steps=128)


def owl_head():
    # ear tufts (teal silhouette, dark outline)
    for sgn in (-1, 1):
        poly([(512 + sgn * 150, 300), (512 + sgn * 300, 196),
              (512 + sgn * 318, 360), (512 + sgn * 205, 392)], INK)
        poly([(512 + sgn * 162, 306), (512 + sgn * 288, 222),
              (512 + sgn * 302, 356), (512 + sgn * 208, 380)], TEAL)
    # huge head: teal outer silhouette, cream face
    ellipse(512, 548, 316, 292, INK)
    ellipse(512, 548, 304, 280, TEAL)
    ellipse(512, 562, 272, 248, CREAM)
    # teal brow band across the top of the face
    ellipse(512, 470, 272, 190, TEAL, a0=math.radians(180),
            a1=math.radians(360))
    ellipse(512, 486, 272, 178, CREAM, a0=math.radians(180),
            a1=math.radians(360))
    # chest feather scallops along the bottom of the face
    for cx in (392, 512, 632):
        arc(cx, 716, 64, 44, math.radians(15), math.radians(165), 12, TEAL)


def crescent_brow():
    # crescent moon sweeping over the left eye as the brow feather:
    # a true crescent polygon (outer arc + concave inner arc), tilted
    cx, cy, rot = 340, 336, math.radians(-24)
    pts = []
    for i in range(33):                     # outer arc, around the left
        a = math.radians(-59 - 242 * i / 32)
        pts.append((cx + 74 * math.cos(a), cy + 74 * math.sin(a)))
    for i in range(33):                     # inner arc back, concave
        a = math.radians(107 + 146 * i / 32)
        pts.append((cx + 50 + 66 * math.cos(a), cy + 66 * math.sin(a)))
    cr, sr = math.cos(rot), math.sin(rot)
    pts = [(cx + (x - cx) * cr - (y - cy) * sr,
            cy + (x - cx) * sr + (y - cy) * cr) for x, y in pts]
    poly([(x + 5, y + 5) for x, y in pts], INK)
    poly(pts, ORANGE)


def clock_eye(cx, cy):
    circle(cx, cy, 118, INK)
    circle(cx, cy, 106, AMBER)
    circle(cx - 38, cy - 42, 30, AMBER_L)          # screen glow
    # four chunky hour marks: 12 / 3 / 6 / 9
    for ang in (0, 90, 180, 270):
        a = math.radians(ang - 90)
        line(cx + 78 * math.cos(a), cy + 78 * math.sin(a),
             cx + 96 * math.cos(a), cy + 96 * math.sin(a), 17, INK)
    # hands at 3:00 -- minute hand up, hour hand right, both bold
    line(cx, cy, cx, cy - 74, 19, INK)
    line(cx, cy, cx + 60, cy, 23, INK)
    circle(cx, cy, 17, INK)
    circle(cx, cy, 8, ORANGE)


def signal_eye(cx, cy):
    circle(cx, cy, 118, INK)
    circle(cx, cy, 106, AMBER)
    circle(cx - 38, cy - 42, 30, AMBER_L)
    # three rising signal bars on a baseline
    base = cy + 62
    for i, hgt in enumerate((52, 92, 132)):
        bx = cx - 66 + i * 52
        poly([(bx, base - hgt), (bx + 38, base - hgt), (bx + 38, base),
              (bx, base)], INK)
        poly([(bx + 6, base - hgt + 6), (bx + 32, base - hgt + 6),
              (bx + 32, base - 6), (bx + 6, base - 6)], TEAL)
    line(cx - 78, base + 14, cx + 78, base + 14, 13, INK)
    # broadcast dot above the tallest bar
    circle(cx + 57, cy - 84, 13, ORANGE)


def beak_and_headset():
    # small orange triangular beak between the eyes, point down
    poly([(512, 668), (458, 596), (566, 596)], INK)
    poly([(512, 652), (472, 602), (552, 602)], ORANGE)
    line(512, 606, 512, 640, 9, INK)
    # headset band arcing over the head
    arc(512, 548, 330, 306, math.radians(183), math.radians(356), 30, INK)
    arc(512, 548, 330, 306, math.radians(183), math.radians(356), 19,
        TEAL_D)
    circle(184, 532, 24, INK)               # band end cap, left side
    circle(184, 532, 15, TEAL_D)
    # one round ear cup on the right
    circle(826, 566, 66, INK)
    circle(826, 566, 55, ORANGE)
    circle(826, 566, 34, TEAL_D)
    circle(826, 566, 15, CREAM)
    # microphone boom from the ear cup to a dot by the beak
    pts = []
    for i in range(21):
        t = i / 20
        x = 812 + (582 - 812) * t
        y = 612 + (656 - 612) * t + 42 * math.sin(t * math.pi * 0.72)
        pts.append((x, y))
    polyline(pts, 17, INK)
    polyline(pts, 9, TEAL_D)
    circle(576, 660, 21, INK)
    circle(576, 660, 13, ORANGE)


def draw():
    patch_base()
    owl_head()
    clock_eye(388, 512)
    signal_eye(636, 512)
    crescent_brow()
    beak_and_headset()
    # lettering + separating stars, clear of the head
    curved_text("NIGHT SHIFT", 388, -math.pi / 2, flip=False)
    curved_text("OPERATOR - 03:00", 388, math.pi / 2, flip=True)
    star(122, 512, 34, ORANGE)
    star(902, 512, 34, ORANGE)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = canvas[y * SS]
        r1 = canvas[y * SS + 1]
        for x in range(W):
            i = x * SS * 3
            raw.append((r0[i] + r0[i + 3] + r1[i] + r1[i + 3] + 2) // 4)
            raw.append((r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4] + 2) // 4)
            raw.append((r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_png(out)


if __name__ == "__main__":
    main()
