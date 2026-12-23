#!/usr/bin/env python3
"""Shiba barista sprint: he is timing himself while pouring his own face.

One clear joke, drawn procedurally with only the standard library: a focused
Shiba in a barista apron and a red sprint headband holds a stopwatch in one
paw and a milk pitcher in the other, and the latte art forming in the big
ceramic cup is a tiny portrait of his own face. Rendered at 2x and averaged
down to a 1024x1024 PNG written to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2            # supersampling factor
W = H = 1024
INK = (74, 44, 26)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self):
        self.w = self.h = W * S
        self.px = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, col):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, col)

    def vgrad(self, y0, y1, top, bot):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, y1 - y0)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(yy, 0, self.w - 1, col)

    def ell(self, cx, cy, rx, ry, col):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            t = ((yy / S) - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, (cx - dx) * S, (cx + dx) * S, col)

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * S, xs[i + 1] * S, col)

    def stamp(self, x, y, r, col):
        self.ell(x, y, r, r, col)

    def line(self, pts, w, col, taper=1.0):
        n = len(pts) - 1
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[i + 1]
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S / 2))
            for k in range(steps + 1):
                t = k / steps
                r = (w / 2) * (1 - (1 - taper) * ((i + t) / n))
                self.stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col)

    def bez(self, p0, p1, p2, p3, w, col, taper=1.0):
        pts = []
        for k in range(41):
            t = k / 40; u = 1 - t
            pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                        u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
        self.line(pts, w, col, taper)

    def outline_ell(self, cx, cy, rx, ry, w, col=INK, a0=0, a1=360):
        pts = []
        steps = 90
        for k in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * k / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, w, col)

    def outline_poly(self, pts, w, col=INK):
        self.line(pts + [pts[0]], w, col)

    def rrect(self, x, y, w, h, r, col):
        self.rect(x + r, y, w - 2 * r, h, col)
        self.rect(x, y + r, w, h - 2 * r, col)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ell(cx, cy, r, r, col)

    def save(self, path):
        # average the 2x2 blocks down to 1024x1024, then encode a PNG by hand
        raw = bytearray()
        for y in range(H):
            raw.append(0)
            for x in range(W):
                acc = [0, 0, 0]
                for dy in (0, 1):
                    base = ((2 * y + dy) * self.w + 2 * x) * 3
                    for dx in (0, 1):
                        i = base + dx * 3
                        acc[0] += self.px[i]; acc[1] += self.px[i + 1]; acc[2] += self.px[i + 2]
                raw += bytes((acc[0] // 4, acc[1] // 4, acc[2] // 4))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


def bean(cv, cx, cy, r, ang, col):
    pts = []
    for k in range(25):
        a = 2 * math.pi * k / 24
        x, y = r * 0.72 * math.cos(a), r * math.sin(a)
        pts.append((cx + x * math.cos(ang) - y * math.sin(ang),
                    cy + x * math.sin(ang) + y * math.cos(ang)))
    cv.poly(pts, col)
    cv.bez((cx - r * 0.5 * math.sin(ang), cy + r * 0.5 * math.cos(ang)),
           (cx + r * 0.35 * math.cos(ang), cy + r * 0.1 * math.sin(ang)),
           (cx - r * 0.35 * math.cos(ang), cy - r * 0.1 * math.sin(ang)),
           (cx + r * 0.5 * math.sin(ang), cy - r * 0.5 * math.cos(ang)),
           max(2.5, r * 0.16), C("4a2c1a"))


def draw():
    cv = Canvas()
    cream, paper = C("fff3dd"), C("f7e3c2")
    teal, teal_d, red, red_d = C("1f7a72"), C("155e57"), C("d6453d"), C("b2332e")
    orange, orange_d, fur = C("e08a3c"), C("c56f2a"), C("fff1dc")
    steel, steel_d, coffee = C("cfd8dc"), C("93a5ad"), C("6b3a22")

    # ---- cafe wall, window, menu board, lamps ------------------------------
    cv.vgrad(0, 800, C("f9e8c9"), C("eec39a"))
    cv.rect(0, 640, 1024, 170, C("2a8a80"))            # tiled lower wall
    for x in range(0, 1024, 86):
        cv.rect(x, 640, 4, 170, C("20746b"))
    cv.rect(0, 636, 1024, 8, C("155e57"))
    # arched window with morning sun, left
    cv.rrect(56, 84, 252, 430, 110, C("8a5a34"))
    cv.rrect(72, 100, 220, 398, 96, C("bfe3ea"))
    cv.ell(150, 205, 52, 52, C("ffd76e"))
    cv.ell(238, 300, 66, 26, C("ffffff")); cv.ell(150, 392, 62, 24, C("eaf6f8"))
    cv.rect(176, 100, 10, 398, C("8a5a34")); cv.rect(72, 292, 220, 10, C("8a5a34"))
    for i in range(5):                                  # striped awning
        cv.poly([(52 + i * 52, 84), (104 + i * 52, 84), (96 + i * 52, 132), (60 + i * 52, 132)],
                red if i % 2 == 0 else cream)
    # chalk menu board, right: doodles only, no words
    cv.rrect(762, 74, 216, 268, 14, C("8a5a34"))
    cv.rrect(776, 88, 188, 240, 10, C("33413f"))
    cv.outline_ell(870, 168, 42, 16, 5, cream)
    cv.poly([(830, 168), (910, 168), (900, 212), (840, 212)], cream)
    cv.bez((852, 138), (842, 120), (862, 112), (852, 94), 5, cream)
    cv.bez((884, 138), (874, 120), (894, 112), (884, 94), 5, cream)
    for i, wd in enumerate((128, 96, 140, 78)):
        cv.line([(806, 248 + i * 22), (806 + wd, 248 + i * 22)], 6, C("cfe0da"))
    bean(cv, 928, 300, 15, 0.6, cream)
    # hanging lamps
    for lx in (420, 650):
        cv.line([(lx, 0), (lx, 66)], 5, INK)
        cv.poly([(lx - 46, 112), (lx + 46, 112), (lx + 20, 64), (lx - 20, 64)], teal_d)
        cv.ell(lx, 120, 17, 17, C("ffd76e"))
    # shelf of cups behind the cup, right
    cv.rect(700, 470, 300, 12, C("8a5a34"))
    for i, col in enumerate((red, teal, C("e8a13c"))):
        x = 730 + i * 88
        cv.poly([(x, 428), (x + 54, 428), (x + 46, 470), (x + 8, 470)], col)
        cv.outline_ell(x + 62, 448, 14, 15, 7, col, -80, 80)

    # ---- counter ------------------------------------------------------------
    cv.rect(0, 800, 1024, 224, C("9c683c"))
    cv.rect(0, 800, 1024, 20, C("b57f4a"))
    for y in (856, 916, 972):
        cv.line([(0, y), (1024, y)], 4, C("85552f"))

    # ---- Shiba body: shirt, apron, neckerchief -----------------------------
    cv.poly([(292, 600), (588, 600), (640, 830), (240, 830)], cream)          # shirt
    cv.poly([(330, 586), (550, 586), (596, 830), (284, 830)], teal)           # apron
    cv.outline_poly([(330, 586), (550, 586), (596, 830), (284, 830)], 6)
    cv.line([(352, 600), (392, 540)], 16, teal_d); cv.line([(528, 600), (488, 540)], 16, teal_d)
    cv.rrect(392, 700, 96, 78, 10, teal_d)                                     # pocket
    bean(cv, 440, 738, 24, 0.5, cream)
    cv.rrect(492, 622, 62, 34, 8, cream)                                       # name tag
    cv.ell(523, 639, 11, 9, orange)
    for dx, dy in ((-14, -9), (0, -14), (14, -9)):
        cv.ell(523 + dx, 639 + dy, 5, 6, orange)
    cv.poly([(372, 536), (508, 536), (440, 648)], red)                         # neckerchief
    cv.ell(440, 548, 20, 16, red_d)

    # ---- ears and head -------------------------------------------------------
    for pts, inner in (((258, 300), (292, 96), (428, 196)), ((278, 268), (306, 142), (392, 202))), \
                      (((462, 190), (596, 88), (630, 292)), ((500, 196), (580, 132), (606, 262))):
        cv.poly(list(pts), orange); cv.outline_poly(list(pts), 7)
        cv.poly(list(inner), C("f2b8a0"))
    cv.ell(440, 382, 222, 200, orange)
    cv.ell(560, 420, 118, 158, orange_d)                                       # shaded side
    cv.ell(428, 374, 214, 196, orange)
    cv.outline_ell(440, 382, 222, 200, 7)
    # cream cheeks and muzzle, cheek fur tufts
    for pts in ([(244, 438), (306, 458), (262, 496), (322, 512), (288, 550), (366, 542)],
                [(636, 438), (574, 458), (618, 496), (558, 512), (592, 550), (514, 542)]):
        cv.poly(pts, fur)
    cv.ell(440, 486, 138, 96, fur)
    cv.ell(338, 452, 62, 52, fur); cv.ell(542, 452, 62, 52, fur)
    # sprint headband with fluttering tails
    cv.poly([(612, 238), (724, 196), (700, 252), (620, 282)], red)
    cv.poly([(618, 282), (716, 292), (676, 332), (612, 316)], red_d)
    cv.poly([(238, 262), (300, 196), (580, 196), (646, 262), (630, 312), (566, 252),
             (316, 252), (252, 312)], red)
    cv.outline_poly([(238, 262), (300, 196), (580, 196), (646, 262), (630, 312),
                     (566, 252), (316, 252), (252, 312)], 6)
    bean(cv, 440, 226, 21, 0.4, cream)
    # focused face: brows down, eyes locked down-right on the cup
    cv.line([(316, 348), (392, 372)], 13, INK)
    cv.line([(564, 348), (488, 372)], 13, INK)
    for ex in (362, 518):
        cv.ell(ex, 404, 27, 32, C("2b1a10"))
        cv.ell(ex + 10, 416, 9, 11, C("ffffff"))
        cv.ell(ex - 8, 390, 6, 7, C("ffffff"))
    for ex in (362, 518):                                                      # lids lowered in focus
        cv.poly([(ex - 30, 392), (ex + 30, 392), (ex + 22, 372), (ex - 22, 372)], orange)
        cv.line([(ex - 30, 392), (ex + 30, 392)], 6, INK)
    cv.ell(440, 472, 34, 24, C("2b1a10"))                                      # nose
    cv.ell(428, 462, 11, 7, C("7a5a48"))
    cv.bez((440, 496), (440, 518), (408, 526), (388, 512), 7, INK)             # mouth
    cv.bez((440, 496), (446, 520), (478, 526), (496, 510), 7, INK)
    cv.ell(500, 530, 20, 26, C("f28ba8"))                                      # tongue tip of effort
    cv.line([(500, 512), (500, 544)], 4, C("d96a8a"))
    for sx in (300, 580):                                                      # whisker dots
        for dx, dy in ((0, 0), (26, 10), (6, 24)):
            cv.ell(sx + dx * (1 if sx < 440 else -1), 478 + dy, 4, 4, C("c9a582"))
    # sweat drop flying off: he is racing the clock
    cv.poly([(668, 330), (694, 386), (642, 386)], C("7ec8e3"))
    cv.ell(668, 386, 27, 27, C("7ec8e3")); cv.ell(658, 378, 8, 11, C("dff3fb"))
    for i in range(3):
        cv.line([(676 + i * 8, 300 - i * 26), (716 + i * 8, 288 - i * 26)], 7, teal)

    # ---- left paw + stopwatch ------------------------------------------------
    cv.line([(322, 646), (238, 676)], 74, cream)
    cv.line([(322, 646), (238, 676)], 74, cream)
    cv.line([(272, 664), (246, 672)], 80, teal)
    cv.ell(222, 682, 46, 42, orange); cv.outline_ell(222, 682, 46, 42, 6)
    cv.rect(196, 596, 52, 20, red_d)                                           # watch button
    cv.ell(222, 682, 62, 62, red); cv.outline_ell(222, 682, 62, 62, 6)
    cv.ell(222, 682, 50, 50, C("ffffff"))
    for k in range(12):
        a = 2 * math.pi * k / 12
        cv.line([(222 + 40 * math.cos(a), 682 + 40 * math.sin(a)),
                 (222 + 47 * math.cos(a), 682 + 47 * math.sin(a))], 4, INK)
    cv.line([(222, 682), (222 + 34 * math.cos(-1.15), 682 + 34 * math.sin(-1.15))], 7, red)
    cv.ell(222, 682, 7, 7, INK)
    for dx in (-30, 0, 30):                                                    # toes gripping
        cv.ell(222 + dx, 736, 15, 13, orange); cv.outline_ell(222 + dx, 736, 15, 13, 4)

    # ---- right arm, pitcher, milk stream ------------------------------------
    cv.line([(574, 636), (668, 584)], 76, cream)
    cv.outline_ell(668, 584, 40, 40, 1, cream)  # keep arm edge soft
    pitcher = [(636, 496), (736, 466), (812, 532), (772, 560), (762, 634), (662, 642), (628, 564)]
    cv.poly(pitcher, steel); cv.outline_poly(pitcher, 7)
    cv.poly([(664, 640), (764, 632), (748, 560), (676, 566)], steel_d)         # shaded belly
    cv.ell(688, 484, 58, 20, C("e8f0f2"))                                      # milk surface
    cv.outline_ell(688, 484, 58, 20, 5)
    cv.bez((640, 520), (584, 540), (592, 616), (652, 622), 15, steel_d)        # handle
    cv.ell(664, 596, 42, 38, orange); cv.outline_ell(664, 596, 42, 38, 6)      # paw on pitcher
    for dx in (-24, 2, 28):
        cv.ell(664 + dx, 630, 14, 12, orange); cv.outline_ell(664 + dx, 630, 14, 12, 4)

    # ---- the big ceramic cup and the self-portrait latte art -----------------
    cv.ell(748, 934, 218, 40, C("e8dcc8")); cv.outline_ell(748, 934, 218, 40, 6)
    cv.ell(748, 926, 168, 28, C("f6ecd9"))
    cv.outline_ell(928, 812, 58, 66, 26, teal, -72, 72)                        # handle
    cv.outline_ell(928, 812, 58, 66, 6, INK, -72, 72)
    cup = [(566, 724), (930, 724), (892, 908), (604, 908)]
    cv.poly(cup, teal); cv.outline_poly(cup, 7)
    cv.poly([(800, 724), (930, 724), (892, 908), (812, 908)], teal_d)          # cup shading
    cv.line([(600, 872), (896, 872)], 10, cream)                               # painted stripe
    bean(cv, 748, 828, 27, 0.5, cream)
    cv.ell(748, 724, 182, 62, coffee)                                          # coffee surface
    cv.outline_ell(748, 724, 182, 62, 7)
    cv.ell(748, 724, 160, 50, C("7d4a2a"))
    # latte art: his own face, in foam
    for pts in ([(688, 700), (700, 668), (730, 692)], [(766, 692), (796, 668), (808, 700)]):
        cv.poly(pts, cream)
    cv.ell(748, 716, 66, 36, cream)
    cv.ell(748, 730, 34, 18, C("fffaf0"))
    cv.poly([(690, 704), (806, 704), (800, 690), (696, 690)], red)
    cv.ell(724, 712, 6, 7, coffee); cv.ell(772, 712, 6, 7, coffee)
    cv.ell(748, 726, 10, 6, coffee)
    cv.bez((748, 732), (740, 740), (730, 740), (724, 734), 4, coffee)
    cv.bez((748, 732), (756, 740), (766, 740), (772, 734), 4, coffee)
    for i in range(3):                                                          # rosetta leaves
        cv.ell(640 - i * 4, 706 + i * 16, 26 - i * 4, 9, cream)
        cv.ell(856 + i * 4, 706 + i * 16, 26 - i * 4, 9, cream)
    # milk stream drawn last so it visibly lands on the foam portrait
    cv.bez((808, 542), (800, 626), (770, 682), (758, 712), 17, C("e8d9bd"), taper=0.45)
    cv.bez((804, 542), (796, 626), (766, 682), (756, 712), 13, C("fffaf0"), taper=0.45)
    cv.ell(758, 714, 14, 6, C("fffaf0"))                                       # where the stream lands
    # steam curls
    cv.bez((612, 668), (592, 630), (628, 604), (606, 564), 8, C("f3e6cf"))

    # ---- counter dressing ------------------------------------------------------
    for bx, by, ang in ((120, 884, 0.4), (176, 916, 1.2), (420, 946, 0.8), (512, 918, 1.9), (96, 946, 2.4)):
        bean(cv, bx, by, 21, ang, C("5a3a22"))
    cv.poly([(452, 830), (516, 830), (504, 892), (464, 892)], red)             # spare cup
    cv.outline_ell(484, 830, 32, 10, 5)
    cv.ell(484, 830, 32, 10, coffee)
    return cv


if __name__ == "__main__":
    n = draw().save("/output/entry.png")
    print("wrote /output/entry.png", n, "bytes")
