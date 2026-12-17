#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Night Shift Operator - retro-futuristic mission patch.

Stdlib only, deterministic. Draws at 2x and box-downsamples to a
1024x1024 PNG at /output/entry.png (or ./entry.png locally).
"""
import math
import os
import struct
import sys
import zlib

SS = 2
W = H = 1024
CW = W * SS

INK = (8, 12, 32)
NAVY = (13, 27, 62)
NAVY2 = (20, 42, 92)
CREAM = (246, 231, 199)
PAPER = (255, 248, 226)
ORANGE = (255, 107, 44)
AMBER = (255, 183, 49)
TEAL = (45, 212, 191)
RED = (239, 68, 68)
DARK = (10, 16, 38)

buf = bytearray(bytes(INK) * CW * CW)


def px(x, y, c):
    if 0 <= x < CW and 0 <= y < CW:
        i = (y * CW + x) * 3
        buf[i:i + 3] = bytes(c)


def fill_rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS)
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, y0), min(CW, y1)):
        i = (y * CW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def _span(y, xa, xb, c):
    xa, xb = max(0, int(xa * SS)), min(CW, int(xb * SS))
    if xb > xa and 0 <= y < CW:
        i = (y * CW + xa) * 3
        buf[i:i + (xb - xa) * 3] = bytes(c) * (xb - xa)


def circle(cx, cy, r, c, r_in=0):
    y0, y1 = int((cy - r) * SS), int((cy + r) * SS)
    for y in range(max(0, y0), min(CW, y1)):
        dy = (y + 0.5) / SS - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        if r_in and abs(dy) < r_in:
            di = math.sqrt(r_in * r_in - dy * dy)
            _span(y, cx - dx, cx - di, c)
            _span(y, cx + di, cx + dx, c)
        else:
            _span(y, cx - dx, cx + dx, c)


def polygon(pts, c):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, x1 = int(min(xs) * SS), int(max(xs) * SS)
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(pts)
    for y in range(max(0, y0), min(CW, y1)):
        fy = (y + 0.5) / SS
        nodes = []
        for i in range(n):
            ax, ay = pts[i]; bx, by = pts[(i + 1) % n]
            if (ay <= fy < by) or (by <= fy < ay):
                nodes.append(ax + (fy - ay) / (by - ay) * (bx - ax))
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[k] * SS)), min(CW, int(nodes[k + 1] * SS))):
                px(x, y, c)


def thick_line(a, b, w, c):
    ax, ay = a; bx, by = b
    steps = max(2, int(math.hypot(bx - ax, by - ay) / max(1.0, w * 0.25)))
    for i in range(steps + 1):
        t = i / steps
        circle(ax + (bx - ax) * t, ay + (by - ay) * t, w / 2, c)


def rounded_rect(x0, y0, x1, y1, r, c):
    fill_rect(x0 + r, y0, x1 - r, y1, c)
    fill_rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in [(x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)]:
        circle(cx, cy, r, c)


def ellipse_ring(cx, cy, rx, ry, w, rot, c, a0=0, a1=360):
    ca, sa = math.cos(rot), math.sin(rot)
    steps = int((a1 - a0) * 2.2)
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        u, v = rx * math.cos(t), ry * math.sin(t)
        circle(cx + u * ca - v * sa, cy + u * sa + v * ca, w / 2, c)


FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'D': ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    'X': ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    'Y': ["10001", "01010", "00100", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '3': ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    ':': ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    '*': ["00100", "10101", "01110", "11111", "01110", "10101", "00100"],
    ' ': ["00000"] * 7,
}


def text(s, cx, cy, scale, c, tracking=1.6):
    w = len(s) * (5 + tracking) * scale - tracking * scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for r, row in enumerate(glyph):
            for col, bit in enumerate(row):
                if bit == '1':
                    fill_rect(x + col * scale, cy - 3.5 * scale + r * scale,
                              x + (col + 1) * scale - scale * 0.12,
                              cy - 3.5 * scale + (r + 1) * scale - scale * 0.12, c)
        x += (5 + tracking) * scale
    return w


def arc_text(s, cx, cy, radius, center_deg, scale, c, flip=False):
    # Each glyph pixel becomes a small rotated square along the arc.
    step = (5.8 * scale) / radius  # radians per glyph
    total = step * (len(s) - 1)
    for i, ch in enumerate(s):
        if flip:
            ang = math.radians(center_deg) + total / 2 - i * step
        else:
            ang = math.radians(center_deg) - total / 2 + i * step
        gx, gy = cx + radius * math.cos(ang), cy + radius * math.sin(ang)
        # local axes: u = tangent (reading direction), v = outward
        if flip:
            ux, uy = math.sin(ang), -math.cos(ang)
            vx, vy = -math.cos(ang), -math.sin(ang)
        else:
            ux, uy = -math.sin(ang), math.cos(ang)
            vx, vy = math.cos(ang), math.sin(ang)
        glyph = FONT.get(ch, FONT[' '])
        for r, row in enumerate(glyph):
            for col, bit in enumerate(row):
                if bit != '1':
                    continue
                lu = (col - 2) * scale
                lv = (3 - r) * scale
                ccx, ccy = gx + ux * lu + vx * lv, gy + uy * lu + vy * lv
                hs = scale * 0.53
                pts = [(ccx + ux * a + vx * b, ccy + uy * a + vy * b)
                       for a, b in [(-hs, -hs), (hs, -hs), (hs, hs), (-hs, hs)]]
                polygon(pts, c)


def star(cx, cy, r, c):
    thick_line((cx - r, cy), (cx + r, cy), r * 0.32, c)
    thick_line((cx, cy - r), (cx, cy + r), r * 0.32, c)
    circle(cx, cy, r * 0.28, c)


def draw():
    # backdrop: ink + halftone dots + sparse stars
    fill_rect(0, 0, W, H, INK)
    for gy in range(24, 1024, 44):
        for gx in range(24 + (22 if (gy // 44) % 2 else 0), 1024, 44):
            if math.hypot(gx - 512, gy - 512) > 452:
                circle(gx, gy, 3, (38, 52, 96))
    for sx, sy, sr in [(86, 120, 13), (930, 96, 11), (110, 900, 11), (922, 884, 14),
                       (70, 512, 9), (954, 500, 9)]:
        star(sx, sy, sr, AMBER)

    # patch body
    circle(512, 512, 448, CREAM)
    circle(512, 512, 448, ORANGE, r_in=424)
    circle(512, 512, 424, NAVY)
    # stitched dashed ring just inside the border
    for k in range(72):
        a = k * math.pi / 36
        if k % 2 == 0:
            thick_line((512 + 406 * math.cos(a), 512 + 406 * math.sin(a)),
                       (512 + 406 * math.cos(a + 0.045), 512 + 406 * math.sin(a + 0.045)),
                       5, CREAM)

    # inner sky: clipped-ish by drawing only inside r<392 via disc redraw trick
    # crescent moon, right field clear of the lettering
    circle(764, 386, 102, AMBER)
    circle(718, 356, 90, NAVY)
    # retro speed stripes flanking the torso
    for yy, col in [(684, ORANGE), (706, AMBER), (728, TEAL)]:
        fill_rect(206, yy, 338, yy + 12, col)
        fill_rect(686, yy, 818, yy + 12, col)
    # stars inside
    for sx, sy, sr in [(252, 330, 15), (330, 238, 11), (812, 470, 12),
                       (226, 500, 10), (610, 196, 10), (430, 210, 8)]:
        star(sx, sy, sr, PAPER)
    for sx, sy in [(300, 430), (770, 600), (640, 640), (360, 640), (820, 360)]:
        circle(sx, sy, 6, TEAL)

    # arc lettering
    arc_text("NIGHT SHIFT", 512, 512, 350, -90, 9.2, PAPER)
    arc_text("OPERATOR", 512, 512, 342, 90, 9.8, AMBER, flip=True)
    star(170, 512, 16, ORANGE)
    star(854, 512, 16, ORANGE)

    # orbit ring behind helmet (upper arc) then helmet, then front arc
    ellipse_ring(512, 538, 276, 90, 13, math.radians(-18), TEAL, a0=180, a1=360)

    # torso / suit
    rounded_rect(378, 636, 646, 740, 40, ORANGE)
    rounded_rect(452, 656, 572, 740, 24, NAVY2)
    circle(512, 698, 27, AMBER)
    circle(512, 698, 16, NAVY)
    star(512, 698, 12, AMBER)

    # ear cups / headphones
    rounded_rect(298, 452, 372, 596, 32, ORANGE)
    rounded_rect(652, 452, 726, 596, 32, ORANGE)
    rounded_rect(318, 480, 352, 568, 15, NAVY)
    rounded_rect(672, 480, 706, 568, 15, NAVY)

    # helmet dome
    circle(512, 500, 178, CREAM)
    fill_rect(334, 500, 690, 660, CREAM)
    rounded_rect(334, 560, 690, 668, 42, CREAM)
    # helmet stripe
    fill_rect(488, 326, 536, 402, ORANGE)
    circle(512, 332, 24, ORANGE)
    # headlamp on the helmet stripe
    circle(512, 368, 21, NAVY)
    circle(512, 368, 14, AMBER)
    circle(512, 368, 6, PAPER)

    # visor
    rounded_rect(386, 438, 638, 618, 64, DARK)
    rounded_rect(386, 438, 638, 618, 64, DARK)
    # visor glass sheen
    polygon([(424, 452), (500, 452), (448, 560), (402, 560)], (34, 58, 110))
    # eyes: glowing amber, friendly determined brows
    circle(462, 522, 27, AMBER)
    circle(562, 522, 27, AMBER)
    circle(462, 522, 12, PAPER)
    circle(562, 522, 12, PAPER)
    thick_line((426, 490), (496, 476), 13, TEAL)
    thick_line((598, 490), (528, 476), 13, TEAL)
    # mouth grille
    for i in range(5):
        fill_rect(478 + i * 18, 574, 488 + i * 18, 600, TEAL)
    # cheek lights
    circle(418, 578, 10, RED)
    circle(606, 578, 10, RED)

    # front orbit arc + satellite
    ellipse_ring(512, 538, 276, 90, 13, math.radians(-18), TEAL, a0=0, a1=180)
    sx = 512 + 276 * math.cos(math.radians(-18)) * math.cos(math.radians(38)) \
        - 90 * math.sin(math.radians(-18)) * math.sin(math.radians(38))
    sy = 538 + 276 * math.sin(math.radians(-18)) * math.cos(math.radians(38)) \
        + 90 * math.cos(math.radians(-18)) * math.sin(math.radians(38))
    circle(sx, sy, 20, AMBER)
    circle(sx, sy, 9, NAVY)

    # unit pill, clear of the OPERATOR arc
    rounded_rect(374, 744, 650, 792, 24, CREAM)
    text("UNIT 07", 512, 769, 5.4, NAVY)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += buf[i]; acc[1] += buf[i + 1]; acc[2] += buf[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    if len(sys.argv) > 1:
        out = sys.argv[1]
    elif os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        out = "entry.png"
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
