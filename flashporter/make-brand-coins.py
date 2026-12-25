#!/usr/bin/env python3
"""Redraws the native coin atlases and the circular profile portrait with FlashPorter art.

Each coin frame keeps its original dimensions so coins.json stays unchanged.
- Light/emblem/about coins: brushed silver-porcelain metallic bezel + clean emblem.
- Dark coins: sleek obsidian-gunmetal bezel with a subtle FlashPorter crimson accent ring.
- Gloss sheen is alpha-composited on a separate RGBA layer (zero alpha overwrite).
- Profile portrait: crisp double-ringed circular badge on transparent background.

Usage: python flashporter/make-brand-coins.py
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ftx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = ROOT / '3ds/romfs/gfx'
META = json.loads((GFX / 'coins.json').read_text(encoding='utf-8'))
SS = 4

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)

SHEETS = {
    'coin-emblem.ftx': ('emblem', False, '#f4f5f7', '#b4bcc4', False),
    'coin-about.ftx': ('about', False, '#f4f5f7', '#b4bcc4', False),
    'coin-light.ftx': ('light', False, '#f8f6f7', '#c7bec4', False),
    'coin-dark.ftx': ('dark', False, '#2e313b', '#14161c', True),
    'coin-light-spin.ftx': ('light', True, '#f8f6f7', '#c7bec4', False),
    'coin-dark-spin.ftx': ('dark', True, '#2e313b', '#14161c', True),
}


def load_clean_avatar():
    arr = np.asarray(Image.open(ROOT / 'assets/brand/forge-icon.png').convert('RGBA')).copy()
    dark = (arr[..., 0] < 18) & (arr[..., 1] < 18) & (arr[..., 2] < 18)
    arr[dark, :3] = [11, 12, 16]
    return Image.fromarray(arr, mode='RGBA')


AVATAR = load_clean_avatar()


def avatar_disc(diameter):
    diameter = max(2, int(round(diameter)))
    image = AVATAR.resize((diameter, diameter), Image.Resampling.LANCZOS)
    mask = Image.new('L', (diameter, diameter), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, diameter - 1, diameter - 1), fill=255)
    out = Image.new('RGBA', (diameter, diameter), (0, 0, 0, 0))
    out.paste(image, (0, 0), mask)
    return out


def frame(width, height, cx, cy, size, phase, rim, edge, is_dark):
    w, h = width * SS, height * SS
    image = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    sx = max(0.1, abs(math.cos(phase)))
    r = size / 2
    # Slight 3D thickness offset when tilted
    tilt_dx = math.sin(phase) * r * 0.09
    draw.ellipse(((cx + tilt_dx - r * sx) * SS, (cy - r) * SS,
                  (cx + tilt_dx + r * sx) * SS, (cy + r) * SS), fill=edge)
    draw.ellipse(((cx - r * sx) * SS, (cy - r) * SS,
                  (cx + r * sx) * SS, (cy + r) * SS), fill=rim)

    face = r * 0.84
    disc = avatar_disc(face * 2 * SS)
    disc = disc.resize((max(1, int(round(face * 2 * sx * SS))), max(1, int(round(face * 2 * SS)))),
                       Image.Resampling.LANCZOS)
    image.alpha_composite(disc, (int(round((cx - face * sx) * SS)), int(round((cy - face) * SS))))

    # Separate RGBA overlay for subtle rim ring & crisp top-left glass crescent sheen
    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    ring_col = (230, 36, 41, 145) if is_dark else (255, 255, 255, 95)
    od.ellipse(((cx - face * sx) * SS, (cy - face) * SS, (cx + face * sx) * SS, (cy + face) * SS),
               outline=ring_col, width=max(1, int(round(SS * 0.9))))
    # Subtle soft upper sheen clipped inside the face disc
    sheen = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.ellipse(((cx - face * 0.88 * sx) * SS, (cy - face * 1.15) * SS,
                (cx + face * 0.88 * sx) * SS, (cy - face * 0.08) * SS),
               fill=(255, 255, 255, 24))
    face_mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(face_mask).ellipse(
        ((cx - face * sx) * SS, (cy - face) * SS, (cx + face * sx) * SS, (cy + face) * SS), fill=255
    )
    sheen_clipped = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sheen_clipped.paste(sheen, (0, 0), face_mask)
    image.alpha_composite(sheen_clipped)
    image.alpha_composite(overlay)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def circular_portrait(width, height):
    """Crisp circular FlashPorter badge with silver + crimson double ring."""
    w, h = width * SS, height * SS
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    diameter = int(round(min(width, height) * 0.94)) * SS
    rim = max(2, int(round(diameter * 0.042)))
    ox = (w - diameter) // 2
    oy = (h - diameter) // 2
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((ox, oy, ox + diameter - 1, oy + diameter - 1), fill=(224, 228, 234, 255))
    inner = diameter - rim * 2
    disc = avatar_disc(inner)
    canvas.alpha_composite(disc, (ox + rim, oy + rim))
    ring = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((ox + rim, oy + rim, ox + diameter - 1 - rim, oy + diameter - 1 - rim),
                                 outline=(230, 36, 41, 130), width=max(1, int(round(SS * 0.85))))
    canvas.alpha_composite(ring)
    return canvas.resize((width, height), Image.Resampling.LANCZOS)


def main():
    for name, (coin, spin, rim, edge, is_dark) in SHEETS.items():
        path = GFX / name
        if not path.exists():
            print(f'{name}: missing, skipped')
            continue
        info = META[coin]
        _, _, _, images = ftx.decode(path)
        count = len(images)
        frames = []
        for i, old in enumerate(images):
            phase = math.tau * i / count if spin else math.sin(math.tau * i / count) * math.radians(24)
            frames.append(frame(old.width, old.height, info['cx'], info['cy'], info['size'], phase, rim, edge, is_dark))
        w, h, compressed = pack.write_sheet(path, frames, pack.RGBA8)
        print(f'{name}: {count} frames redrawn  {w}x{h}  {compressed // 1024} KB')

    profile = GFX / 'profile.ftx'
    if profile.exists():
        _, _, _, images = ftx.decode(profile)
        old = images[0]
        canvas = circular_portrait(old.width, old.height)
        w, h, compressed = pack.write_sheet(profile, [canvas], pack.RGBA8)
        print(f'profile.ftx: circular portrait redrawn  {w}x{h}  {compressed // 1024} KB')


if __name__ == '__main__':
    main()
