"""The app's own title bar pieces: glossy minimize / maximize / close buttons (the Windows title bar is hidden)."""

import flet as ft

BALLS = [("Minimize", ft.Icons.REMOVE, ("#fff3c4", "#ffc02e", "#d18a00")),
         ("Maximize", ft.Icons.CROP_SQUARE, ("#c9ffd0", "#2fd147", "#0f8f26")),
         ("Close", ft.Icons.CLOSE, ("#ffd0cc", "#ff5a50", "#c4201a"))]


def _ball(tip, glyph, colors, fn):
    """Lit from the top left, with a soft glow of its own colour around it."""
    c = ft.Container(ft.Icon(glyph, size=11, color="#cc1a1a1a"), width=24, height=24, border_radius=12,
                     alignment=ft.Alignment(0, 0), tooltip=tip, on_click=fn, animate_scale=120,
                     gradient=ft.RadialGradient(list(colors), center=ft.Alignment(-0.3, -0.55), radius=0.95,
                                                stops=[0.0, 0.45, 1.0]),
                     border=ft.Border.all(1, "#40ffffff"),
                     shadow=ft.BoxShadow(blur_radius=9, color="#66" + colors[1][1:]))

    def hover(e):
        c.scale = 1.15 if e.data in (True, "true") else 1
    c.on_hover = hover
    return c


def window_buttons(app):
    w = app.page.window

    def mini(e):
        w.minimized = True
        app.pump.mark()                        # inside an isolated view (reader) nothing else sends page changes

    def zoom(e):
        if w.full_screen:
            app.toggle_full()
        else:
            w.maximized = not w.maximized
            app.pump.mark()

    fns = [mini, zoom, lambda e: app.page.run_task(app.quit)]
    return ft.Row([_ball(*b, fn) for b, fn in zip(BALLS, fns)], spacing=11, tight=True)
