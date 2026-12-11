#!/usr/bin/env python3
"""The Fridge at 3 A.M. — a deterministic, stdlib-only PNG scene.

Every pixel is drawn by hand-rolled raster helpers (rects, ellipses,
polygons, thick lines, radial glows, a tiny 5x7 pixel font) into an
in-memory RGB buffer, then encoded with a from-scratch PNG writer
(zlib + struct, filter 0). No image libraries, no downloaded art,
no randomness beyond a fixed-seed LCG for confetti placement.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)
INK = (24, 28, 48)          # consistent dark outline
CREAM = (255, 243, 214)


# ---------------------------------------------------------------- raster core
def px(x, y, color, alpha=255):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 255:
            buf[i], buf[i + 1], buf[i + 2] = color
        elif alpha > 0:
            a = alpha / 255.0
            buf[i] = int(buf[i] * (1 - a) + color[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            px(x, y, color, alpha)


def rrect(x0, y0, x1, y1, r, color, alpha=255, outline=None, ow=5):
    if outline:
        rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline, alpha)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            cx = min(max(x, x0 + r), x1 - r - 1)
            cy = min(max(y, y0 + r), y1 - r - 1)
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, outline=None, ow=5):
    if outline:
        ellipse(cx, cy, rx + ow, ry + ow, outline, alpha)
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        for x in range(max(0, cx - dx), min(W, cx + dx + 1)):
            px(x, y, color, alpha)


def circle(cx, cy, r, color, alpha=255, outline=None, ow=5):
    ellipse(cx, cy, r, r, color, alpha, outline, ow)


def line(x0, y0, x1, y1, w, color, alpha=255, outline=False):
    if outline:
        line(x0, y0, x1, y1, w + 7, INK, alpha)
    steps = max(1, int(math.hypot(x1 - x0, y1 - y0)))
    for s in range(steps + 1):
        t = s / steps
        ellipse(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                w // 2, w // 2, color, alpha)


def poly(points, color, alpha=255, outline=None, ow=6):
    ys = [p[1] for p in points]
    for y in range(max(0, min(ys)), min(H, max(ys) + 1)):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)):
                px(x, y, color, alpha)
    if outline:
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            line(x0, y0, x1, y1, ow, outline, alpha)


def vgrad(x0, y0, x1, y1, top, bottom, alpha=255):
    for y in range(max(0, y0), min(H, y1)):
        t = (y - y0) / max(1, (y1 - y0))
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        for x in range(max(0, x0), min(W, x1)):
            px(x, y, c, alpha)


def glow(cx, cy, r, color, strength=120):
    for y in range(max(0, cy - r), min(H, cy + r)):
        for x in range(max(0, cx - r), min(W, cx + r)):
            d = math.hypot(x - cx, y - cy) / r
            if d < 1:
                px(x, y, color, int(strength * (1 - d) ** 2))


def arc(cx, cy, r, a0, a1, w, color, alpha=255):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        ellipse(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)),
                w // 2, w // 2, color, alpha)


# ---------------------------------------------------------------- pixel font
FONT = {
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ':': ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'D': ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    ' ': ["00000"] * 7,
}


def text(x, y, s, scale, color, alpha=255):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale,
                         color, alpha)
        cx += 6 * scale
    return cx


def text_centered(cx, y, s, scale, color, alpha=255):
    text(cx - len(s) * 6 * scale // 2, y, s, scale, color, alpha)


# ---------------------------------------------------------------- faces / bits
def face(cx, cy, gap=26, eye=11, mood='smile', look=(0, 0), blush=True):
    for sgn in (-1, 1):
        ex = cx + sgn * gap
        if mood == 'sleep':
            arc(ex, cy, eye, math.pi * 0.15, math.pi * 0.85, 5, INK)
        elif mood == 'happy':      # closed ^ ^ eyes
            arc(ex, cy + 4, eye, math.pi * 1.1, math.pi * 1.9, 5, INK)
        else:
            ellipse(ex, cy, eye, eye + 3, (255, 255, 255), outline=INK, ow=3)
            circle(ex + look[0], cy + look[1], max(4, eye // 2), INK)
            circle(ex + look[0] + 3, cy + look[1] - 4, 3, (255, 255, 255))
        if blush:
            ellipse(cx + sgn * (gap + 24), cy + 20, 13, 7, (255, 140, 150), 150)
    if mood in ('smile', 'happy'):
        arc(cx, cy + 16, 17, math.pi * 0.12, math.pi * 0.88, 6, INK)
    elif mood == 'open':           # singing / laughing
        ellipse(cx, cy + 30, 15, 18, (120, 40, 55), outline=INK, ow=3)
        ellipse(cx, cy + 40, 9, 7, (255, 120, 140))
    elif mood == 'yawn':
        ellipse(cx, cy + 30, 12, 15, (120, 40, 55), outline=INK, ow=3)
    elif mood == 'sleep':
        arc(cx, cy + 34, 9, math.pi * 0.15, math.pi * 0.85, 5, INK)
    elif mood == 'smirk':
        arc(cx + 6, cy + 18, 15, math.pi * 0.1, math.pi * 0.75, 6, INK)


def arm(x0, y0, x1, y1, color, hand=True):
    line(x0, y0, x1, y1, 13, color, outline=True)
    if hand:
        circle(x1, y1, 11, color, outline=INK, ow=3)


def leg(x0, y0, x1, y1, color, shoe):
    line(x0, y0, x1, y1, 13, color, outline=True)
    ellipse(x1 + 6, y1 + 4, 20, 10, shoe, outline=INK, ow=3)


def party_hat(cx, cy, color, stripe):
    poly([(cx - 30, cy), (cx + 30, cy), (cx + 4, cy - 74)], color,
         outline=INK, ow=5)
    line(cx - 17, cy - 26, cx + 22, cy - 26, 9, stripe)
    line(cx - 8, cy - 50, cx + 15, cy - 50, 9, stripe)
    circle(cx + 4, cy - 78, 13, stripe, outline=INK, ow=3)


def sunglasses(cx, cy, gap=28):
    for sgn in (-1, 1):
        rrect(cx + sgn * gap - 26, cy - 15, cx + sgn * gap + 26, cy + 17,
              12, (28, 30, 44), outline=INK, ow=3)
        line(cx + sgn * gap - 16, cy + 8, cx + sgn * gap + 4, cy - 9, 6,
             (170, 220, 255), 200)
    line(cx - gap + 24, cy - 4, cx + gap - 24, cy - 4, 7, INK)


def music_note(x, y, color, scale=1.0):
    ellipse(x, y, int(13 * scale), int(10 * scale), color, outline=INK, ow=3)
    line(x + int(12 * scale), y - 2, x + int(12 * scale),
         y - int(46 * scale), 6, color, outline=True)
    poly([(x + int(12 * scale), y - int(46 * scale)),
          (x + int(34 * scale), y - int(36 * scale)),
          (x + int(12 * scale), y - int(24 * scale))], color, outline=INK, ow=4)


def shadow(cx, cy, rx):
    ellipse(cx, cy, rx, 15, (4, 10, 24), 130)


def star(x, y, r, color=(255, 240, 180)):
    poly([(x, y - r), (x + r // 3, y - r // 3), (x + r, y),
          (x + r // 3, y + r // 3), (x, y + r), (x - r // 3, y + r // 3),
          (x - r, y), (x - r // 3, y - r // 3)], color)
    circle(x, y, 2, (255, 255, 255))


# fixed-seed LCG so confetti is identical on every run
_seed = 0x3A11


def rnd(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return _seed % n


# ---------------------------------------------------------------- the room
def draw_room():
    vgrad(0, 0, W, H, (10, 16, 34), (4, 7, 18))
    # fridge shell
    rrect(30, 22, 994, 1002, 42, (52, 68, 96), outline=(12, 16, 30), ow=6)
    rrect(58, 50, 966, 974, 34, (30, 46, 72))
    # back wall
    vgrad(150, 128, 874, 916, (38, 74, 96), (18, 40, 66))
    rect(150, 128, 874, 916, (0, 0, 0), 0)
    # side walls (perspective)
    poly([(66, 58), (150, 128), (150, 916), (66, 966)], (44, 66, 94), outline=INK, ow=4)
    poly([(958, 58), (874, 128), (874, 916), (958, 966)], (36, 56, 82), outline=INK, ow=4)
    poly([(66, 58), (958, 58), (874, 128), (150, 128)], (58, 82, 110), outline=INK, ow=4)
    poly([(66, 966), (150, 916), (874, 916), (958, 966)], (24, 38, 60), outline=INK, ow=4)
    # frosty freezer window with moon + stars
    rrect(178, 150, 392, 318, 22, (16, 34, 72), outline=(150, 205, 230), ow=6)
    for sx, sy, sr in [(215, 190, 7), (270, 240, 5), (350, 285, 6),
                       (235, 285, 5), (365, 185, 5), (305, 175, 4)]:
        star(sx, sy, sr)
    circle(228, 218, 32, (255, 238, 175))
    circle(245, 206, 28, (16, 34, 72))
    for i in range(26):  # frost speckles on the glass
        circle(190 + rnd(190), 162 + rnd(142), 2 + rnd(3), (200, 232, 248), 120)
    line(285, 150, 285, 318, 7, (150, 205, 230))
    # wall clock: exactly 3:00
    circle(812, 222, 70, CREAM, outline=INK, ow=7)
    circle(812, 222, 58, (255, 250, 235))
    for k in range(12):
        a = k * math.pi / 6
        line(int(812 + 46 * math.cos(a)), int(222 + 46 * math.sin(a)),
             int(812 + 54 * math.cos(a)), int(222 + 54 * math.sin(a)), 5, INK)
    line(812, 222, 812, 176, 9, INK)          # minute hand up
    line(812, 222, 850, 222, 11, (220, 70, 80))  # hour hand on 3
    circle(812, 222, 8, INK)
    rrect(438, 148, 586, 196, 12, (16, 26, 46), outline=(120, 255, 190), ow=3)
    glow(512, 172, 90, (90, 255, 180), 55)
    text_centered(512, 158, "3:00", 5, (140, 255, 200))
    # fridge lamp + warm cone of light
    glow(512, 108, 330, (255, 205, 120), 105)
    poly([(452, 96), (572, 96), (860, 700), (164, 700)], (255, 214, 140), 34)
    rrect(462, 66, 562, 96, 12, (90, 104, 130), outline=INK, ow=4)
    ellipse(512, 108, 44, 24, (255, 232, 170), outline=INK, ow=4)
    ellipse(512, 104, 26, 13, (255, 252, 230))
    # door handle + temperature dial on the shell
    rrect(972, 300, 988, 520, 8, (150, 175, 205), outline=INK, ow=3)
    # string lights sagging across the top shelf
    bulb_cols = [(255, 110, 130), (255, 205, 90), (110, 230, 190),
                 (120, 180, 255), (220, 140, 255)]
    for i in range(13):
        t = i / 12
        x = int(150 + 724 * t)
        y = int(352 + 46 * math.sin(math.pi * t))
        if i:
            pt = (i - 1) / 12
            line(int(150 + 724 * pt), int(352 + 46 * math.sin(math.pi * pt)),
                 x, y, 4, (20, 26, 44))
        c = bulb_cols[i % len(bulb_cols)]
        glow(x, y + 14, 34, c, 90)
        circle(x, y + 14, 9, c, outline=INK, ow=3)


def shelf(y):
    rrect(118, y, 906, y + 20, 9, (140, 205, 225), 165, outline=INK, ow=4)
    rect(132, y + 3, 892, y + 8, (230, 250, 255), 170)
    for bx in (170, 512, 854):
        poly([(bx - 16, y + 20), (bx + 16, y + 20), (bx, y + 48)],
             (70, 96, 124), outline=INK, ow=3)


# ---------------------------------------------------------------- characters
def milk_carton():
    shadow(308, 470, 86)
    leg(284, 438, 262, 468, (240, 246, 252), (230, 80, 95))
    leg(334, 438, 368, 462, (240, 246, 252), (230, 80, 95))
    arm(242, 330, 186, 272, (240, 246, 252))     # arms thrown up, dancing
    arm(376, 330, 428, 262, (240, 246, 252))
    poly([(242, 252), (376, 252), (346, 196), (272, 196)], (214, 232, 246),
         outline=INK, ow=6)                     # gable top
    rect(272, 182, 346, 200, (190, 214, 236))
    line(272, 182, 346, 182, 6, INK)
    rrect(242, 252, 376, 446, 14, (248, 251, 255), outline=INK, ow=6)
    rect(242, 392, 376, 446, (86, 160, 230))
    line(242, 392, 376, 392, 5, INK)
    ellipse(309, 420, 46, 18, (255, 255, 255), 235)
    text_centered(309, 410, "MILK", 3, (40, 100, 180))
    face(309, 322, gap=30, eye=12, mood='open', look=(3, -3))
    party_hat(346, 196, (255, 110, 150), (255, 220, 90))


def cheese():
    shadow(520, 470, 104)
    leg(478, 440, 458, 468, (250, 196, 70), (70, 130, 220))
    leg(560, 440, 592, 466, (250, 196, 70), (70, 130, 220))
    arm(432, 392, 386, 340, (250, 196, 70))
    arm(608, 368, 662, 318, (250, 196, 70))
    circle(384, 332, 17, (240, 90, 90), outline=INK, ow=4)   # maracas
    circle(666, 310, 17, (90, 200, 160), outline=INK, ow=4)
    poly([(420, 446), (626, 446), (626, 300)], (252, 205, 78),
         outline=INK, ow=6)
    for hx, hy, hr in [(560, 400, 22), (500, 428, 15), (592, 340, 14),
                       (470, 438, 10)]:
        circle(hx, hy, hr, (232, 168, 48), outline=(196, 132, 32), ow=3)
    sunglasses(545, 362, gap=27)
    arc(552, 396, 18, math.pi * 0.1, math.pi * 0.85, 6, INK)
    ellipse(492, 402, 13, 7, (255, 140, 150), 150)
    ellipse(604, 402, 13, 7, (255, 140, 150), 150)


def jam_jar():
    shadow(716, 470, 62)
    leg(696, 440, 680, 468, (200, 60, 90), (255, 220, 90))
    leg(738, 440, 760, 466, (200, 60, 90), (255, 220, 90))
    arm(662, 372, 622, 404, (200, 60, 90))
    arm(772, 372, 806, 330, (200, 60, 90))
    rrect(662, 292, 772, 446, 26, (214, 64, 96), outline=INK, ow=6)
    rrect(678, 306, 706, 430, 12, (255, 150, 170), 130)   # glass shine
    rrect(654, 258, 780, 296, 12, (250, 240, 220), outline=INK, ow=5)
    for lx in range(672, 770, 18):
        line(lx, 264, lx, 290, 5, (230, 90, 110))
    ellipse(717, 404, 36, 22, CREAM, outline=INK, ow=3)
    text_centered(717, 394, "JAM", 3, (190, 50, 80))
    face(717, 342, gap=24, eye=10, mood='happy')
    party_hat(688, 262, (110, 220, 190), (255, 110, 150))


def eggs():
    shadow(856, 470, 66)
    rrect(788, 420, 924, 458, 10, (196, 160, 120), outline=INK, ow=5)
    for ex, mood, look in [(820, 'smile', (-3, 0)), (858, 'yawn', (0, 2)),
                           (896, 'happy', (3, -2))]:
        ellipse(ex, 384, 27, 38, (255, 248, 232), outline=INK, ow=5)
        face(ex, 378, gap=11, eye=6, mood=mood, look=look, blush=False)
    text(884, 306, "Z", 4, (170, 215, 255), 220)


def pizza():
    shadow(238, 728, 100)
    leg(214, 700, 196, 726, (250, 214, 130), (90, 190, 120))
    leg(264, 700, 292, 724, (250, 214, 130), (90, 190, 120))
    arm(168, 600, 118, 648, (250, 214, 130))
    arm(312, 600, 366, 552, (250, 214, 130))
    poly([(138, 548), (342, 548), (240, 712)], (252, 220, 140),
         outline=INK, ow=6)
    # crust along the top edge
    for cx in range(152, 340, 27):
        circle(cx, 544, 18, (226, 156, 80), outline=INK, ow=4)
    for hx, hy in [(182, 584), (300, 584)]:
        circle(hx, hy, 19, (206, 64, 64), outline=INK, ow=4)
        circle(hx - 6, hy - 6, 5, (255, 150, 140))
    for gx, gy in [(222, 574), (268, 622), (206, 632)]:
        rrect(gx - 11, gy - 7, gx + 11, gy + 7, 6, (80, 180, 100), outline=INK, ow=3)
    # DJ headphones
    arc(240, 576, 66, math.pi * 1.02, math.pi * 1.98, 13, (60, 64, 96))
    rrect(158, 556, 192, 606, 12, (60, 64, 96), outline=INK, ow=4)
    rrect(288, 556, 322, 606, 12, (60, 64, 96), outline=INK, ow=4)
    circle(175, 581, 10, (255, 110, 150))
    circle(305, 581, 10, (255, 110, 150))
    face(240, 606, gap=26, eye=11, mood='open', look=(0, -3))


def ketchup():
    shadow(442, 728, 58)
    leg(424, 700, 406, 726, (216, 52, 60), (255, 240, 200))
    leg(462, 700, 488, 724, (216, 52, 60), (255, 240, 200))
    arm(402, 612, 356, 566, (216, 52, 60))
    arm(484, 612, 532, 574, (216, 52, 60))
    poly([(424, 522), (462, 522), (486, 576), (400, 576)], (216, 52, 60),
         outline=INK, ow=6)
    rrect(398, 572, 488, 706, 22, (224, 58, 66), outline=INK, ow=6)
    rrect(424, 486, 462, 526, 8, (250, 240, 220), outline=INK, ow=5)
    rrect(412, 588, 434, 690, 10, (255, 150, 150), 120)
    ellipse(443, 678, 32, 17, CREAM, outline=INK, ow=3)
    circle(443, 678, 10, (216, 52, 60))
    sunglasses(443, 606, gap=25)
    arc(450, 632, 15, math.pi * 0.1, math.pi * 0.8, 6, INK)


def broccoli():
    shadow(612, 728, 76)
    leg(592, 700, 574, 726, (150, 205, 140), (240, 130, 90))
    leg(632, 700, 656, 724, (150, 205, 140), (240, 130, 90))
    arm(578, 636, 532, 600, (150, 205, 140))
    arm(646, 636, 694, 606, (150, 205, 140))
    poly([(588, 706), (636, 706), (626, 612), (598, 612)], (168, 218, 150),
         outline=INK, ow=6)
    for cx, cy, r in [(556, 566, 42), (612, 528, 52), (668, 566, 42),
                      (580, 596, 36), (646, 596, 36)]:
        circle(cx, cy, r, (62, 168, 92), outline=INK, ow=5)
    for cx, cy, r in [(596, 512, 16), (552, 552, 13), (664, 550, 13),
                      (626, 562, 12)]:
        circle(cx, cy, r, (96, 200, 120))
    face(612, 556, gap=24, eye=10, mood='smile', look=(-3, 0))
    # bow tie
    poly([(612, 640), (578, 624), (578, 656)], (255, 110, 150), outline=INK, ow=4)
    poly([(612, 640), (646, 624), (646, 656)], (255, 110, 150), outline=INK, ow=4)
    circle(612, 640, 9, (220, 70, 110), outline=INK, ow=3)


def cake():
    shadow(806, 728, 96)
    leg(776, 700, 758, 726, (255, 214, 226), (120, 160, 255))
    leg(838, 700, 862, 724, (255, 214, 226), (120, 160, 255))
    arm(724, 640, 684, 596, (255, 214, 226))
    arm(888, 640, 922, 606, (255, 214, 226))
    rrect(722, 556, 892, 706, 16, (255, 226, 236), outline=INK, ow=6)
    rect(722, 606, 892, 640, (140, 84, 60))
    rect(722, 664, 892, 692, (255, 150, 180))
    line(722, 606, 892, 606, 5, INK)
    line(722, 640, 892, 640, 5, INK)
    # dripping frosting
    for dx in range(736, 890, 30):
        ellipse(dx, 560, 17, 20, (255, 248, 252), outline=INK, ow=3)
    rrect(722, 540, 892, 566, 12, (255, 248, 252), outline=INK, ow=4)
    line(806, 540, 806, 500, 7, (120, 200, 255), outline=True)   # candle
    glow(806, 484, 44, (255, 190, 90), 130)
    ellipse(806, 486, 11, 17, (255, 176, 66), outline=INK, ow=3)
    ellipse(806, 490, 5, 9, (255, 240, 180))
    circle(756, 534, 15, (220, 50, 80), outline=INK, ow=4)       # cherry
    face(806, 622, gap=27, eye=11, mood='happy')


def leftovers():
    shadow(246, 950, 118)
    rrect(132, 758, 362, 940, 24, (196, 226, 238), outline=INK, ow=6)
    rrect(122, 728, 372, 772, 16, (120, 190, 220), outline=INK, ow=6)
    for lx in range(150, 360, 34):
        line(lx, 736, lx, 764, 6, (80, 150, 190))
    rrect(150, 788, 214, 884, 12, (255, 255, 255), 110)
    face(246, 822, gap=30, eye=12, mood='sleep', blush=True)
    # sleep mask pushed up on the lid
    rrect(196, 700, 298, 736, 16, (150, 110, 230), outline=INK, ow=5)
    star(222, 718, 8, (255, 240, 180))
    star(268, 718, 8, (255, 240, 180))
    # blanket tucked over the bottom half
    rrect(132, 876, 362, 940, 20, (110, 130, 240), outline=INK, ow=5)
    for bx in range(158, 356, 36):
        star(bx, 908, 9, (255, 240, 180))
    text(382, 800, "Z", 5, (170, 215, 255))
    text(416, 756, "Z", 7, (170, 215, 255), 205)
    text(456, 700, "Z", 8, (170, 215, 255), 160)


def soda():
    shadow(548, 950, 56)
    leg(530, 922, 512, 948, (64, 190, 200), (255, 110, 150))
    leg(568, 922, 594, 946, (64, 190, 200), (255, 110, 150))
    arm(506, 838, 462, 796, (64, 190, 200))
    arm(592, 838, 636, 806, (64, 190, 200))
    line(566, 748, 606, 700, 11, (255, 110, 150), outline=True)  # straw
    rrect(504, 744, 594, 928, 18, (64, 190, 200), outline=INK, ow=6)
    ellipse(549, 748, 45, 13, (200, 226, 234), outline=INK, ow=5)
    ellipse(549, 748, 16, 6, (150, 180, 196), outline=INK, ow=3)
    rect(504, 856, 594, 896, (255, 220, 90))
    line(504, 856, 594, 856, 5, INK)
    line(504, 896, 594, 896, 5, INK)
    text_centered(549, 866, "SODA", 3, (30, 110, 130))
    rrect(516, 762, 534, 916, 8, (255, 255, 255), 110)
    for bx, by, br in [(572, 800, 7), (528, 826, 5), (578, 842, 5)]:
        circle(bx, by, br, (220, 250, 255), 170, outline=(255, 255, 255), ow=2)
    face(549, 806, gap=24, eye=10, mood='open', look=(3, -3))


def card_game():
    # carrot player
    shadow(672, 950, 44)
    poly([(642, 786), (704, 786), (673, 936)], (248, 140, 56),
         outline=INK, ow=6)
    for gy in (830, 866, 896):
        line(660, gy, 688, gy - 6, 6, (214, 104, 36))
    for a in (-0.7, -0.25, 0.25, 0.7):     # leafy hair
        line(673, 788, int(673 + 52 * math.sin(a)), int(788 - 58 * math.cos(a)),
             11, (70, 190, 100), outline=True)
    face(673, 822, gap=17, eye=8, mood='smirk', look=(4, 2), blush=False)
    arm(650, 856, 700, 884, (248, 140, 56))
    # pickle jar player
    shadow(884, 950, 58)
    rrect(828, 772, 940, 936, 24, (150, 205, 150), outline=INK, ow=6)
    rrect(820, 736, 948, 776, 12, (240, 190, 80), outline=INK, ow=5)
    for px_, py_ in [(856, 892), (912, 892)]:
        ellipse(px_, py_, 16, 36, (84, 160, 84), outline=INK, ow=4)
        for bx_, by_ in [(px_ - 5, py_ - 16), (px_ + 5, py_ + 2),
                         (px_ - 4, py_ + 18)]:
            circle(bx_, by_, 3, (150, 210, 140))
    rrect(842, 788, 862, 920, 9, (255, 255, 255), 100)
    face(884, 816, gap=22, eye=10, mood='smile', look=(-4, 2))
    arm(832, 856, 788, 884, (150, 205, 150))
    # little table with playing cards between them
    rrect(700, 878, 812, 900, 8, (150, 96, 64), outline=INK, ow=5)
    line(724, 900, 716, 946, 12, (120, 74, 48), outline=True)
    line(788, 900, 796, 946, 12, (120, 74, 48), outline=True)
    for cx, cy, col in [(728, 856, (220, 60, 70)), (758, 848, (40, 50, 90)),
                        (786, 858, (220, 60, 70))]:
        rrect(cx - 17, cy - 24, cx + 17, cy + 24, 5, (255, 252, 246),
              outline=INK, ow=3)
        circle(cx, cy, 7, col)
    ellipse(756, 888, 30, 9, (255, 220, 90), outline=INK, ow=3)  # chip stack
    ellipse(756, 880, 30, 9, (255, 110, 150), outline=INK, ow=3)


def party_air():
    cols = [(255, 110, 150), (255, 220, 90), (110, 230, 190),
            (120, 180, 255), (220, 140, 255), (255, 160, 90)]
    for _ in range(105):
        x, y = 120 + rnd(784), 150 + rnd(760)
        c = cols[rnd(len(cols))]
        if rnd(3) == 0:
            circle(x, y, 4, c, 200)
        else:
            line(x, y, x + rnd(17) - 8, y + rnd(13) - 6, 5, c, 200)
    music_note(428, 252, (255, 220, 90))
    music_note(648, 470, (120, 220, 255), 0.85)
    music_note(118, 700, (255, 150, 190), 0.9)
    music_note(918, 660, (170, 255, 200), 0.8)
    music_note(408, 300, (220, 170, 255), 0.75)


def vignette():
    cx, cy = W / 2, H / 2
    maxd = math.hypot(cx, cy)
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - cx, y - cy) / maxd
            if d > 0.55:
                f = 1 - 0.42 * ((d - 0.55) / 0.45) ** 2
                i = (y * W + x) * 3
                buf[i] = int(buf[i] * f)
                buf[i + 1] = int(buf[i + 1] * f)
                buf[i + 2] = int(buf[i + 2] * f)


def festoon(y):
    """Party bulbs strung along a shelf front, drawn over the characters."""
    cols = [(255, 110, 130), (255, 205, 90), (110, 230, 190),
            (120, 180, 255), (220, 140, 255)]
    for i in range(11):
        t = i / 10
        x = int(150 + 724 * t)
        yy = int(y + 30 * math.sin(math.pi * t))
        if i:
            pt = (i - 1) / 10
            line(int(150 + 724 * pt), int(y + 30 * math.sin(math.pi * pt)),
                 x, yy, 4, (16, 22, 40))
        c = cols[i % len(cols)]
        glow(x, yy + 12, 30, c, 85)
        circle(x, yy + 12, 8, c, outline=INK, ow=3)


def draw():
    draw_room()
    milk_carton()
    cheese()
    jam_jar()
    eggs()
    shelf(468)
    pizza()
    ketchup()
    broccoli()
    cake()
    shelf(726)
    leftovers()
    soda()
    card_game()
    festoon(492)      # foreground strings, in front of the dancers
    festoon(750)
    party_air()
    vignette()


# ---------------------------------------------------------------- PNG writer
def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += buf[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    path = os.environ.get("ENTRY_PNG_PATH") or "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        size = write_png(path)
    except OSError:
        path = "./entry.png"
        size = write_png(path)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
