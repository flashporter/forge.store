#!/usr/bin/env python3
"""Applies the FlashPorter overlay to the forge.store tree.

Every change is reproducible from this repository's overlay files, which is what
keeps the fork rebaseable: after `git rebase upstream/main`, resolve conflicts by
taking upstream's version of the generated files, then run this script again.

  flashporter/brand.json     identity, repository, categories and requirements
  flashporter/catalog.json   the store catalog (made by make-catalog.py)
  flashporter/make-art.py    the artwork referenced by the catalog

Generated paths: catalog/forge-store.json, 3ds/romfs/catalog.json,
assets/store-resources/manifest.json, 3ds/romfs/media.json and the brand strings
listed in RULES below.

Usage: python flashporter/apply.py [--check]
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
REPO = BRAND['repository']
BRANCH = BRAND.get('branch', 'main')
ORG = BRAND['organization']
SITE = BRAND['site']

# (path or glob, pattern, replacement, is_regex)
RULES = [
    # Web reference
    ('src/js/core/i18n.js', "'intro.tagline': 'Tienda de ports para Nintendo 3DS'",
     "'intro.tagline': 'Tienda de juegos Flash para Nintendo 3DS'", False),
    ('src/js/core/i18n.js', "'intro.tagline': 'Nintendo 3DS port store'",
     "'intro.tagline': 'Nintendo 3DS Flash game store'", False),
    ('src/js/i18n/de.js', "'intro.tagline': 'Shop für Nintendo-3DS-Ports'",
     "'intro.tagline': 'Flash-Spiele-Shop für Nintendo 3DS'", False),
    ('src/js/i18n/fr.js', "'intro.tagline': 'Boutique de portages Nintendo 3DS'",
     "'intro.tagline': 'Boutique de jeux Flash pour Nintendo 3DS'", False),
    ('src/js/i18n/it.js', "'intro.tagline': 'Negozio di port per Nintendo 3DS'",
     "'intro.tagline': 'Negozio di giochi Flash per Nintendo 3DS'", False),
    ('src/js/i18n/pt.js', "'intro.tagline': 'Loja de portes para Nintendo 3DS'",
     "'intro.tagline': 'Loja de jogos Flash para Nintendo 3DS'", False),
    ('src/js/i18n/ru.js', "'intro.tagline': 'Магазин портов для Nintendo 3DS'",
     "'intro.tagline': 'Магазин Flash-игр для Nintendo 3DS'", False),
    ('src/js/i18n/ja.js', "'intro.tagline': 'Nintendo 3DS移植ストア'",
     "'intro.tagline': 'Nintendo 3DS向けFlashゲームストア'", False),
    ('src/js/core/i18n.js', "'forge.enter': 'Enter your code to enable Forge Mode.'",
     "'forge.enter': 'Enter your code to enable FlashPorter Mode.'", False),
    ('src/js/core/i18n.js', "'forge.enter': 'Introduce tu código para activar Forge Mode.'",
     "'forge.enter': 'Introduce tu código para activar FlashPorter Mode.'", False),
    ('src/js/core/i18n.js', "'forge.enabled': 'forge mode enabled'",
     "'forge.enabled': 'flashporter mode enabled'", False),
    ('src/js/core/i18n.js', "'forge.ready': 'Forge unlocked'",
     "'forge.ready': 'FlashPorter unlocked'", False),
    ('src/js/core/i18n.js', "'forge.ready': 'Forja activada'",
     "'forge.ready': 'FlashPorter activado'", False),
    ('src/js/scenes/search.js', "h('small.secret-eyebrow', 'FORGE MODE')",
     "h('small.secret-eyebrow', 'FLASHPORTER MODE')", False),
    ('src/js/scenes/sdcard.js', "h('span.chip.amber', 'forge.store')",
     "h('span.chip.amber', 'flashporter.store')", False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "Este port aún se está forjando"',
     '"detail.devTitle": "Este port aún está en desarrollo"', False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "This port is still being forged"',
     '"detail.devTitle": "This port is still in development"', False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "Este porte ainda está sendo forjado"',
     '"detail.devTitle": "Este porte ainda está em desenvolvimento"', False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "Questo port è ancora in forgiatura"',
     '"detail.devTitle": "Questo port è ancora in sviluppo"', False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "Ce portage est encore en forge"',
     '"detail.devTitle": "Ce portage est encore en développement"', False),
    ('3ds/romfs/strings.json', '"detail.devTitle": "Dieser Port wird noch geschmiedet"',
     '"detail.devTitle": "Dieser Port ist noch in Entwicklung"', False),
    ('src/js/core/i18n.js', "'detail.devTitle': 'Este port aún se está forjando'",
     "'detail.devTitle': 'Este port aún está en desarrollo'", False),
    ('src/js/core/i18n.js', "'detail.devTitle': 'This port is still being forged'",
     "'detail.devTitle': 'This port is still in development'", False),
    ('src/js/i18n/pt.js', "'detail.devTitle': 'Este porte ainda está sendo forjado'",
     "'detail.devTitle': 'Este porte ainda está em desenvolvimento'", False),
    ('src/js/i18n/it.js', "'detail.devTitle': 'Questo port è ancora in forgiatura'",
     "'detail.devTitle': 'Questo port è ancora in sviluppo'", False),
    ('src/js/i18n/fr.js', "'detail.devTitle': 'Ce portage est encore en forge'",
     "'detail.devTitle': 'Ce portage est encore en développement'", False),
    ('src/js/i18n/de.js', "'detail.devTitle': 'Dieser Port wird noch geschmiedet'",
     "'detail.devTitle': 'Dieser Port ist noch in Entwicklung'", False),
    ('src/js/scenes/intro.js', r"'esteban[’']s ',\s*h\('b', 'forge\.'\)", "h('b', 'flashporter'), '.'", True),
    ('src/js/scenes/homemenu.js', r"'esteban[’']s ',\s*h\('b', 'forge\.'\)", "h('b', 'flashporter'), '.'", True),
    ('src/js/scenes/homemenu.js', r"title: 'forge\.store'", "title: 'flashporter.store'", True),
    ('src/js/ui/components.js', r"h\('b', 'forge\.'\), 'store'", "h('b', 'flashporter.'), 'store'", True),
    ('src/js/scenes/settings.js', r"h\('b', 'forge\.'\), 'store'", "h('b', 'flashporter.'), 'store'", True),
    ('src/js/scenes/settings.js', r'"Esteban\'s Forge"', '"FlashPorter"', True),
    ('src/js/scenes/github.js', r"'EstebanPdN'", f"'{ORG}'", True),
    ('src/js/core/ghapi.js', r'EstebanPdN', ORG, True),
    ('src/js/i18n/*.js', r"Esteban(?:\\u0027|\\'|'|’)s(?:-|\s)Forge", 'FlashPorter', True),
    ('src/js/core/i18n.js', r"Esteban(?:\\u0027|\\'|'|’)s(?:-|\s)Forge", 'FlashPorter', True),
    ('src/js/scenes/intro.js', r"Esteban('|’)s Forge", 'FlashPorter', True),
    ('src/css/intro.css', r"Esteban('|’)s Forge", 'FlashPorter', True),
    ('3ds/romfs/strings.json', r"Esteban(?:\\u0027|\\'|'|’)s(?:-|\s)Forge", 'FlashPorter', True),
    ('3ds/romfs/strings.json', r'forge\.store', 'flashporter.store', True),
    ('3ds/native-strings.json', r'forge\.store', 'flashporter.store', True),
    ('3ds/romfs/strings.json', '"intro.tagline": "Tienda de ports para Nintendo 3DS"',
     '"intro.tagline": "Tienda de juegos Flash para Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Nintendo 3DS port store"',
     '"intro.tagline": "Nintendo 3DS Flash game store"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Loja de portes para Nintendo 3DS"',
     '"intro.tagline": "Loja de jogos Flash para Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Negozio di port per Nintendo 3DS"',
     '"intro.tagline": "Negozio di giochi Flash per Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Boutique de portages Nintendo 3DS"',
     '"intro.tagline": "Boutique de jeux Flash pour Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Shop für Nintendo-3DS-Ports"',
     '"intro.tagline": "Flash-Spiele-Shop für Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Магазин портов для Nintendo 3DS"',
     '"intro.tagline": "Магазин Flash-игр для Nintendo 3DS"', False),
    ('3ds/romfs/strings.json', '"intro.tagline": "Nintendo 3DS移植ストア"',
     '"intro.tagline": "Nintendo 3DS向けFlashゲームストア"', False),
    ('3ds/romfs/strings.json', '"forge.enter": "Enter your code to enable Forge Mode."',
     '"forge.enter": "Enter your code to enable FlashPorter Mode."', False),
    ('3ds/romfs/strings.json', '"forge.enter": "Introduce tu código para activar Forge Mode."',
     '"forge.enter": "Introduce tu código para activar FlashPorter Mode."', False),
    ('3ds/romfs/strings.json', '"forge.enabled": "forge mode enabled"',
     '"forge.enabled": "flashporter mode enabled"', False),
    ('3ds/romfs/strings.json', '"forge.ready": "Forge unlocked"',
     '"forge.ready": "FlashPorter unlocked"', False),
    ('3ds/romfs/strings.json', '"forge.ready": "Forja activada"',
     '"forge.ready": "FlashPorter activado"', False),
    ('3ds/source/panels.inc', r'text_style\("FORGE MODE"', 'text_style("FLASHPORTER MODE"', True),
    ('3ds/source/scenes.c', r'return "Forge Mode";', 'return "FlashPorter Mode";', True),
    ('index.html', r'<title>forge\.store', '<title>flashporter.store', True),
    ('index.html', r'<span>esteban’s <b>forge\.</b></span>', '<span><b>flashporter</b>.store</span>', True),
    # Native interface strings & FlashPorter Crimson theme
    ('3ds/source/common.h', r'#define FORGE 0xff8a1f', '#define FORGE 0xe62429', True),
    ('3ds/source/common.h', r'#define FORGE2 0xff5a2c', '#define FORGE2 0xff4d3a', True),
    ('3ds/source/scenes.c',
     r'TH = \(Theme\)\{0x1b1c1f, 0xeef1f2, 0xc2ccd1, 0xa1b0b8, 0x26282c, 0x2f3236, 0x3a3d42, 0x26282c,\r?\n\s+0xffffff, 0xa3c6b8, 0xf1f2f3, 0x6cc3a5, 0xffa63d, \.97f,\s+\.16f,\s+true\};',
     'TH = (Theme){0x15161b, 0xf2f3f5, 0xc4c9d1, 0x9aa3af, 0x21232a, 0x2b2e37, 0x363a45, 0x21232a,\n                     0xffffff, 0xd99699, 0xf4f5f7, 0x5cc79f, 0xff5257, .97f,     .16f,     true};',
     True),
    ('3ds/source/scenes.c',
     r'TH = \(Theme\)\{0xf4f7f8, 0x2c3e45, 0x455c66, 0x5d7079, 0xffffff, 0xeef2f4, 0xe3e9ec, 0xffffff,\r?\n\s+0x2c3e45, 0x6b8d83, 0x34464d, 0x4f9e86, 0xffa63d, \.96f,\s+\.17f,\s+false\};',
     'TH = (Theme){0xf6f5f7, 0x232930, 0x49535e, 0x6b7682, 0xffffff, 0xefeff2, 0xe4e5ea, 0xffffff,\n                     0x232930, 0x8c4a4e, 0x232930, 0x3da37d, 0xe62429, .96f,     .17f,     false};',
     True),
    ('src/css/tokens.css', r'--forge: #ff8a1f;', '--forge: #e62429;', True),
    ('src/css/tokens.css', r'--forge-2: #ff5a2c;', '--forge-2: #ff4d3a;', True),
    ('src/css/tokens.css', r'--forge-soft: #fff0e1;', '--forge-soft: #fdeaea;', True),
    ('src/css/tokens.css', r'--forge-soft: rgba\(255, 138, 31, 0\.16\);', '--forge-soft: rgba(230, 36, 41, 0.18);', True),
    ('src/css/tokens.css', r'--cursor-glow: rgba\(255, 166, 61, 0\.75\);', '--cursor-glow: rgba(230, 36, 41, 0.72);', True),
    ('src/css/tokens.css', r'--bg: #f4f7f8;', '--bg: #f6f5f7;', True),
    ('src/css/tokens.css', r'--bg-haze-1: rgba\(219, 236, 228, 0\.7\);', '--bg-haze-1: rgba(230, 36, 41, 0.08);', True),
    ('src/css/tokens.css', r'--bg-haze-2: rgba\(228, 224, 240, 0\.55\);', '--bg-haze-2: rgba(58, 72, 102, 0.07);', True),
    ('src/css/tokens.css', r'--bg: #1b1c1f;', '--bg: #15161b;', True),
    ('src/css/tokens.css', r'--bg-haze-1: rgba\(65, 109, 90, 0\.22\);', '--bg-haze-1: rgba(230, 36, 41, 0.14);', True),
    ('src/css/tokens.css', r'--bg-haze-2: rgba\(93, 75, 120, 0\.16\);', '--bg-haze-2: rgba(48, 66, 98, 0.14);', True),
    ('3ds/source/main.c', r'text_style_w\("forge\.",15,750,FONT_BRAND\)',
     'text_style_w("flashporter.",15,750,FONT_BRAND)', True),
    ('3ds/source/main.c', r'text_style\("(?:forge|flashporter)\.",bx,ty,15,750,FONT_BRAND,ink,AL_LEFT\)',
     'text_style("flashporter.",bx,ty,15,750,FONT_BRAND,rgb(FORGE,a),AL_LEFT)', True),
    ('3ds/source/scenes.c', r'text_ex_w\("forge\."', 'text_ex_w("flashporter."', True),
    ('3ds/source/scenes.c', r'text_ex\("(?:forge|flashporter)\.", 71, cy \+ 8, 15, 750, 1, -\.5f, C\(TH\.ink, sa\), AL_LEFT\)',
     'text_ex("flashporter.", 71, cy + 8, 15, 750, 1, -.5f, C(FORGE, sa), AL_LEFT)', True),
    ('3ds/source/scenes.c', r'"Esteban\'s Forge"', '"FlashPorter"', True),
    ('3ds/source/scenes.c', r'user\?"EstebanPdN":"EstebanPdN/zelda-alttp-3ds"',
     f'user?"{ORG}":"{REPO}"', True),
    ('3ds/source/github_prefetch.c', r'api\.github\.com/users/EstebanPdN', f'api.github.com/users/{ORG}', True),
    ('3ds/source/github_prefetch.c', r'readme\("EstebanPdN/EstebanPdN", "main"\)',
     f'readme("{ORG}/{ORG}", "main")', True),
    ('3ds/source/github_prefetch.c', r'"EstebanPdN/forge\.store"', f'"{REPO}"', True),
    ('3ds/source/remote_image.c', r'raw\.githubusercontent\.com/EstebanPdN/',
     f'raw.githubusercontent.com/{ORG}/', True),
    ('3ds/source/http_cache.c', r'api\.github\.com/repos/EstebanPdN/', f'api.github.com/repos/{ORG}/', True),
    ('3ds/source/catalog_remote.c', r'raw\.githubusercontent\.com/EstebanPdN/forge\.store/main',
     f'raw.githubusercontent.com/{REPO}/{BRANCH}', True),
    ('3ds/source/catalog_remote.c', r'#define SITE "https://estebanpdn\.github\.io/"',
     f'#define SITE "{SITE}"', True),
    ('3ds/source/catalog_remote.c',
     r'    const char \*old = "EstebanPdN/dusklight-3ds", \*current = "EstebanPdN/twilight-princess-3d";\r?\n    return !strcmp\(id,"dusklight"\) &&\r?\n        \(\(!strcasecmp\(repo,old\) && !strcasecmp\(other,current\)\) \|\|\r?\n         \(!strcasecmp\(repo,current\) && !strcasecmp\(other,old\)\)\);',
     '    (void)id;\n    return false;', True),
    ('3ds/source/github_profile.inc', r'!strcmp\(gh_name,"EstebanPdN"\)', f'!strcmp(gh_name,"{ORG}")', True),
    ('3ds/source/store_update.c', r'repos/EstebanPdN/forge\.store', f'repos/{REPO}', True),
    ('3ds/source/store_update.c', r'github\.com/EstebanPdN/forge\.store', f'github.com/{REPO}', True),
    ('3ds/source/media.c', r'raw\.githubusercontent\.com/EstebanPdN/forge\.store/',
     f'raw.githubusercontent.com/{REPO}/', True),
    ('3ds/source/media.c', r'github\.com/EstebanPdN/forge\.store/raw/',
     f'github.com/{REPO}/raw/', True),
    ('3ds/source/network.c', r'forge\.store/" STORE_VERSION " \(Nintendo 3DS\)',
     'flashporter.store/" STORE_VERSION " (Nintendo 3DS)', True),
    ('3ds/source/install.c', r'forge\.store/1\.0 \(Nintendo 3DS\)', 'flashporter.store/1.0 (Nintendo 3DS)', True),
    ('3ds/source/common.h', r'#define DATA_DIR "sdmc:/3ds/forge-store"', '#define DATA_DIR "sdmc:/3ds/flashporter"', True),
    ('3ds/source/install.c', r'"%TMP%", "/3ds/forge-store/tmp"', '"%TMP%", "/3ds/flashporter/tmp"', True),
    ('3ds/source/forge_mode.c', r'strncmp\(out,"/3ds/forge-store/tmp/",21\)',
     'strncmp(out,"/3ds/flashporter/tmp/",22)', True),
    ('3ds/source/forge_mode.c', r'"/3ds/forge-store/tmp/forge-%s\.cia"', '"/3ds/flashporter/tmp/forge-%s.cia"', True),
    # Package identity
    ('3ds/forge-store.rsf', r'Title\s+: forge\.store', 'Title                   : flashporter.store', True),
    ('3ds/forge-store.rsf', r'ProductCode\s+: CTR-H-FRGS', 'ProductCode             : CTR-H-FLPT', True),
    ('3ds/forge-store.rsf', r'UniqueId\s+: 0xF0F5E', 'UniqueId                : 0xF0F5F', True),
    ('3ds/source/store_version.h', r'#define STORE_TITLE_ID 0x000400000F0F5E00ULL',
     '#define STORE_TITLE_ID 0x000400000F0F5F00ULL', True),
    ('3ds/build.sh', r'"forge\.store" "Ports for Nintendo 3DS" "Esteban\'s Forge"',
     '"flashporter.store" "Flash games for Nintendo 3DS" "FlashPorter"', True),
    ('3ds/build.sh', r'-s "forge\.store" -l "[^"]*" -p "Esteban\'s Forge"',
     '-s "flashporter.store" -l "flashporter.store - Flash games for Nintendo 3DS" -p "FlashPorter"', True),
    # HOME Menu banner generator (FlashPorter Crimson Red + crisp LANCZOS medallion)
    ('3ds/tools/make-home-banner.py', r"bold=ImageFont\.truetype\(str\(out/'brand\.ttf'\),(?:88|56)\);",
     "bold=ImageFont.truetype(str(out/'brand.ttf'),46);", True),
    ('3ds/tools/make-home-banner.py', r"regular=ImageFont\.truetype\(str\(out/'brand\.ttf'\),(?:88|56)\);",
     "regular=ImageFont.truetype(str(out/'brand.ttf'),46);", True),
    ('3ds/tools/make-home-banner.py', r"ui=ImageFont\.truetype\(str\(out/'ui\.ttf'\),(?:28|24)\);",
     "ui=ImageFont.truetype(str(out/'ui.ttf'),23);", True),
    ('3ds/tools/make-home-banner.py',
     r"d\.text\(\(0,66\),'(?:forge|flashporter)\.',font=bold,fill='#(?:dd741b|e62429)',anchor='ls'\);(?:d\.text\(\(round\(d\.textlength\('forge\.',font=bold\)\),66\),'store',font=regular,fill='#2c3e45',anchor='ls'\);)?d\.text\(\(4,119\),'(?:Ports|Flash games) for Nintendo 3DS',font=ui,fill='#(?:465960|54616a)',anchor='ls'\);",
     "d.text((0,66),'flashporter.',font=bold,fill='#e62429',anchor='ls');d.text((round(d.textlength('flashporter.',font=bold)),66),'store',font=regular,fill='#232930',anchor='ls');d.text((4,114),'Flash games for Nintendo 3DS',font=ui,fill='#54616a',anchor='ls');",
     True),
    ('3ds/tools/make-home-banner.py',
     r"\.resize\(\(128,128\),Image\.Resampling\.NEAREST\)",
     ".resize((128,128),Image.Resampling.LANCZOS)", True),
    # Keep all FlashPorter banners, screenshots, and reader-data inside the CIA RomFS so
    # everything works instantaneously offline. Only optional Universal-DB banners stay in packs.
    ('3ds/tools/store_packs.py', r"REPO = 'EstebanPdN/forge\.store'", f"REPO = '{REPO}'", True),
    ('3ds/tools/store_packs.py',
     r"MOVED = \('gfx/universal', 'gfx/shots', 'gfx/install', 'video', 'reader-art', 'reader-data'\)",
     "MOVED = ('gfx/universal', 'gfx/install', 'video', 'reader-art')", True),
    ('3ds/tools/store_packs.py',
     r"return \{p\.name for p in \(ROOT / 'assets/ports'\)\.iterdir\(\) if p\.is_dir\(\)\}",
     "return {app['id'] for app in catalog_apps()}", True),
    ('3ds/tools/store_packs.py',
     r"files = sorted\(\(ROMFS / 'gfx/shots'\)\.glob\(f'\{app\}-\*\.ftx'\)\)\r?\n\s+files \+=",
     "files =", True),
    ('3ds/tools/store_packs.py',
     r"    packs \+= _chunks\('github-pages', sorted\(\(ROMFS / 'reader-data'\)\.iterdir\(\)\)\)\r?\n",
     "", True),
    ('3ds/tools/media-manifest.py', r"REPO = 'EstebanPdN/forge\.store'", f"REPO = '{REPO}'", True),
    ('tools/package-build.py', r'raw\.githubusercontent\.com/EstebanPdN/forge\.store/',
     f'raw.githubusercontent.com/{REPO}/', True),
    ('tools/check-repository.py', r"LANGS=\{'es','en','pt','it','fr','de','ru','ja'\}",
     "LANGS={'es','en','pt','it','fr','de','ru','ja','tr'}", True),
    ('tools/check-repository.py', r"'EstebanPdN/forge\.store'", f"'{REPO}'", True),
    ('tools/check-repository.py', r'raw\.githubusercontent\.com/EstebanPdN/forge\.store',
     f'raw.githubusercontent.com/{REPO}', True),
    ('tools/sync-releases.py', r"(?m)^SITE = 'https://estebanpdn\.github\.io/'",
     f"SITE = '{SITE}'", True),
]


def files(pattern):
    return sorted(ROOT.glob(pattern)) if any(c in pattern for c in '*?[') else [ROOT / pattern]


def apply_rules(check):
    applied = skipped = 0
    warnings = []
    for pattern, find, replace, is_regex in RULES:
        for path in files(pattern):
            if not path.is_file():
                warnings.append(f'missing file: {pattern}')
                continue
            text = path.read_text(encoding='utf-8')
            match = re.search(find, text) if is_regex else (find in text)
            if match:
                if check:
                    warnings.append(f'would change: {path.relative_to(ROOT)}')
                    continue
                text = re.sub(find, replace.replace('\\', '\\\\'), text) if is_regex \
                    else text.replace(find, replace)
                path.write_text(text, encoding='utf-8', newline='\n')
                applied += 1
            elif replace and replace in text:
                skipped += 1
            elif not replace:
                skipped += 1
            else:
                warnings.append(f'not found (upstream changed?): {path.relative_to(ROOT)} :: {find[:70]}')
    return applied, skipped, warnings


def write_catalog(check):
    source = HERE / 'catalog.json'
    if not source.exists():
        return ['flashporter/catalog.json missing; run make-catalog.py']
    data = source.read_bytes()
    json.loads(data)  # refuse to install a broken catalog
    changed = []
    for target in ('catalog/forge-store.json', '3ds/romfs/catalog.json'):
        path = ROOT / target
        if not path.exists() or path.read_bytes() != data:
            changed.append(target)
            if not check:
                path.write_bytes(data)
    return [f'catalog differs: {p}' for p in changed] if check else []


def clear_media(check):
    changed = []
    report = ROOT / 'assets/store-resources/report.json'
    if report.exists():
        data = json.loads(report.read_text(encoding='utf-8'))
        if data.get('files') or data.get('total_bytes'):
            changed.append('assets/store-resources/report.json')
            if not check:
                data['files'] = []
                data['total_bytes'] = 0
                report.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    for target in ('assets/store-resources/manifest.json', '3ds/romfs/media.json'):
        path = ROOT / target
        if path.exists() and json.loads(path.read_text(encoding='utf-8')) == {}:
            continue
        changed.append(target)
        if not check:
            path.write_text('{}\n', encoding='utf-8', newline='\n')
    return [f'media manifest not empty: {p}' for p in changed] if check else []


def write_readme(check):
    source = HERE / 'store-README.md'
    target = ROOT / 'README.md'
    data = source.read_bytes()
    if target.exists() and target.read_bytes() == data:
        return []
    if check:
        return ['README.md differs from flashporter/store-README.md']
    target.write_bytes(data)
    return []


def write_profile(check):
    source = HERE / 'profile.json'
    data = source.read_bytes()
    changed = []
    for target in ('assets/reader-data/profile.json', '3ds/romfs/profile.json'):
        path = ROOT / target
        if not path.exists() or path.read_bytes() != data:
            changed.append(target)
            if not check:
                path.write_bytes(data)
    return [f'profile differs: {p}' for p in changed] if check else []


def clear_stale_romfs(check):
    """RomFS art of the upstream catalog that the FlashPorter catalog no longer names."""
    stale = []
    for folder in ('3ds/romfs/gfx/install', '3ds/romfs/video', '3ds/romfs/reader-art'):
        path = ROOT / folder
        if not path.exists():
            continue
        for file in sorted(path.iterdir()):
            if file.is_file() and file.name != '.gitkeep':
                stale.append(str(file.relative_to(ROOT)))
                if not check:
                    file.unlink()
    return [f'stale upstream asset: {p}' for p in stale] if check else []


def write_turkish_strings(check):
    """Merges flashporter/tr-strings.json into 3ds/romfs/strings.json."""
    source = HERE / 'tr-strings.json'
    target = ROOT / '3ds/romfs/strings.json'
    if not source.exists() or not target.exists():
        return ['missing tr-strings.json or 3ds/romfs/strings.json']
    tr = json.loads(source.read_text(encoding='utf-8'))
    data = json.loads(target.read_text(encoding='utf-8'))
    if data.get('tr') == tr:
        return []
    if check:
        return ['3ds/romfs/strings.json missing or outdated Turkish (tr) locale']
    data['tr'] = tr
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return []


def main():
    check = '--check' in sys.argv
    applied, skipped, warnings = apply_rules(check)
    warnings += write_catalog(check)
    warnings += write_turkish_strings(check)
    warnings += clear_media(check)
    warnings += clear_stale_romfs(check)
    warnings += write_readme(check)
    warnings += write_profile(check)
    for warning in warnings:
        print('WARN:', warning)
    if check:
        print(f'CHECK: {skipped} rules already applied, {len(warnings)} pending')
        raise SystemExit(1 if warnings else 0)
    print(f'APPLIED: {applied} replacements, {skipped} already applied, {len(warnings)} warnings')


if __name__ == '__main__':
    main()
