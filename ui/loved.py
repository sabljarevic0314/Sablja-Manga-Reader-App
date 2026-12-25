"""Loved: the spreads you pressed the heart on. Click one to see it big or jump back to that page."""

import flet as ft

import loved
from storage import DB

from .core import Tile, age_str, muted


def picture(e, h, max_w=None):
    """The saved page(s) side by side, h px tall (shrunk to fit max_w)."""
    dims = [(row[0][1], sum(p[2] for p in row)) for row in e["files"]]
    total = sum(h * w / ph for w, ph in dims)
    if max_w and total > max_w:
        h *= max_w / total
    return ft.Row([ft.Column([ft.Image(src=loved.path(n), width=h * w / ph, height=h * bh / ph, fit=ft.BoxFit.FILL)
                              for n, _pw, bh in row], spacing=0, tight=True)
                   for row, (w, ph) in zip(e["files"], dims)], spacing=0, tight=True, alignment=ft.MainAxisAlignment.CENTER)


def place(e):
    p = sorted(e["pages"])
    return f"{e['ch']['title']} · page {'–'.join(str(i + 1) for i in ([p[0], p[-1]] if len(p) > 1 else p))}"


class LovedView:
    TITLE = "Loved"

    def __init__(self, app):
        self.app = app
        self.grid = ft.GridView(expand=True, max_extent=300, child_aspect_ratio=0.86, spacing=12, run_spacing=12,
                                padding=ft.Padding.only(left=16, right=16, bottom=16))
        self.empty = ft.Container(ft.Text("No loved spreads yet.\nPress the heart in the reader when a page is worth keeping.",
                                          text_align=ft.TextAlign.CENTER, color=ft.Colors.ON_SURFACE_VARIANT, size=14),
                                  alignment=ft.Alignment(0, -0.3))
        self.control = ft.Stack([self.grid, self.empty], expand=True, fit=ft.StackFit.EXPAND)

    def show(self):
        self.grid.controls = [self.tile(e) for e in reversed(DB["loved"])]
        self.empty.visible = not DB["loved"]
        self.app.pump.mark()

    def tile(self, e):
        # One page fills the card; a double spread is shown whole.
        first = e["files"][0][0][0]
        pic = (ft.Image(src=loved.path(first), fit=ft.BoxFit.COVER, expand=True, cache_width=450)
               if len(e["files"]) == 1 else ft.Container(picture(e, 260, 300), alignment=ft.Alignment(0, 0), expand=True))
        return Tile(ft.Container(ft.Column([
            ft.Container(pic, expand=True, clip_behavior=ft.ClipBehavior.HARD_EDGE),
            ft.Container(ft.Column([ft.Text(e["m"]["title"], size=13, weight=ft.FontWeight.BOLD, max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS),
                                    muted(place(e), 11, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)], spacing=1, tight=True),
                         padding=ft.Padding.only(left=12, right=12, top=6, bottom=10))],
            spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH), border_radius=14, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, ink=True, on_click=lambda _: self.big(e)),
            on_secondary_tap_down=lambda ev: self.menu(e, ev), mouse_cursor=ft.MouseCursor.CLICK)

    def menu(self, e, ev):
        g = ev.global_position
        self.app.context_menu((g.x, g.y), [(ft.Icons.FULLSCREEN, "View", lambda: self.big(e)),
                                           (ft.Icons.MENU_BOOK, "Open in the reader", lambda: self.go(e)), None,
                                           (ft.Icons.HEART_BROKEN, "Remove", lambda: self.remove(e))], header=e["m"]["title"])

    def go(self, e):
        self.app.open_spot(e["m"], e["ch"]["url"], min(e["pages"]))

    def remove(self, e):
        loved.drop(e)
        self.show()

    def big(self, e):
        page = self.app.page
        w, h = max(300, self.app.width() - 160), max(240, self.app.height() - 210)
        tall = any(sum(p[2] for p in row) > 2.2 * row[0][1] for row in e["files"])      # webtoon strip: scroll it
        pic = (ft.Column([picture(e, min(w, 620) * sum(p[2] for p in e["files"][0]) / e["files"][0][0][1])],
                         scroll=ft.ScrollMode.AUTO, height=h) if tall else picture(e, h, w))

        def then(fn):
            def run(_):
                page.pop_dialog()
                fn(e)
            return run
        page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"{e['m']['title']}  ·  {place(e)}", size=15, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            content=pic, inset_padding=20, actions=[
                muted(f"Loved {age_str(e['ts'])}"), ft.TextButton("Remove", on_click=then(self.remove)),
                ft.OutlinedButton("Open in the reader", icon=ft.Icons.MENU_BOOK, on_click=then(self.go)),
                ft.FilledButton("Close", on_click=lambda _: page.pop_dialog())]))
