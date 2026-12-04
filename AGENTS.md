# Sablja Manga Reader App — Agent Instructions

## Token, Output & Git Rules
- **Replies:** after code work, 1–3 lines (changed files, check result, bug/blocker); no tool narration or diffs. Questions get a direct, complete answer.
- **Quiet commands:** cap output (`| Select-Object -Last 20`). Don't re-read a file just edited. No subagents unless asked.
- **Targeted reads only:** Never read files >25 KB whole (`sources.py` 40 KB, `ui/reader.py` 35 KB)—grep symbol/section first and read ±60 lines. **Never** read `assets.py` (62 KB base64 icon—edit `tools/make_icon.py` instead) or `data/` / `dist/` / `build/`.
- **Never delete or rewrite `data\`** (`db.json`, `cache\`, `gifs\`, `backups\`, `update.json`).
- **Fast quiet verification:** Run both checks after code/JSON edits; **never** run `build.ps1` or `make_setup.ps1` unless explicitly asked:
  ```powershell
  .venv\Scripts\python -m compileall -q main.py config.py storage.py sources.py downloads.py desktop.py stats.py updater.py ui
  .venv\Scripts\python -c "import json; json.load(open('sources.json', encoding='utf-8'))"
  ```
- **Git:** Commit with the configured git author (check `git config user.name` is `Sabljarevic`; never change it); never force-push. Always ask before committing or tagging.

## File Map (Python + Flet 1.1.2, Windows-only, v2.1.1+)
- `main.py` — Entry point: cache trim + `ft.run(ui.app.main)`
- `config.py` — `BASE`, `DATA`, `DB_FILE`, defaults, `APP_VERSION`, `REPO_URL`, `UPDATE_ASSET`
- `storage.py` — Atomic `db.json` load/save (`.tmp` + `os.replace`), backups, update state
- `sources.py` & `sources.json` — `Source` HTTP/pacing/429 backoff, selector engine, `api:` adapters (`webtoons`, `fanfox`, `mangahub`), worker pool `bg()`, `rebuild_sources()`. **`sources.json` is the only file edited to add/fix selector sources** (hot-reloaded).
- `downloads.py`, `desktop.py`, `stats.py`, `updater.py` — CBZ downloader; `pystray` tray/toasts + PIN hash + `norm_title`; daily reading log/streaks; SHA-256 GitHub release updater
- `ui/` — `app.py` (shell, nav rail, keys, PIN, `prevent_close` quit saves `db.json`), `core.py` (theme, `sources.Q` UI pump, `thumb`/`cover_image`), `library.py`, `history.py`, `ratings.py`, `browse.py`, `details.py`, `reader.py`, `downloads_view.py`, `settings.py`, `updates.py`, `gifs.py` + `gif_lines.py` (rail anime GIFs; prep via `tools/prep_gifs.py`; never bring back 3D/sprite mascots)

## Flet 1.1.2 & UI Invariants
- **Threading:** Workers never touch controls—post to `sources.Q` (`sources.bg`, `core.post`) and call `core.dirty()` / `app.pump.mark()` (one `page.update()` per batch). Never test `control.page` (raises when unmounted); read button labels via `.content`.
- **Card grids:** `ft.GridView` with `max_extent` from `DENSITY` (S/M/L) and `child_aspect_ratio=0.69`. Page appends add controls to the existing grid—never rebuild the whole grid or bump the view generation counter on append. Cards come strictly from listing HTML via `ui/core.py` thumbnail pipeline (zero per-card HTTP requests).
- **Reader chapter picker (`ui/reader.py`, key `C`):** Must stay usable on 1,000+ chapters—lazy `ft.ListView` with fixed `item_extent` (never eager heavyweight widgets per chapter) + auto-focused chapter-number Enter jump (inline error on missing chapter, never auto-close).

## On-Demand Task Guides (Read ONLY When Needed)
- Adding, fixing, or testing manga sources (`sources.json` / `sources.py` / `autoprobe.py`) -> `.agents/skills/manga-sources/SKILL.md`
- Building `.exe` / NSIS installer / cutting a release -> `.agents/skills/release/SKILL.md`
