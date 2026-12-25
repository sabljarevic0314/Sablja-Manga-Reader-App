"""Loved spreads: DB["loved"] entries plus a copy of each page in data\\loved, so they outlive the cache."""

import os
import shutil
import time

from config import DATA
from storage import DB, save_db

LOVED_DIR = os.path.join(DATA, "loved")


def find(key, ch_url, pages):
    """The loved entry that covers any of these pages."""
    return next((x for x in DB["loved"] if x["key"] == key and x["ch"]["url"] == ch_url and set(x["pages"]) & set(pages)), None)


def save(key, m, ch, pages, files):
    """files: one list of image pieces (top to bottom) per page, in the order they are shown."""
    os.makedirs(LOVED_DIR, exist_ok=True)
    lid, kept = str(time.time_ns()), []
    for a, parts in enumerate(files):
        row = []
        for b, (path, w, h) in enumerate(parts):
            name = f"{lid}_{a}_{b}{os.path.splitext(path)[1] or '.jpg'}"
            shutil.copyfile(path, os.path.join(LOVED_DIR, name))
            row.append([name, w, h])
        kept.append(row)
    e = {"id": lid, "key": key, "m": {k: m.get(k, "") for k in ("source", "url", "title", "cover")},
         "ch": {"title": ch.get("title", ""), "url": ch["url"]}, "pages": list(pages), "files": kept, "ts": int(time.time())}
    DB["loved"].append(e)
    save_db()
    return e


def drop(e):
    if e in DB["loved"]:
        DB["loved"].remove(e)
        save_db()
    for row in e["files"]:
        for name, _w, _h in row:
            try:
                os.remove(os.path.join(LOVED_DIR, os.path.basename(name)))
            except OSError:
                pass


def path(name):
    return os.path.join(LOVED_DIR, name)
