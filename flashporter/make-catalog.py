#!/usr/bin/env python3
"""Builds flashporter/catalog.json from the FlashPorter GitHub organization.

The catalog is the single source of the fork's store data. `apply.py` copies it
to catalog/forge-store.json and 3ds/romfs/catalog.json.

Uses `gh api` when authenticated (falling back to urllib), caches GitHub
responses in flashporter/cache/, reads each port's `port.json`, extracts CIA
Title IDs and versions for automatic installed-app detection, and discovers
dual-screen 3DS screenshots from each game repository.

Usage: python flashporter/make-catalog.py [--refresh]
"""
import json
import re
import shutil
import struct
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCAL_REPOS = ROOT.parent  # sibling clones (e.g. C:\Users\...\GitHub\<repo>)
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
CACHE = HERE / 'cache'
LANGS = ['es', 'en', 'pt', 'it', 'fr', 'de', 'ru', 'ja', 'tr']
UA = {'User-Agent': 'flashporter-store-catalog', 'Accept': 'application/vnd.github+json'}
HAS_GH = shutil.which('gh') is not None
SIGNATURE = {0x10000: 0x23C, 0x10001: 0x13C, 0x10002: 0x7C, 0x10003: 0x23C, 0x10004: 0x13C, 0x10005: 0x7C}

RELEASE_NOTES = {
    'es': ['Compilación nativa para Nintendo 3DS (CIA y 3DSX).', 'Consulta el historial completo en GitHub.'],
    'en': ['Native Nintendo 3DS build (CIA and 3DSX).', 'Read the full changelog on GitHub.'],
    'pt': ['Compilação nativa para Nintendo 3DS (CIA e 3DSX).', 'Veja o histórico completo no GitHub.'],
    'it': ['Build nativa per Nintendo 3DS (CIA e 3DSX).', 'Leggi il changelog completo su GitHub.'],
    'fr': ['Build natif pour Nintendo 3DS (CIA et 3DSX).', "Consultez l'historique complet sur GitHub."],
    'de': ['Nativer Nintendo-3DS-Build (CIA und 3DSX).', 'Den vollständigen Changelog gibt es auf GitHub.'],
    'ru': ['Нативная сборка для Nintendo 3DS (CIA и 3DSX).', 'Полный список изменений — на GitHub.'],
    'ja': ['Nintendo 3DS向けネイティブビルド（CIA / 3DSX）。', '変更履歴の全文は GitHub をご覧ください。'],
    'tr': ['Nintendo 3DS yerel sürümü (CIA ve 3DSX).', "Tüm değişiklik geçmişi için GitHub'a göz at."],
}

SCREEN_LABEL = {
    'es': 'Pantalla {n}',
    'en': 'Screen {n}',
    'pt': 'Tela {n}',
    'it': 'Schermo {n}',
    'fr': 'Écran {n}',
    'de': 'Bildschirm {n}',
    'ru': 'Экран {n}',
    'ja': '画面 {n}',
    'tr': 'Ekran {n}',
}

CONTROLS_PREFIX = {
    'es': 'Controles',
    'en': 'Controls',
    'pt': 'Controles',
    'it': 'Comandi',
    'fr': 'Commandes',
    'de': 'Steuerung',
    'ru': 'Управление',
    'ja': '操作',
    'tr': 'Kontroller',
}

TOUCH_WORD = {
    'es': 'Pantalla táctil',
    'en': 'Touch screen',
    'pt': 'Tela de toque',
    'it': 'Touch screen',
    'fr': 'Écran tactile',
    'de': 'Touchscreen',
    'ru': 'Сенсорный экран',
    'ja': 'タッチスクリーン',
    'tr': 'Dokunmatik ekran',
}

FEATURES_COMMON = {
    'as2c': {
        'es': 'ActionScript traducido a C nativo con FlashPorter (as2c)',
        'en': 'ActionScript translated to native C with FlashPorter (as2c)',
        'pt': 'ActionScript traduzido para C nativo com FlashPorter (as2c)',
        'it': 'ActionScript tradotto in C nativo con FlashPorter (as2c)',
        'fr': 'ActionScript traduit en C natif avec FlashPorter (as2c)',
        'de': 'ActionScript mit FlashPorter (as2c) in natives C übersetzt',
        'ru': 'ActionScript переведён в нативный C через FlashPorter (as2c)',
        'ja': 'FlashPorter (as2c) でActionScriptをネイティブCに変換',
        'tr': 'ActionScript, FlashPorter (as2c) ile yerel C koduna çevrildi',
    },
    'touch': {
        'es': 'Compatible con la pantalla táctil de Nintendo 3DS',
        'en': 'Nintendo 3DS touch screen controls',
        'pt': 'Controles na tela de toque do Nintendo 3DS',
        'it': 'Comandi sul touch screen di Nintendo 3DS',
        'fr': "Commandes sur l'écran tactile Nintendo 3DS",
        'de': 'Touchscreen-Steuerung auf dem Nintendo 3DS',
        'ru': 'Управление через сенсорный экран Nintendo 3DS',
        'ja': 'Nintendo 3DSタッチスクリーン操作に対応',
        'tr': 'Nintendo 3DS dokunmatik ekran kontrol desteği',
    },
    'buttons': {
        'es': 'Controles adaptados a cruceta y botones de 3DS',
        'en': 'Mapped to Nintendo 3DS D-Pad and face buttons',
        'pt': 'Controles mapeados para direcional e botões do 3DS',
        'it': 'Comandi mappati su D-Pad e pulsanti del 3DS',
        'fr': 'Commandes adaptées à la croix et aux boutons 3DS',
        'de': 'An Steuerkreuz und Tasten des Nintendo 3DS angepasst',
        'ru': 'Управление адаптировано под крестовину и кнопки 3DS',
        'ja': '3DSの十字ボタンと各種ボタンに操作を最適化',
        'tr': '3DS D-Pad ve aksiyon tuşlarına uyarlandı',
    },
    'both_models': {
        'es': 'Funciona en Old 3DS, 2DS y New 3DS',
        'en': 'Runs on Old 3DS, 2DS and New 3DS',
        'pt': 'Funciona no Old 3DS, 2DS e New 3DS',
        'it': 'Funziona su Old 3DS, 2DS e New 3DS',
        'fr': 'Fonctionne sur Old 3DS, 2DS et New 3DS',
        'de': 'Läuft auf Old 3DS, 2DS und New 3DS',
        'ru': 'Работает на Old 3DS, 2DS и New 3DS',
        'ja': 'Old 3DS・2DS・New 3DSすべてで動作',
        'tr': 'Old 3DS, 2DS ve New 3DS ile tam uyumlu',
    },
    'formats': {
        'es': 'Disponible en formato CIA y 3DSX con audio DSP',
        'en': 'Ships as CIA and 3DSX with DSP sound support',
        'pt': 'Disponível em CIA e 3DSX com áudio DSP',
        'it': 'Disponibile in formato CIA e 3DSX con audio DSP',
        'fr': 'Disponible en CIA et 3DSX avec audio DSP',
        'de': 'Als CIA und 3DSX mit DSP-Sound-Unterstützung',
        'ru': 'Доступно в форматах CIA и 3DSX со звуком DSP',
        'ja': 'DSP音声対応のCIA・3DSX両形式で配信',
        'tr': 'DSP ses destekli CIA ve 3DSX sürümleri hazır',
    },
}


def gh_api_json(endpoint):
    if HAS_GH:
        proc = subprocess.run(['gh', 'api', '--paginate', endpoint], capture_output=True, text=True, timeout=60)
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout)
    url = 'https://api.github.com/' + endpoint.lstrip('/')
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode('utf-8'))


def cached(name, endpoint, refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding='utf-8'))
    data = gh_api_json(endpoint)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def org_repos(refresh):
    repos = cached('repos.json', 'orgs/flashporter/repos?per_page=100', refresh=refresh)
    return [r for r in repos if not r.get('archived')]


def releases(repo, refresh):
    return cached(f'releases-{repo}.json', f'repos/flashporter/{repo}/releases?per_page=5', refresh=refresh)


def local_or_remote_text(repo, rel_path, branch='main', refresh=False):
    local = LOCAL_REPOS / repo / rel_path
    if local.is_file():
        return local.read_text(encoding='utf-8', errors='replace')
    cache_name = f'raw-{repo}-{rel_path.replace("/", "-")}'
    path = CACHE / cache_name
    if path.exists() and not refresh:
        return path.read_text(encoding='utf-8', errors='replace')
    for br in (branch, 'master'):
        url = f'https://raw.githubusercontent.com/flashporter/{repo}/{br}/{rel_path}'
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA['User-Agent']})
            with urllib.request.urlopen(req, timeout=30) as response:
                text = response.read().decode('utf-8', 'replace')
            CACHE.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
            return text
        except urllib.error.HTTPError as err:
            if err.code == 404:
                continue
            raise
    return ''


def read_port_json(repo, branch='main', refresh=False):
    text = local_or_remote_text(repo, 'port.json', branch=branch, refresh=refresh)
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


def list_screenshots(repo, branch='main', refresh=False):
    local_dir = LOCAL_REPOS / repo / 'screenshots'
    if local_dir.is_dir():
        return sorted(p.name for p in local_dir.glob('*.png'))
    cache_name = f'shots-list-{repo}.json'
    path = CACHE / cache_name
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding='utf-8'))
    try:
        items = gh_api_json(f'repos/flashporter/{repo}/contents/screenshots?ref={branch}')
        names = sorted(it['name'] for it in items if isinstance(it, dict) and str(it.get('name', '')).lower().endswith('.png'))
    except Exception:
        names = []
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(names), encoding='utf-8')
    return names


def cia_identity(head):
    """(title ID, title version) from a CIA's first 64 KiB."""
    if len(head) < 0x20:
        return None
    header, _, _, certs, ticket = struct.unpack_from('<IHHII', head, 0)
    align = lambda n: (n + 63) & ~63
    tmd = align(header) + align(certs) + align(ticket)
    if tmd + 4 > len(head):
        return None
    sig = SIGNATURE.get(struct.unpack_from('>I', head, tmd)[0])
    body = tmd + 4 + (sig or 0)
    if not sig or body + 0x9E > len(head):
        return None
    title = struct.unpack_from('>Q', head, body + 0x4C)[0]
    version = struct.unpack_from('>H', head, body + 0x9C)[0]
    return (title, version) if title >> 32 == 0x00040000 else None


def read_cia_identity(repo, asset, refresh=False):
    cache_path = CACHE / f'cia-id-{repo}.json'
    if cache_path.exists() and not refresh:
        cached_val = json.loads(cache_path.read_text(encoding='utf-8'))
        if cached_val.get('sha256') == asset.get('sha256') and cached_val.get('ciaTitle'):
            return cached_val['ciaTitle'], cached_val['ciaVersion']
    head = None
    local_cia = LOCAL_REPOS / repo / 'release' / asset['name']
    if local_cia.is_file() and local_cia.stat().st_size == asset['size']:
        head = local_cia.read_bytes()[:65536]
    if head is None:
        req = urllib.request.Request(asset['url'], headers={'User-Agent': UA['User-Agent'], 'Range': 'bytes=0-65535'})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                head = resp.read(65536)
        except Exception:
            head = None
    ident = cia_identity(head) if head else None
    if not ident:
        return None, None
    title_hex = f'{ident[0]:016x}'
    ver = ident[1]
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({'sha256': asset.get('sha256'), 'ciaTitle': title_hex, 'ciaVersion': ver}), encoding='utf-8')
    return title_hex, ver


def plain(markdown):
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', markdown)
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = text.replace('**', '').replace('__', '').replace('`', '')
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def readme_title(repo, markdown):
    match = re.search(r'^#\s+(.+)$', markdown, re.M)
    if match:
        return plain(match.group(1))
    return repo.replace('-', ' ').replace('_', ' ').title()


def readme_summary(repo, markdown, title):
    for block in re.split(r'\n\s*\n', markdown):
        block = block.strip()
        if not block or block.startswith(('#', '!', '[', '<', '```', '|', '>')):
            continue
        text = plain(block)
        if len(text) > 24:
            return text[:240]
    return f'{title} for the Nintendo 3DS.'


def clean_author(raw_author):
    if not raw_author:
        return BRAND['app']['author']
    cleaned = re.sub(r'\s*/\s*FlashPorter\s*$', '', raw_author, flags=re.I)
    cleaned = re.sub(r'\s*\([^)]*\)', '', cleaned)
    cleaned = re.sub(r',\s*music\b.*$', '', cleaned, flags=re.I).strip()
    return cleaned or BRAND['app']['author']


def localized(text):
    return {lang: text for lang in LANGS}


def controls_summary(port_json):
    """Builds a localized per-game 3DS controls highlight directly from port.json."""
    c3 = port_json.get('3ds') or {}
    raw_keys = []
    for entry in (c3.get('keys') or []):
        if isinstance(entry, (list, tuple)) and entry and isinstance(entry[0], str):
            k = entry[0].upper()
            if k not in raw_keys:
                raw_keys.append(k)
    has_touch = bool(c3.get('touch')) or ('TOUCH' in raw_keys)
    dirs = [k for k in ('LEFT', 'RIGHT', 'UP', 'DOWN') if k in raw_keys]
    ordered_btns = [k for k in ('A', 'B', 'X', 'Y', 'L', 'R', 'START', 'SELECT') if k in raw_keys]
    if not dirs and not ordered_btns and not has_touch:
        return None
    out = {}
    for lang in LANGS:
        parts = []
        if len(dirs) >= 3:
            parts.append('D-Pad')
        elif dirs:
            parts.append('D-Pad (' + '/'.join(d.title() for d in dirs) + ')')
        if ordered_btns:
            parts.append(', '.join(ordered_btns))
        if has_touch:
            parts.append(TOUCH_WORD[lang])
        out[lang] = f"{CONTROLS_PREFIX[lang]}: {' · '.join(parts)}"
    return out


def build_features(port_json, is_engine):
    if is_engine:
        return {lang: [FEATURES_COMMON['as2c'][lang], FEATURES_COMMON['both_models'][lang]] for lang in LANGS}
    ctrl = controls_summary(port_json)
    out = {}
    for lang in LANGS:
        items = []
        if ctrl:
            items.append(ctrl[lang])
        items.append(FEATURES_COMMON['as2c'][lang])
        items.append(FEATURES_COMMON['both_models'][lang])
        items.append(FEATURES_COMMON['formats'][lang])
        out[lang] = items
    return out


def release_assets(release):
    assets = {}
    for asset in release.get('assets') or []:
        name = asset.get('name') or ''
        key = 'cia' if name.lower().endswith('.cia') else '3dsx' if name.lower().endswith('.3dsx') else None
        if not key:
            continue
        item = {
            'name': name,
            'size': asset['size'],
            'url': asset['browser_download_url'],
        }
        digest = asset.get('digest') or ''
        if digest.startswith('sha256:') and len(digest) == 71:
            item['sha256'] = digest[7:]
        assets[key] = item
    return assets


def install_plan(title, assets):
    folder = '/3ds/' + re.sub(r'[\\/:*?"<>|]', '-', title).strip().rstrip('.')
    plan = {}
    if 'cia' in assets:
        cia = f"%TMP%/{assets['cia']['name']}"
        plan['cia'] = [
            {'type': 'downloadRelease', 'asset': 'cia', 'output': cia},
            {'type': 'installCia', 'file': cia},
            {'type': 'deleteFile', 'file': cia},
            {'type': 'dumpDsp'},
        ]
    if '3dsx' in assets:
        plan['3dsx'] = [
            {'type': 'mkdir', 'directory': folder + '/'},
            {'type': 'downloadRelease', 'asset': '3dsx', 'output': f"{folder}/{assets['3dsx']['name']}"},
            {'type': 'dumpDsp'},
        ]
    return plan


def sort_key(repo):
    name = repo['name']
    game_order = BRAND['app'].get('gameOrder', [])
    demo_repos = BRAND['app'].get('demoRepos', [])
    if name in game_order:
        return (0, game_order.index(name), name.lower())
    if name == BRAND['app']['engineRepo']:
        return (3, 0, name.lower())
    if name in demo_repos or name.startswith('flx') or name.endswith('demo'):
        idx = demo_repos.index(name) if name in demo_repos else 999
        return (2, idx, name.lower())
    return (1, 0, name.lower())


def main():
    refresh = '--refresh' in sys.argv
    repos = sorted(org_repos(refresh), key=sort_key)
    demo_set = set(BRAND['app'].get('demoRepos', []))
    featured_set = set(BRAND['app'].get('featuredRepos', []))
    smooth_icons = set(BRAND['app'].get('smoothIcons', []))
    app_colors = BRAND['app'].get('appColors', {})
    app_fx = BRAND['app'].get('appFx', {})
    years = BRAND['app'].get('years', {})
    taglines = BRAND['app'].get('taglines', {})
    apps = []

    for index, repo in enumerate(repos):
        name = repo['name']
        if name in BRAND['app']['skipRepos']:
            continue
        branch = repo.get('default_branch') or 'main'
        rels = [r for r in releases(name, refresh) if not r.get('draft')]
        rels.sort(key=lambda r: r.get('published_at') or '', reverse=True)
        live = next((r for r in rels if release_assets(r)), None)
        assets = release_assets(live) if live else {}
        download_count = sum(
            int(a.get('download_count') or 0)
            for r in rels
            for a in (r.get('assets') or [])
            if (a.get('state') or 'uploaded') == 'uploaded'
        )
        port_json = read_port_json(name, branch=branch, refresh=refresh)
        markdown = local_or_remote_text(name, 'README.md', branch=branch, refresh=refresh)
        title = port_json.get('title') or readme_title(name, markdown)
        summary = readme_summary(name, markdown, title)
        author = clean_author(port_json.get('author'))
        is_engine = name == BRAND['app']['engineRepo']
        is_demo = (not is_engine) and (name in demo_set or name.startswith('flx') or name.endswith('demo'))
        category = (
            BRAND['app']['toolCategory'] if is_engine
            else BRAND['app']['demoCategory'] if is_demo
            else BRAND['app']['category']
        )
        color = app_colors.get(name) or BRAND['colors'][index % len(BRAND['colors'])]
        fx = app_fx.get(name, 'sparkles')
        origin = {'platform': 'Flash'}
        if name in years:
            origin['year'] = years[name]

        shot_files = list_screenshots(name, branch=branch, refresh=refresh)[:6]
        shots = [
            {
                'top': f'assets/flashporter/{name}/shots/{i + 1:02d}-top.webp',
                'bottom': f'assets/flashporter/{name}/shots/{i + 1:02d}-bottom.webp',
                'caption': {lang: SCREEN_LABEL[lang].format(n=i + 1) for lang in LANGS},
            }
            for i in range(len(shot_files))
        ]

        tagline = taglines.get(name) or localized(summary)
        description = taglines.get(name) or localized(summary)
        if name in taglines:
            # Keep the curated localized tagline, and give a fuller English/localized summary in description
            description = {
                lang: f"{taglines[name][lang]}" for lang in LANGS
            }

        app = {
            'id': name,
            'title': title,
            'fullTitle': title,
            'category': category,
            'author': author,
            'origin': origin,
            'color': color,
            'pixelIcon': (not is_engine) and (name not in smooth_icons),
            'status': 'released' if assets else 'development',
            'featured': (name in featured_set) and bool(assets),
            'repo': f'flashporter/{name}',
            'sourceUrl': f'https://github.com/flashporter/{name}',
            'stars': repo.get('stargazers_count', 0),
            'icon': f'assets/flashporter/{name}/icon.webp',
            'banner': {
                'bg': f'assets/flashporter/{name}/background.webp',
                'bgPos': '50% 50%',
                'fx': fx,
                'cardIcon': True,
                'gradient': [color, '#10131a'],
            },
            'shots': shots,
            'tagline': tagline,
            'description': description,
            'features': build_features(port_json, is_engine),
            'compat': {'o3ds': True, 'n3ds': True, 'stereo': False},
            'folder': '/3ds/' + re.sub(r'[\\/:*?"<>|]', '-', title).strip().rstrip('.') + '/',
            'releases': {},
            'install': {},
            'verifiedAt': date.today().isoformat(),
        }
        if live:
            app['downloadCount'] = download_count
            asset_updated = max((a.get('updated_at', '') for a in (live.get('assets') or [])), default='')
            stable = {
                'tag': live['tag_name'],
                'date': (asset_updated or live.get('published_at') or '')[:10],
                'publishedAt': live.get('published_at'),
                'assets': assets,
                'notes': RELEASE_NOTES,
            }
            if asset_updated:
                stable['assetUpdated'] = asset_updated
            detect_ids = []
            if 'cia' in assets:
                cia_title, cia_ver = read_cia_identity(name, assets['cia'], refresh=refresh)
                if cia_title:
                    stable['ciaTitle'] = cia_title
                    stable['ciaVersion'] = cia_ver
                    detect_ids.append((int(cia_title, 16) >> 8) & 0xFFFFFF)
            app['releases']['stable'] = stable
            app['install'] = install_plan(title, assets)
            app['releasePinned'] = True
            files = [step['output'] for step in app['install'].get('3dsx', []) if step['type'] == 'downloadRelease']
            if '3dsx' in assets:
                root_3dsx = f"%3DSX%/{assets['3dsx']['name']}"
                if root_3dsx not in files:
                    files.append(root_3dsx)
            detect = {'files': files}
            if detect_ids:
                detect['ids'] = detect_ids
            app['detect'] = detect
        apps.append(app)
        cia_note = app['releases'].get('stable', {}).get('ciaTitle', '-')
        print(f"{name:16s} {category:6s} {app['status']:11s} shots={len(shots)} cia={cia_note}  {title}")

    catalog = {
        'format': 'forge-store/1',
        'store': {
            'id': BRAND['store']['id'],
            'title': BRAND['store']['title'],
            'name': BRAND['store']['name'],
            'author': BRAND['store']['author'],
            'subtitle': BRAND['subtitle'],
            'revision': 2,
            'updated': date.today().isoformat(),
            'url': BRAND['catalogRaw'],
            'site': BRAND['site'],
            'sources': [
                {'id': 'flashporter', 'title': 'FlashPorter', 'type': 'forge-store',
                 'url': BRAND['catalogRaw'], 'enabled': True},
                {'id': 'universal-db', 'title': 'Universal-DB', 'type': 'unistore',
                 'url': 'https://db.universal-team.net/unistore/universal-db.unistore', 'enabled': False},
            ],
        },
        'vars': {'3DSX': '/3ds', 'TMP': '/3ds/flashporter/tmp', 'NDS': '/nds', 'FIRM': '/luma/payloads'},
        'globalRequirements': BRAND['globalRequirements'],
        'categories': BRAND['categories'],
        'apps': apps,
    }
    out = HERE / 'catalog.json'
    out.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'wrote {out.relative_to(ROOT)}: {len(apps)} apps')


if __name__ == '__main__':
    main()
