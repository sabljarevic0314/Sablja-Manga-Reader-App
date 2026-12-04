---
name: release
description: >-
  Use this skill ONLY when the user explicitly asks to build SabljaMangaReaderApp.exe,
  compile the NSIS installer, test a packaged exe, or cut a GitHub release.
---

# Sablja Manga Reader — Build & Release Workflow

## Local Build (Needs `pyinstaller` + `flet-cli==1.1.2` in `.venv`)
Run in exact order (`build.ps1` does NOT refresh the NSIS installer by itself):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\make_setup.ps1
```
- Produces `dist\SabljaMangaReaderApp.exe`, `dist\sources.json`, and `dist\SabljaMangaReaderApp-Setup.exe`.
- If app icon artwork changed, edit `tools/make_icon.py` (never base64 in `assets.py`), run `python tools/make_icon.py`, and bump cached icon filenames in `ui/app.py`.

## Safe Packaged EXE Testing
- Copy `dist\SabljaMangaReaderApp.exe` + `dist\sources.json` to a temporary scratch folder before launching (it reads/writes `data\` next to the exe).
- **Stop test copies strictly by PID**—never kill `SabljaMangaReaderApp.exe` or `flet.exe` by image name, which would kill the owner's installed copy!

## Cutting a Release (Ask User First!)
1. Bump `APP_VERSION` in `config.py`.
2. Add release notes in `CHANGELOG.md`.
3. Commit with the configured git author and push tag `X.Y.Z` (`.github/workflows/release.yml` builds and attaches the installer used by `updater.py`).
