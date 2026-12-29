#!/usr/bin/env python3
"""Draw the Harbor Lantern avatar: a glowing lantern over dark harbor water.
Pure stdlib PNG writer (zlib + struct), 512x512, no external assets.
"""
import math
import struct
import zlib
from pathlib import Path

W = H = 512
OUT = Path(__file__).resolve().parent.parent / "avatar-harbor-lantern.png"


def pixel(x: int, y: int) -> tuple[int, int, int]:
    # deep navy sky fading to teal at the horizon
    t = y / H
    r, g, b = int(10 + 8 * t), int(24 + 46 * t), int(52 + 40 * t)
    # water band with soft wave stripes
    if y > 360:
        wave = 10 * math.sin(x / 26.0 + y / 9.0)
        r, g, b = 8, int(52 + wave), int(74 + wave)
    cx, cy = 256, 218
    dist = math.hypot(x - cx, y - cy)
    # lantern glow
    if dist < 190:
        glow = (1 - dist / 190) ** 2
        r = min(255, int(r + 235 * glow))
        g = min(255, int(g + 165 * glow))
        b = min(255, int(b + 60 * glow))
    # lantern body: rounded amber capsule with dark ribs
    if abs(x - cx) < 62 and 150 < y < 292:
        edge = 62 - abs(y - 221) * 0.22
        if abs(x - cx) < edge:
            r, g, b = 255, 176, 64
            if abs(x - cx) < 20:
                r, g, b = 255, 214, 120
            if (x - cx) % 24 in (0, 1):
                r, g, b = 120, 66, 20
    # caps, handle and hanging line
    if abs(x - cx) < 70 and (138 < y < 152 or 290 < y < 304):
        r, g, b = 38, 30, 34
    if abs(x - cx) < 3 and y < 138:
        r, g, b = 200, 190, 170
    if 96 < y < 140 and abs(math.hypot(x - cx, y - 118) - 22) < 3:
        r, g, b = 200, 190, 170
    # reflection shimmer under the lantern
    if y > 360 and abs(x - cx) < 46:
        shimmer = max(0.0, 1 - abs(x - cx) / 46) * (0.6 + 0.4 * math.sin(y / 7.0))
        r = min(255, int(r + 190 * shimmer))
        g = min(255, int(g + 120 * shimmer))
    return r, g, b


def chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


rows = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(W))
                for y in range(H))
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(rows, 9))
       + chunk(b"IEND", b""))
OUT.write_bytes(png)
print(f"wrote {OUT} ({len(png)} bytes)")
