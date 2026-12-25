#!/usr/bin/env python3
"""Rebuilds the native RomFS art for the FlashPorter catalog.

- Icons: one FTX sheet per size in catalog order (matches catalog.c's a->icon).
- Banners: uses upstream's pack-banner-icons.py to draw each banner background
  and tilted icon card from catalog.json.
- Screenshots: packs each app's dual-screen 3DS screenshots (top 400x240,
  bottom 320x240, plus 46x28 thumbnail strip) into 3ds/romfs/gfx/shots/.

Usage: python flashporter/make-native-assets.py
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CATALOG = json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))
ROMFS = ROOT / '3ds/romfs'
GFX = ROMFS / 'gfx'

spec = importlib.util.spec_from_file_location('forge_pack', ROOT / '3ds/tools/pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)

SIZES = {'icons.ftx': 48, 'icons-20.ftx': 20, 'icons-32.ftx': 32, 'icons-40.ftx': 40, 'icons-44.ftx': 44, 'icons-64.ftx': 64}


def load_icon(app, size):
    im = Image.open(ROOT / app['icon']).convert('RGBA')
    sampling = Image.Resampling.NEAREST if (app.get('pixelIcon') and size in (48,)) else Image.Resampling.LANCZOS
    return im.resize((size, size), sampling)


def pack_shots():
    folder = GFX / 'shots'
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)
    meta = {}
    files = 0
    total_bytes = 0
    for app in CATALOG['apps']:
        shots = (app.get('shots') or [])[:12]
        if not shots:
            continue
        thumbs = []
        bottom_flags = []
        for i, shot in enumerate(shots):
            top = Image.open(ROOT / shot['top']).convert('RGBA').resize((400, 240), Image.Resampling.LANCZOS)
            thumbs.append(top.resize((46, 28), Image.Resampling.LANCZOS))
            t_path = folder / f"{app['id']}-t-{i}.ftx"
            pack.write_sheet(t_path, [top], pack.RGB565)
            total_bytes += t_path.stat().st_size
            files += 1
            has_bottom = bool(shot.get('bottom')) and (ROOT / shot['bottom']).is_file()
            bottom_flags.append(has_bottom)
            if has_bottom:
                bot = Image.open(ROOT / shot['bottom']).convert('RGBA').resize((320, 240), Image.Resampling.LANCZOS)
                b_path = folder / f"{app['id']}-b-{i}.ftx"
                pack.write_sheet(b_path, [bot], pack.RGB565)
                total_bytes += b_path.stat().st_size
                files += 1
        th_path = folder / f"{app['id']}-thumbs.ftx"
        pack.write_sheet(th_path, thumbs, pack.RGB565)
        total_bytes += th_path.stat().st_size
        files += 1
        meta[app['id']] = {'count': len(shots), 'bottom': bottom_flags}
    (GFX / 'shots.json').write_text(json.dumps(meta, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'shots: {len(meta)} galleries, {files} files, {total_bytes // 1024} KB')


def main():
    (GFX / 'banners.json').write_text('{}\n', encoding='utf-8')
    for folder in (GFX / 'banner', GFX / 'shots'):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)

    for name, size in SIZES.items():
        images = [load_icon(app, size) for app in CATALOG['apps']]
        w, h, compressed = pack.write_sheet(GFX / name, images, pack.RGBA8)
        print(f'{name:12s} {len(images):2d} icons  {w}x{h}  {compressed // 1024} KB')

    subprocess.run([sys.executable, str(ROOT / '3ds/tools/pack-banner-icons.py')], check=True,
                   env={**os.environ, 'PYTHONUTF8': '1'})
    banners = json.loads((GFX / 'banners.json').read_text(encoding='utf-8'))
    missing = [app['id'] for app in CATALOG['apps'] if app['id'] not in banners]
    print(f'banners: {len(banners)} packed, {len(missing)} without a foreground layer')
    if missing:
        print('  ' + ', '.join(missing))
    pack_shots()


if __name__ == '__main__':
    main()
