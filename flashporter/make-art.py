#!/usr/bin/env python3
"""Draws the fork's artwork: store emblem, portrait, app icons, banners, and dual-screen shots.

Outputs
  assets/brand/forge-icon.png                  400x400 store emblem
  3ds/meta/icon.png                            48x48 HOME Menu icon
  3ds/meta/banner.png                          256x128 documentation banner
  assets/reader-data/portrait.png              108x142 circular badge portrait
  assets/flashporter/<app>/icon.webp           192x192 (4x nearest for pixel art)
  assets/flashporter/<app>/background.webp     800x530 (edge-to-edge fit, no black bars)
  assets/flashporter/<app>/shots/01-top.webp   400x240 top-screen shot
  assets/flashporter/<app>/shots/01-bottom.webp 320x240 bottom-screen shot

Usage: python flashporter/make-art.py
"""
import io
import json
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCAL_REPOS = ROOT.parent
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
CATALOG = json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))
CACHE = HERE / 'cache' / 'art'
UA = {'User-Agent': 'flashporter-store-art'}
FONTS = [Path('C:/Windows/Fonts/arialbd.ttf'), Path('C:/Windows/Fonts/arial.ttf')]


def font(size):
    for path in FONTS:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def download(url, name):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if path.exists():
        return path.read_bytes()
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as response:
            body = response.read()
    except (urllib.error.HTTPError, urllib.error.URLError):
        return None
    path.write_bytes(body)
    return body


def local_or_download(repo_name, repo_slug, rel_path, cache_key):
    local = LOCAL_REPOS / repo_name / rel_path
    if local.is_file():
        return local.read_bytes()
    return download(f'https://raw.githubusercontent.com/{repo_slug}/main/{rel_path}', cache_key)


def gradient(size, top, bottom):
    w, h = size
    image = Image.new('RGB', size)
    px = image.load()
    for y in range(h):
        t = y / max(1, h - 1)
        color = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = color
    return image


def hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def mix(color, other, t):
    return tuple(round(color[i] + (other[i] - color[i]) * t) for i in range(3))


def circular_badge(emblem, diameter):
    """Draws the FlashPorter avatar as a clean circular badge with a subtle metallic rim."""
    ss = 4
    d = diameter * ss
    canvas = Image.new('RGBA', (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # Soft outer rim matching the store's icon aesthetic
    draw.ellipse((0, 0, d - 1, d - 1), fill=(215, 222, 228, 255))
    rim = max(2, int(round(d * 0.035)))
    inner = d - rim * 2
    disc = emblem.resize((inner, inner), Image.Resampling.LANCZOS)
    mask = Image.new('L', (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    canvas.paste(disc, (rim, rim), mask)
    ring = Image.new('RGBA', (d, d), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((rim, rim, d - 1 - rim, d - 1 - rim),
                                 outline=(255, 255, 255, 65), width=max(1, ss))
    canvas.alpha_composite(ring)
    return canvas.resize((diameter, diameter), Image.Resampling.LANCZOS)


def monogram(text, color, size=(192, 192)):
    image = gradient(size, mix(color, (255, 255, 255), .22), mix(color, (0, 0, 0), .45)).convert('RGBA')
    draw = ImageDraw.Draw(image)
    initials = ''.join(part[0] for part in text.split()[:3]).upper() or text[:2].upper()
    f = font(int(size[1] * .42))
    box = draw.textbbox((0, 0), initials, font=f)
    draw.text(((size[0] - (box[2] - box[0])) / 2 - box[0], (size[1] - (box[3] - box[1])) / 2 - box[1]),
              initials, font=f, fill=(255, 255, 255, 235))
    return image


def fit_text(draw, text, max_width, start, minimum=14):
    size = start
    while size > minimum:
        f = font(size)
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_width:
            return f
        size -= 2
    return font(minimum)


def background(title, color, size=(800, 530)):
    image = gradient(size, mix(color, (8, 10, 16), .72), mix(color, (8, 10, 16), .94)).convert('RGBA')
    draw = ImageDraw.Draw(image, 'RGBA')
    for i in range(6):
        r = 120 + i * 70
        draw.ellipse((size[0] - r * 1.2 + i * 25, size[1] - r + i * 20, size[0] + r + i * 25, size[1] + r + i * 20),
                     fill=(*color, 14))
    f = fit_text(draw, title, size[0] - 120, 64)
    draw.text((60, size[1] - 210), title, font=f, fill=(255, 255, 255, 245))
    small = font(24)
    draw.text((62, size[1] - 140), 'FlashPorter', font=small, fill=(*color, 255))
    return image


def avatar():
    body = download('https://avatars.githubusercontent.com/u/364830814?s=400&v=4', 'org-avatar.png')
    if not body:
        return monogram('FlashPorter', hex_rgb(BRAND['colors'][0]), (400, 400))
    return Image.open(io.BytesIO(body)).convert('RGBA').resize((400, 400), Image.Resampling.LANCZOS)


def save_webp(image, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, 'WEBP', quality=90, method=4)


def split_3ds_screenshot(raw_bytes):
    """Splits a 400x480 dual-screen 3DS capture into (400x240 top, 320x240 bottom)."""
    im = Image.open(io.BytesIO(raw_bytes)).convert('RGB')
    w, h = im.size
    if w == 400 and h == 480:
        top = im.crop((0, 0, 400, 240))
        bottom = im.crop((40, 240, 360, 480))
        return top, bottom
    top = ImageOps.fit(im, (400, 240), Image.Resampling.LANCZOS)
    return top, None


def main():
    emblem = avatar()
    (ROOT / 'assets/brand').mkdir(parents=True, exist_ok=True)
    emblem.save(ROOT / 'assets/brand/forge-icon.png')
    emblem.resize((48, 48), Image.Resampling.LANCZOS).save(ROOT / '3ds/meta/icon.png')
    emblem.resize((256, 128), Image.Resampling.LANCZOS).save(ROOT / '3ds/meta/banner.png')

    portrait = Image.new('RGBA', (108, 142), (0, 0, 0, 0))
    badge = circular_badge(emblem, 102)
    portrait.alpha_composite(badge, (3, 20))
    (ROOT / 'assets/reader-data').mkdir(parents=True, exist_ok=True)
    portrait.save(ROOT / 'assets/reader-data/portrait.png')

    total_shots = 0
    for app in CATALOG['apps']:
        name = app['id']
        repo = app['repo']
        color = hex_rgb(app['color'])
        folder = ROOT / 'assets/flashporter' / name
        icon_sampling = Image.Resampling.NEAREST if app.get('pixelIcon') else Image.Resampling.LANCZOS

        icon = None
        for candidate in ('home/3ds/icon.png', 'home/icon.png', 'tools/home/icon.png', 'icon.png'):
            body = local_or_download(name, repo, candidate, f"{name}-{candidate.replace('/', '-')}")
            if body:
                icon = Image.open(io.BytesIO(body)).convert('RGBA').resize((192, 192), icon_sampling)
                break
        if icon is None:
            icon = circular_badge(emblem, 192) if name == BRAND['app']['engineRepo'] else monogram(app['title'], color)
        save_webp(icon, folder / 'icon.webp')

        bg = None
        for candidate in ('home/3ds/banner.png', 'home/banner.png', 'banner.png'):
            body = local_or_download(name, repo, candidate, f"{name}-{candidate.replace('/', '-')}")
            if body:
                image = Image.open(io.BytesIO(body)).convert('RGB')
                bg = ImageOps.fit(image, (800, 530), Image.Resampling.LANCZOS).convert('RGBA')
                break
        if bg is None:
            bg = background(app['title'], color)
        save_webp(bg, folder / 'background.webp')

        # Dual-screen 3DS screenshots
        shots_dir = folder / 'shots'
        if shots_dir.exists():
            for old in shots_dir.glob('*.webp'):
                old.unlink()
        local_shots_dir = LOCAL_REPOS / name / 'screenshots'
        raw_shots = sorted(local_shots_dir.glob('*.png'))[:len(app.get('shots') or [])] if local_shots_dir.is_dir() else []
        for idx, shot_meta in enumerate(app.get('shots') or []):
            raw_bytes = raw_shots[idx].read_bytes() if idx < len(raw_shots) else local_or_download(
                name, repo, f'screenshots/{idx + 1}.png', f'{name}-shot-{idx + 1}.png'
            )
            if not raw_bytes:
                continue
            top, bottom = split_3ds_screenshot(raw_bytes)
            save_webp(top, ROOT / shot_meta['top'])
            if bottom is not None and shot_meta.get('bottom'):
                save_webp(bottom, ROOT / shot_meta['bottom'])
            total_shots += 1
        print(f"{name:16s} icon + background + {len(app.get('shots') or [])} shots")
    print(f'done: {len(CATALOG["apps"])} apps, {total_shots} screenshots')


if __name__ == '__main__':
    main()
