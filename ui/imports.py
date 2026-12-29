"""Import: your own CBZ/CBR files as series, next to everything else."""

import flet as ft

import localfiles as lf
from sources import DISK_POOL, bg
from storage import DB, S, pkey

from .core import muted, post, setv
from .library import DENSITY, manga_tile

SORTS = ("Title", "Recently read", "Recently added", "Most files")
HINT = "Add your own CBZ or CBR files.\nEach folder becomes one series; loose files are grouped by name."


class ImportView:
    TITLE = "Import"

    def __init__(self, app):
        self.app = app
        self.busy = False
        self.picker = None
        self.query = ""
        self.tiles = {}              # cards kept between redraws, so typing in the search box stays quick
        lf.regroup()
        self.search = ft.TextField(hint_text="Search imports", prefix_icon=ft.Icons.SEARCH, dense=True, width=240, border_radius=20,
                                   content_padding=ft.Padding.symmetric(horizontal=12, vertical=8), on_change=self._search)
        self.sort = ft.Dropdown(value=S("imp_sort") if S("imp_sort") in SORTS else SORTS[0],
                                options=[ft.DropdownOption(x) for x in SORTS], dense=True, width=175,
                                on_select=lambda e: (setv("imp_sort", e.control.value), self.show()))
        self.status = muted("")
        self.status.visible = False
        self.grid = ft.GridView(expand=True, max_extent=DENSITY["M"], child_aspect_ratio=0.69, spacing=10, run_spacing=10,
                                padding=ft.Padding.only(left=16, right=16, bottom=16))
        self.empty = ft.Container(ft.Text(HINT, text_align=ft.TextAlign.CENTER, color=ft.Colors.ON_SURFACE_VARIANT, size=14),
                                  alignment=ft.Alignment(0, -0.3))
        bar = ft.Row([ft.FilledButton("Add files", icon=ft.Icons.NOTE_ADD_OUTLINED, on_click=self.pick_files),
                      ft.OutlinedButton("Add folder", icon=ft.Icons.CREATE_NEW_FOLDER_OUTLINED, on_click=self.pick_folder),
                      ft.Container(expand=True), self.search, self.sort], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.control = ft.Column([ft.Container(ft.Column([bar, self.status], spacing=6, tight=True), padding=ft.Padding.only(left=16, right=16, bottom=10)),
                                  ft.Stack([self.grid, self.empty], expand=True, fit=ft.StackFit.EXPAND)],
                                 spacing=0, expand=True)
        old = lf.copies()
        if old:
            bg(lambda: lf.find_originals(old), self.originals_found, pool=DISK_POOL)

    def _search(self, e):
        self.query = (e.control.value or "").strip().lower().replace("’", "'")
        self.show()

    def show(self):
        self.grid.max_extent = DENSITY.get(S("lib_size"), DENSITY["M"])
        words = self.query.split()
        shown = sorted((e for e in DB["imports"] if all(w in e["title"].lower().replace("’", "'") for w in words)), key=lambda e: e["title"].lower())
        how = self.sort.value                     # sorts are stable: ties stay in title order
        if how == "Recently read":
            shown.sort(key=lambda e: -DB["progress"].get(pkey(lf.manga(e)), {}).get("ts", 0))
        elif how == "Recently added":
            shown.sort(key=lambda e: -e.get("ts", 0))
        elif how == "Most files":
            shown.sort(key=lambda e: -len(e["chapters"]))
        cards = []
        for e in shown:
            m, n = lf.manga(e), len(e["chapters"])
            k = repr((m, n))
            if k not in self.tiles:
                self.tiles[k] = manga_tile(m, self.app.open_manga, self.menu, sub=f"{n} file{'s' if n != 1 else ''}")
            cards.append(self.tiles[k])
        self.grid.controls = cards
        self.empty.content.value = "No imports match your search." if DB["imports"] else HINT
        self.empty.visible = not shown
        self.app.pump.mark()

    def menu(self, m, pos=None):
        self.app.manga_menu(m, after=self.show, pos=pos, extra=[
            None, (ft.Icons.DELETE_OUTLINE, "Remove from Import (keeps your files)", lambda: self.remove(m))])

    def remove(self, m):
        lf.remove(m["url"])
        self.show()

    def _picker(self):
        if self.picker is None:
            self.picker = ft.FilePicker()
        return self.picker

    async def pick_files(self, e):
        files = await self._picker().pick_files(dialog_title="Add comics", file_type=ft.FilePickerFileType.CUSTOM,
                                                allowed_extensions=list(lf.EXTS), allow_multiple=True)
        self.load([f.path for f in files or [] if f.path])

    async def pick_folder(self, e):
        d = await self._picker().get_directory_path(dialog_title="Add a folder of comics")
        self.load([d] if d else [])

    def load(self, paths):
        if not paths or self.busy:
            return
        self.busy = True
        self.say("Reading files…")
        bg(lambda: lf.prepare(paths, lambda i, n: post(self.say, f"Reading {i} of {n}…")), self.loaded)

    def say(self, text):
        self.status.value, self.status.visible = text, bool(text)
        self.app.pump.mark()

    def loaded(self, res, err):
        self.busy = False
        if err:
            self.say(f"Import failed: {str(err)[:120]}")
            return
        items, errs = res
        n = lf.add(items)
        text = f"Added {n} file{'s' if n != 1 else ''}" if items else "" if errs else "No CBZ or CBR files found"
        if items and n < len(items):
            text += f", {len(items) - n} already here"
        if errs:
            text += f"{'. ' if text else ''}{len(errs)} couldn't be opened ({errs[0][:110]})"
        self.show()
        self.say(text)

    def originals_found(self, found, err):
        if found:
            freed = lf.use_originals(found)
            self.show()
            self.say(f"CBR files are now read from where they are. Removed {freed / 1024 ** 3:.1f} GB of converted copies.")
