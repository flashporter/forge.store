<h1 align="center">flashporter.store</h1>

<p align="center">
  <strong>Every FlashPorter game. One place on your 3DS.</strong><br>
  FlashPorter's homebrew store, made natively for Nintendo 3DS.
</p>

<p align="center">
  <a href="https://github.com/flashporter">FlashPorter on GitHub</a> ·
  <a href="flashporter/README.md">Fork and rebase guide</a> ·
  <a href="LICENSE.md">License</a>
</p>

This is a FlashPorter adaptation of [forge.store](https://github.com/EstebanPdN/forge.store),
Esteban's Forge's native Nintendo 3DS store. The catalog lists the games and tools of the
[FlashPorter organization](https://github.com/flashporter).

No ROMs, game data, DSP firmware or saves are included. Games that need your own files say
which file to place on the SD card.

## What the fork changes

| Area | Where |
| --- | --- |
| Store identity, subtitle and categories | `flashporter/brand.json` |
| Catalog built from the organization | `flashporter/catalog.json` (`make-catalog.py`) |
| App and store artwork | `assets/flashporter/`, `assets/brand/` (`make-art.py`) |
| Brand strings in the web and native UI | `flashporter/apply.py` |
| Rebase workflow | `flashporter/README.md` |

Upstream's internal names (`FORGE_*`, `forge.store/1` catalog format, install paths under
`/3ds`) are kept on purpose: the fork stays a thin, rebaseable layer over forge.store.

## Build

The native build is unchanged from upstream: install devkitARM, libctru, Citro2D/Citro3D and
the documented portlibs, then run `zsh 3ds/build.sh`. See [docs/BUILDING.md](docs/BUILDING.md).
The web reference runs with `python tools/serve.py`.

## Credits

- EstebanPdN and the forge.store project for the store this fork is based on.
- The original authors of every game in the catalog; each entry links to its repository.
- [devkitPro](https://github.com/devkitPro) for devkitARM, libctru, Citro2D and Citro3D.

## License

See [LICENSE.md](LICENSE.md). Third-party components keep their original licenses. This is an
unofficial homebrew project, unaffiliated with Nintendo or Adobe.
