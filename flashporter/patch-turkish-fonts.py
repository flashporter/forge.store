#!/usr/bin/env python3
"""Adds missing Turkish glyphs (ğ, Ğ, ş, Ş, ı, İ) to 3ds/romfs/gfx/fonts.bin.

Preserves every existing glyph, page (0..4), kerning table and SVG icon
byte-for-byte, and appends one small A8 page (`glyphs-5.ftx`) with the six
Turkish Latin-Extended-A glyphs rasterized in the exact same Inter / DM Sans /
Space Mono styles and FNT3 metrics as 3ds/tools/render-fonts.py.

Idempotent: if all six codepoints are already present in fonts.bin, exits cleanly.

Usage: python flashporter/patch-turkish-fonts.py
"""
import importlib.util
import struct
import tempfile
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = ROOT / '3ds/romfs/gfx'
FONTS_BIN = GFX / 'fonts.bin'
INTER = ROOT / 'assets/fonts/inter/Inter-var.ttf'
MONO = [ROOT / 'assets/fonts/space-mono/SpaceMono-Regular.ttf', ROOT / 'assets/fonts/space-mono/SpaceMono-Bold.ttf']
DM_WOFF2 = ROOT / 'assets/fonts/468d56b6b25b05b70190.woff2'
TURKISH_CHARS = 'ğĞşŞıİ'
TURKISH_CPS = [ord(c) for c in TURKISH_CHARS]

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def cmap_of(path):
    with TTFont(path, fontNumber=0) as tt:
        return set(tt.getBestCmap())


def load_face(path, size, weight):
    f = ImageFont.truetype(str(path), int(round(size)))
    try:
        axes = f.get_variation_axes()
        vals = []
        for ax in axes:
            name = ax.get('name', b'')
            tag = ax.get('tag', b'')
            if name == b'Weight' or tag in (b'wght', 'wght'):
                vals.append(min(ax['maximum'], max(ax['minimum'], weight)))
            elif name == b'Optical size' or tag in (b'opsz', 'opsz'):
                vals.append(min(ax['maximum'], max(ax['minimum'], size)))
            else:
                vals.append(ax['default'])
        if vals:
            f.set_variation_by_axes(vals)
    except OSError:
        pass
    return f


def raster_glyph(font, ch):
    bounds = font.getbbox(ch, anchor='ls')
    if not bounds:
        return 0, 0, 0, 0, round(font.getlength(ch) * 64), None, 0
    x0, y0, x1, y1 = bounds
    mask = Image.new('L', (max(1, x1 - x0), max(1, y1 - y0)), 0)
    ImageDraw.Draw(mask).text((-x0, -y0), ch, font=font, fill=255, anchor='ls')
    crop = mask.getbbox()
    adv64 = max(0, min(65535, round(font.getlength(ch) * 64)))
    if not crop:
        return 0, 0, 0, 0, adv64, None, 0
    mask = mask.crop(crop)
    w, h = mask.size
    ox = max(-128, min(127, x0 + crop[0]))
    oy = max(-128, min(127, y0 + crop[1]))
    arr = np.asarray(mask, dtype=np.uint8)
    cols = np.flatnonzero(np.any(arr >= 32, axis=0))
    inset = 0
    if len(cols):
        left, right = int(cols[0]), w - 1 - int(cols[-1])
        if left <= 15 and right <= 15:
            inset = left | (right << 4)
    return w, h, ox, oy, adv64, arr, inset


def main():
    raw = FONTS_BIN.read_bytes()
    magic, nstyles, npages, nglyphs = struct.unpack_from('<4sHHI', raw, 0)
    assert magic == b'FNT3', 'Expected FNT3 fonts.bin'

    off = 12
    styles = []
    for _ in range(nstyles):
        kind, family, weight, size, ascent, descent, line, first, count = struct.unpack_from('<BBHffffII', raw, off)
        styles.append({
            'kind': kind, 'family': family, 'weight': weight, 'size': size,
            'ascent': ascent, 'descent': descent, 'line': line, 'first': first, 'count': count,
        })
        off += 28

    all_glyphs = []
    for _ in range(nglyphs):
        all_glyphs.append(struct.unpack_from('<IHHBBbbHBB', raw, off))
        off += 16
    tail = raw[off:]  # icon names table preserved byte-for-byte

    # Check if already patched
    first_font = next(st for st in styles if st['kind'] == 0)
    existing_cps = {g[0] for g in all_glyphs[first_font['first']:first_font['first'] + first_font['count']]}
    if set(TURKISH_CPS) <= existing_cps:
        print(f'fonts.bin already contains all Turkish glyphs ({TURKISH_CHARS}); nothing to do')
        return

    assert npages < 16, 'fonts.bin already uses all 16 glyph pages'
    new_page = npages

    with tempfile.TemporaryDirectory() as tmp:
        dm_ttf = Path(tmp) / 'dm.ttf'
        if DM_WOFF2.exists():
            tt = TTFont(DM_WOFF2)
            tt.flavor = None
            tt.save(dm_ttf)
            dm_cmap = cmap_of(dm_ttf)
        else:
            dm_ttf, dm_cmap = None, set()
        inter_cmap = cmap_of(INTER)
        mono_cmaps = [cmap_of(p) for p in MONO]

        face_cache = {}

        def get_face(family, size, weight, cp):
            if family == 1 and dm_ttf and cp in dm_cmap:
                path = dm_ttf
            elif family == 2 and cp in mono_cmaps[1 if weight >= 600 else 0]:
                path = MONO[1 if weight >= 600 else 0]
            elif cp in inter_cmap:
                path = INTER
            else:
                path = INTER
            key = (str(path), size, weight)
            if key not in face_cache:
                face_cache[key] = load_face(path, size, weight)
            return face_cache[key]

        # Shelf-pack new Turkish glyphs into one A8 page (max 1024x1024)
        PAGE = 1024
        canvas = np.zeros((PAGE, PAGE), dtype=np.uint8)
        px = py = shelf = 0
        new_styles_glyphs = []
        added_total = 0

        for st in styles:
            s_glyphs = list(all_glyphs[st['first']:st['first'] + st['count']])
            if st['kind'] == 0:
                have = {g[0] for g in s_glyphs}
                for cp in TURKISH_CPS:
                    if cp in have:
                        continue
                    f = get_face(st['family'], st['size'], st['weight'], cp)
                    w, h, ox, oy, adv64, arr, inset = raster_glyph(f, chr(cp))
                    if w > 0 and h > 0 and arr is not None:
                        if px + w + 1 > PAGE:
                            px, py, shelf = 0, py + shelf, 0
                        assert py + h + 1 <= PAGE, 'Turkish glyph page overflowed 1024x1024'
                        canvas[py + 1:py + 1 + h, px + 1:px + 1 + w] = arr
                        gx, gy = px + 1, py + 1
                        px += w + 1
                        shelf = max(shelf, h + 1)
                    else:
                        gx = gy = 0
                    s_glyphs.append((cp, gx, gy, w, h, ox, oy, adv64, new_page, inset))
                    added_total += 1
                s_glyphs.sort(key=lambda g: g[0])
            new_styles_glyphs.append(s_glyphs)

        used_h = min(PAGE, pack.pow2(py + shelf + 1))
        z_bytes = pack.write_alpha_page(GFX / f'glyphs-{new_page}.ftx', canvas[:used_h])

    # Rewrite fonts.bin with updated style offsets, glyph table and preserved icon tail
    total_glyphs = sum(len(g) for g in new_styles_glyphs)
    out = bytearray(struct.pack('<4sHHI', b'FNT3', nstyles, npages + 1, total_glyphs))
    cursor = 0
    for st, s_glyphs in zip(styles, new_styles_glyphs):
        out += struct.pack(
            '<BBHffffII',
            st['kind'], st['family'], st['weight'], st['size'],
            st['ascent'], st['descent'], st['line'], cursor, len(s_glyphs),
        )
        cursor += len(s_glyphs)
    for s_glyphs in new_styles_glyphs:
        for g in s_glyphs:
            out += struct.pack('<IHHBBbbHBB', *g)
    out += tail
    FONTS_BIN.write_bytes(bytes(out))
    print(f'fonts.bin: added {added_total} Turkish glyphs ({TURKISH_CHARS}) on glyphs-{new_page}.ftx (1024x{used_h}, {z_bytes // 1024} KB)')


if __name__ == '__main__':
    main()
