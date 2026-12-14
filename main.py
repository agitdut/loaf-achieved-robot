#!/usr/bin/env python3
"""Loaf Achieved - a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib deterministic renderer: draws the scene with scanline spans on a
2x supersampled canvas, box-downsamples to 1024x1024 and writes a PNG to
/output/entry.png (falling back to ./entry.png when /output is absent).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW = CH = W * S
buf = bytearray(CW * CH * 3)


def C(hexs):
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col, alpha=255):
    """Fill one horizontal span (scene coords) with optional alpha."""
    y = int(round(y * S))
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(round(x0 * S)))
    x1 = min(CW - 1, int(round(x1 * S)))
    if x1 < x0:
        return
    row = y * CW * 3
    if alpha >= 255:
        buf[row + x0 * 3:row + (x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = col
        for x in range(x0, x1 + 1):
            i = row + x * 3
            buf[i] = int(buf[i] * ia + r * a)
            buf[i + 1] = int(buf[i + 1] * ia + g * a)
            buf[i + 2] = int(buf[i + 2] * ia + b * a)


def rect(x, y, w, h, col, alpha=255):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy / S, x, x + w, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
    for yy in range(y0, y1 + 1):
        t = (yy / S - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy / S, cx - dx, cx + dx, col, alpha)


def rrect(x, y, w, h, r, col, alpha=255):
    y0, y1 = int(y * S), int((y + h) * S)
    for yy in range(y0, y1 + 1):
        py = yy / S
        dy = 0.0
        if py < y + r:
            dy = (y + r) - py
        elif py > y + h - r:
            dy = py - (y + h - r)
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
        span(py, x + inset, x + w - inset, col, alpha)


def poly(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * S), int(max(ys) * S)
    n = len(pts)
    for yy in range(y0, y1 + 1):
        py = yy / S
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= py < yy2) or (yy2 <= py < yy1):
                xs.append(x1 + (py - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(py, xs[i], xs[i + 1], col, alpha)


def capsule(x1, y1, x2, y2, r, col, alpha=255):
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * r, dx / ln * r
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
    ellipse(x1, y1, r, r, col, alpha)
    ellipse(x2, y2, r, r, col, alpha)


def arc(cx, cy, r, a0, a1, width, col, alpha=255):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width / 2, col, alpha)
        prev = p


def smooth(pts, closed=True, per=10):
    """Catmull-Rom through pts."""
    out = []
    n = len(pts)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[(i + 1) % n] if closed else pts[i + 1]
        p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
        for j in range(per):
            t = j / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                       (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                       (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def blob(cx, cy, rx, ry, wobble, seed, col, alpha=255):
    pts = []
    for i in range(28):
        a = i / 28 * 2 * math.pi
        k = 1 + wobble * math.sin(a * 3 + seed) + wobble * 0.6 * math.sin(a * 5 + seed * 2)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    poly(smooth(pts, per=4), col, alpha)


def heart(cx, cy, size, col, alpha=255):
    pts = []
    for i in range(40):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * size / 16, cy - y * size / 16))
    poly(pts, col, alpha)


def sparkle(cx, cy, r, col, alpha=255):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col, alpha)


# 5x7 bitmap font, only the glyphs the chalkboard needs
FONT = {
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    " ": ["00000"] * 7,
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def text(s, cx, cy, scale, col, alpha=255):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, cy - 3.5 * scale + gy * scale,
                         scale * 0.92, scale * 0.92, col, alpha)
        x += 6 * scale


# ---------------------------------------------------------------- palette
WALL_T, WALL_B = C("f7d9b0"), C("eeb98a")
WOOD_D, WOOD, WOOD_L = C("8a5a34"), C("b07a45"), C("cf9a5e")
TEAL_D, TEAL, TEAL_L = C("1e6f6a"), C("2e9a90"), C("7fd1c4")
CREAM, CREAM_D = C("fff3dd"), C("f2ddba")
FACE = C("173f42")
AMBER, AMBER_L = C("ffb43a"), C("ffe29a")
PINK = C("ff9d9d")
CRUST_D, CRUST, CRUST_L = C("9c5518"), C("c97e2c"), C("eda94e")
CRUMB = C("f7e3b5")
FLOUR = C("fffaf0")
INK = C("4a3220")


def background():
    for yy in range(CH):
        t = yy / CH
        col = mix(WALL_T, WALL_B, t)
        row = yy * CW * 3
        buf[row:row + CW * 3] = bytes(col) * CW
    # warm radial glow behind the hero
    for r, a in [(520, 26), (430, 34), (340, 42)]:
        ellipse(512, 470, r, r * 0.92, C("fff0cf"), a)
    # arched window, left
    rrect(66, 118, 196, 330, 92, WOOD_D)
    rrect(80, 132, 168, 302, 80, C("ffe9bd"))
    rrect(80, 132, 168, 170, 80, C("ffd98f"))
    ellipse(150, 212, 42, 42, C("fff7dd"))
    rect(158, 132, 10, 302, WOOD_D)
    rect(80, 282, 168, 10, WOOD_D)
    # little plant on the sill
    poly([(112, 448), (164, 448), (156, 492), (120, 492)], C("c96f4a"))
    for dx, dy, r in [(-16, -26, 20), (14, -34, 24), (0, -52, 22)]:
        ellipse(138 + dx, 448 + dy, r, r * 0.8, C("5da464"))
    # shelf with jars, right
    rect(762, 300, 212, 16, WOOD)
    rect(762, 316, 212, 8, WOOD_D)
    for i, (jx, jw, jh, jc) in enumerate([
            (782, 48, 74, C("e8a13c")), (842, 40, 58, C("d96c4f")),
            (892, 52, 84, C("7fb069"))]):
        rrect(jx, 300 - jh, jw, jh, 10, jc)
        rrect(jx + 4, 300 - jh - 12, jw - 8, 16, 6, WOOD_D)
        ellipse(jx + jw / 2, 300 - jh / 2, jw * 0.26, jh * 0.3, C("ffffff"), 70)
    # chalkboard with the day's triumph
    rrect(768, 368, 206, 128, 12, WOOD_D)
    rrect(780, 380, 182, 104, 8, C("33524a"))
    text("FIRST", 871, 412, 4.6, C("fdf6e3"))
    text("LOAF!", 871, 452, 4.6, C("ffe29a"))
    # string lights across the top corners (wire first, then bulbs)
    prev = None
    for i in range(41):
        t = i / 40
        x = 30 + t * 964
        y = 18 + 66 * math.sin(t * math.pi) ** 1.4
        if prev and not (330 < x < 700):
            capsule(prev[0], prev[1], x, y, 2.5, WOOD_D, 160)
        prev = (x, y)
    for i in range(15):
        t = i / 14
        x = 30 + t * 964
        y = 26 + 66 * math.sin(t * math.pi) ** 1.4 + (18 if i % 2 else 0)
        if 330 < x < 700:
            continue
        ellipse(x, y, 26, 26, AMBER, 42)
        ellipse(x, y, 9, 11, AMBER_L)
    # counter
    rect(0, 806, 1024, 218, WOOD)
    rect(0, 806, 1024, 22, WOOD_L)
    for i in range(6):
        rect(0, 856 + i * 30, 1024, 4, WOOD_D, 90)
    ellipse(512, 902, 330, 46, C("5e3c1e"), 70)      # hero shadow


def flour_mess():
    # tipped flour sack, left of the robot
    poly(smooth([(128, 880), (150, 786), (216, 756), (272, 800),
                 (282, 886), (206, 906)], per=6), C("e8dcc4"))
    poly(smooth([(150, 786), (216, 756), (272, 800), (236, 824),
                 (178, 820)], per=6), FLOUR)
    rect(140, 836, 132, 26, C("d96c4f"))          # sack label band
    heart(206, 849, 11, CREAM)
    blob(300, 896, 92, 26, 0.16, 1.7, FLOUR)
    blob(206, 912, 120, 30, 0.14, 4.1, FLOUR)
    # rolling pin + eggs, right
    capsule(742, 918, 900, 888, 24, WOOD_L)
    capsule(712, 924, 748, 916, 10, WOOD_D)
    capsule(894, 890, 930, 882, 10, WOOD_D)
    poly(smooth([(796, 812), (888, 812), (864, 862), (820, 862)], per=6),
         C("d96c4f"))
    ellipse(842, 812, 46, 12, C("b5502f"))
    for ex in (820, 846, 866):
        ellipse(ex, 800, 16, 20, CREAM)
        ellipse(ex - 4, 792, 6, 8, C("ffffff"))
    # flour puffs drifting around the hero
    for cx, cy, r, a in [(238, 640, 56, 120), (790, 612, 64, 110),
                         (300, 470, 40, 90), (736, 430, 44, 90),
                         (180, 790, 48, 100), (884, 700, 44, 80)]:
        blob(cx, cy, r, r * 0.72, 0.2, cx * 0.01, FLOUR, a)
    # scattered flour specks (deterministic pseudo-random)
    seed = 1234567
    for _ in range(260):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 60 + seed % 904
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 300 + seed % 620
        r = 2 + seed % 5
        ellipse(x, y, r, r * 0.8, FLOUR, 130)


def loaf_and_board():
    # board, tilted so the right end dips
    poly([(238, 300), (796, 348), (788, 382), (232, 334)], WOOD)
    poly([(238, 300), (796, 348), (792, 362), (234, 314)], WOOD_L)
    ellipse(262, 322, 12, 12, WOOD_D)
    # the lopsided loaf: proud dome on the left, sagging droop on the right
    pts = [(292, 306), (300, 226), (372, 168), (486, 146), (596, 168),
           (676, 214), (726, 282), (724, 352), (688, 398), (640, 392),
           (622, 340), (560, 322), (420, 316), (330, 322)]
    poly(smooth(pts, per=10), CRUST)
    pts2 = [(316, 292), (330, 226), (396, 182), (494, 164), (588, 184),
            (654, 226), (692, 284), (688, 338), (656, 366), (634, 322),
            (556, 306), (430, 300), (350, 306)]
    poly(smooth(pts2, per=10), CRUST_L, 200)
    # pale score slashes across the dome (curved, inset, crumb-coloured)
    for sx, sy, ln in [(402, 226, 46), (502, 206, 54), (594, 228, 42)]:
        capsule(sx - ln / 2, sy + 12, sx + ln / 2, sy - 12, 10, CRUST_D)
        capsule(sx - ln / 2, sy + 9, sx + ln / 2, sy - 15, 7, CRUMB)
    # drooping tip sagging well past the board + crumbs about to fall
    poly(smooth([(668, 330), (724, 352), (720, 424), (684, 448),
                 (656, 420), (652, 366)], per=8), CRUST)
    ellipse(688, 438, 24, 20, CRUST_L)
    ellipse(700, 492, 11, 14, CRUST_L)
    ellipse(668, 526, 7, 9, CRUST_L)
    for r in (52, 76):                            # slide motion arcs
        arc(688, 392, r, math.pi * 0.15, math.pi * 0.62, 6, WOOD_D, 150)
    # flour dusting on top
    for cx, cy, r in [(420, 176, 52), (540, 168, 44), (640, 222, 34)]:
        blob(cx, cy, r, r * 0.42, 0.2, cx * 0.02, FLOUR, 150)
    # steam hearts
    heart(428, 104, 26, PINK, 210)
    heart(540, 76, 20, PINK, 180)
    heart(636, 112, 16, PINK, 150)
    sparkle(330, 128, 20, AMBER_L)
    sparkle(716, 168, 16, AMBER_L)


def robot():
    cx = 512
    # arms raised, hoisting the board (drawn first, hands over board later)
    capsule(cx - 128, 660, cx - 196, 420, 34, TEAL_D)
    capsule(cx + 128, 660, cx + 196, 452, 34, TEAL_D)
    capsule(cx - 128, 660, cx - 196, 420, 24, TEAL)
    capsule(cx + 128, 660, cx + 196, 452, 24, TEAL)
    for t in (0.32, 0.58, 0.82):                 # arm segment rings
        for sx, sy, ex, ey in [(cx - 128, 660, cx - 196, 420),
                               (cx + 128, 660, cx + 196, 452)]:
            px, py = sx + (ex - sx) * t, sy + (ey - sy) * t
            capsule(px - 20, py + 6, px + 20, py - 6, 5, TEAL_D, 170)
    # legs + feet planted wide with effort
    capsule(cx - 62, 836, cx - 96, 892, 26, TEAL_D)
    capsule(cx + 62, 836, cx + 96, 892, 26, TEAL_D)
    ellipse(cx - 112, 902, 52, 22, TEAL_D)
    ellipse(cx + 112, 902, 52, 22, TEAL_D)
    ellipse(cx - 112, 894, 52, 18, TEAL)
    ellipse(cx + 112, 894, 52, 18, TEAL)
    # body
    poly(smooth([(cx - 138, 640), (cx + 138, 640), (cx + 156, 812),
                 (cx + 96, 862), (cx - 96, 862), (cx - 156, 812)], per=8), TEAL)
    ellipse(cx, 700, 120, 92, TEAL_L, 90)
    # apron, flour-dusted, with a heart pocket
    poly(smooth([(cx - 96, 652), (cx + 96, 652), (cx + 118, 806),
                 (cx + 62, 850), (cx - 62, 850), (cx - 118, 806)], per=8), CREAM)
    capsule(cx - 96, 652, cx - 40, 616, 10, CREAM_D)
    capsule(cx + 96, 652, cx + 40, 616, 10, CREAM_D)
    heart(cx, 742, 34, C("e2604f"))
    blob(cx - 58, 806, 44, 30, 0.25, 2.2, FLOUR, 220)
    blob(cx + 66, 700, 34, 24, 0.25, 5.0, FLOUR, 200)
    blob(cx + 30, 826, 40, 22, 0.25, 8.0, FLOUR, 210)
    # flour handprint on the apron
    ellipse(cx - 62, 716, 17, 20, FLOUR, 235)
    for i, dx in enumerate((-18, -6, 6, 18)):
        capsule(cx - 62 + dx, 704, cx - 62 + dx * 1.25, 682 - (i % 2) * 6,
                6, FLOUR, 235)
    # neck + head
    rect(cx - 34, 596, 68, 44, TEAL_D)
    ellipse(cx - 168, 512, 30, 44, TEAL_D)     # ear bolts
    ellipse(cx + 168, 512, 30, 44, TEAL_D)
    ellipse(cx - 168, 512, 16, 26, AMBER)
    ellipse(cx + 168, 512, 16, 26, AMBER)
    rrect(cx - 168, 392, 336, 238, 96, TEAL)
    rrect(cx - 168, 392, 336, 120, 96, TEAL_L, 110)
    # flour splat across the head
    blob(cx - 104, 420, 66, 34, 0.22, 3.3, FLOUR, 225)
    blob(cx + 118, 452, 44, 28, 0.22, 6.6, FLOUR, 200)
    # face screen
    rrect(cx - 132, 430, 264, 168, 76, FACE)
    # one huge glowing eye, squinting up at the loaf with pride:
    # amber crescent under a happy lid, small pupil glancing up-right
    ellipse(cx - 8, 500, 92, 84, AMBER, 55)          # glow
    ellipse(cx - 8, 500, 62, 57, AMBER)
    ellipse(cx - 8, 493, 62, 50, AMBER_L)
    ellipse(cx + 16, 478, 21, 24, FACE)              # pupil glancing up-right
    ellipse(cx + 24, 466, 8, 10, C("ffffff"))
    ellipse(cx + 6, 492, 5, 6, C("ffffff"))
    # proud squint: lid line sweeping low over the top of the eye
    arc(cx - 8, 512, 64, math.pi * 1.14, math.pi * 1.86, 13, FACE)
    arc(cx - 8, 512, 72, math.pi * 1.18, math.pi * 1.82, 6, TEAL_L)
    # rosy cheeks + tiny open smile
    ellipse(cx - 96, 552, 26, 16, PINK, 200)
    ellipse(cx + 88, 552, 26, 16, PINK, 200)
    poly(smooth([(cx - 26, 556), (cx + 26, 556), (cx + 14, 588),
                 (cx - 14, 588)], per=6), C("7a3b2e"))
    ellipse(cx, 580, 15, 9, PINK)
    # mitten hands gripping the board from below
    ellipse(cx - 198, 386, 40, 34, TEAL_D)
    ellipse(cx - 198, 380, 36, 30, TEAL)
    ellipse(cx + 198, 418, 40, 34, TEAL_D)
    ellipse(cx + 198, 412, 36, 30, TEAL)
    blob(cx - 206, 366, 30, 18, 0.2, 9.0, FLOUR, 220)
    blob(cx + 190, 398, 28, 16, 0.2, 4.4, FLOUR, 220)


def foreground():
    # flour cloud burst at the feet + drifting sparkles
    for cx, cy, r, a in [(318, 908, 70, 150), (712, 910, 76, 140),
                         (512, 938, 104, 110)]:
        blob(cx, cy, r, r * 0.4, 0.18, cx * 0.03, FLOUR, a)
    sparkle(196, 330, 18, AMBER_L, 220)
    sparkle(838, 556, 15, AMBER_L, 200)
    sparkle(150, 560, 13, AMBER_L, 190)
    heart(838, 640, 15, PINK, 190)
    heart(176, 700, 13, PINK, 170)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = r0 + CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return out


def write_png(path, px):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += px[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    flour_mess()
    robot()
    loaf_and_board()
    # hands were drawn in robot(); redraw fingertips over the board edge
    ellipse(314, 352, 34, 26, TEAL)
    ellipse(710, 384, 34, 26, TEAL)
    blob(306, 338, 26, 15, 0.2, 9.0, FLOUR, 220)
    blob(702, 370, 24, 14, 0.2, 4.4, FLOUR, 220)
    foreground()
    px = downsample()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    n = write_png(out, px)
    print(f"wrote {out} {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()
