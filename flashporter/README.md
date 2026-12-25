# FlashPorter overlay

Everything the fork changes on top of [forge.store](https://github.com/EstebanPdN/forge.store)
lives here. The point is to stay **rebaseable**: no upstream file is hand-edited as the
source of truth; the overlay holds the data and a script that applies it.

## Files

| File | Purpose |
| --- | --- |
| `brand.json` | Organization, store identity, subtitles, categories, curated game order/years/taglines, DSP requirement. |
| `make-catalog.py` | Reads the `flashporter` GitHub org + `port.json`, extracts CIA Title IDs/versions and 3DS screenshots, writes `catalog.json`. |
| `catalog.json` | Generated catalog (the store data for every app). |
| `make-art.py` | Draws store emblem, circular portrait, icons (4x nearest for pixel art), edge-to-edge banners, and dual-screen 3DS screenshots. |
| `apply.py` | Copies the catalog into the tree, applies brand strings/URLs, and cleans stale upstream assets. |
| `make-native-assets.py` | Rebuilds RomFS icon sheets, banner atlases, and dual-screen screenshot galleries (`gfx/shots/`). |
| `make-ui-brand.py` | Rebrands the native UI atlas (`ui.ftx`) with aligned supersampled wordmark and crimson halo. |
| `make-theme-bg.py` | Generates FlashPorter's porcelain/crimson Light and obsidian/crimson Dark dot-grid backgrounds. |
| `make-brand-coins.py` | Redraws the 6 metallic coin atlases (proper RGBA alpha compositing) and crimson-ringed circular `profile.ftx`. |
| `make-reader-data.py` | Packs FlashPorter's own public GitHub offline reader data (`FGH2`) and removes upstream `reader-art`. |
| `patch-turkish-fonts.py` | Adds missing Turkish glyphs (`ğĞşŞıİ`) to `3ds/romfs/gfx/fonts.bin` on `glyphs-5.ftx`. |
| `tr-strings.json` | Complete Turkish (`tr`) native UI strings merged into `3ds/romfs/strings.json` by `apply.py`. |
| `check.py` | Validates the catalog (9 languages), Turkish glyphs, CIA detection, screenshots, assets and applied state. |
| `store-README.md` | The repository README of the fork. |
| `cache/` | GitHub responses, downloaded art and local Windows build helpers; ignored by git. |

## Commands

```sh
python flashporter/make-catalog.py --refresh  # refresh catalog, CIA IDs and screenshots
python flashporter/make-art.py                # draw icons, banners, portrait and split screenshots
python flashporter/apply.py                   # apply catalog + brand strings to the tree
python flashporter/make-native-assets.py      # rebuild RomFS icons, banners and shot galleries
python flashporter/make-theme-bg.py           # regenerate Light and Dark store backgrounds
python flashporter/make-ui-brand.py           # rebrand the native UI atlas (ui.ftx)
python flashporter/make-brand-coins.py        # redraw the coin atlases and circular profile portrait
python flashporter/make-reader-data.py        # pack FlashPorter offline GitHub reader data
python flashporter/patch-turkish-fonts.py     # ensure Turkish glyphs (ğĞşŞıİ) are in fonts.bin
python flashporter/check.py                   # validate everything
```

`make-catalog.py` uses `gh api` when authenticated (falling back to anonymous HTTPS) and
caches GitHub responses in `cache/`; pass `--refresh` to fetch fresh release data.

## HOME banner

`3ds/meta/banner.cgfx` is regenerated from the same authoring tool upstream uses. It needs
[pycgfx](https://github.com/skyfloogle/pycgfx) at the pinned commit and `gltflib`:

```sh
git clone https://github.com/skyfloogle/pycgfx.git flashporter/cache/pycgfx
git -C flashporter/cache/pycgfx checkout 6c2e0cd53a5f4c3265b9aa9a1f30806f8291116e
python -m venv --system-site-packages flashporter/cache/venv
flashporter/cache/venv/Scripts/pip install gltflib      # bin/pip on macOS and Linux
flashporter/cache/venv/Scripts/python 3ds/tools/make-home-banner.py \
  --pycgfx flashporter/cache/pycgfx --out flashporter/cache/home-banner
cp flashporter/cache/home-banner/banner.cgfx 3ds/meta/
python 3ds/tools/home_banner_validate.py 3ds/meta/banner.cgfx --require-static
```

`apply.py` sets the banner's title and subtitle, and the face uses `assets/brand/forge-icon.png`.

## Rebasing on upstream

```sh
git fetch upstream
git rebase upstream/main
# if a generated file conflicts, keep upstream's side and regenerate:
git checkout --theirs catalog/forge-store.json 3ds/romfs/catalog.json
python flashporter/apply.py
git add catalog/forge-store.json 3ds/romfs/catalog.json
git rebase --continue
```

`apply.py` is idempotent and reports every rule it could not apply, so a rebase that moved
an upstream line shows up as a `WARN` instead of a silent loss. Fix that rule in
`apply.py` and run it again.

## Generated paths

- `catalog/forge-store.json`, `3ds/romfs/catalog.json`
- `assets/store-resources/manifest.json`, `3ds/romfs/media.json` (empty: the fork has no videos yet)
- `assets/reader-data/manifest.json`, `assets/reader-data/pages.json`, `3ds/romfs/reader-data/`
- `3ds/romfs/gfx/shots/`, `3ds/romfs/gfx/shots.json` (kept inside RomFS so screenshots work offline)
- Brand strings and URLs in the web UI, native UI, strings files and package metadata (see `RULES` in `apply.py`)

## Deliberately kept from upstream

- Internal identifiers: `FORGE_*` macros, the `forge-store/1` catalog format, `forge_mode`
  and its encrypted personal catalog, and the `/3ds` app install root.
- The catalog schema, install plan types and optional Universal-DB resource packs.
- Upstream documentation other than the root README.

## Automation workflows (`.github/workflows/`)

- `sync-flashporter.yml` — runs every 6 hours (and via `workflow_dispatch`) to refresh the catalog, artwork, native RomFS assets, and offline reader data, validate with `flashporter/check.py`, and commit updates.
- `build-and-release.yml` — runs in `devkitpro/devkitarm:latest` on `v*` tags (or manual dispatch with `publish_release=true`) to compile `.cia`/`.3dsx` with the HOME/LCD guard, package `update.json`/`manifest.json`/`SHA256SUMS`, and publish a GitHub Release compatible with 3DS self-updates.
- `deploy-pages.yml` — deploys the static FlashPorter web storefront (`index.html`, `src/`, `catalog/`, `assets/`, `builds/`, `3ds/meta/`) to GitHub Pages on pushes to `main`.

## Native build status

Rebased onto upstream `forge.store` v1.7.1 / v1.8 (`cde1203`) and built locally on 2026-12-25
with devkitARM 16.1.0: `forge-store.elf`, `.3dsx` and `.cia` (version `1.8`, build `2026122504`),
with the HOME banner package validated (`home_banner_validate.py --require-static`), and verified
in Azahar:

- 27 FlashPorter apps loaded (12 Games, 14 Demos, 1 Tool; 26 released with CIA Title IDs and
  `assetUpdated` update detection),
- 60 dual-screen 3DS screenshots bundled directly in RomFS,
- 110 FlashPorter offline GitHub reader responses bundled directly in RomFS (zero upstream
  EstebanPdN personal pages/images),
- Fixed coin alpha-compositing glitch and circular GitHub profile portrait,
- All upstream 1.6.2–1.8 fixes included (large-archive OOM fix, live GitHub stars sync,
  retagged `latest` asset detection, game file verification on Open, never overwriting SD game files).

The full `3ds/build.sh` ran with the HOME/LCD guard included (it passed). Local Windows build
substitutions remain strictly inside `flashporter/cache/` and are not committed.

## Known gaps

- Remote catalog and self-update URLs in `brand.json` point at `flashporter/forge.store` (branch
  `main`). Create/push that repository (or change `repository`/`branch` in `brand.json` and run
  `python flashporter/apply.py`) before calling remote catalog refresh and self-updates live.
- `builds/3ds/` holds the local 1.8 verification package; it has not been pushed to GitHub or
  tested on physical 3DS hardware.
