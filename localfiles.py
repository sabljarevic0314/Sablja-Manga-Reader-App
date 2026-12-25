"""Your own comic files: CBZ/ZIP are read where they are, CBR/RAR/7Z are converted once to a CBZ in
data\\imported. DB["imports"] holds one entry per series; your original files are never changed."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

from config import DATA
from desktop import norm_title
from sources import cbz_pages, image_names, nat_key
from storage import DB, save_db

LOCAL_ID = "local"
IMPORT_DIR = os.path.join(DATA, "imported")
EXTS = ("cbz", "cbr", "zip", "rar", "cb7", "7z")
TAR = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")   # reads RAR and 7z on Windows 11

_TAGS = re.compile(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}")
_NUM = r"\d+(?:\.\d+)?"


def series_name(stem):
    """'One Piece v01 (2003)' -> 'One Piece'; '' when the name is only a chapter ('Ch 3 - Start', '012')."""
    s = re.sub(r"\s+", " ", _TAGS.sub(" ", stem).replace("_", " ")).strip()
    m = (re.match(rf"^(.*?)[\s.,-]*(?:\b(?:volume|vol|v|tomo|chapter|chap|ch|cap|c|issue)\.?\s*#?|#){_NUM}", s, re.I)
         or re.match(rf"^(){_NUM}(?:\s*[-:.].*)?$", s)
         or re.match(rf"^(.*?)[\s.-]+{_NUM}(?:\s*[-:].*)?$", s))
    return (m.group(1) if m else s).strip(" -.,")


def find_archives(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, files in os.walk(p):
                out += [os.path.join(root, f) for f in files if f.lower().rsplit(".", 1)[-1] in EXTS]
        elif p.lower().rsplit(".", 1)[-1] in EXTS:
            out.append(p)
    return sorted({os.path.abspath(p) for p in out}, key=nat_key)


def to_cbz(path):
    """Path of a readable CBZ for this archive (the file itself when it already is a zip)."""
    if zipfile.is_zipfile(path):
        return path
    st = os.stat(path)
    dest = os.path.join(IMPORT_DIR, hashlib.md5(f"{path}|{st.st_size}|{st.st_mtime}".encode()).hexdigest() + ".cbz")
    if os.path.exists(dest):
        return dest
    if not os.path.exists(TAR):
        raise RuntimeError("Windows' tar.exe is missing, so CBR files can't be opened")
    os.makedirs(IMPORT_DIR, exist_ok=True)
    work = tempfile.mkdtemp(dir=IMPORT_DIR)
    try:
        src, out = os.path.join(work, "in.bin"), os.path.join(work, "out")     # plain names: no encoding trouble
        os.mkdir(out)
        try:
            os.link(path, src)
        except OSError:
            shutil.copyfile(path, src)
        r = subprocess.run([TAR, "-xf", src, "-C", out], capture_output=True, stdin=subprocess.DEVNULL, timeout=600,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        files = [os.path.relpath(os.path.join(d, f), out) for d, _s, fs in os.walk(out) for f in fs
                 if not os.path.islink(os.path.join(d, f))]
        names = image_names(files)
        if r.returncode or not names:             # a partly unpacked comic would silently miss pages
            msg = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(msg[0][:120] if msg else "no pages inside")
        tmp = os.path.join(work, "out.cbz")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            for n in names:
                z.write(os.path.join(out, n), n.replace("\\", "/"))
        os.replace(tmp, dest)
        return dest
    finally:
        shutil.rmtree(work, ignore_errors=True)


def prepare(paths, progress=None):
    """Worker: ([(series, chapter)], [error text]). Touches no DB."""
    files, out, errs = find_archives(paths), [], []
    for i, f in enumerate(files):
        if progress:
            progress(i + 1, len(files))
        stem = os.path.splitext(os.path.basename(f))[0]
        try:
            cbz = to_cbz(f)
            pages = cbz_pages(cbz)
            if not pages:
                raise RuntimeError("no pages inside")
            series = series_name(stem) or os.path.basename(os.path.dirname(f)) or stem
            out.append((series, {"title": stem, "url": "file:" + f, "path": cbz, "cover": pages[0]}))
        except Exception as e:
            errs.append(f"{os.path.basename(f)}: {e}")
    return out, errs


def add(items):
    """UI thread: merge prepared files into DB["imports"]; returns how many are new."""
    n = 0
    for series, ch in items:
        key = norm_title(series) or series.lower()
        e = next((x for x in DB["imports"] if (norm_title(x["title"]) or x["title"].lower()) == key), None)
        if e is None:
            e = {"id": hashlib.md5(f"{key}|{time.time()}".encode()).hexdigest()[:12], "title": series, "chapters": [],
                 "ts": int(time.time())}
            DB["imports"].append(e)
        old = next((c for c in e["chapters"] if c["url"] == ch["url"]), None)
        if old:
            old.update(ch)
        else:
            e["chapters"].append(ch)
            n += 1
        e["chapters"].sort(key=lambda c: nat_key(c["title"]))
    save_db()
    return n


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
        if os.path.dirname(os.path.abspath(c["path"])) == os.path.abspath(IMPORT_DIR):
            try:
                os.remove(c["path"])
            except OSError:
                pass
