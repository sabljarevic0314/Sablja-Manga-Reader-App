"""data/debug.log: menu switches, slow UI updates, and where the code is stuck when the UI stops.

A watchdog thread checks two things: that the UI loop still ticks (Pump.run calls beat()), and that the
Flutter window still answers Windows. A stall of STALL_S or more is logged once, with the UI thread's stack.
"""

import ctypes
import os
import sys
import threading
import time
import traceback

from config import APP_VERSION, DATA

LOG = os.path.join(DATA, "debug.log")
LOG_MAX = 1024 * 1024                # then it moves to debug.log.old
STALL_S = 2.0
SLOW_S = 0.15
TITLE = "Sablja Manga Reader App"

_lock = threading.Lock()
_beat = 0.0                          # 0 = the UI loop is not running
_ui_thread = 0
quitting = False


def log(msg):
    """Append one line; never fatal."""
    try:
        now = time.time()
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)) + f".{int(now % 1 * 1000):03d}"
        with _lock:
            if os.path.exists(LOG) and os.path.getsize(LOG) > LOG_MAX:
                os.replace(LOG, LOG + ".old")
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(f"[{stamp}] {msg}\n")
    except Exception:
        pass


def slow(what, t0):
    """Log `what` if it took SLOW_S or longer since t0 (time.perf_counter())."""
    took = time.perf_counter() - t0
    if took >= SLOW_S:
        log(f"SLOW {what}: {took * 1000:.0f} ms")


def beat():
    global _beat
    _beat = time.monotonic()


def stopped(why):
    global _beat, quitting
    quitting = True
    _beat = 0.0
    log(f"UI pump stopped: {why}")


def start():
    """Call on the UI thread."""
    global _ui_thread
    _ui_thread = threading.get_ident()
    log(f"---- start {APP_VERSION} (pid {os.getpid()}) ----")
    beat()
    threading.Thread(target=_watch, daemon=True).start()


def _window_answers():
    user = ctypes.WinDLL("user32")
    user.FindWindowW.restype = ctypes.c_void_p
    user.SendMessageTimeoutW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p,
                                         ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    hwnd = user.FindWindowW(None, TITLE)
    if not hwnd:
        return True
    res = ctypes.c_size_t()
    return bool(user.SendMessageTimeoutW(hwnd, 0, None, None, 0, int(STALL_S * 1000), ctypes.byref(res)))


def _watch():
    stuck = frozen = 0.0
    while True:
        time.sleep(0.5)
        try:
            now, last = time.monotonic(), _beat
            if last and now - last >= STALL_S:
                if not stuck:
                    stuck = last
                    frame = sys._current_frames().get(_ui_thread)
                    log("UI LOOP STUCK at:\n" + ("".join(traceback.format_stack(frame)) if frame else "(no stack)"))
            elif stuck:
                log(f"UI loop back after {now - stuck:.1f} s")
                stuck = 0.0
            ok = _window_answers()
            if not ok and not frozen:
                frozen = now
                log("WINDOW FROZEN: the Flutter window does not answer Windows")
            elif ok and frozen:
                log(f"window back after {time.monotonic() - frozen:.1f} s")
                frozen = 0.0
        except Exception as ex:
            log(f"watchdog: {ex!r}")
