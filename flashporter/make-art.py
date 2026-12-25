#!/usr/bin/env python3
"""Draws all FlashPorter artwork: store emblem, HOME icon/banner, portrait, icons,
cinematic gameplay banners, and dual-screen 3DS screenshots.

- Store emblem (`assets/brand/forge-icon.png`): JPEG-noise-cleaned 400x400 emblem.
- HOME Menu icon (`3ds/meta/icon.png`): 48x48 glossy dark-carbon 3DS tile.
- Docs banner (`3ds/meta/banner.png`): proper 256x128 horizontal banner (un-squished!).
- Game icons (`icon.webp`): 4x NEAREST for pixel art, circular emblem for FlashPorter tool.
- Game banners (`background.webp`): curated scenic gameplay frame with pillarboxes
  auto-trimmed, subtle depth-of-field blur, vibrancy boost, and smooth cinema scrim
  so the crisp white title + tilted hero card pop with zero cropped/duplicate text.
- Screenshots (`shots/01-top.webp`, `01-bottom.webp`): exact 400x240 + 320x240 captures.

Usage: python flashporter/make-art.py
"""
import io
import json
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCAL_REPOS = ROOT.parent
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
CATALOG = json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))
CACHE = HERE / 'cache' / 'art'
UA = {'User-Agent': 'flashporter-store-art'}
INTER = ROOT / 'assets/fonts/inter/Inter-var.ttf'
WIN_BOLD = [Path('C:/Windows/Fonts/segoeuib.ttf'), Path('C:/Windows/Fonts/arialbd.ttf')]
WIN_REG = [Path('C:/Windows/Fonts/segoeui.ttf'), Path('C:/Windows/Fonts/arial.ttf')]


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
                    vals.append(min(ax['maximum'], max(ax['minimum'], size)))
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


def hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def clean_emblem(img):
    """Removes dark JPEG noise from the FlashPorter avatar background."""
    arr = np.asarray(img.convert('RGBA')).copy()
    dark = (arr[..., 0] < 18) & (arr[..., 1] < 18) & (arr[..., 2] < 18)
    arr[dark, :3] = [11, 12, 16]
    return Image.fromarray(arr, mode='RGBA')


def circular_badge(emblem, diameter, crimson_ring=True):
    ss = 4
    d = diameter * ss
    canvas = Image.new('RGBA', (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((0, 0, d - 1, d - 1), fill=(224, 228, 234, 255))
    rim = max(2, int(round(d * 0.04)))
    inner = d - rim * 2
    disc = emblem.resize((inner, inner), Image.Resampling.LANCZOS)
    mask = Image.new('L', (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    canvas.paste(disc, (rim, rim), mask)
    ring = Image.new('RGBA', (d, d), (0, 0, 0, 0))
    col = (230, 36, 41, 135) if crimson_ring else (255, 255, 255, 75)
    ImageDraw.Draw(ring).ellipse((rim, rim, d - 1 - rim, d - 1 - rim), outline=col, width=max(1, ss))
    canvas.alpha_composite(ring)
    return canvas.resize((diameter, diameter), Image.Resampling.LANCZOS)


def make_home_icon(emblem):
    """Glossy 48x48 Nintendo 3DS HOME Menu icon."""
    ss = 4
    s = 48 * ss
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) / float(s)
    # Deep carbon-crimson vertical gradient backdrop
    r = 18 + 26 * np.clip(1.0 - yy * 1.4, 0, 1) * np.clip(1.0 - np.abs(xx - 0.5) * 1.6, 0, 1)
    g = 19 + 4 * (1.0 - yy)
    b = 25 + 6 * (1.0 - yy)
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    arr[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    arr[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    arr[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    arr[..., 3] = 255
    tile = Image.fromarray(arr, mode='RGBA')

    # Crisp circular emblem centered inside with subtle breathing room
    pad = int(round(s * 0.09))
    badge_d = s - pad * 2
    disc = emblem.resize((badge_d, badge_d), Image.Resampling.LANCZOS)
    mask = Image.new('L', (badge_d, badge_d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, badge_d - 1, badge_d - 1), fill=255)
    tile.paste(disc, (pad, pad), mask)

    # Subtle crimson border + soft top gloss highlight
    overlay = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((pad, pad, s - 1 - pad, s - 1 - pad), outline=(230, 36, 41, 140), width=ss)
    od.ellipse((-s * 0.15, -s * 0.55, s * 1.15, s * 0.42), fill=(255, 255, 255, 22))
    od.rectangle((0, 0, s - 1, s - 1), outline=(255, 255, 255, 36), width=ss)
    tile.alpha_composite(overlay)
    return tile.resize((48, 48), Image.Resampling.LANCZOS).convert('RGB')


def make_docs_banner(emblem):
    """Proper 256x128 horizontal banner for README / docs (zero aspect distortion)."""
    ss = 2
    w, h = 256 * ss, 128 * ss
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    base = np.array([21.0, 22.0, 27.0], dtype=np.float32)
    r1 = np.sqrt(((nx - 0.18) / 0.55) ** 2 + ((ny - 0.50) / 0.85) ** 2)
    a1 = (0.34 * np.clip(1.0 - r1, 0, 1) ** 1.6)[..., None]
    c1 = np.array([230.0, 36.0, 41.0], dtype=np.float32)
    rgb = base * (1.0 - a1) + c1 * a1
    # Subtle dot matrix
    dx, dy = (xx % 14.0) - 7.0, (yy % 14.0) - 7.0
    dot = (0.09 * np.clip((2.0 - np.sqrt(dx * dx + dy * dy)) / 1.0, 0, 1))[..., None]
    rgb = rgb * (1.0 - dot) + np.array([200.0, 205.0, 215.0]) * dot
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[..., 3] = 255
    img = Image.fromarray(arr, mode='RGBA')

    badge = circular_badge(emblem, int(h * 0.68), crimson_ring=True)
    img.alpha_composite(badge, (int(w * 0.06), (h - badge.height) // 2))

    draw = ImageDraw.Draw(img)
    fb = load_font(33, bold=True)
    fl = load_font(33, bold=False)
    fs = load_font(16, bold=False)
    tx = int(w * 0.05) + badge.width + 18
    by = int(h * 0.52)
    wb = draw.textlength('flashporter.', font=fb)
    draw.text((tx, by), 'flashporter.', font=fb, fill=(242, 54, 60, 255), anchor='ls')
    draw.text((tx + wb, by), 'store', font=fl, fill=(244, 245, 248, 255), anchor='ls')
    draw.text((tx + 2, by + 28), 'Nintendo 3DS Flash game store', font=fs, fill=(182, 190, 202, 255), anchor='ls')
    return img.resize((256, 128), Image.Resampling.LANCZOS).convert('RGB')


def make_engine_banner(emblem, color):
    """Sleek studio hero banner for the FlashPorter engine/compiler entry."""
    w, h = 800, 530
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    base = np.array([24.0, 25.0, 34.0], dtype=np.float32)
    r1 = np.sqrt(((nx - 0.70) / 0.65) ** 2 + ((ny - 0.40) / 0.76) ** 2)
    a1 = (0.68 * np.clip(1.0 - r1, 0, 1) ** 1.35)[..., None]
    c1 = np.array(color, dtype=np.float32)
    r2 = np.sqrt(((nx - 0.14) / 0.60) ** 2 + ((ny - 0.85) / 0.68) ** 2)
    a2 = (0.28 * np.clip(1.0 - r2, 0, 1) ** 1.4)[..., None]
    c2 = np.array([78.0, 108.0, 172.0], dtype=np.float32)
    rgb = base * (1 - a1) + c1 * a1
    rgb = rgb * (1 - a2) + c2 * a2
    dx, dy = (xx % 20.0) - 10.0, (yy % 20.0) - 10.0
    dot = (0.16 * np.clip((2.4 - np.sqrt(dx * dx + dy * dy)) / 1.0, 0, 1))[..., None]
    rgb = rgb * (1 - dot) + np.array([240.0, 244.0, 252.0]) * dot
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[..., 3] = 255
    img = Image.fromarray(arr, mode='RGBA')
    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for rad in (120, 195, 280, 380):
        od.ellipse((570 - rad, 220 - rad, 570 + rad, 220 + rad), outline=(255, 255, 255, 36), width=2)
    img.alpha_composite(overlay)
    # Soft emblem watermark on the right side
    mark = circular_badge(emblem, 260, crimson_ring=True)
    mark_arr = np.asarray(mark).copy()
    mark_arr[..., 3] = (mark_arr[..., 3].astype(np.float32) * 0.42).astype(np.uint8)
    img.alpha_composite(Image.fromarray(mark_arr, mode='RGBA'), (440, 90))
    return img


def padded_banner_art(raw_banner_bytes, color):
    """Frames a 256x128 art banner into 800x530 with edge-extended top/bottom glow (zero cropping)."""
    src = Image.open(io.BytesIO(raw_banner_bytes)).convert('RGB')
    w, h = 800, 530
    scaled_h = round(src.height * w / src.width)
    scaled = src.resize((w, scaled_h), Image.Resampling.LANCZOS)
    canvas = Image.new('RGB', (w, h))
    y0 = max(0, (h - scaled_h) // 2)
    # Fill top & bottom margins by smoothly stretching edge rows + color glow
    arr_s = np.asarray(scaled)
    canvas_arr = np.zeros((h, w, 3), dtype=np.uint8)
    if y0 > 0:
        canvas_arr[:y0] = arr_s[0:1]
    paste_h = min(scaled_h, h - y0)
    canvas_arr[y0:y0 + paste_h] = arr_s[:paste_h]
    if y0 + paste_h < h:
        canvas_arr[y0 + paste_h:] = arr_s[-1:]
    canvas = Image.fromarray(canvas_arr, mode='RGB')
    canvas = ImageEnhance.Color(canvas).enhance(1.16)
    canvas = ImageEnhance.Brightness(canvas).enhance(1.08)
    arr = np.asarray(canvas, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    # Gentle accent radiance so even dark retro demos look luminous & vivid
    glow_r = np.sqrt(((nx - 0.50) / 0.72) ** 2 + ((ny - 0.45) / 0.75) ** 2)
    glow_a = (0.20 * np.clip(1.0 - glow_r, 0.0, 1.0) ** 1.4)[..., None]
    arr = arr * (1.0 - glow_a) + np.array(color, dtype=np.float32) * glow_a
    bot_scrim = (0.36 * np.clip((ny - 0.62) / 0.38, 0.0, 1.0) ** 1.4)[..., None]
    tint = np.array(color, dtype=np.float32) * 0.25 + np.array([12.0, 14.0, 20.0], dtype=np.float32) * 0.75
    arr = arr * (1.0 - bot_scrim) + tint * bot_scrim
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    out[..., 3] = 255
    return Image.fromarray(out, mode='RGBA')


def trim_pillarboxes(im, crop_top=0.0):
    """Removes pure-black sidebars from 4:3 Flash captures and optional top title slice."""
    w, h = im.size
    if crop_top > 0:
        im = im.crop((0, int(round(h * crop_top)), w, h))
        w, h = im.size
    arr = np.asarray(im.convert('RGB'))
    col_max = arr.max(axis=(0, 2))
    active = np.flatnonzero(col_max > 14)
    if len(active) >= int(w * 0.45):
        left, right = int(active[0]), int(active[-1]) + 1
        if right - left >= int(w * 0.48):
            im = im.crop((left, 0, right, h))
    return im


def cinematic_banner(raw_img, color, crop_top=0.0):
    """Turns a scenic gameplay capture into a clean 800x530 depth-of-field hero banner."""
    trimmed = trim_pillarboxes(raw_img, crop_top=crop_top)
    w, h = 800, 530
    fitted = ImageOps.fit(trimmed.convert('RGB'), (w, h), Image.Resampling.LANCZOS)
    src_mean = float(np.asarray(fitted, dtype=np.float32).mean())
    fitted = ImageEnhance.Color(fitted).enhance(1.22)
    fitted = ImageEnhance.Contrast(fitted).enhance(1.06)
    if src_mean < 65.0:
        fitted = ImageEnhance.Brightness(fitted).enhance(1.22)
    fitted = fitted.filter(ImageFilter.GaussianBlur(radius=1.5))

    # Rich left + bottom directional scrim (lighter on naturally dark scenes so detail stays vivid)
    arr = np.asarray(fitted, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    scrim_scale = 0.55 if src_mean < 65.0 else 1.0
    left_scrim = (0.30 * scrim_scale * np.clip(1.0 - nx / 0.60, 0.0, 1.0) ** 1.3)[..., None]
    bot_scrim = (0.48 * scrim_scale * np.clip((ny - 0.50) / 0.50, 0.0, 1.0) ** 1.4)[..., None]
    tint = np.array(color, dtype=np.float32) * 0.28 + np.array([12.0, 14.0, 20.0], dtype=np.float32) * 0.72
    arr = arr * (1.0 - left_scrim) + tint * left_scrim
    arr = arr * (1.0 - bot_scrim) + tint * bot_scrim
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    out[..., 3] = 255
    return Image.fromarray(out, mode='RGBA')


def avatar():
    body = download('https://avatars.githubusercontent.com/u/364830814?s=400&v=4', 'org-avatar.png')
    if not body:
        raise SystemExit('Could not fetch FlashPorter org avatar')
    return clean_emblem(Image.open(io.BytesIO(body)).convert('RGBA').resize((400, 400), Image.Resampling.LANCZOS))


def save_webp(image, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, 'WEBP', quality=90, method=4)


def split_3ds_screenshot(raw_bytes):
    im = Image.open(io.BytesIO(raw_bytes)).convert('RGB')
    w, h = im.size
    if w == 400 and h == 480:
        return im.crop((0, 0, 400, 240)), im.crop((40, 240, 360, 480))
    return ImageOps.fit(im, (400, 240), Image.Resampling.LANCZOS), None


def main():
    emblem = avatar()
    (ROOT / 'assets/brand').mkdir(parents=True, exist_ok=True)
    emblem.save(ROOT / 'assets/brand/forge-icon.png')
    make_home_icon(emblem).save(ROOT / '3ds/meta/icon.png')
    make_docs_banner(emblem).save(ROOT / '3ds/meta/banner.png')

    portrait = Image.new('RGBA', (108, 142), (0, 0, 0, 0))
    badge = circular_badge(emblem, 102, crimson_ring=True)
    portrait.alpha_composite(badge, (3, 20))
    (ROOT / 'assets/reader-data').mkdir(parents=True, exist_ok=True)
    portrait.save(ROOT / 'assets/reader-data/portrait.png')

    banner_shots_cfg = BRAND['app'].get('bannerShots', {})
    total_shots = 0
    for app in CATALOG['apps']:
        name = app['id']
        repo = app['repo']
        color = hex_rgb(app['color'])
        folder = ROOT / 'assets/flashporter' / name
        icon_sampling = Image.Resampling.NEAREST if app.get('pixelIcon') else Image.Resampling.LANCZOS

        # Icon (use the real FlashPorter emblem for the engine tool entry!)
        if name == BRAND['app']['engineRepo']:
            icon = circular_badge(emblem, 192, crimson_ring=True)
        else:
            icon = None
            for candidate in ('home/3ds/icon.png', 'home/icon.png', 'tools/home/icon.png', 'icon.png'):
                body = local_or_download(name, repo, candidate, f"{name}-{candidate.replace('/', '-')}")
                if body:
                    icon = Image.open(io.BytesIO(body)).convert('RGBA').resize((192, 192), icon_sampling)
                    break
            if icon is None:
                icon = circular_badge(emblem, 192, crimson_ring=True)
        save_webp(icon, folder / 'icon.webp')

        # Split dual-screen 3DS screenshots first so we can compose scenic banners from them
        shots_dir = folder / 'shots'
        if shots_dir.exists():
            for old in shots_dir.glob('*.webp'):
                old.unlink()
        local_shots_dir = LOCAL_REPOS / name / 'screenshots'
        raw_shots = sorted(local_shots_dir.glob('*.png'))[:len(app.get('shots') or [])] if local_shots_dir.is_dir() else []
        cached_list_file = HERE / 'cache' / f'shots-list-{name}.json'
        remote_shot_names = json.loads(cached_list_file.read_text(encoding='utf-8')) if cached_list_file.is_file() else []
        top_captures = []
        for idx, shot_meta in enumerate(app.get('shots') or []):
            if idx < len(raw_shots):
                raw_bytes = raw_shots[idx].read_bytes()
            else:
                fname = remote_shot_names[idx] if idx < len(remote_shot_names) else f'{idx + 1}.png'
                raw_bytes = local_or_download(name, repo, f'screenshots/{fname}', f'{name}-shot-{fname}')
            if not raw_bytes:
                continue
            top, bottom = split_3ds_screenshot(raw_bytes)
            top_captures.append(top)
            save_webp(top, ROOT / shot_meta['top'])
            if bottom is not None and shot_meta.get('bottom'):
                save_webp(bottom, ROOT / shot_meta['bottom'])
            total_shots += 1

        # Hero banner: cinematic gameplay scenery; for sparse black-screen demos fall back
        # to their colorful home/3ds/banner.png padded cleanly without side-cropping!
        if name == BRAND['app']['engineRepo']:
            bg = make_engine_banner(emblem, color)
        elif top_captures:
            cfg = banner_shots_cfg.get(name) or {}
            pick_idx = min(cfg.get('index', 0), len(top_captures) - 1)
            raw_shot = top_captures[pick_idx]
            shot_mean = float(np.asarray(trim_pillarboxes(raw_shot, float(cfg.get('cropTop', 0.0))), dtype=np.float32).mean())
            if app.get('category') == 'demos' and shot_mean < 45.0:
                banner_body = None
                for candidate in ('home/3ds/banner.png', 'home/banner.png', 'banner.png'):
                    banner_body = local_or_download(name, repo, candidate, f"{name}-{candidate.replace('/', '-')}")
                    if banner_body:
                        break
                bg = padded_banner_art(banner_body, color) if banner_body else cinematic_banner(raw_shot, color)
            else:
                bg = cinematic_banner(raw_shot, color, crop_top=float(cfg.get('cropTop', 0.0)))
        else:
            bg = make_engine_banner(emblem, color)
        save_webp(bg, folder / 'background.webp')
        print(f"{name:16s} icon + scenic banner + {len(top_captures)} shots")
    print(f'done: {len(CATALOG["apps"])} apps, {total_shots} screenshots')


if __name__ == '__main__':
    main()
