#!/usr/bin/env python3
"""Sleepy owl barista pouring a hilariously crooked latte heart.

Pure-stdlib rasterizer: shapes are drawn at 2x and box-downsampled to a
1024x1024 PNG written to /output/entry.png (or argv[1] for local trials).
"""
import hashlib
import math
import os
import random
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024
CW = W * S
buf = bytearray(CW * CW * 3)


def hx(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


def px(x, y, col, a=1.0):
    if 0 <= x < CW and 0 <= y < CW:
        i = (y * CW + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            b = 1.0 - a
            buf[i] = int(buf[i] * b + col[0] * a)
            buf[i + 1] = int(buf[i + 1] * b + col[1] * a)
            buf[i + 2] = int(buf[i + 2] * b + col[2] * a)


def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0):
    if rot:  # few, small: bbox test is fine
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        r = max(rx, ry) + 2
        cs, sn = math.cos(rot), math.sin(rot)
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cs + dy * sn) / rx
                v = (-dx * sn + dy * cs) / ry
                if u * u + v * v <= 1.0:
                    px(x, y, col, a)
        return
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        span = rx * math.sqrt(max(0.0, 1.0 - t * t))
        x0, x1 = max(0, int(cx - span)), min(CW - 1, int(cx + span))
        if a >= 1.0 and 0 <= y < CW:
            i = (y * CW + x0) * 3
            buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
        else:
            for x in range(x0, x1 + 1):
                px(x, y, col, a)


def ring(cx, cy, rx, ry, w, col, a=1.0, a0=0.0, a1=6.2832, rot=0.0):
    steps = max(12, int((a1 - a0) * max(rx, ry) / 6))
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        x, y = rx * math.cos(t), ry * math.sin(t)
        cs, sn = math.cos(rot), math.sin(rot)
        pts.append((cx + x * cs - y * sn, cy + x * sn + y * cs))
    for p, q in zip(pts, pts[1:]):
        capsule(p[0], p[1], q[0], q[1], w, col, a)


def poly(points, col, a=1.0):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                px(x, y, col, a)


def capsule(x1, y1, x2, y2, w, col, a=1.0):
    x1, y1, x2, y2, w = x1 * S, y1 * S, x2 * S, y2 * S, w * S
    r = w / 2
    dx, dy = x2 - x1, y2 - y1
    ln = dx * dx + dy * dy or 1.0
    for y in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        for x in range(int(min(x1, x2) - r), int(max(x1, x2) + r) + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ln))
            ex, ey = x1 + t * dx - x, y1 + t * dy - y
            if ex * ex + ey * ey <= r * r:
                px(x, y, col, a)


def curve(points, w, col, a=1.0, taper=1.0):
    """Quadratic-ish smooth stroke through points (Catmull-Rom)."""
    pts = [points[0]] + list(points) + [points[-1]]
    segs = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for j in range(16):
            t = j / 16
            segs.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                for k in (0, 1)))
    segs.append(points[-1])
    n = len(segs) - 1
    for i in range(n):
        f = 1.0 - (1.0 - taper) * i / max(n - 1, 1)
        capsule(*segs[i], *segs[i + 1], w * f, col, a)


def rrect(x, y, w, h, r, col, a=1.0):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                    (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col, a)


def heart(cx, cy, size, col, a=1.0, crook=0.0, rot=0.0, squash=1.0):
    pts = []
    for i in range(72):
        t = i / 72 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        if crook:  # one lobe swells, the other shrinks: the gag
            x *= (1.0 + crook) if x < 0 else (1.0 - crook * 0.85)
            y += crook * 4 if x > 0 else 0
        x, y = x * size / 16, -y * size / 16 * squash
        cs, sn = math.cos(rot), math.sin(rot)
        pts.append((cx + x * cs - y * sn, cy + x * sn + y * cs))
    poly(pts, col, a)


# tiny stroke font, 4x6 grid, only the glyphs the chalkboard needs
FONT = {
    "f": [[(3, 0), (2, 0), (2, 6)], [(1, 2), (3, 2)]],
    "i": [[(2, 2), (2, 6)], [(2, 0), (2, 0.4)]],
    "r": [[(1, 6), (1, 2)], [(1, 3), (2.5, 2), (3.5, 3)]],
    "s": [[(3.5, 2.8), (2, 2), (1, 3), (2, 4), (3.5, 4.6), (2, 6), (0.5, 5.2)]],
    "t": [[(2, 0.5), (2, 5.5), (3, 6)], [(0.5, 2), (3.5, 2)]],
    "h": [[(1, 0), (1, 6)], [(1, 3.4), (2.4, 2), (3.5, 3), (3.5, 6)]],
    "z": [[(0.5, 0), (3.5, 0), (0.5, 4), (3.5, 4)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
}


def text(s, x, y, size, col, w=4, a=0.92):
    for ch in s:
        for stroke in FONT.get(ch, []):
            for p, q in zip(stroke, stroke[1:]):
                capsule(x + p[0] * size / 4, y + p[1] * size / 6,
                        x + q[0] * size / 4, y + q[1] * size / 6, w, col, a)
        x += size * 1.18


def draw():
    cream, peach = hx("#f6dfba"), hx("#eebd8f")
    # wall gradient
    for y in range(CW):
        t = y / CW
        col = tuple(int(cream[i] + (peach[i] - cream[i]) * t) for i in range(3))
        row = bytes(col) * CW
        buf[y * CW * 3:(y + 1) * CW * 3] = row
    # morning window, arched, left
    rrect(64, 120, 300, 470, 140, hx("#8a5a3b"))
    rrect(84, 140, 260, 430, 120, hx("#ffd9a0"))
    ellipse(250, 300, 150, 190, hx("#ffe9bd"), 0.8)
    ellipse(268, 268, 62, 62, hx("#ffb84d"))
    ellipse(268, 268, 84, 84, hx("#ffcf7d"), 0.35)
    capsule(214, 150, 214, 560, 12, hx("#8a5a3b"))
    capsule(90, 360, 338, 360, 12, hx("#8a5a3b"))
    for bx, by in ((140, 470), (300, 500), (170, 520)):  # sill plants
        ellipse(bx, by, 34, 22, hx("#6d9c59"))
        ellipse(bx - 22, by + 8, 24, 16, hx("#87b06d"))
    poly([(112, 540), (196, 540), (184, 592), (124, 592)], hx("#c96f4a"))
    # hanging lamp
    capsule(560, 0, 560, 92, 6, hx("#6b4632"))
    poly([(500, 150), (620, 150), (584, 88), (536, 88)], hx("#3f7d74"))
    ellipse(560, 158, 34, 16, hx("#ffe6a8"))
    ellipse(560, 210, 150, 90, hx("#ffdf9e"), 0.16)
    # chalkboard: the story in two words
    rrect(692, 84, 268, 196, 18, hx("#7a4e30"))
    rrect(706, 98, 240, 168, 12, hx("#33544c"))
    text("first", 742, 118, 34, hx("#fdf6e3"))
    text("shift", 742, 172, 34, hx("#fdf6e3"))
    heart(905, 232, 26, hx("#f6dfba"), crook=0.45, rot=-0.25)
    # counter
    poly([(0, 782), (1024, 782), (1024, 1024), (0, 1024)], hx("#9a653f"))
    poly([(0, 782), (1024, 782), (1024, 822), (0, 822)], hx("#b57e50"))
    for i, yy in enumerate((862, 916, 970)):
        capsule(0, yy, 1024, yy + (6 if i % 2 else -4), 5, hx("#7e5130"), 0.55)
    ellipse(430, 806, 250, 34, hx("#5e3a22"), 0.35)   # owl shadow
    ellipse(792, 958, 215, 30, hx("#5e3a22"), 0.4)    # mug shadow

    # ---------------- the owl ----------------
    brown, dark = hx("#8a5a38"), hx("#6e452a")
    # ear tufts, ruffled: three spikes each side, uneven on purpose
    poly([(300, 300), (268, 196), (338, 252), (330, 176), (392, 244),
          (420, 300)], brown)
    poly([(560, 300), (596, 214), (528, 254), (548, 190), (478, 246),
          (452, 300)], brown)
    ellipse(432, 556, 218, 262, brown)                       # body
    ellipse(432, 700, 150, 150, hx("#a5713f"), 0.5)
    # face disc, heart-shaped pair of lobes
    ellipse(362, 408, 112, 118, hx("#f3dfbc"))
    ellipse(502, 408, 112, 118, hx("#f3dfbc"))
    ellipse(432, 486, 104, 84, hx("#f3dfbc"))
    # ruffled cheek feathers
    for cx, cy, r in ((286, 470, 26), (300, 528, 22), (578, 470, 26),
                      (564, 528, 22), (330, 286, 20), (536, 282, 18)):
        ring(cx, cy, r, r * 0.7, 7, dark, 0.5, 0.3, 2.9)
    # open eye (left): wide awake, barely
    ellipse(362, 412, 40, 46, hx("#2b1c12"))
    ellipse(376, 394, 13, 13, hx("#ffffff"))
    ellipse(350, 428, 6, 6, hx("#ffffff"), 0.8)
    ring(362, 412, 48, 54, 6, dark, 0.65, 3.4, 6.0)
    # half-shut eye (right): lid droops over most of it
    ellipse(502, 412, 40, 46, hx("#2b1c12"))
    ellipse(514, 428, 9, 9, hx("#ffffff"), 0.9)
    ellipse(502, 390, 52, 40, hx("#eed3a8"))                 # heavy lid
    curve([(452, 414), (482, 430), (522, 430), (552, 412)], 9, dark)
    for lx in (470, 502, 534):                               # lashes
        capsule(lx, 428, lx - 4, 444, 6, dark)
    # beak + blush
    poly([(408, 462), (456, 462), (432, 494)], hx("#e8873a"))
    ellipse(300, 492, 34, 18, hx("#f0a184"), 0.75)
    ellipse(566, 492, 34, 18, hx("#f0a184"), 0.75)
    # sleepy Zzz drifting up
    text("Z", 596, 252, 40, hx("#7a6a9c"), 7, 0.95)
    text("z", 642, 208, 28, hx("#7a6a9c"), 6, 0.8)
    text("z", 666, 174, 19, hx("#7a6a9c"), 5, 0.6)
    # apron: sage bib, straps, pocket, crooked-heart pin
    capsule(340, 520, 392, 600, 20, hx("#4d7a6a"))
    capsule(524, 520, 472, 600, 20, hx("#4d7a6a"))
    poly([(336, 596), (528, 596), (566, 824), (298, 824)], hx("#5d8f7b"))
    poly([(336, 596), (528, 596), (540, 668), (324, 668)], hx("#6fa38c"))
    rrect(382, 712, 100, 78, 14, hx("#4d7a6a"))
    capsule(382, 736, 482, 736, 6, hx("#fdf6e3"), 0.7)
    heart(488, 640, 24, hx("#e8873a"), crook=0.5, rot=-0.3)
    for sx in (352, 512):
        ellipse(sx, 612, 9, 9, hx("#fdf6e3"))
    # chest scallops peeking over the bib
    for cx in (372, 432, 492):
        ring(cx, 572, 30, 20, 7, hx("#f3dfbc"), 0.85, 0.2, 3.0)
    # left wing resting on the counter, right wing reaching out
    ellipse(252, 668, 62, 128, dark, 1.0, 0.35)
    for i in range(3):
        ring(238 + i * 16, 700 + i * 30, 26, 16, 6, brown, 0.8, 0.2, 3.0)
    curve([(576, 606), (648, 556), (700, 502)], 74, dark)
    curve([(576, 606), (648, 556), (700, 502)], 52, brown)
    # feet on the counter
    for fx in (352, 500):
        for toe in (-26, 0, 26):
            capsule(fx + toe, 812, fx + toe * 1.5, 840, 15, hx("#e8873a"))

    # ---------------- pitcher + milk stream ----------------
    # tilted steel jug, spout low toward the mug
    ring(668, 494, 32, 42, 13, hx("#8d97a1"), 1.0, 1.4, 4.9)    # handle
    poly([(688, 438), (786, 470), (770, 566), (676, 548)], hx("#c8ccd2"))
    poly([(688, 438), (786, 470), (780, 506), (682, 486)], hx("#e6eaef"))
    poly([(780, 466), (828, 498), (782, 524)], hx("#aeb6bf"))   # spout
    capsule(688, 438, 676, 548, 7, hx("#8d97a1"))
    capsule(676, 548, 770, 566, 7, hx("#8d97a1"))
    ellipse(734, 453, 46, 14, hx("#fdf6e3"), 1.0, 0.30)         # milk surface
    ellipse(712, 520, 18, 32, hx("#ffffff"), 0.45, 0.2)         # shine
    # wing tips gripping the handle
    ellipse(672, 524, 26, 18, dark, 1.0, -0.5)
    ellipse(686, 552, 22, 15, dark, 1.0, -0.4)
    # the pour: one careful, wobbling stream
    curve([(818, 508), (826, 566), (812, 624), (800, 676)], 17,
          hx("#fffaf0"), 1.0, taper=0.45)
    curve([(818, 508), (826, 566), (812, 624), (800, 676)], 7,
          hx("#ffffff"), 1.0, taper=0.4)
    for dx, dy, r in ((842, 560, 7), (788, 600, 6), (836, 636, 5)):
        ellipse(dx, dy, r, r * 1.4, hx("#fffaf0"))

    # ---------------- the mug, hero-sized ----------------
    ellipse(792, 952, 196, 34, hx("#e8dcc4"))                    # saucer
    ellipse(792, 944, 150, 24, hx("#d8c8a8"))
    ring(946, 820, 48, 84, 28, hx("#2f6f6a"))                    # handle
    poly([(622, 700), (962, 700), (938, 934), (646, 934)], hx("#35827b"))
    poly([(622, 700), (700, 700), (686, 934), (646, 934)], hx("#43938a"))
    ellipse(792, 700, 172, 56, hx("#f3ead6"))                    # rim
    ellipse(792, 700, 152, 45, hx("#5a3620"))                    # coffee
    ellipse(792, 700, 152, 45, hx("#6e452a"), 0.35)
    # THE crooked heart: one fat lobe, one shy lobe, leaning hard,
    # squashed flat onto the coffee surface so it reads as latte art
    heart(842, 707, 110, hx("#d9b078"), crook=0.55, rot=-0.16, squash=0.48)
    heart(842, 701, 110, hx("#fdf3dd"), crook=0.55, rot=-0.16, squash=0.48)
    ellipse(724, 684, 24, 9, hx("#ffffff"), 0.85, -0.2)          # foam shine
    for dx, dy, r in ((668, 716, 9), (900, 690, 7), (876, 724, 6),
                      (700, 668, 6)):
        ellipse(dx, dy, r, r * 0.55, hx("#fdf3dd"), 0.9)         # stray foam
    # one steam curl, clear of the pour
    curve([(918, 640), (944, 590), (916, 540), (938, 494)], 11,
          hx("#ffffff"), 0.45)
    # croissant on a plate, beans scattered: cafe, but uncluttered
    ellipse(150, 900, 108, 26, hx("#e8dcc4"))
    ellipse(150, 856, 76, 42, hx("#d99a4e"))
    for cx in (104, 150, 196):
        ring(cx, 856, 26, 40, 8, hx("#b57a34"), 0.8, 1.2, 5.1)
    rng = random.Random(7)
    for _ in range(15):
        bx, by = rng.uniform(280, 600), rng.uniform(850, 990)
        ellipse(bx, by, 11, 8, hx("#5a3620"), 0.85, rng.uniform(0, 3))
        capsule(bx - 7, by, bx + 7, by, 3, hx("#3c2414"), 0.8)
    # warm corners, cheap vignette
    for cx, cy in ((0, 0), (1024, 0), (0, 1024), (1024, 1024)):
        ellipse(cx, cy, 560, 560, hx("#7a4a26"), 0.05)


def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        top, bot = (2 * y) * CW * 3, (2 * y + 1) * CW * 3
        for x in range(W):
            i = top + 2 * x * 3
            j = bot + 2 * x * 3
            for k in range(3):
                raw.append((buf[i + k] + buf[i + 3 + k]
                            + buf[j + k] + buf[j + 3 + k] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


EXPECTED_BYTES = 63584
EXPECTED_SHA256 = "27570d917d68d85b46aedc7f78773017a21056c35ba8ec627f0697d13c039e50"


def main():
    draw()
    data = png_bytes()
    assert len(data) == EXPECTED_BYTES, len(data)
    assert hashlib.sha256(data).hexdigest() == EXPECTED_SHA256
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(out, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
