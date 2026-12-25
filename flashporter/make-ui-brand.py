#!/usr/bin/env python3
"""Rebrands the native UI atlas (3ds/romfs/gfx/ui.ftx).

Only the brand pieces change: the emblems become the FlashPorter avatar and the
title/wordmark become "flashporter." in the same dimensions as upstream, so the
native layout keeps its geometry. Badges, halo and coin shadow are kept.

Usage: python flashporter/make-ui-brand.py
"""
import importlib.util
import json
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = ROOT / '3ds/romfs/gfx'
NAMES = json.loads((GFX / 'ui.json').read_text(encoding='utf-8'))
AVATAR = Image.open(ROOT / 'assets/brand/forge-icon.png').convert('RGBA')
FONTS = [Path('C:/Windows/Fonts/arialbd.ttf'), Path('C:/Windows/Fonts/arial.ttf')]
INTER = ROOT / 'assets/fonts/inter/Inter-var.ttf'

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def font(size, weight=None):
    if INTER.exists():
        f = ImageFont.truetype(str(INTER), size)
        if weight:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        return f
    for path in FONTS:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def decode(path):
    """(width, height, format, [PIL images]) of an FTX sheet."""
    data = path.read_bytes()
    magic, tw, th, fmt, count, _ = struct.unpack('<4sHHBBH', data[:12])
    assert magic == b'FTX1', path
    at = 12
    rects = [struct.unpack('<HHHH', data[at + 8 * i:at + 8 * (i + 1)]) for i in range(count)]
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
    else:
        raise SystemExit(f'{path}: unsupported format {fmt}')
    canvas = px.reshape(th, tw, -1).astype(np.uint8)
    return tw, th, [Image.fromarray(canvas[y:y + h, x:x + w]) for x, y, w, h in rects]


def circle(image, size):
    image = image.resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(image, (0, 0), mask)
    return out


def wordmark(size, strong='flashporter', light='.store', color=(255, 255, 255, 255)):
    """Two weights of the brand name, at the largest size that fits."""
    w, h = size
    image = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    best = None
    for point in range(h, 5, -1):
        fb, fl = font(point, 800), font(point, 450)
        box_b, box_l = draw.textbbox((0, 0), strong, font=fb), draw.textbbox((0, 0), light, font=fl)
        width = (box_b[2] - box_b[0]) + (box_l[2] - box_l[0])
        height = max(box_b[3] - box_b[1], box_l[3] - box_l[1])
        if width <= w and height <= h:
            best = (fb, fl, box_b, box_l, width, height)
            break
    if not best:
        return image
    fb, fl, box_b, box_l, width, height = best
    x = (w - width) / 2
    y = (h - height) / 2
    draw.text((x - box_b[0], y - box_b[1]), strong, font=fb, fill=color)
    draw.text((x + (box_b[2] - box_b[0]) - box_l[0], y - box_l[1]), light, font=fl, fill=color)
    return image


def main():
    path = GFX / 'ui.ftx'
    tw, th, images = decode(path)
    assert len(images) == len(NAMES), 'ui.ftx and ui.json disagree'
    by_name = dict(zip(NAMES, images))
    by_name['emblem'] = circle(AVATAR, 76)
    by_name['emblem-small'] = circle(AVATAR, 34)
    by_name['sb-emblem'] = circle(AVATAR, 18)
    by_name['title'] = wordmark((218, 45))
    by_name['wordmark'] = wordmark((53, 17), light='.')
    ordered = [by_name[name] for name in NAMES]
    w, h, compressed = pack.write_sheet(path, ordered, pack.RGBA8)
    print(f'ui.ftx: {len(ordered)} pieces  {w}x{h}  {compressed // 1024} KB  (was {tw}x{th})')
    for name in ('emblem', 'emblem-small', 'sb-emblem', 'title', 'wordmark'):
        print(f'  replaced {name}')


if __name__ == '__main__':
    main()
