#!/usr/bin/env python3
"""Redraws the native coin atlases and the profile portrait with FlashPorter art.

Each coin frame keeps its original dimensions so coins.json stays unchanged.
All highlights/rings are alpha-composited on a separate RGBA layer so Pillow
never punches transparent holes through the dark emblem face.

Usage: python flashporter/make-brand-coins.py
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ftx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = ROOT / '3ds/romfs/gfx'
AVATAR = Image.open(ROOT / 'assets/brand/forge-icon.png').convert('RGBA')
META = json.loads((GFX / 'coins.json').read_text(encoding='utf-8'))
SS = 4  # supersampling

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)

SHEETS = {
    'coin-emblem.ftx': ('emblem', False, '#f2f2f2', '#b9c4ca'),
    'coin-about.ftx': ('about', False, '#f2f2f2', '#b9c4ca'),
    'coin-light.ftx': ('light', False, '#fdf6ec', '#d8c8b4'),
    'coin-dark.ftx': ('dark', False, '#2b2f36', '#14171c'),
    'coin-light-spin.ftx': ('light', True, '#fdf6ec', '#d8c8b4'),
    'coin-dark-spin.ftx': ('dark', True, '#2b2f36', '#14171c'),
}


def avatar_disc(diameter):
    diameter = max(2, int(round(diameter)))
    image = AVATAR.resize((diameter, diameter), Image.Resampling.LANCZOS)
    mask = Image.new('L', (diameter, diameter), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, diameter - 1, diameter - 1), fill=255)
    out = Image.new('RGBA', (diameter, diameter), (0, 0, 0, 0))
    out.paste(image, (0, 0), mask)
    return out


def frame(width, height, cx, cy, size, phase, rim, edge):
    w, h = width * SS, height * SS
    image = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    sx = max(0.1, abs(math.cos(phase)))
    r = size / 2
    left, right = (cx - r * sx) * SS, (cx + r * sx) * SS
    top, bottom = (cy - r) * SS, (cy + r) * SS
    draw.ellipse((left, top, right, bottom), fill=edge)
    inset = r * 0.06
    draw.ellipse(((cx - (r - inset) * sx) * SS, (cy - r + inset) * SS,
                  (cx + (r - inset) * sx) * SS, (cy + r - inset) * SS), fill=rim)
    face = r * 0.84
    disc = avatar_disc(face * 2 * SS)
    disc = disc.resize((max(1, int(round(face * 2 * sx * SS))), max(1, int(round(face * 2 * SS)))),
                       Image.Resampling.LANCZOS)
    image.alpha_composite(disc, (int(round((cx - face * sx) * SS)), int(round((cy - face) * SS))))

    # Inner ring & subtle edge gloss drawn on a separate RGBA overlay and alpha-composited
    # so semi-transparent white blends smoothly instead of replacing the face's alpha channel.
    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse(((cx - face * sx) * SS, (cy - face) * SS, (cx + face * sx) * SS, (cy + face) * SS),
               outline=(255, 255, 255, 72), width=max(1, int(round(SS * 0.85))))
    image.alpha_composite(overlay)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def circular_portrait(width, height):
    """Crisp circular FlashPorter emblem centered inside the 108x142 profile slot."""
    w, h = width * SS, height * SS
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    diameter = int(round(min(width, height) * 0.94)) * SS
    rim = max(2, int(round(diameter * 0.035)))
    ox = (w - diameter) // 2
    oy = (h - diameter) // 2
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((ox, oy, ox + diameter - 1, oy + diameter - 1), fill=(215, 222, 228, 255))
    inner = diameter - rim * 2
    disc = avatar_disc(inner)
    canvas.alpha_composite(disc, (ox + rim, oy + rim))
    ring = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((ox + rim, oy + rim, ox + diameter - 1 - rim, oy + diameter - 1 - rim),
                                 outline=(255, 255, 255, 70), width=max(1, SS))
    canvas.alpha_composite(ring)
    return canvas.resize((width, height), Image.Resampling.LANCZOS)


def main():
    for name, (coin, spin, rim, edge) in SHEETS.items():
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
            frames.append(frame(old.width, old.height, info['cx'], info['cy'], info['size'], phase, rim, edge))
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
