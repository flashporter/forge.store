"""Minimal FTX reader shared by the local brand asset scripts.

FTX is the store's own texture container (see 3ds/tools/pack.py for the
writer): a header, one rectangle per image and zlib-compressed pixels in
8x8 Morton order.
"""
import struct
import zlib

import numpy as np
from PIL import Image


def decode(path):
    """Returns (width, height, format, [PIL images])."""
    data = path.read_bytes()
    magic, tw, th, fmt, count, _ = struct.unpack('<4sHHBBH', data[:12])
    if magic != b'FTX1':
        raise ValueError(f'{path}: not an FTX file')
    at = 12
    rects = [struct.unpack('<HHHH', data[at + 8 * i: at + 8 * (i + 1)]) for i in range(count)]
    at += 8 * count
    _, z_size = struct.unpack('<II', data[at:at + 8])
    flat = np.frombuffer(zlib.decompress(data[at + 8:at + 8 + z_size]), np.uint8)
    y, x = np.mgrid[0:th, 0:tw]
    m = (x & 1) | ((y & 1) << 1) | ((x & 2) << 1) | ((y & 2) << 2) | ((x & 4) << 2) | ((y & 4) << 3)
    index = ((((y >> 3) * (tw >> 3) + (x >> 3)) << 6) + m).ravel()
    if fmt == 0:  # RGBA8 stored as ABGR
        px = flat.reshape(-1, 4)[index][:, [3, 2, 1, 0]]
    elif fmt == 4:
        px = flat.reshape(-1, 3)[index][:, [2, 1, 0]]
    elif fmt == 1:  # RGB565
        v = flat.view('<u2').reshape(-1)[index]
        px = np.stack([((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], -1).astype(np.uint8)
    else:
        px = flat[index][:, None]
    canvas = px.reshape(th, tw, -1).astype(np.uint8)
    return tw, th, fmt, [Image.fromarray(canvas[y:y + h, x:x + w]) for x, y, w, h in rects]
