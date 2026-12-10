"""Draws the PWA icons (public/icons/icon-192.png, icon-512.png) without dependencies.

Maskable design: solid accent background to the edges, a white pixel-block "ą"
kept inside the central 80% safe zone.
Run: python tools/make_icons.py
"""
import os
import struct
import zlib

BG = (0x1A, 0x5F, 0xB4)  # --accent in style.css
FG = (0xFF, 0xFF, 0xFF)
GLYPH = [
    ".XXXXX.",
    "X.....X",
    "......X",
    ".XXXXXX",
    "X.....X",
    "X.....X",
    ".XXXXXX",
    "......X",
    ".....X.",
    "....XX.",
]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public", "icons")


def render(size):
    rows, cols = len(GLYPH), len(GLYPH[0])
    cell = int(size * 0.60) // rows  # glyph height ~62% of the icon, inside the 80% safe zone
    x0 = (size - cell * cols) // 2
    y0 = (size - cell * rows) // 2
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter: none
        gy = (y - y0) // cell if y >= y0 else -1
        for x in range(size):
            gx = (x - x0) // cell if x >= x0 else -1
            on = 0 <= gy < rows and 0 <= gx < cols and GLYPH[gy][gx] == "X"
            raw.extend(FG if on else BG)
    return bytes(raw)


def png(size):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(render(size), 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    for s in (192, 512):
        path = os.path.join(OUT, "icon-%d.png" % s)
        with open(path, "wb") as f:
            f.write(png(s))
        print(path)
