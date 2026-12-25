#!/usr/bin/env python3
"""Validates the FlashPorter catalog, its artwork, CIA detection, screenshots and overlay.

Usage: python flashporter/check.py
"""
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LANGS = {'es', 'en', 'pt', 'it', 'fr', 'de', 'ru', 'ja', 'tr'}
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
errors = []
checks = 0


def check(ok, reason):
    global checks
    checks += 1
    if not ok:
        errors.append(reason)


catalog = json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))
store = catalog.get('store') or {}
for key in ('id', 'title', 'name', 'author', 'subtitle', 'url', 'site', 'sources'):
    check(key in store, f'store.{key} missing')
check(store.get('author') == 'FlashPorter', 'store author is not FlashPorter')
check(catalog.get('format') == 'forge-store/1', 'unexpected catalog format')
check(bool(catalog.get('apps')), 'catalog has no apps')
check(bool(catalog.get('categories')), 'catalog has no categories')

category_ids = {c.get('id') for c in catalog.get('categories', [])}
seen = set()
expected_shots = {}
for app in catalog.get('apps', []):
    where = app.get('id', '?')
    check(where not in seen, f'{where}: duplicate id')
    seen.add(where)
    check(app.get('category') in category_ids, f'{where}: unknown category {app.get("category")}')
    check(app.get('repo', '').startswith('flashporter/'), f'{where}: repo is not in the organization')
    check(app.get('status') in ('released', 'development'), f'{where}: bad status')
    for key in ('icon', 'banner'):
        value = app.get(key)
        if isinstance(value, dict):
            value = value.get('bg')
        if value:
            check((ROOT / value).is_file(), f'{where}: missing asset {value}')
    for key in ('tagline', 'description', 'features'):
        text = app.get(key) or {}
        check(set(text) == LANGS, f'{where}: {key} is not in all eight languages')
    shots = app.get('shots') or []
    if shots:
        expected_shots[where] = len(shots)
        for i, shot in enumerate(shots):
            check((ROOT / shot['top']).is_file(), f'{where}: missing shot top {shot["top"]}')
            if shot.get('bottom'):
                check((ROOT / shot['bottom']).is_file(), f'{where}: missing shot bottom {shot["bottom"]}')
            check(set(shot.get('caption') or {}) == LANGS, f'{where}: shot {i} caption missing languages')
    releases = app.get('releases') or {}
    install = app.get('install') or {}
    for channel, release in releases.items():
        check(bool(release.get('tag')), f'{where}/{channel}: missing tag')
        check(bool(release.get('assets')), f'{where}/{channel}: no assets')
        for name, asset in (release.get('assets') or {}).items():
            check(bool(asset.get('url')), f'{where}/{channel}/{name}: missing url')
            check(isinstance(asset.get('size'), int) and asset['size'] > 0, f'{where}/{channel}/{name}: bad size')
            check(not asset.get('sha256') or len(asset['sha256']) == 64, f'{where}/{channel}/{name}: bad sha256')
        if 'cia' in (release.get('assets') or {}):
            check(bool(release.get('ciaTitle')) and len(release['ciaTitle']) == 16, f'{where}/{channel}: missing ciaTitle')
    for fmt, steps in install.items():
        check(fmt in ('cia', '3dsx'), f'{where}: unknown install format {fmt}')
        check(isinstance(steps, list) and bool(steps), f'{where}/{fmt}: empty plan')
        assets = set((releases.get('stable') or {}).get('assets') or {})
        for step in steps or []:
            kind = step.get('type')
            check(kind in ('mkdir', 'downloadRelease', 'installCia', 'deleteFile', 'dumpDsp', 'verifySha256'),
                  f'{where}/{fmt}: unsupported step {kind}')
            if kind == 'downloadRelease':
                check(step.get('asset') in assets, f'{where}/{fmt}: no release asset {step.get("asset")}')
                check(str(step.get('output', '')).startswith(('%TMP%', '%3DSX%', '/3ds/')),
                      f'{where}/{fmt}: output outside the store paths')
    if app.get('status') == 'released':
        check('stable' in releases, f'{where}: released without a stable release')
        check(bool(install), f'{where}: released without an install plan')
        if 'cia' in ((releases.get('stable') or {}).get('assets') or {}):
            check(bool((app.get('detect') or {}).get('ids')), f'{where}: missing detect.ids for CIA')
    else:
        check(not releases, f'{where}: development app should not ship releases')


def same(name):
    path = ROOT / name
    check(path.is_file(), f'{name} missing')
    return path.read_bytes() if path.is_file() else b''


bundled = (HERE / 'catalog.json').read_bytes()
check(same('catalog/forge-store.json') == bundled, 'catalog/forge-store.json differs from flashporter/catalog.json')
check(same('3ds/romfs/catalog.json') == bundled, '3ds/romfs/catalog.json differs from flashporter/catalog.json')
check(same('README.md') == same('flashporter/store-README.md'), 'README.md differs from flashporter/store-README.md')
check(json.loads(same('assets/store-resources/manifest.json') or b'{}') == {}, 'media manifest is not empty')
check(json.loads(same('3ds/romfs/media.json') or b'{}') == {}, 'bundled media manifest is not empty')
check(same('assets/reader-data/profile.json') == same('flashporter/profile.json'), 'reader profile differs')
check(same('3ds/romfs/profile.json') == same('flashporter/profile.json'), 'bundled reader profile differs')

for name in ('assets/brand/forge-icon.png', '3ds/meta/icon.png', 'assets/reader-data/portrait.png'):
    check((ROOT / name).is_file(), f'missing artwork: {name}')

# Native RomFS atlases must follow the same catalog order as catalog.c's a->icon.
icons = (ROOT / '3ds/romfs/gfx/icons.ftx').read_bytes()
magic, _, _, _, count, _ = struct.unpack('<4sHHBBH', icons[:12])
check(magic == b'FTX1' and count == len(catalog['apps']), 'native icon sheet does not match the catalog')
home_icons = (ROOT / '3ds/romfs/gfx/icons-44.ftx').read_bytes()
magic, _, _, _, count44, _ = struct.unpack('<4sHHBBH', home_icons[:12])
check(magic == b'FTX1' and count44 == len(catalog['apps']), 'HOME icon sheet does not match the catalog')
banners = json.loads((ROOT / '3ds/romfs/gfx/banners.json').read_text(encoding='utf-8'))
check({a['id'] for a in catalog['apps']} <= set(banners), 'native banner metadata is missing apps')
shots_meta = json.loads((ROOT / '3ds/romfs/gfx/shots.json').read_text(encoding='utf-8'))
check({k: v.get('count') for k, v in shots_meta.items()} == expected_shots, 'native shot atlas disagrees with catalog shots')
ui_names = json.loads((ROOT / '3ds/romfs/gfx/ui.json').read_text(encoding='utf-8'))
ui = (ROOT / '3ds/romfs/gfx/ui.ftx').read_bytes()
magic, _, _, _, count, _ = struct.unpack('<4sHHBBH', ui[:12])
check(magic == b'FTX1' and count == len(ui_names), 'native UI atlas does not match ui.json')
banner = (ROOT / '3ds/meta/banner.cgfx').read_bytes()
check(banner.startswith(b'CGFX') and len(banner) < 0x80000, 'HOME banner is not a CGFX under 512 KiB')

# Zero upstream reader-art leftovers
stale_art = [f.name for f in (ROOT / '3ds/romfs/reader-art').glob('*.rimg')] if (ROOT / '3ds/romfs/reader-art').exists() else []
check(not stale_art, f'stale upstream reader-art files remain: {len(stale_art)}')

if (ROOT / 'index.html').exists():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    check('flashporter' in html and 'esteban’s <b>forge.' not in html, 'index.html still shows the old brand')

for line, path in [('text_ex("forge."', ROOT / '3ds/source/scenes.c'), ('text_ex_w("forge."', ROOT / '3ds/source/scenes.c'),
                   ('text_style("forge."', ROOT / '3ds/source/main.c'),
                   ('text_style_w("forge."', ROOT / '3ds/source/main.c'),
                   ('FORGE MODE', ROOT / '3ds/source/panels.inc'),
                   ('return "Forge Mode";', ROOT / '3ds/source/scenes.c'),
                   ("Esteban's Forge", ROOT / '3ds/source/scenes.c'),
                   ('forge.store/1.0', ROOT / '3ds/source/install.c'),
                   ('EstebanPdN', ROOT / '3ds/source/catalog_remote.c'), ('EstebanPdN', ROOT / '3ds/source/store_update.c')]:
    check(path.is_file() and line not in path.read_text(encoding='utf-8', errors='replace'), f'{path.name}: still contains {line!r}')

strings = json.loads((ROOT / '3ds/romfs/strings.json').read_text(encoding='utf-8'))
for lang, subtitle in BRAND['subtitle'].items():
    check(strings.get(lang, {}).get('intro.tagline') == subtitle,
          f'strings.json/{lang}: intro.tagline is not the FlashPorter subtitle')
check(set(strings.get('tr') or {}) >= set(strings.get('en') or {}), 'strings.json/tr is missing UI keys')
for lang, values in strings.items():
    for key, value in values.items():
        check('Forge Mode' not in str(value) and 'Forge unlocked' not in str(value),
              f'strings.json/{lang}/{key}: still uses the upstream Forge Mode name')

# Turkish glyphs must be present in fonts.bin
fonts_raw = (ROOT / '3ds/romfs/gfx/fonts.bin').read_bytes()
_, nstyles_f, npages_f, nglyphs_f = struct.unpack_from('<4sHHI', fonts_raw, 0)
f_off = 12 + nstyles_f * 28
f_cps = {struct.unpack_from('<I', fonts_raw, f_off + i * 16)[0] for i in range(nglyphs_f)}
for ch in 'ğĞşŞıİçÇöÖüÜ':
    check(ord(ch) in f_cps, f'fonts.bin missing Turkish glyph {ch!r}')

if errors:
    for error in errors:
        print('FAIL:', error, file=sys.stderr)
    sys.exit(1)
apps = len(catalog['apps'])
released = sum(1 for a in catalog['apps'] if a.get('status') == 'released')
total_shots = sum(expected_shots.values())
print(f'PASS: {checks} checks; {apps} apps ({released} released, {apps - released} in development), '
      f'{total_shots} dual-screen screenshots; catalog, CIA detection, artwork, bundled copies and brand verified')
