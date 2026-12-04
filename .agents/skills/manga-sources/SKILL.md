---
name: manga-sources
description: >-
  Use this skill whenever adding, editing, debugging, or probing manga/webtoon sources in
  sources.json, sources.py, or autoprobe.py in Sablja Manga Reader.
---

# Sablja Manga Reader — Mandatory Source Rules

Every source change **must** satisfy all 6 rules before touching `sources.json`:

1. **Pagination is mandatory:**
   - Never set `"single_page": true` unless page 2 genuinely has no distinct items on the site.
   - Explicitly fetch page 1 and page 2 and verify they return **different** titles/URLs.
   - Known shapes: MangaDoom `/popular-manga?page={page}` (homepage isn't paginated); ReadManga `/browse?page={page}` & `/browse/latest-manga?page={page}` (`/browse/hot-manga` reshuffles); MangaTown `/hot/romance/{page}.htm` (page 1 = `1.htm`).
2. **Test the full chain live** (not just listing selectors):
   - Listing page 1 & page 2 -> Search -> Details -> Full chapter list (not just recent) -> Chapter page images (download first image, verify HTTP 200 + `image/*` content-type).
3. **Cards must be cheap:**
   - Build cards strictly from listing HTML—never make 1 HTTP request per card.
   - Prefer smaller CDN thumbnail URLs; use `cover_rewrite` when listing HTML emits broken local cover paths so cards don't 404-retry.
4. **18+ (`"nsfw": true`) sources always go last** in `sources.json` (`rebuild_sources()` also enforces this).
5. **Do NOT re-add MangaDex** (removed permanently due to empty entries, mixed languages, missing chapters) or **Hentai18** (broken).
6. **Selector schema quick ref (`sources.json`):**
   - `popular` / `latest` / `search`: `url` (`{page}` / `{query}`), `item`, `title`, `link`, `cover`, `cover_attr`, `tags`, `cover_rewrite`
   - `details`, `chapters` (`item`, `newest_first`, `title_pattern`, `title_format`, `list_path`, `single_page`), `pages` (`image`, `attr`, `page_urls`, `script_regex`, `url_suffix`)
   - Optional: `request_delay`, `headers`, `impersonate` (`curl_cffi` required for Cloudflare hosts).
   - Probe helper: `.venv\Scripts\python autoprobe.py <listing-url>`
   - Registry smoke test: `.venv\Scripts\python -c "import sources as S; S.rebuild_sources(); print([s.name for s in S.SOURCES.values()])"`

## Special Adapter Note: MangaHub (`api: "mangahub"`, `_mh_*` in `sources.py`)
- Chapter HTML only carries 3–6 images; full pages/chapters come from `https://api.mghcdn.com/graphql` (`chapter(x:m01,slug,number){pages}` on `https://imgx.mghcdn.com/`, `manga(x:m01,slug){chapters{number}}`) using the `mhub_access` cookie (refreshed via `?reloadKey=1`) sent as `x-mhub-access` header. Falls back to HTML selectors and logs to `data\errors.log`. Never attempt to bypass Cloudflare Turnstile challenges from automated sandboxes.
