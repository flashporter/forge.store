#!/usr/bin/env python3
"""Builds FlashPorter's own offline GitHub reader data (FGH2) and clears upstream leftovers.

Fetches public GitHub API responses for the `flashporter` organization and every
repository in flashporter/catalog.json using `gh api`, strips any private/permission
metadata, writes CRC-checked FGH2 files into 3ds/romfs/reader-data/ and updates
assets/reader-data/manifest.json + pages.json. Also removes EstebanPdN's leftover
reader-art images so the CIA ships zero upstream personal assets.

Usage: python flashporter/make-reader-data.py
"""
import datetime
import hashlib
import json
import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
CATALOG = json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))
JSON_ACCEPT = 'application/vnd.github+json'
RAW_ACCEPT = 'application/vnd.github.raw+json'


def gh_fetch(endpoint, accept):
    proc = subprocess.run(
        ['gh', 'api', '-H', f'Accept: {accept}', endpoint],
        capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45,
    )
    if proc.returncode != 0:
        return None
    body = proc.stdout
    if accept == JSON_ACCEPT:
        data = json.loads(body)
        if isinstance(data, dict):
            if data.get('private'):
                return None
            data.pop('permissions', None)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    item.pop('permissions', None)
        body = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    return body


def main():
    if not shutil.which('gh'):
        raise SystemExit('gh CLI is required to build FlashPorter offline reader data')

    org = BRAND['organization']
    repos = sorted({a['repo'] for a in CATALOG['apps'] if a.get('repo')} | {BRAND['repository']})
    targets = [
        (f'https://api.github.com/users/{org}', JSON_ACCEPT),
        (f'https://api.github.com/users/{org}/repos?sort=pushed&per_page=40', JSON_ACCEPT),
    ]
    for repo in repos:
        targets.append((f'https://api.github.com/repos/{repo}', JSON_ACCEPT))
        targets.append((f'https://api.github.com/repos/{repo}/readme', RAW_ACCEPT))
        targets.append((f'https://api.github.com/repos/{repo}/releases?per_page=12', JSON_ACCEPT))
        targets.append((f'https://api.github.com/repos/{repo}/commits?per_page=10', JSON_ACCEPT))

    captured = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    captured_iso = captured.isoformat().replace('+00:00', 'Z')
    stamp = int(captured.timestamp())

    out_dir = ROOT / '3ds/romfs/reader-data'
    out_dir.mkdir(parents=True, exist_ok=True)
    report = []
    pages = {}
    written_names = set()

    for url, accept in targets:
        endpoint = url.removeprefix('https://api.github.com/')
        body = gh_fetch(endpoint, accept)
        if not body:
            print(f'SKIP (unavailable): {endpoint}')
            continue
        raw = body.encode('utf-8')
        if len(raw) > 1024 * 1024:
            print(f'SKIP (too large): {endpoint}')
            continue
        key = hashlib.sha256((url + accept).encode('utf-8')).hexdigest()
        payload = struct.pack('<4sQII', b'FGH2', stamp, len(raw), zlib.crc32(raw)) + raw
        target = out_dir / key
        target.write_bytes(payload)
        written_names.add(key)
        report.append({
            'url': url,
            'accept': accept,
            'file': target.relative_to(ROOT).as_posix(),
            'bytes': len(raw),
            'sha256': hashlib.sha256(payload).hexdigest(),
        })
        path = url.removeprefix('https://api.github.com')
        if accept == RAW_ACCEPT:
            pages['html:' + path] = f'<pre>{body}</pre>'
        else:
            pages['json:' + path] = json.loads(body)

    # Remove all stale/upstream FGH2 files not in FlashPorter's snapshot
    removed = 0
    for f in out_dir.iterdir():
        if re.fullmatch(r'[0-9a-f]{64}', f.name) and f.name not in written_names:
            f.unlink()
            removed += 1

    # Remove all stale/upstream reader-art files (EstebanPdN's personal README images)
    art_removed = 0
    for art_dir in (ROOT / '3ds/romfs/reader-art', ROOT / 'assets/reader-art'):
        if not art_dir.exists():
            continue
        for f in list(art_dir.iterdir()):
            if f.is_file() and f.name not in ('urls.json', '.gitkeep'):
                f.unlink()
                art_removed += 1
    urls_json = ROOT / 'assets/reader-art/urls.json'
    if urls_json.exists():
        urls_json.write_text('{}\n', encoding='utf-8', newline='\n')

    manifest = ROOT / 'assets/reader-data/manifest.json'
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps({'format': 'FGH2', 'captured_at': captured_iso, 'responses': report}, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8', newline='\n',
    )
    (manifest.parent / 'pages.json').write_text(
        json.dumps({'captured_at': captured_iso, 'pages': pages}, ensure_ascii=False, separators=(',', ':')) + '\n',
        encoding='utf-8', newline='\n',
    )
    total_kb = sum(r['bytes'] for r in report) // 1024
    print(f'reader-data: {len(report)} FlashPorter responses ({total_kb} KB), removed {removed} stale FGH2 + {art_removed} stale reader-art files')


if __name__ == '__main__':
    main()
