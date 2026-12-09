"""
tm_window_inspect.py - READ-ONLY inspector for Tournament Manager windows (Windows only).

Lists TM's top-level windows (including hidden ones, e.g. a closed Field Set
dialog) and every child control: class, text, control ID, radio/checkbox
state and combo box items. It only *reads* (WM_GETTEXT, BM_GETCHECK,
CB_GET* messages) - it never clicks, types or changes anything in TM.

Usage:
    python tm_window_inspect.py            # TM-related windows only
    python tm_window_inspect.py --all      # every top-level window title (short list)

Output is printed and also saved to tm_windows.txt next to this script.
Run it with: Field Set Control open + one audience display open, then again
after CLOSING the Field Set Control dialog. Paste both outputs back to Claude.

Standard library only (ctypes).
"""
import argparse
import ctypes
import os
import sys
from ctypes import wintypes

if sys.platform != "win32":
    sys.exit("This inspector only runs on Windows (the TM computer).")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumChildWindows.argtypes = [wintypes.HWND, WNDENUMPROC, wintypes.LPARAM]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.GetDlgCtrlID.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
]
user32.SendMessageTimeoutW.restype = wintypes.LPARAM

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

WM_GETTEXT, WM_GETTEXTLENGTH = 0x000D, 0x000E
BM_GETCHECK = 0x00F0
CB_GETCOUNT, CB_GETCURSEL, CB_GETLBTEXT, CB_GETLBTEXTLEN = 0x0146, 0x0147, 0x0148, 0x0149
SMTO_ABORTIFHUNG = 0x0002
GWL_STYLE = -16
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

BUTTON_KINDS = {0: "push", 1: "defpush", 2: "checkbox", 3: "autocheckbox",
                4: "radio", 5: "3state", 6: "auto3state", 7: "groupbox", 9: "autoradio"}

TITLE_KEYWORDS = ("field set", "tournament manager", "display", "audience", "vex")
PATH_KEYWORDS = ("\\vex\\", "tournament")


def send(hwnd, msg, wparam=0, lparam=0, timeout_ms=500):
    result = ctypes.c_size_t(0)
    ok = user32.SendMessageTimeoutW(hwnd, msg, wparam, lparam, SMTO_ABORTIFHUNG,
                                    timeout_ms, ctypes.byref(result))
    return result.value if ok else None


def window_text(hwnd):
    n = send(hwnd, WM_GETTEXTLENGTH)
    if not n:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    send(hwnd, WM_GETTEXT, n + 1, ctypes.addressof(buf))
    return buf.value


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def process_path(hwnd):
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return pid.value, "?"
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return pid.value, buf.value
        return pid.value, "?"
    finally:
        kernel32.CloseHandle(h)


def combo_items(hwnd):
    count = send(hwnd, CB_GETCOUNT)
    if count is None or count > 500:
        return None, None
    items = []
    for i in range(count):
        n = send(hwnd, CB_GETLBTEXTLEN, i)
        if n is None or n > 1000:
            items.append("?")
            continue
        buf = ctypes.create_unicode_buffer(n + 1)
        send(hwnd, CB_GETLBTEXT, i, ctypes.addressof(buf))
        items.append(buf.value)
    sel = send(hwnd, CB_GETCURSEL)
    if sel is not None and sel >= 2**31:  # CB_ERR (-1) as unsigned
        sel = -1
    return items, sel


def describe_control(hwnd):
    cls = class_name(hwnd)
    text = window_text(hwnd)
    vis = "V" if user32.IsWindowVisible(hwnd) else "h"
    cid = user32.GetDlgCtrlID(hwnd)
    extra = ""
    if cls.lower() == "button":
        kind = BUTTON_KINDS.get(user32.GetWindowLongW(hwnd, GWL_STYLE) & 0xF, "button")
        extra = f" [{kind}"
        if kind in ("radio", "autoradio", "checkbox", "autocheckbox", "3state", "auto3state"):
            extra += f", checked={send(hwnd, BM_GETCHECK)}"
        extra += "]"
    elif "combobox" in cls.lower():
        items, sel = combo_items(hwnd)
        if items is not None:
            extra = f" [items={items}, selected={sel}]"
    return f"{vis} id={cid:<6} class={cls:<28} text={text!r}{extra}"


def depth_of(hwnd, top):
    d, p = 0, hwnd
    while p and p != top and d < 30:
        p = user32.GetParent(p)
        d += 1
    return d


def top_windows():
    found = []

    @WNDENUMPROC
    def cb(hwnd, _):
        found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return found


def children(top):
    found = []

    @WNDENUMPROC
    def cb(hwnd, _):
        found.append(hwnd)
        return True

    user32.EnumChildWindows(top, cb, 0)
    return found


def is_tm_related(title, path):
    t, p = title.lower(), path.lower()
    return any(k in t for k in TITLE_KEYWORDS) or any(k in p for k in PATH_KEYWORDS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="list every titled top-level window")
    args = ap.parse_args()

    lines = []
    out = lines.append

    for top in top_windows():
        title = window_text(top)
        pid, path = process_path(top)
        if args.all:
            if title:
                vis = "V" if user32.IsWindowVisible(top) else "h"
                out(f"{vis} pid={pid:<6} {os.path.basename(path):<32} {title!r}")
            continue
        if not is_tm_related(title, path):
            continue
        kids = children(top)
        if not title and not kids:
            continue
        vis = "VISIBLE" if user32.IsWindowVisible(top) else "hidden"
        out("=" * 100)
        out(f"WINDOW {title!r}  ({vis})  class={class_name(top)}  pid={pid}  exe={path}")
        out(f"  {len(kids)} child controls")
        for k in kids:
            out("  " + "  " * max(depth_of(k, top) - 1, 0) + describe_control(k))

    if not lines:
        lines.append("No TM-related windows found. Is Tournament Manager running? Try --all.")

    text = "\n".join(lines)
    print(text)
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tm_windows.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
