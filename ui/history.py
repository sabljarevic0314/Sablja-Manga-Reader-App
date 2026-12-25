"""History: every series you've opened, newest first, with where you are, time spent and your rating."""

import re

import flet as ft

import stats
from storage import DB, pkey, save_db

from sources import source_label

from .core import age_str, card, cover_image, fmt_time, muted
from .downloads_view import confirm


def hist_entries():
    """Newest-first rows: (ts, key, manga, progress)."""
    bm = {pkey(b): b for b in DB["bookmarks"]}
    last = DB["last"] or {}
    out = []
    for key, p in DB["progress"].items():
        if not p.get("chapter"):
            continue
        m = p.get("manga") or bm.get(key)
        if not m and last.get("key") == key:
            m = last.get("manga")
        if not m:
            src_id, _, url = key.partition("|")
            tail = url.rstrip("/").split("/")[-1] or url
            m = {"source": src_id, "url": url, "title": (re.sub(r"[-_]+", " ", tail).strip()[:44] or "Unknown").title(),
                 "cover": ""}
        out.append((p.get("ts") or 0, key, m, p))
    out.sort(key=lambda t: t[0], reverse=True)
    return out


def stars(score):
    if not score:
        return None
    full = round(score / 2)
    return "★" * full + "☆" * (5 - full)


class HistoryView:
    TITLE = "History"

    def __init__(self, app):
        self.app = app
        self.query = ""
        self.gen = 0
        self.filter = ft.TextField(hint_text="Filter", prefix_icon=ft.Icons.SEARCH, dense=True, width=220,
                                   border_radius=20, content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                                   on_change=lambda e: (setattr(self, "query", (e.control.value or "").lower()), self.show()))
        self.tab = "list"
        self.selecting = False
        self.sel = set()
        self.tabs = ft.SegmentedButton(selected=["list"], show_selected_icon=False, on_change=self._tab,
                                       segments=[ft.Segment(value="list", label=ft.Text("History")),
                                                 ft.Segment(value="stats", label=ft.Text("Statistics"))])
        self.pick_btn = ft.OutlinedButton("Select", icon=ft.Icons.CHECKLIST, on_click=lambda e: self.select_mode(True))
        self.all_btn = ft.TextButton("Select all", on_click=lambda e: self.select_all())
        self.del_btn = ft.FilledButton("Remove", icon=ft.Icons.DELETE_OUTLINE, on_click=lambda e: self.remove_selected())
        self.done_btn = ft.TextButton("Cancel", on_click=lambda e: self.select_mode(False))
        self.list = ft.ListView(expand=True, spacing=8, padding=ft.Padding.only(left=16, right=16, bottom=16))
        self.control = ft.Column([ft.Container(ft.Row([self.tabs, ft.Container(expand=True), self.pick_btn, self.all_btn,
                                                       self.del_btn, self.done_btn, self.filter], spacing=8,
                                                      vertical_alignment=ft.CrossAxisAlignment.CENTER),
                                               padding=ft.Padding.only(left=16, right=16, bottom=10)),
                                  self.list], spacing=0, expand=True)

    def stat(self, big, small, icon):
        return ft.Container(ft.Row([ft.Icon(icon, size=20, color=ft.Colors.PRIMARY),
                                    ft.Column([ft.Text(big, size=16, weight=ft.FontWeight.BOLD), muted(small, 11)],
                                              spacing=0, tight=True)], spacing=10, tight=True),
                            padding=ft.Padding.symmetric(horizontal=14, vertical=8), border_radius=14,
                            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)

    def show(self):
        self.gen += 1
        gen = self.gen
        listing = self.tab == "list"
        self.filter.visible = listing
        self.pick_btn.visible = listing and not self.selecting
        self.all_btn.visible = self.del_btn.visible = self.done_btn.visible = listing and self.selecting
        if not listing:
            self.list.controls = self.stats_page()
            self.app.pump.mark()
            return
        alive = lambda: gen == self.gen and self.app.cur == "History"
        rows = hist_entries()
        if self.query:
            rows = [r for r in rows if self.query in r[2].get("title", "").lower()]
        self.shown = [key for _, key, _, _ in rows]
        self.sel &= set(self.shown)
        self.pick_btn.disabled = not rows
        self.count_sel()
        self.list.controls = [self.row(ts, key, m, p, alive) for ts, key, m, p in rows] or [
            ft.Container(muted("Nothing read yet. Your series show up here with time spent and progress.", 14),
                         padding=40, alignment=ft.Alignment(0, 0))]
        self.app.pump.mark()

    def _tab(self, e):
        self.tab = list(e.control.selected)[0]
        self.selecting = False
        self.show()

    # ----- statistics -----
    def stats_page(self):
        t = stats.totals()
        streak, best = stats.streak()
        pace = stats.pace_sec_per_chapter()
        week = sum(r.get("sec", 0) for _, r in stats.week())
        cards = ft.Row([
            self.stat(fmt_time(t["sec"]), "total reading time", ft.Icons.SCHEDULE),
            self.stat(fmt_time(week), "last 7 days", ft.Icons.DATE_RANGE),
            self.stat(fmt_time(t["avg"]), "per reading day", ft.Icons.TIMELAPSE),
            self.stat(f"{t['ch']}", "chapters finished", ft.Icons.TASK_ALT),
            self.stat(f"{t['pg']}", "pages read", ft.Icons.AUTO_STORIES),
            self.stat(fmt_time(pace) if pace else "—", "per chapter", ft.Icons.SPEED),
            self.stat(f"{streak} day{'s' if streak != 1 else ''}", f"streak · best {best}", ft.Icons.LOCAL_FIRE_DEPARTMENT)],
            spacing=10, run_spacing=10, wrap=True)
        month = [(f"{d.day}", r.get("sec", 0), f"{d:%a %d %b}: {fmt_time(r.get('sec', 0))}, {r.get('ch', 0)} chapters")
                 for d, r in stats.days(30)]
        names = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        wd = [(n, s, f"{n}: {fmt_time(s)}") for n, s in zip(names, stats.by_weekday())]
        series = [(p.get("sec", 0), m) for _, _, m, p in hist_entries() if p.get("sec")]
        by_src = {}
        for sec, m in series:
            k = "Your files" if m.get("source") == "local" else source_label(m)
            by_src[k] = by_src.get(k, 0) + sec
        top = [(m.get("title", "?"), sec) for sec, m in sorted(series, key=lambda x: -x[0])[:10]]
        srcs = sorted(by_src.items(), key=lambda x: -x[1])[:10]
        head = lambda s: ft.Text(s, size=15, weight=ft.FontWeight.BOLD)
        return [cards, card(head("Reading time, last 30 days"), self.bars(month), padding=16),
                ft.Row([ft.Container(card(head("Most read series"), *self.hbars(top), padding=16), expand=3),
                        ft.Container(ft.Column([card(head("By weekday"), self.bars(wd, 90), padding=16),
                                                card(head("By source"), *self.hbars(srcs), padding=16)], spacing=8), expand=2)],
                       spacing=8, vertical_alignment=ft.CrossAxisAlignment.START)]

    def bars(self, data, height=130):
        top = max((v for _, v, _ in data), default=0) or 1
        return ft.Row([ft.Column([
            ft.Container(ft.Container(height=max(2, height * v / top), border_radius=ft.BorderRadius.only(top_left=4, top_right=4),
                                      bgcolor=ft.Colors.PRIMARY if v else ft.Colors.OUTLINE_VARIANT),
                         height=height, alignment=ft.Alignment(0, 1), tooltip=tip),
            muted(lab, 10, text_align=ft.TextAlign.CENTER)], spacing=4, expand=True, tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH) for lab, v, tip in data], spacing=4)

    def hbars(self, data):
        if not data:
            return [muted("Nothing yet. Read for a minute and it shows up here.")]
        top = max(v for _, v in data) or 1
        return [ft.Column([ft.Row([ft.Text(n, size=13, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                                   muted(fmt_time(v))]),
                           ft.ProgressBar(value=v / top, bar_height=5, border_radius=3)], spacing=4, tight=True)
                for n, v in data]

    # ----- selecting -----
    def select_mode(self, on):
        self.selecting, self.sel = on, set()
        self.show()

    def select_all(self):
        self.sel = set() if len(self.sel) == len(self.shown) else set(self.shown)
        self.show()

    def tick(self, key, on):
        (self.sel.add if on else self.sel.discard)(key)
        self.count_sel()
        self.app.pump.mark()

    def count_sel(self):
        n = len(self.sel)
        self.del_btn.content = f"Remove {n}" if n else "Remove"
        self.del_btn.disabled = not n
        self.all_btn.content = "Select none" if n and n == len(self.shown) else "Select all"

    def remove_selected(self):
        keys = list(self.sel)

        def go():
            self.selecting = False
            self.remove(*keys)
        confirm(self.app, "Remove from History", f"Remove {len(keys)} series from History? Read chapters, ratings and "
                "statistics stay.", go, yes="Remove")

    def row(self, ts, key, m, p, alive):
        read = len(p.get("read") or [])
        total = (DB["meta"].get("chapter_seen") or {}).get(key)
        rating = (DB["ratings"].get(key) or {}).get("score")
        new = self.app.fresh.get(key, {}).get("n", 0)
        chapter = p.get("title") or "Chapter ?"
        prog = []
        if total:
            prog = [ft.ProgressBar(value=min(1, read / total), bar_height=5, border_radius=3, width=220),
                    muted(f"{read} of {total} chapters read", 11)]
        elif read:
            prog = [muted(f"{read} chapters read", 11)]
        rate_btn = ft.TextButton(
            content=ft.Row([ft.Text(stars(rating), color="#f5c451", size=15), muted(f"{rating}/10", 12)], spacing=6, tight=True)
            if rating else muted("Rate it", 12), on_click=lambda e: self.app.rate(m, self.show), tooltip="Your rating")
        info = ft.Column([
            ft.Row([ft.Text(m.get("title", "?"), size=15, weight=ft.FontWeight.BOLD, max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                    *( [ft.Container(ft.Text(f"+{new} new", size=11, color="#06211e", weight=ft.FontWeight.BOLD),
                                     bgcolor="#5fd0c2", border_radius=10, padding=ft.Padding.symmetric(horizontal=8, vertical=2))]
                       if new else [])]),
            ft.Row([ft.Icon(ft.Icons.BOOKMARK, size=16, color=ft.Colors.PRIMARY),
                    ft.Text(chapter, size=14, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY, max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS),
                    muted(f"page {p.get('page', 0) + 1}", 12)], spacing=6),
            *prog,
            ft.Row([ft.Icon(ft.Icons.SCHEDULE, size=14, color=ft.Colors.ON_SURFACE_VARIANT), muted(fmt_time(p.get("sec")), 12),
                    ft.Container(width=8), ft.Icon(ft.Icons.UPDATE, size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                    muted(age_str(ts), 12), ft.Container(width=8), rate_btn], spacing=4,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ], spacing=4, expand=True, tight=True)
        actions = ft.Column([
            ft.FilledButton("Continue", icon=ft.Icons.PLAY_ARROW, on_click=lambda e: self.app.open_manga(m, resume=True)),
            ft.Row([ft.IconButton(ft.Icons.INFO_OUTLINE, tooltip="Details", on_click=lambda e: self.app.open_manga(m)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Remove from history",
                                  on_click=lambda e: self.remove(key))], spacing=0, tight=True),
        ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2, tight=True)
        cover = ft.Container(cover_image(m, 72, 102, 10, alive), on_click=lambda e: self.app.open_manga(m),
                             tooltip="Open series")
        box = [ft.Checkbox(value=key in self.sel, on_change=lambda e: self.tick(key, bool(e.control.value)))] if self.selecting else []
        return ft.Container(ft.Row([*box, cover, info, actions], spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                            padding=12, border_radius=16, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)

    def remove(self, *keys):
        """Drop series from History (read chapters and ratings stay). Undo from the snackbar."""
        saved, last = {}, DB["last"]
        for key in keys:
            p = DB["progress"].get(key)
            if p is not None:
                saved[key] = {k: p.pop(k) for k in ("chapter", "title", "page", "ts") if k in p}
        if not saved:
            return
        if last and last.get("key") in saved:
            DB["last"] = None
        save_db()
        self.show()

        def undo(e):
            for key, old in saved.items():
                p = DB["progress"].setdefault(key, {"read": []})
                if not p.get("chapter"):              # not opened again in the meantime
                    p.update(old)
            if DB["last"] is None:
                DB["last"] = last
            save_db()
            self.show()

        n = len(saved)
        self.app.page.show_dialog(ft.SnackBar(ft.Text("Removed from History" if n == 1 else f"Removed {n} series from History"),
                                              action="Undo", on_action=undo, behavior=ft.SnackBarBehavior.FLOATING,
                                              duration=4000 if n == 1 else 9000, persist=False))
