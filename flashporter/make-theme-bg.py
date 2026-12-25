#!/usr/bin/env python3
"""Generates FlashPorter's native Light and Dark store background textures.

Replaces upstream's mint-green/lavender haze with FlashPorter's porcelain/crimson
Light backdrop and obsidian/crimson Dark backdrop, preserving the exact native
dimensions (+7 px overscan for the seamless 7 px drifting dot grid in scenes.c).

Outputs (RGB8 FTX):
  3ds/romfs/gfx/bg-top-light.ftx     407x247
  3ds/romfs/gfx/bg-top-dark.ftx      407x247
  3ds/romfs/gfx/bg-bottom-light.ftx  327x247
  3ds/romfs/gfx/bg-bottom-dark.ftx   327x247

Usage: python flashporter/make-theme-bg.py
"""
import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = ROOT / '3ds/romfs/gfx'

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def render_bg(w, h, dark):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / float(w)
    ny = yy / float(h)

    if dark:
        base = np.array([21.0, 22.0, 27.0], dtype=np.float32)  # #15161b obsidian
        # Top-left subtle FlashPorter crimson ambient glow
        r1 = np.sqrt(((nx - 0.14) / 0.72) ** 2 + ((ny - 0.12) / 0.78) ** 2)
        a1 = (0.17 * np.clip(1.0 - r1, 0.0, 1.0) ** 1.6)[..., None]
        c1 = np.array([218.0, 38.0, 46.0], dtype=np.float32)
        # Bottom-right cool midnight steel glow
        r2 = np.sqrt(((nx - 0.88) / 0.75) ** 2 + ((ny - 0.90) / 0.78) ** 2)
        a2 = (0.16 * np.clip(1.0 - r2, 0.0, 1.0) ** 1.6)[..., None]
        c2 = np.array([58.0, 76.0, 118.0], dtype=np.float32)
        dot_col = np.array([175.0, 182.0, 198.0], dtype=np.float32)
        dot_a = 0.085
    else:
        base = np.array([246.0, 245.0, 247.0], dtype=np.float32)  # #f6f5f7 warm porcelain
        # Top-left soft FlashPorter rose-crimson wash
        r1 = np.sqrt(((nx - 0.12) / 0.75) ** 2 + ((ny - 0.10) / 0.82) ** 2)
        a1 = (0.105 * np.clip(1.0 - r1, 0.0, 1.0) ** 1.5)[..., None]
        c1 = np.array([235.0, 74.0, 82.0], dtype=np.float32)
        # Bottom-right cool slate-indigo wash
        r2 = np.sqrt(((nx - 0.90) / 0.76) ** 2 + ((ny - 0.88) / 0.80) ** 2)
        a2 = (0.095 * np.clip(1.0 - r2, 0.0, 1.0) ** 1.5)[..., None]
        c2 = np.array([104.0, 124.0, 160.0], dtype=np.float32)
        dot_col = np.array([128.0, 118.0, 128.0], dtype=np.float32)
        dot_a = 0.16

    rgb = base * (1.0 - a1) + c1 * a1
    rgb = rgb * (1.0 - a2) + c2 * a2

    # Seamless 7x7 soft circular dot grid (matches scenes.c's 7 px scroll period)
    dx = (xx % 7.0) - 3.0
    dy = (yy % 7.0) - 3.0
    dist = np.sqrt(dx * dx + dy * dy)
    dot = (dot_a * np.clip((1.05 - dist) / 0.55, 0.0, 1.0))[..., None]
    rgb = rgb * (1.0 - dot) + dot_col * dot

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    rgba[..., 3] = 255
    return Image.fromarray(rgba, mode='RGBA')


def main():
    specs = [
        ('bg-top-light.ftx', 407, 247, False),
        ('bg-top-dark.ftx', 407, 247, True),
        ('bg-bottom-light.ftx', 327, 247, False),
        ('bg-bottom-dark.ftx', 327, 247, True),
    ]
    for name, w, h, dark in specs:
        im = render_bg(w, h, dark)
        tw, th, z = pack.write_sheet(GFX / name, [im], pack.RGB8)
        print(f'{name:20s} {w}x{h} -> {tw}x{th}  {z // 1024} KB')


if __name__ == '__main__':
    main()
