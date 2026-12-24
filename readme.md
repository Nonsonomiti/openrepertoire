# openrepertoire

Open-source spaced repetition for chess openings. Works in English and Italian, your data stays on your computer. / Ripetizione spaziata open source per le aperture di scacchi. Funziona in inglese e in italiano, i dati restano sul tuo computer.

**Full guide: [English](GUIDE.md) · [Italiano](GUIDA.md)**

## Get it / Scaricala

Download the app for your system from the [releases page](https://github.com/Nonsonomiti/openrepertoire/releases), no Python needed. / Scarica l'app per il tuo sistema dalla [pagina delle release](https://github.com/Nonsonomiti/openrepertoire/releases), Python non serve.

- Windows: `OpenRepertoire-Windows.zip`
- Mac: `OpenRepertoire-macOS-AppleSilicon.zip` or/o `OpenRepertoire-macOS-Intel.zip`
- Linux: `OpenRepertoire-Linux.tar.gz`

From source / dal codice: run `MacOS_start_app.command`, `Windows_start_app.bat` or/o `start.sh` (Python 3 required; flask and python-chess install themselves).

## Tests / Test

`pip install -r requirements.txt pytest`, then `python -m pytest tests` (PGN import/export and the spaced-repetition engine; each test uses a temporary data folder, your repertoire is never touched). / Ogni test usa una cartella dati temporanea, il tuo repertorio non viene toccato.

Browser smoke test / Prova nel browser: `pip install playwright`, `python -m playwright install chromium`, then `python -m pytest tests/e2e` (loads the sample course and plays Learn → Consolidate → Review with the mouse; skipped when Playwright is not installed).

## Building packages / Costruire i pacchetti

`pip install -r packaging/requirements-build.txt`, then `pyinstaller packaging/openrepertoire.spec` (output in `dist/`). On GitHub the `pacchetti` workflow builds the four packages on every `v*` tag (and on pull requests that touch packaging, startup or the updater), and tries each one for real: an older copy opens, downloads the new package, replaces itself and restarts (`packaging/prova_pacchetto.py`). A tag publishes the release only when the tests and all four packages pass; the tag must match `__version__` in `app.py`. If GitHub has no free machine, the `riprova` workflow runs the missing jobs again by itself.

The packaged app updates itself from the latest release each time it is opened. / L'app impacchettata si aggiorna da sola dall'ultima release a ogni apertura.

## Licence / Licenza

GPL-3.0 (see `LICENSE`, also included in the packages). The app contains Lichess's chessground and python-chess, both GPL-3.0: anyone redistributing it, even modified, must use the same licence and provide the source code. It also uses flask (BSD-3), chess.js (BSD-2), certifi (MPL-2.0), chessboard.js, jquery and qrcode-generator (MIT).

Bug reports and suggestions / segnalazioni e suggerimenti: @nonsonomiti on Instagram.
