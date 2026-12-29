"""Reads comic archives where they are. ZIP/CBZ with Python, RAR/CBR/7Z with Windows' own tar.exe, which sends one page
at a time to memory. Nothing is converted or copied; only pages you look at land in data\\cache, which has a size limit."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile

from config import CACHE
from storage import cache_path

TAR = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")   # reads RAR and 7z on Windows 11
UNPACK = "unpack_"                               # temp folders in data\cache; prune_cache removes any a crash left
_tar_slots = threading.Semaphore(4)              # 12 image workers would make a hard disk jump around
_unpack_lock = threading.Lock()


def nat_key(s):
    """Sort key that puts 'page 2' before 'page 10'."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"[0-9]+|[^0-9]+", str(s).lower())]


def image_names(names):
    """The page images of an archive, in reading order (skips ComicInfo.xml, macOS leftovers, …)."""
    return sorted((n for n in names if re.search(r"\.(?:jpe?g|png|webp|gif|bmp|avif)$", n, re.I)
                   and "__MACOSX" not in n and not os.path.basename(n).startswith("._")), key=nat_key)


def page_url(path, member):
    return f"cbz|{path}|{member}"


def _tar(*args, timeout=120):
    if not os.path.exists(TAR):
        raise RuntimeError("Windows' tar.exe is missing, so CBR files can't be opened")
    with _tar_slots:
        return subprocess.run([TAR, *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout,
                              creationflags=subprocess.CREATE_NO_WINDOW)


def _error(r):
    msg = r.stderr.decode("utf-8", "replace").strip().splitlines()
    return RuntimeError(msg[0][:120] if msg else "no pages inside")


def _member(path, name):
    """Bytes of one file; b'' when tar can't find it by this name."""
    return _tar("-xOqf", path, "--", re.sub(r"([\[\]*?\\])", r"\\\1", name)).stdout


def _unpack(path):
    """tar can't print or look up names with letters outside the system's code page, but it unpacks them fine:
    put the pages of such an archive in the cache in one go. Returns their names."""
    work = tempfile.mkdtemp(prefix=UNPACK, dir=CACHE)
    try:
        r = _tar("-xf", path, "-C", work, timeout=600)
        names = image_names(os.path.relpath(os.path.join(d, f), work).replace("\\", "/")
                            for d, _s, fs in os.walk(work) for f in fs if not os.path.islink(os.path.join(d, f)))
        if r.returncode or not names:             # a partly unpacked comic would silently miss pages
            raise _error(r)
        for n in names:
            os.replace(os.path.join(work, n), cache_path(page_url(path, n)))
        return names
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _tar_names(path):
    r = _tar("-tf", path)
    if not r.returncode and r.stdout.isascii():
        names = image_names(r.stdout.decode("ascii").splitlines())
        # 'Č' may be listed as a plain 'C': make sure the names really lead to pages
        if names and len(set(names)) == len(names) and _member(path, names[0]) and _member(path, names[-1]):
            return names
    with _unpack_lock:
        return _unpack(path)


def names(path):
    """The page names of any comic archive, in reading order."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return image_names(z.namelist())
    st = os.stat(path)                            # listing a 1 GB RAR takes seconds, so remember it
    memo = cache_path(f"names|{path}|{st.st_size}|{st.st_mtime}")
    try:
        with open(memo, encoding="utf-8") as f:
            out = json.load(f)
        os.utime(memo)                            # the cache drops its oldest files first
        return out
    except (OSError, ValueError):
        pass
    out = _tar_names(path)
    tmp = f"{memo}.{threading.get_ident()}.part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    os.replace(tmp, memo)
    return out


def read(path, member):
    """Bytes of one page."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return z.read(member)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{os.path.basename(path)} was moved or deleted")
    data = _member(path, member) if member.isascii() else b""
    if data:
        return data
    cached = cache_path(page_url(path, member))
    with _unpack_lock:                            # the first page of a chapter unpacks for all the others
        if not os.path.exists(cached):
            _unpack(path)
    with open(cached, "rb") as f:
        return f.read()
