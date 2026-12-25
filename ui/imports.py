"""Import: your own CBZ/CBR files as series, next to everything else."""

import flet as ft

import localfiles as lf
from sources import bg
from storage import DB, S

from .core import muted, post
from .library import DENSITY, manga_tile


class ImportView:
    TITLE = "Import"

    def __init__(self, app):
        self.app = app
        self.busy = False
        self.picker = None
        self.status = muted("")
        self.grid = ft.GridView(expand=True, max_extent=DENSITY["M"], child_aspect_ratio=0.69, spacing=10, run_spacing=10,
                                padding=ft.Padding.only(left=16, right=16, bottom=16))
        self.empty = ft.Container(ft.Text("Add your own CBZ or CBR files.\nFiles of the same series are grouped by name.",
                                          text_align=ft.TextAlign.CENTER, color=ft.Colors.ON_SURFACE_VARIANT, size=14),
                                  alignment=ft.Alignment(0, -0.3))
        bar = ft.Row([ft.FilledButton("Add files", icon=ft.Icons.NOTE_ADD_OUTLINED, on_click=self.pick_files),
                      ft.OutlinedButton("Add folder", icon=ft.Icons.CREATE_NEW_FOLDER_OUTLINED, on_click=self.pick_folder),
                      self.status], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.control = ft.Column([ft.Container(bar, padding=ft.Padding.only(left=16, right=16, bottom=10)),
                                  ft.Stack([self.grid, self.empty], expand=True, fit=ft.StackFit.EXPAND)],
                                 spacing=0, expand=True)

    def show(self):
        self.grid.max_extent = DENSITY.get(S("lib_size"), DENSITY["M"])
        self.grid.controls = [manga_tile(lf.manga(e), self.app.open_manga, self.menu,
                                         sub=f"{len(e['chapters'])} file{'s' if len(e['chapters']) != 1 else ''}")
                              for e in sorted(DB["imports"], key=lambda e: e["title"].lower())]
        self.empty.visible = not DB["imports"]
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
        self.status.value = text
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
