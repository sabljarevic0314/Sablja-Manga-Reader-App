"""Your own comic files, read where they are (archives.py); they are never copied or changed.
DB["imports"] holds one entry per series. data\\imported only has CBZ copies made of CBR files before 2.8."""

import hashlib
import os
import re
import time

from config import DATA
from desktop import norm_title
from archives import nat_key
from sources import cbz_pages
from storage import DB, pkey, save_db

LOCAL_ID = "local"
IMPORT_DIR = os.path.join(DATA, "imported")
EXTS = ("cbz", "cbr", "zip", "rar", "cb7", "7z")

_TAGS = re.compile(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}")
_NUM = r"\d+(?:\.\d+)?"


def series_name(stem):
    """'One Piece v01 (2003)' -> 'One Piece'; '' when the name is only a chapter ('Ch 3 - Start', '012')."""
    s = re.sub(r"\s+", " ", _TAGS.sub(" ", stem).replace("_", " ")).strip()
    m = (re.match(rf"^(.*?)[\s.,-]*(?:\b(?:volume|vol|v|tomo|chapter|chap|ch|cap|c|issue)\.?\s*#?|#){_NUM}", s, re.I)
         or re.match(rf"^(){_NUM}(?:\s*[-:.].*)?$", s)
         or re.match(rf"^(.*?)[\s.-]+{_NUM}(?:\s*[-:].*)?$", s))
    return (m.group(1) if m else s).strip(" -.,")


# After a number, one digit is a revision ("012 v2") but two are a volume ("Lv999 v01").
_VOLUME = re.compile(r"\b(?:volume|vol|v|tomo)\.?\s*\d\d|(?<!\d)(?<!\d\s)\b(?:volume|vol|v|tomo)\.?\s*\d", re.I)
_PART_DIR = re.compile(r"^(?:season|volumes?|vol|v|tomo|part|arc|chapters?|ch)[\s._-]*\d[\d\s._-]*$", re.I)


def file_order(ch):
    """Volumes first, then loose chapters: 'v01' is the start of a series that also has 'Chapter 187'."""
    return not _VOLUME.search(_TAGS.sub(" ", ch["title"])), nat_key(ch["title"])


def _key(title):
    return norm_title(title) or title.lower()


def folder_title(folder, top=""):
    """Series name of a folder; 'Naruto\\Season 1' is Naruto. Never climbs above top."""
    while _PART_DIR.match(os.path.basename(folder)):
        up = os.path.dirname(folder)
        if up == folder or not os.path.basename(up) or os.path.normcase(folder) == os.path.normcase(top):
            break
        folder = up
    return os.path.basename(folder)


def one_series(folder, stems):
    """Do the files lying in this folder belong to the series it is named after? (A mixed pile does not.)"""
    name = norm_title(_TAGS.sub(" ", os.path.basename(folder)))
    hits = sum(not n or bool(name) and norm_title(n).startswith(name) for n in map(series_name, stems))
    return hits * 2 >= len(stems)


def find_archives(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, files in os.walk(p):
                out += [os.path.join(root, f) for f in files if f.lower().rsplit(".", 1)[-1] in EXTS]
        elif p.lower().rsplit(".", 1)[-1] in EXTS:
            out.append(p)
    return sorted({os.path.abspath(p) for p in out}, key=nat_key)


def prepare(paths, progress=None):
    """Worker: ([(series, chapter)], [error text]). Touches no DB."""
    files, out, errs = find_archives(paths), [], []
    roots = [os.path.abspath(p) for p in paths if os.path.isdir(p)]
    stems = {}
    for f in files:
        stems.setdefault(os.path.dirname(f), []).append(os.path.splitext(os.path.basename(f))[0])
    titles = {}                                   # folder -> series; folders missing here go by file name
    for d, names in stems.items():
        top = next((r for r in roots if os.path.normcase(d + os.sep).startswith(os.path.normcase(r.rstrip(os.sep) + os.sep))), None)
        if top and (os.path.normcase(d) != os.path.normcase(top) or one_series(d, names)):
            titles[d] = folder_title(d, top)      # a folder inside the added one is a series of its own
    for i, f in enumerate(files):
        if progress:
            progress(i + 1, len(files))
        stem = os.path.splitext(os.path.basename(f))[0]
        try:
            pages = cbz_pages(f)
            if not pages:
                raise RuntimeError("no pages inside")
            d = os.path.dirname(f)
            series = titles.get(d) or series_name(stem) or os.path.basename(d) or stem
            out.append((series, {"title": stem, "url": "file:" + f, "path": f, "cover": pages[0]}))
        except Exception as e:
            errs.append(f"{os.path.basename(f)}: {e}")
    return out, errs


def add(items):
    """UI thread: merge prepared files into DB["imports"]; returns how many are new."""
    n, now = 0, int(time.time())
    by_key = {_key(e["title"]): e for e in DB["imports"]}
    known = {c["url"]: (e, c) for e in DB["imports"] for c in e["chapters"]}
    touched = {}
    for series, ch in items:
        if ch["url"] in known:                    # already here: refresh it where it is
            e, old = known[ch["url"]]
            old.update(ch)
        else:
            folder = os.path.dirname(ch["url"][5:])
            e = by_key.get(_key(os.path.basename(folder)))     # a new file next to ones that are already in
            if e is None or not any(os.path.dirname(c["url"][5:]) == folder for c in e["chapters"]):
                e = by_key.get(_key(series))
            if e is None:
                e = {"id": hashlib.md5(f"{_key(series)}|{time.time()}".encode()).hexdigest()[:12], "title": series,
                     "chapters": [], "ts": now}
                DB["imports"].append(e)
                by_key[_key(series)] = e
            e["chapters"].append(ch)
            e["ts"] = now
            known[ch["url"]] = (e, ch)
            n += 1
        touched[e["id"]] = e
    for e in touched.values():
        e["chapters"].sort(key=file_order)
    save_db()
    return n


def _move_state(old, e):
    """Point everything saved for the import url `old` (progress, bookmark, rating, loved) at series e."""
    m = manga(e)
    k_old, k = f"{LOCAL_ID}|{old}", pkey(m)
    p = DB["progress"].pop(k_old, None)
    if p:
        q = DB["progress"].get(k)
        if q:
            new, other = (p, q) if p.get("ts", 0) > q.get("ts", 0) else (q, p)
            p = {**new, "read": list(dict.fromkeys((new.get("read") or []) + (other.get("read") or [])))}
        DB["progress"][k] = {**p, "manga": {**(p.get("manga") or {}), **m}}
    r = DB["ratings"].pop(k_old, None)
    if r:
        DB["ratings"].setdefault(k, {**r, "m": m})
    for b in [b for b in DB["bookmarks"] if pkey(b) == k_old]:
        if k != k_old and any(pkey(x) == k for x in DB["bookmarks"]):
            DB["bookmarks"].remove(b)
        else:
            b.update(m)
    for x in DB["loved"]:
        if x["key"] == k_old:
            x.update(key=k, m=m)
    last = (DB["last"] or {}).get("manga")
    if last and pkey(last) == k_old:
        last.update(m)


def regroup():
    """Once: imports made before 2.6 were grouped by file name only; put the files of a series folder together."""
    if DB["meta"].get("imports_by_folder"):
        return
    DB["meta"]["imports_by_folder"] = True
    folders = {}
    for e in DB["imports"]:
        for c in e["chapters"]:
            folders.setdefault(os.path.dirname(c["url"][5:]), []).append((e, c))
    siblings = {}
    for d in folders:
        siblings[os.path.dirname(d)] = siblings.get(os.path.dirname(d), 0) + 1
    series = {}
    for d, files in folders.items():
        if siblings[os.path.dirname(d)] > 1 or one_series(d, [c["title"] for _e, c in files]):
            t = folder_title(d)
            series.setdefault(_key(t), (t, []))[1].extend(files)
    before = {e["id"]: e for e in DB["imports"]}
    goes_to, used = {}, set()
    for title, files in series.values():
        count = {}
        for e, _c in files:
            count[e["id"]] = count.get(e["id"], 0) + 1
        free = [i for i in count if i not in used]
        if free:                                  # the biggest part keeps its id, and with it the reading progress
            home = before[max(free, key=lambda i: count[i])]
        else:
            home = {"id": hashlib.md5(f"{title}|{time.time()}".encode()).hexdigest()[:12], "chapters": [],
                    "ts": files[0][0].get("ts", 0)}
            DB["imports"].append(home)
        used.add(home["id"])
        home["title"] = title
        for e, c in files:
            if e is not home:
                e["chapters"].remove(c)
                home["chapters"].append(c)
                goes_to.setdefault(e["id"], home)
    DB["imports"][:] = [e for e in DB["imports"] if e["chapters"]]
    for e in DB["imports"]:
        e["chapters"].sort(key=file_order)
        _move_state("local:" + e["id"], e)        # new title and cover
    left = {e["id"] for e in DB["imports"]}
    for i, home in goes_to.items():
        if i not in left:
            _move_state("local:" + i, home)
    save_db()


def _is_copy(path):
    return os.path.normcase(os.path.dirname(os.path.abspath(path))) == os.path.normcase(os.path.abspath(IMPORT_DIR))


def copies():
    """[(url, path)] of files still read from a converted copy (made before 2.8)."""
    return [(c["url"], c["path"]) for e in DB["imports"] for c in e["chapters"] if _is_copy(c["path"])]


def find_originals(items):
    """Worker: [(url, copy, cover)] of the copies whose original file is there and has the same pages."""
    out = []
    for url, copy in items:
        try:
            pages = cbz_pages(url[5:])
            if pages and (not os.path.exists(copy)
                          or [p.split("|", 2)[2] for p in pages] == [p.split("|", 2)[2] for p in cbz_pages(copy)]):
                out.append((url, copy, pages[0]))
        except Exception:                         # drive not connected, file gone: keep reading the copy
            pass
    return out


def use_originals(found):
    """UI thread: read these files from the original and delete the copies. Returns the bytes freed."""
    new, freed = {url: (copy, cover) for url, copy, cover in found}, 0
    for e in DB["imports"]:
        mine = [c for c in e["chapters"] if c["url"] in new and c["path"] == new[c["url"]][0]]
        for c in mine:
            c.update(path=c["url"][5:], cover=new[c["url"]][1])
        if mine:
            _move_state("local:" + e["id"], e)    # new cover
    save_db()
    used = {path for _url, path in copies()}
    for copy, _cover in new.values():
        if copy not in used:
            try:
                size = os.path.getsize(copy)
                os.remove(copy)
                freed += size
            except OSError:
                pass
    return freed


def manga(e):
    return {"source": LOCAL_ID, "url": "local:" + e["id"], "title": e["title"],
            "cover": e["chapters"][0]["cover"] if e["chapters"] else ""}


def entry(url):
    return next((e for e in DB["imports"] if "local:" + e["id"] == url), None)


def details(url):
    e = entry(url)
    if not e:
        raise RuntimeError("this import was removed")
    missing = sum(not os.path.exists(c["path"]) for c in e["chapters"])
    note = f" {missing} of them can't be found: they were moved or deleted." if missing else ""
    return {**manga(e), "description": f"Your own files, {len(e['chapters'])} in total.{note}",
            "chapters": [dict(c) for c in e["chapters"]], "genres": []}


def remove(url):
    """Forget a series. Your files stay; only copies this app converted from CBR are deleted."""
    e = entry(url)
    if not e:
        return
    DB["imports"].remove(e)
    save_db()
    for c in e["chapters"]:
        if _is_copy(c["path"]):
            try:
                os.remove(c["path"])
            except OSError:
                pass
