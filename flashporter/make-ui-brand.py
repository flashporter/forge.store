#!/usr/bin/env python3
"""Rebrands the native UI atlas (3ds/romfs/gfx/ui.ftx) for FlashPorter.

- Fixes Inter-var weight axes and uses a shared baseline (`anchor='ls'`) with 4x
  supersampling so `flashporter` (ExtraBold) and `.store` (Regular) align cleanly.
- Draws crisp supersampled circular emblems with a subtle silver-crimson rim.
- Re-tints the intro `halo` to a subtle FlashPorter crimson-white glow.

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
INTER = ROOT / 'assets/fonts/inter/Inter-var.ttf'
WIN_BOLD = [Path('C:/Windows/Fonts/segoeuib.ttf'), Path('C:/Windows/Fonts/arialbd.ttf')]
WIN_REG = [Path('C:/Windows/Fonts/segoeui.ttf'), Path('C:/Windows/Fonts/arial.ttf')]
SS = 4

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def load_font(size, bold=False):
    if INTER.exists():
        f = ImageFont.truetype(str(INTER), size)
        try:
            axes = f.get_variation_axes()
            vals = []
            for ax in axes:
                tag = ax['tag'].decode() if isinstance(ax['tag'], bytes) else str(ax['tag'])
                if tag == 'wght':
                    vals.append(800 if bold else 400)
                elif tag == 'opsz':
                    vals.append(min(ax['maximum'], max(ax['minimum'], size / SS)))
                else:
                    vals.append(ax['default'])
            if vals:
                f.set_variation_by_axes(vals)
            return f
        except Exception:
            pass
    for path in (WIN_BOLD if bold else WIN_REG):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def decode(path):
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
    if fmt == 0:
        px = flat.reshape(-1, 4)[index][:, [3, 2, 1, 0]]
    elif fmt == 4:
        px = flat.reshape(-1, 3)[index][:, [2, 1, 0]]
    else:
        raise SystemExit(f'{path}: unsupported format {fmt}')
    canvas = px.reshape(th, tw, -1).astype(np.uint8)
    return tw, th, [Image.fromarray(canvas[y:y + h, x:x + w]) for x, y, w, h in rects]


def clean_avatar(img):
    arr = np.asarray(img.convert('RGBA')).copy()
    dark = (arr[..., 0] < 18) & (arr[..., 1] < 18) & (arr[..., 2] < 18)
    arr[dark, :3] = [11, 12, 16]
    return Image.fromarray(arr, mode='RGBA')


def circle_emblem(image, size):
    d = size * SS
    canvas = Image.new('RGBA', (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rim = max(2, int(round(d * 0.045))) if size >= 30 else max(1, int(round(d * 0.05)))
    draw.ellipse((0, 0, d - 1, d - 1), fill=(224, 228, 232, 255))
    inner = d - rim * 2
    disc = clean_avatar(image).resize((inner, inner), Image.Resampling.LANCZOS)
    mask = Image.new('L', (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    canvas.paste(disc, (rim, rim), mask)
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def wordmark(size, strong='flashporter', light='.store'):
    """Two weights on a shared baseline (`anchor='ls'`), 4x supersampled."""
    w, h = size[0] * SS, size[1] * SS
    image = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    best = None
    for point in range(int(h * 0.86), 8 * SS, -2):
        fb = load_font(point, bold=True)
        fl = load_font(point, bold=False)
        wb = draw.textlength(strong, font=fb)
        wl = draw.textlength(light, font=fl)
        bb = draw.textbbox((0, 0), strong, font=fb, anchor='ls')
        bl = draw.textbbox((0, 0), light, font=fl, anchor='ls')
        top = min(bb[1], bl[1])
        bottom = max(bb[3], bl[3])
        total_w = wb + wl
        total_h = bottom - top
        if total_w <= w * 0.96 and total_h <= h * 0.88:
            best = (fb, fl, wb, total_w, top, bottom)
            break
    if not best:
        return image.resize(size, Image.Resampling.LANCZOS)
    fb, fl, wb, total_w, top, bottom = best
    x0 = (w - total_w) / 2.0
    baseline_y = (h - (bottom - top)) / 2.0 - top
    draw.text((x0, baseline_y), strong, font=fb, fill=(255, 255, 255, 255), anchor='ls')
    draw.text((x0 + wb, baseline_y), light, font=fl, fill=(255, 255, 255, 195), anchor='ls')
    return image.resize(size, Image.Resampling.LANCZOS)


def crimson_halo(size):
    """Soft FlashPorter crimson-white radial glow for the intro coin."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    r = np.sqrt(((xx - cx) / (w / 2.0)) ** 2 + ((yy - cy) / (h / 2.0)) ** 2)
    ring = np.exp(-((r - 0.56) / 0.22) ** 2)
    core = np.clip(1.0 - r, 0.0, 1.0) ** 2.2
    alpha = np.clip((ring * 0.55 + core * 0.42) * np.clip(1.0 - r, 0.0, 1.0) * 1.4, 0.0, 0.72)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    # Warm crimson outer glow fading to bright rose-white inner ring
    t = np.clip(r, 0.0, 1.0)
    rgba[..., 0] = np.clip(255 - 15 * t, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(175 - 125 * t, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(175 - 120 * t, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode='RGBA')


def main():
    path = GFX / 'ui.ftx'
    tw, th, images = decode(path)
    assert len(images) == len(NAMES), 'ui.ftx and ui.json disagree'
    by_name = dict(zip(NAMES, images))
    by_name['emblem'] = circle_emblem(AVATAR, 76)
    by_name['emblem-small'] = circle_emblem(AVATAR, 34)
    by_name['sb-emblem'] = circle_emblem(AVATAR, 18)
    by_name['title'] = wordmark((218, 45), 'flashporter', '.store')
    by_name['wordmark'] = wordmark((53, 17), 'flashporter', '.')
    if 'halo' in by_name:
        by_name['halo'] = crimson_halo(by_name['halo'].size)
    ordered = [by_name[name] for name in NAMES]
    w, h, compressed = pack.write_sheet(path, ordered, pack.RGBA8)
    print(f'ui.ftx: {len(ordered)} pieces  {w}x{h}  {compressed // 1024} KB  (was {tw}x{th})')
    for name in ('emblem', 'emblem-small', 'sb-emblem', 'title', 'wordmark', 'halo'):
        if name in by_name:
            print(f'  replaced {name}')


if __name__ == '__main__':
    main()
