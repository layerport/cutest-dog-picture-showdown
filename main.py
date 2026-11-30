#!/usr/bin/env python3
"""Cutest Dog Picture Showdown -- procedural golden puppy portrait.

Draws a single cute golden puppy (big head, floppy ears, huge glossy eyes,
flower crown) on a warm glowing background, using only the Python standard
library.  Writes /output/entry.png (1024x1024, deterministic).

No randomness, no network, no files read at runtime: every pixel comes from
the vector/shape code below.  A tiny hand-written PNG encoder (zlib +
struct) turns the RGB buffer into a PNG.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---- palette ---------------------------------------------------------------
CREAM_BG_TOP = (253, 235, 215)
CREAM_BG_BOT = (249, 214, 168)
GLOW = (255, 214, 160)
FUR_DARK = (201, 138, 61)      # ear / outline gold-brown
FUR = (242, 192, 120)          # main golden fur
FUR_LIGHT = (248, 211, 150)    # forehead / chest light gold
MUZZLE = (251, 238, 211)       # cream muzzle and chest
NOSE = (58, 42, 34)            # dark brown nose / mouth
EYE = (43, 29, 22)             # near-black glossy eye
WHITE = (255, 255, 255)
BLUSH = (244, 150, 150)
PINK = (247, 168, 184)
LILAC = (196, 168, 220)
LEAF = (139, 178, 120)
YELLOW = (252, 209, 92)
SHADOW = (120, 70, 30)

# ---- pixel buffer ----------------------------------------------------------
buf = bytearray(W * H * 3)


def _row_bytes(rgb):
    return bytes(rgb) * 1


def fill_row(y, x0, x1, rgb):
    """Opaque horizontal run on row y, clipped to the canvas."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    buf[base:base + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def blend_px(x, y, rgb, alpha):
    """Blend one pixel towards rgb by alpha (0..1)."""
    if x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    buf[i] = int(buf[i] * inv + rgb[0] * alpha + 0.5)
    buf[i + 1] = int(buf[i + 1] * inv + rgb[1] * alpha + 0.5)
    buf[i + 2] = int(buf[i + 2] * inv + rgb[2] * alpha + 0.5)


def fill_ellipse(cx, cy, rx, ry, rgb, alpha=1.0):
    """Filled ellipse with a 1px soft edge.  Opaque path uses fast row fills."""
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(H - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        xl = cx - dx
        xr = cx + dx
        if alpha >= 1.0:
            # solid interior, soft fractional edge pixels
            fill_row(y, int(math.ceil(xl + 0.5)), int(math.floor(xr - 0.5)), rgb)
            for x, frac in ((int(math.floor(xl)), xl - math.floor(xl)),
                            (int(math.ceil(xr)), math.ceil(xr) - xr)):
                if 0 <= x < W:
                    blend_px(x, y, rgb, 1.0 - frac if frac > 0 else 1.0)
        else:
            xi0 = max(0, int(math.floor(xl)))
            xi1 = min(W - 1, int(math.ceil(xr)))
            for x in range(xi0, xi1 + 1):
                blend_px(x, y, rgb, alpha)


def fill_circle(cx, cy, r, rgb, alpha=1.0):
    fill_ellipse(cx, cy, r, r, rgb, alpha)


def fill_rotated_ellipse(cx, cy, rx, ry, deg, rgb, alpha=1.0):
    """Filled ellipse rotated by deg degrees (for the floppy ears)."""
    th = math.radians(deg)
    c = math.cos(th)
    s = math.sin(th)
    y0 = max(0, int(math.floor(cy - max(rx, ry))))
    y1 = min(H - 1, int(math.ceil(cy + max(rx, ry))))
    inv_rx2 = 1.0 / (rx * rx)
    inv_ry2 = 1.0 / (ry * ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        # (c*t + s*dy)^2/rx^2 + (-s*t + c*dy)^2/ry^2 <= 1, t = x - cx
        a = c * c * inv_rx2 + s * s * inv_ry2
        b = 2.0 * dy * (c * s * inv_rx2 - s * c * inv_ry2)
        cc = dy * dy * (s * s * inv_rx2 + c * c * inv_ry2) - 1.0
        disc = b * b - 4.0 * a * cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        t0 = (-b - sq) / (2.0 * a)
        t1 = (-b + sq) / (2.0 * a)
        if alpha >= 1.0:
            fill_row(y, int(math.ceil(cx + t0 + 0.5)), int(math.floor(cx + t1 - 0.5)), rgb)
        else:
            for x in range(max(0, int(math.floor(cx + t0))),
                           min(W - 1, int(math.ceil(cx + t1)) + 1)):
                blend_px(x, y, rgb, alpha)


def thick_line(x0, y0, x1, y1, r, rgb):
    """A thick line drawn as a chain of small circles (mouth, smile)."""
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist / max(1.0, r * 0.7)))
    for i in range(steps + 1):
        t = i / steps
        fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, rgb)


def arc_points(cx, cy, rx, ry, a0, a1, n=40):
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def thick_arc(cx, cy, rx, ry, a0, a1, r, rgb):
    pts = arc_points(cx, cy, rx, ry, a0, a1)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        thick_line(x0, y0, x1, y1, r, rgb)


def vertical_gradient(top, bot):
    """Fast per-row gradient background."""
    for y in range(H):
        t = y / (H - 1)
        rgb = tuple(int(top[i] + (bot[i] - top[i]) * t + 0.5) for i in range(3))
        base = y * W * 3
        buf[base:base + W * 3] = bytes(rgb) * W


# ---- PNG encoder (stdlib only) ---------------------------------------------
def write_png(path, width, height, data):
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter: none
        raw += data[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, payload):
        out = struct.pack(">I", len(payload)) + tag + payload
        out += struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---- drawing ----------------------------------------------------------------
def draw_background():
    vertical_gradient(CREAM_BG_TOP, CREAM_BG_BOT)
    # soft radial glow behind the dog: concentric translucent circles
    for i, (r, a) in enumerate([(430, 0.16), (380, 0.14), (330, 0.13),
                               (280, 0.12), (230, 0.10), (180, 0.09)]):
        fill_circle(512, 470, r, GLOW, a)
    # a few tiny soft paw prints at the edges, very faint, never near the face
    for (px, py, s) in [(110, 880, 1.0), (920, 140, 0.9), (150, 180, 0.8),
                        (905, 860, 1.0)]:
        fill_circle(px, py, int(16 * s), (233, 170, 110), 0.35)
        for dx, dy in [(-20, -16), (0, -24), (20, -16), (-12, -30), (12, -30)]:
            fill_circle(px + int(dx * s), py + int(dy * s), int(7 * s),
                        (233, 170, 110), 0.35)


def draw_flower(cx, cy, petal, centre, r=30):
    """One small five-petal flower."""
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        fill_circle(cx + r * 0.62 * math.cos(a), cy + r * 0.62 * math.sin(a),
                    int(r * 0.52), petal)
    fill_circle(cx, cy, int(r * 0.42), centre)
    fill_circle(cx - 3, cy - 4, int(r * 0.14), WHITE, 0.85)


def draw_dog():
    # soft ground shadow
    fill_ellipse(512, 968, 250, 34, SHADOW, 0.18)

    # body + chest, overlapping the head so the puppy reads as one animal
    fill_ellipse(512, 920, 285, 225, FUR)
    fill_ellipse(512, 900, 200, 150, MUZZLE)
    # paws
    fill_ellipse(392, 992, 92, 52, MUZZLE)
    fill_ellipse(632, 992, 92, 52, MUZZLE)
    thick_line(392, 962, 392, 1000, 4, (214, 164, 102))
    thick_line(632, 962, 632, 1000, 4, (214, 164, 102))

    # floppy ears (behind the head): outer dark gold, inner lighter
    fill_rotated_ellipse(258, 440, 100, 200, 24, FUR_DARK)
    fill_rotated_ellipse(766, 440, 100, 200, -24, FUR_DARK)
    fill_rotated_ellipse(268, 460, 62, 150, 24, (222, 158, 92))
    fill_rotated_ellipse(756, 460, 62, 150, -24, (222, 158, 92))

    # head: darker rim, then main fur, then light forehead patch
    fill_ellipse(512, 452, 316, 296, (216, 154, 74))
    fill_ellipse(512, 450, 300, 280, FUR)
    fill_ellipse(512, 330, 185, 105, FUR_LIGHT, 0.55)

    # forehead tuft: three soft spikes of lighter fur
    for (tx, ty, tr) in [(470, 190, 34), (512, 176, 38), (556, 190, 34)]:
        fill_circle(tx, ty, tr, FUR_LIGHT, 0.9)

    # blush cheeks (soft, translucent)
    fill_ellipse(322, 545, 58, 34, BLUSH, 0.45)
    fill_ellipse(702, 545, 58, 34, BLUSH, 0.45)

    # muzzle
    fill_ellipse(512, 585, 172, 118, MUZZLE)
    fill_ellipse(512, 600, 130, 82, (253, 244, 224), 0.6)

    # eyes: huge, dark and glossy, with two white highlights each
    for ex in (388, 636):
        fill_ellipse(ex, 402, 63, 80, EYE)
        fill_circle(ex - 20, 372, 21, WHITE)
        fill_circle(ex + 22, 432, 9, WHITE, 0.9)
        # gentle upper lash line
        thick_arc(ex, 402, 63, 80, math.pi * 1.08, math.pi * 1.92, 5, EYE)
    # tiny eyebrow tufts above the eyes
    fill_ellipse(388, 300, 42, 16, FUR_LIGHT, 0.85)
    fill_ellipse(636, 300, 42, 16, FUR_LIGHT, 0.85)

    # nose with a shine spot
    fill_ellipse(512, 540, 64, 44, NOSE)
    fill_ellipse(492, 526, 18, 10, (120, 88, 78), 0.9)
    # philtrum + smiling mouth
    thick_line(512, 582, 512, 612, 5, NOSE)
    thick_arc(462, 596, 52, 42, math.pi * 0.15, math.pi * 0.85, 6, NOSE)
    thick_arc(562, 596, 52, 42, math.pi * 0.15, math.pi * 0.85, 6, NOSE)
    # little tongue peeking out, happy and small
    fill_ellipse(512, 668, 34, 26, (240, 140, 150))
    fill_ellipse(512, 660, 34, 18, (247, 168, 176))

    # flower crown: one small idea, sitting on top of the head
    fill_ellipse(430, 196, 34, 14, LEAF, 0.9)
    fill_ellipse(596, 196, 34, 14, LEAF, 0.9)
    draw_flower(392, 178, PINK, YELLOW, 30)
    draw_flower(470, 158, WHITE, YELLOW, 26)
    draw_flower(548, 158, PINK, YELLOW, 26)
    draw_flower(626, 178, LILAC, YELLOW, 30)


def main():
    draw_background()
    draw_dog()
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    n = write_png(path, W, H, buf)
    print(f"wrote {path} {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()
