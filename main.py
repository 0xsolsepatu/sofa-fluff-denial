#!/usr/bin/env python3
"""Sofa Fluff Denial: a golden retriever, proudly innocent.

Pure-stdlib editorial-cartoon renderer. Draws the scene with scanline
shapes on a 2x supersampled canvas, box-downsamples to 1024x1024 and
writes a deterministic PNG to /output/entry.png (falling back to a
local output/ folder when /output is not writable, for local tests).
No randomness beyond a fixed seed, no network, no external files.
"""
import math
import os
import random
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024
CW = W * SS            # canvas width/height in device pixels
rng = random.Random(48346)

# ---------------------------------------------------------------- palette
INK = (43, 36, 32)            # warm near-black outline
WALL_TOP = (250, 238, 205)
WALL_BOT = (238, 214, 166)
FLOOR = (178, 116, 66)
FLOOR_D = (150, 94, 50)
RUG = (176, 62, 52)
RUG_D = (146, 46, 40)
SOFA = (31, 122, 122)
SOFA_D = (20, 88, 92)
SOFA_L = (52, 152, 148)
CUSHION = (224, 122, 58)      # the victim: a coral-orange cushion
CUSHION_D = (188, 92, 40)
HOLE = (74, 40, 30)
FLUFF = (255, 253, 248)
FLUFF_SH = (206, 216, 228)
FLUFF_LINE = (176, 190, 206)
GOLD = (233, 166, 62)
GOLD_D = (199, 128, 38)
GOLD_DD = (166, 100, 28)
CREAM = (252, 232, 196)
NOSE = (52, 38, 36)
PINK = (242, 150, 140)
WHITE = (255, 255, 255)

canvas = bytearray(CW * CW * 3)


def S(v):
    """Scene units (1024 space) -> device pixels."""
    return v * SS


def span(y, x0, x1, color):
    if y < 0 or y >= CW:
        return
    x0 = max(0, int(x0))
    x1 = min(CW, int(x1))
    if x1 <= x0:
        return
    i = (y * CW + x0) * 3
    canvas[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def blend_span(y, x0, x1, color, alpha):
    if y < 0 or y >= CW:
        return
    x0 = max(0, int(x0))
    x1 = min(CW, int(x1))
    ia = 1.0 - alpha
    r, g, b = color
    base = y * CW * 3
    for x in range(x0, x1):
        i = base + x * 3
        canvas[i] = int(canvas[i] * ia + r * alpha)
        canvas[i + 1] = int(canvas[i + 1] * ia + g * alpha)
        canvas[i + 2] = int(canvas[i + 2] * ia + b * alpha)


def rect(x, y, w, h, color):
    for yy in range(int(S(y)), int(S(y + h))):
        span(yy, S(x), S(x + w), color)


def ellipse(cx, cy, rx, ry, color, alpha=None):
    y0, y1 = int(S(cy - ry)), int(S(cy + ry))
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        if alpha is None:
            span(yy, S(cx - dx), S(cx + dx), color)
        else:
            blend_span(yy, S(cx - dx), S(cx + dx), color, alpha)


def ellipse_o(cx, cy, rx, ry, color, outline=INK, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, outline)
    ellipse(cx, cy, rx, ry, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    pts = [(S(x), S(y)) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i], nodes[i + 1], color)


def line(x1, y1, x2, y2, w, color):
    """Thick line: a quad plus round caps."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * w / 2, dx / length * w / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
    circle(x1, y1, w / 2, color)
    circle(x2, y2, w / 2, color)


def polyline(points, w, color):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1],
             points[i + 1][0], points[i + 1][1], w, color)


def curve(p0, p1, p2, w, color, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    polyline(pts, w, color)


def arc(cx, cy, rx, ry, a0, a1, w, color, steps=28):
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, w, color)


def rounded_rect(x, y, w, h, r, color, outline=None, ow=5):
    if outline is not None:
        rounded_rect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color)


def star(cx, cy, r, color):
    pts = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    polygon(pts, color)


# ------------------------------------------------------------------- fluff
def puff(cx, cy, r, shadow=True):
    """One cloud of cushion stuffing: overlapping circles, soft shade."""
    blobs = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.16, 0.7),
             (-0.3, -0.42, 0.62), (0.34, -0.4, 0.6), (0, 0.34, 0.72)]
    if shadow:
        for dx, dy, s in blobs:
            circle(cx + dx * r, cy + dy * r + r * 0.16, r * s, FLUFF_SH)
    for dx, dy, s in blobs:
        circle(cx + dx * r, cy + dy * r, r * s, FLUFF)
    arc(cx - r * 0.28, cy + r * 0.28, r * 0.4, r * 0.34, 205, 320, 3.2,
        FLUFF_LINE, steps=12)
    arc(cx + r * 0.36, cy + r * 0.1, r * 0.32, r * 0.28, 215, 335, 3.0,
        FLUFF_LINE, steps=12)


def fluff_pile(cx, cy, width, rows=2):
    n = max(3, int(width / 62))
    for row in range(rows):
        yy = cy - row * 34
        shrink = row * 46
        for i in range(n - row):
            t = i / max(1, (n - row - 1))
            x = cx - width / 2 + shrink + t * (width - 2 * shrink)
            puff(x + rng.uniform(-7, 7), yy + rng.uniform(-5, 5),
                 rng.uniform(34, 48))


def paw_print(cx, cy, s, color, alpha=0.55):
    ellipse(cx, cy, 17 * s, 13 * s, color, alpha=alpha)
    for dx, dy in ((-20, -16), (-7, -22), (7, -22), (20, -16)):
        ellipse(cx + dx * s, cy + dy * s, 7 * s, 9 * s, color, alpha=alpha)


# ------------------------------------------------------------------- text
# Hand-lettered stroke glyphs in a unit box (x right, y down).
GLYPHS = {
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.66), (0.76, 0.66)]],
    "C": [[(0.92, 0.22), (0.62, 0.02), (0.3, 0.08), (0.06, 0.36),
           (0.06, 0.64), (0.3, 0.92), (0.62, 0.98), (0.92, 0.78)]],
    "E": [[(0.95, 0), (0.05, 0), (0.05, 1), (0.95, 1)],
          [(0.05, 0.5), (0.78, 0.5)]],
    "H": [[(0.05, 0), (0.05, 1)], [(0.95, 0), (0.95, 1)],
          [(0.05, 0.5), (0.95, 0.5)]],
    "I": [[(0.5, 0.06), (0.5, 0.94)], [(0.18, 0), (0.82, 0)],
          [(0.18, 1), (0.82, 1)]],
    "L": [[(0.08, 0), (0.08, 1), (0.92, 1)]],
    "N": [[(0.05, 1), (0.05, 0), (0.95, 1), (0.95, 0)]],
    "O": [[(0.5, 0), (0.85, 0.08), (0.98, 0.38), (0.9, 0.78),
           (0.58, 0.98), (0.24, 0.94), (0.04, 0.66), (0.04, 0.32),
           (0.2, 0.08), (0.5, 0)]],
    "R": [[(0.08, 1), (0.08, 0), (0.68, 0), (0.94, 0.2), (0.94, 0.38),
           (0.68, 0.55), (0.08, 0.55)], [(0.52, 0.55), (0.98, 1)]],
    "S": [[(0.9, 0.16), (0.6, 0.0), (0.26, 0.08), (0.1, 0.3),
           (0.34, 0.5), (0.72, 0.56), (0.9, 0.72), (0.72, 0.96),
           (0.36, 1.0), (0.08, 0.86)]],
    "T": [[(0.02, 0), (0.98, 0)], [(0.5, 0), (0.5, 1)]],
    "U": [[(0.06, 0), (0.06, 0.68), (0.28, 0.96), (0.72, 0.96),
           (0.94, 0.68), (0.94, 0)]],
    "V": [[(0.02, 0), (0.5, 1), (0.98, 0)]],
    ".": [],
}


def draw_text(text, cx, cy, size, color, w=7.5):
    adv = size * 0.78
    total = adv * len(text) - size * 0.22
    x = cx - total / 2
    for ch in text:
        if ch == ".":
            circle(x + size * 0.28, cy + size * 0.92, w * 0.72, color)
        elif ch in GLYPHS:
            for stroke in GLYPHS[ch]:
                pts = [(x + gx * size * 0.56, cy + gy * size)
                       for gx, gy in stroke]
                polyline(pts, w, color)
        x += adv


# ------------------------------------------------------------------- scene
def background():
    for yy in range(int(S(648))):
        t = yy / S(648)
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                  for i in range(3))
        span(yy, 0, CW, c)
    rect(0, 648, 1024, 376, FLOOR)
    for i, y in enumerate(range(692, 1024, 62)):
        rect(0, y, 1024, 5, FLOOR_D)
        for x in range((i * 173) % 340, 1024, 340):
            rect(x, y - 57, 5, 57, FLOOR_D)
    rect(0, 632, 1024, 16, (255, 248, 230))          # skirting board
    line(0, 632, 1024, 632, 4, (196, 168, 124))
    # rug
    ellipse_o(512, 918, 452, 104, RUG, outline=RUG_D, ow=7)
    ellipse(512, 918, 398, 82, RUG)
    ellipse(512, 918, 398, 82, RUG_D, alpha=0.0)
    arc(512, 918, 398, 82, 0, 360, 5, (222, 150, 110), steps=64)
    arc(512, 918, 330, 62, 0, 360, 4, (222, 150, 110), steps=56)


def wall_decor():
    # crooked picture of a paw, knocked askew by the "accident"
    cx, cy, ang = 152, 292, math.radians(-11)
    def rot(x, y):
        return (cx + x * math.cos(ang) - y * math.sin(ang),
                cy + x * math.sin(ang) + y * math.cos(ang))
    polygon([rot(-72, -88), rot(72, -88), rot(72, 88), rot(-72, 88)],
            (120, 76, 44))
    polygon([rot(-56, -72), rot(56, -72), rot(56, 72), rot(-56, 72)],
            (214, 236, 232))
    px, py = rot(0, 14)
    paw_print(px, py, 1.25, SOFA_D, alpha=0.85)
    # clock, hands at the moment of the crime
    ellipse_o(896, 268, 62, 62, WHITE, ow=7)
    for k in range(12):
        a = k * math.pi / 6
        line(896 + 46 * math.sin(a), 268 - 46 * math.cos(a),
             896 + 54 * math.sin(a), 268 - 54 * math.cos(a), 4, INK)
    line(896, 268, 896, 228, 7, INK)
    line(896, 268, 928, 282, 7, INK)
    circle(896, 268, 7, RUG)
    # floor lamp leaning drunkenly behind the sofa's left arm
    line(38, 660, 52, 392, 9, (90, 70, 52))
    polygon([(14, 396), (92, 388), (78, 318), (30, 322)],
            (246, 196, 92))
    polyline([(14, 396), (92, 388), (78, 318), (30, 322), (14, 396)],
              5, INK)


def sofa():
    ellipse(512, 812, 452, 42, (90, 50, 30), alpha=0.35)   # floor shadow
    # back
    rounded_rect(96, 348, 832, 330, 64, SOFA, outline=INK, ow=6)
    # intact left back cushion
    rounded_rect(140, 386, 318, 252, 44, SOFA_L, outline=SOFA_D, ow=5)
    for bx in (218, 299, 380):
        for by in (452, 538):
            circle(bx, by, 9, SOFA_D)
    # right back cushion: burst open, stuffing erupting
    rounded_rect(566, 386, 318, 252, 44, SOFA_L, outline=SOFA_D, ow=5)
    jag = [(640, 470), (700, 424), (742, 478), (806, 438), (826, 512),
           (772, 548), (800, 606), (716, 592), (676, 632), (646, 562),
           (600, 540), (624, 500)]
    polygon(jag, HOLE)
    polyline(jag + [jag[0]], 6, INK)
    for x, y, r in ((700, 492, 62), (784, 462, 54), (748, 556, 54),
                    (656, 552, 42), (820, 536, 44), (852, 452, 36)):
        puff(x, y, r)
    polygon([(812, 470), (876, 428), (838, 520)], CUSHION)
    polyline([(812, 470), (876, 428), (838, 520)], 5, INK)
    polygon([(726, 438), (690, 392), (772, 420)], CUSHION)
    polyline([(726, 438), (690, 392), (772, 420)], 5, INK)
    curve((758, 500), (796, 522), (824, 500), 9, HOLE)
    # torn fabric flaps curling off the hole
    polygon([(640, 470), (596, 430), (624, 500)], CUSHION)
    polyline([(640, 470), (596, 430), (624, 500)], 5, INK)
    polygon([(800, 606), (852, 640), (772, 548)], CUSHION)
    polyline([(800, 606), (852, 640), (772, 548)], 5, INK)
    # seat base + front rail
    rounded_rect(120, 618, 784, 168, 40, SOFA, outline=INK, ow=6)
    rect(150, 700, 724, 10, SOFA_D)
    # arms
    rounded_rect(72, 500, 128, 292, 54, SOFA, outline=INK, ow=6)
    rounded_rect(824, 500, 128, 292, 54, SOFA, outline=INK, ow=6)
    arc(136, 556, 40, 34, 180, 360, 5, SOFA_D)
    arc(888, 556, 40, 34, 180, 360, 5, SOFA_D)
    # stubby legs
    rect(150, 786, 34, 44, (90, 58, 36))
    rect(840, 786, 34, 44, (90, 58, 36))
    # the murdered cushion itself, slumped on the seat at right
    cx, cy, ang = 772, 682, math.radians(16)
    def rot(x, y):
        return (cx + x * math.cos(ang) - y * math.sin(ang),
                cy + x * math.sin(ang) + y * math.cos(ang))
    body = [rot(-104, -58), rot(104, -58), rot(118, 40), rot(60, 66),
            rot(-70, 62), rot(-118, 30)]
    polygon(body, CUSHION)
    polyline(body + [body[0]], 6, INK)
    rip = [rot(-70, -30), rot(-24, -52), rot(6, -18), rot(44, -44),
           rot(72, -8), rot(30, 16), rot(-8, 2), rot(-44, 22)]
    polygon(rip, HOLE)
    polyline(rip + [rip[0]], 5, CUSHION_D)
    for dx, dy, r in ((-30, -34, 34), (26, -26, 38), (2, 2, 30)):
        px, py = rot(dx, dy)
        puff(px, py, r)
    # a sprung spring boinging out of the seat
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((196 + 34 * math.sin(t * math.pi * 7), 640 - t * 108))
    polyline(pts, 6, (120, 128, 138))


def floating_fluff():
    spots = [(176, 452, 30), (252, 372, 24), (872, 420, 32),
             (806, 330, 24), (330, 300, 20), (700, 292, 22),
             (128, 620, 34), (908, 640, 36), (262, 560, 22),
             (762, 756, 30), (214, 742, 28)]
    for x, y, r in spots:
        puff(x, y, r)
    # little motion arcs: fluff still settling
    for x, y in ((176, 410), (872, 378), (700, 252)):
        arc(x, y, 34, 16, 200, 330, 4, FLUFF_LINE, steps=14)


def dog():
    cx = 512
    ellipse(cx, 958, 300, 40, (90, 50, 30), alpha=0.35)    # ground shadow
    # tail sweeping out to the left, tip buried in fluff
    curve((356, 880), (238, 902), (196, 812), 64, GOLD_D)
    curve((356, 880), (238, 902), (196, 812), 46, GOLD)
    puff(196, 806, 40)
    # haunches: wide proud sit
    ellipse_o(cx - 168, 848, 128, 118, GOLD, ow=6)
    ellipse_o(cx + 168, 848, 128, 118, GOLD, ow=6)
    # body / chest held high
    polygon([(cx - 178, 930), (cx - 196, 640), (cx - 128, 520),
             (cx + 128, 520), (cx + 196, 640), (cx + 178, 930)], GOLD)
    curve((cx - 196, 640), (cx - 210, 800), (cx - 178, 930), 7, INK)
    curve((cx + 196, 640), (cx + 210, 800), (cx + 178, 930), 7, INK)
    # cream chest bib with zigzag fur edge
    bib = [(cx - 96, 560), (cx + 96, 560), (cx + 84, 700), (cx + 52, 668),
           (cx + 30, 726), (cx, 686), (cx - 30, 726), (cx - 52, 668),
           (cx - 84, 700)]
    polygon(bib, CREAM)
    # front legs planted straight, paws forward like a statue
    for sx in (-1, 1):
        lx = cx + sx * 104
        rounded_rect(lx - 42, 706, 84, 222, 38, (240, 182, 84),
                     outline=INK, ow=6)
        ellipse_o(lx, 940, 64, 36, (240, 182, 84), ow=6)
        for tx in (-24, 0, 24):
            line(lx + tx, 916, lx + tx, 946, 5, GOLD_DD)
    # red collar + tag: dressed for the denial press conference
    arc(cx, 548, 118, 66, 24, 156, 30, RUG, steps=32)
    arc(cx, 548, 118, 66, 24, 156, 6, RUG_D, steps=32)
    ellipse_o(cx, 640, 24, 24, (246, 196, 92), ow=4)
    star(cx, 640, 13, (190, 130, 30))
    # side fur strokes
    for sx in (-1, 1):
        for i in range(4):
            y = 620 + i * 62
            curve((cx + sx * 176, y), (cx + sx * 150, y + 26),
                  (cx + sx * 168, y + 52), 6, GOLD_D)

    # ---- head, chin up, eyes sliding sideways: peak innocence
    hy = 428
    # ears first (behind head), long and floppy
    for sx in (-1, 1):
        ex = cx + sx * 178
        polygon([(ex - sx * 10, hy - 118), (ex + sx * 66, hy - 66),
                 (ex + sx * 58, hy + 96), (ex + sx * 6, hy + 168),
                 (ex - sx * 52, hy + 96), (ex - sx * 56, hy - 40)],
                GOLD_D)
        polyline([(ex - sx * 10, hy - 118), (ex + sx * 66, hy - 66),
                  (ex + sx * 58, hy + 96), (ex + sx * 6, hy + 168),
                  (ex - sx * 52, hy + 96)], 6, INK)
        for i in range(3):
            curve((ex + sx * 34, hy - 30 + i * 52),
                  (ex + sx * 8, hy + 6 + i * 52),
                  (ex + sx * 26, hy + 40 + i * 52), 6, GOLD_DD)
    ellipse_o(cx, hy, 196, 172, GOLD, ow=7)
    # forehead tuft
    polygon([(cx - 52, hy - 158), (cx - 18, hy - 196), (cx + 8, hy - 162),
             (cx + 40, hy - 198), (cx + 58, hy - 156)], GOLD)
    polyline([(cx - 52, hy - 158), (cx - 18, hy - 196), (cx + 8, hy - 162),
              (cx + 40, hy - 198), (cx + 58, hy - 156)], 6, INK)
    # cream muzzle
    ellipse(cx, hy + 84, 118, 84, CREAM)
    arc(cx, hy + 84, 118, 84, 18, 162, 5, GOLD_D, steps=32)
    # nose
    ellipse_o(cx, hy + 44, 46, 34, NOSE, ow=4)
    ellipse(cx - 15, hy + 32, 15, 9, (255, 255, 255), alpha=0.75)
    # smug little closed smile, one corner lifted
    curve((cx, hy + 76), (cx - 4, hy + 108), (cx - 52, hy + 112), 7, INK)
    curve((cx, hy + 76), (cx + 10, hy + 104), (cx + 62, hy + 98), 7, INK)
    circle(cx + 66, hy + 96, 6, INK)
    # whisker dots
    for sx in (-1, 1):
        for dx, dy in ((58, 78), (80, 92), (56, 100)):
            circle(cx + sx * dx, hy + dy, 4, GOLD_DD)
    # cheeks
    ellipse(cx - 138, hy + 66, 34, 20, PINK, alpha=0.55)
    ellipse(cx + 138, hy + 66, 34, 20, PINK, alpha=0.55)
    # eyes: big, glossy, pupils slid hard to HIS left (our right),
    # away from the wreckage, brows raised in wounded innocence
    for sx in (-1, 1):
        ex = cx + sx * 84
        ellipse_o(ex, hy - 42, 40, 46, WHITE, ow=5)
        circle(ex + 20, hy - 52, 21, (38, 28, 24))
        circle(ex + 27, hy - 60, 7, WHITE)
        circle(ex + 13, hy - 43, 3.5, WHITE)
        # upper lid line, half-lowered for maximum smug
        arc(ex, hy - 48, 42, 44, 195, 345, 7, INK, steps=24)
        # raised brow
        curve((ex - 44, hy - 118), (ex, hy - 140), (ex + 46, hy - 122),
              9, GOLD_DD)
    # a single bead of sweat: the only crack in the story
    polygon([(cx + 238, hy - 110), (cx + 258, hy - 68), (cx + 238, hy - 52),
             (cx + 218, hy - 68)], (140, 200, 235))
    polyline([(cx + 238, hy - 110), (cx + 258, hy - 68), (cx + 238, hy - 52),
              (cx + 218, hy - 68), (cx + 238, hy - 110)], 4, (90, 150, 200))
    # fluff worn as a wig and a beard: evidence, worn proudly
    puff(cx - 104, hy - 176, 38)
    puff(cx + 2, hy - 198, 44)
    puff(cx + 108, hy - 170, 36)
    puff(cx - 128, hy + 128, 30)
    puff(cx + 132, hy + 122, 28)
    curve((cx + 58, hy + 104), (cx + 84, hy + 132), (cx + 74, hy + 158),
          7, FLUFF)
    curve((cx + 58, hy + 104), (cx + 84, hy + 132), (cx + 74, hy + 158),
          2.5, FLUFF_LINE)
    # innocent sparkles
    star(cx - 248, hy - 128, 26, (246, 196, 92))
    star(cx + 252, hy - 170, 20, (246, 196, 92))
    star(cx - 262, hy + 30, 17, (246, 196, 92))


def foreground():
    # paw-print trail in the fluff, leading straight from the sofa to him
    paw_print(150, 856, 0.85, (120, 72, 40), alpha=0.5)
    paw_print(112, 906, 0.85, (120, 72, 40), alpha=0.5)
    paw_print(884, 856, 0.85, (120, 72, 40), alpha=0.5)
    fluff_pile(182, 962, 320, rows=2)
    fluff_pile(850, 962, 320, rows=2)
    fluff_pile(512, 1012, 460, rows=1)
    # one heroic puff balanced on the left paw
    puff(352, 918, 30)
    # stray feathers of stuffing drifting down
    for x, y in ((300, 250), (742, 218), (880, 540), (150, 540)):
        arc(x, y, 20, 9, 10, 170, 5, FLUFF_LINE, steps=14)
        arc(x, y + 8, 20, 9, 190, 350, 5, FLUFF, steps=14)


def speech_bubble():
    # tail first so the bubble body overlaps its base
    polygon([(452, 168), (404, 252), (512, 178)], WHITE)
    polyline([(452, 168), (404, 252)], 6, INK)
    polyline([(404, 252), (512, 178)], 6, INK)
    ellipse_o(512, 102, 368, 90, WHITE, ow=7)
    draw_text("I HAVE NEVER SEEN", 512, 46, 44, INK, w=7.5)
    draw_text("THAT CUSHION.", 512, 104, 44, INK, w=7.5)


def render():
    background()
    wall_decor()
    sofa()
    floating_fluff()
    dog()
    foreground()
    speech_bubble()


# ------------------------------------------------------------------- output
def downsample():
    out = bytearray(W * H * 3)
    src = canvas
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = r0 + CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] +
                          src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] +
                          src[i1 + 2] + src[i1 + 5]) >> 2
            o += 3
    return out


def png_bytes(pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    render()
    data = png_bytes(downsample())
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print("wrote", path, len(data), "bytes")


if __name__ == "__main__":
    main()
