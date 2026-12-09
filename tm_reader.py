"""Reads what each Tournament Manager field set is doing, straight from TM's own windows.

READ ONLY: it sends Windows "get" messages (WM_GETTEXT, BM_GETCHECK, CB_GET*) and never clicks,
types or changes anything in Tournament Manager.

How TM lays this out (checked against TM v2026_27.1.3):
- Every field set has a control panel ("Match Field Set #1", "Skills Field Set #2", ...).
  The panel exists as soon as TM starts, even if its dialog has never been opened.
- When the dialog is open, the panel sits inside a window titled with the field set's name.
  When the dialog is closed, TM moves the same panel (hidden) into the main TM window,
  so it can still be read, but it no longer has a title.
- The main window's Display Settings has a "Field Set" dropdown listing every field set in
  ID order. That list names panels whose dialog is closed, and gives Field Set IDs.

The parsing below works on plain dicts ("controls") so it can be tested without Windows.
"""
import sys
import time

DISPLAY_MODES = ["None", "Logo", "Up Next", "In-Match", "Saved Match Results", "Schedule", "Rankings",
                 "Skills Rankings", "Alliance Selection", "Elim Bracket", "Award Slides", "Inspection"]
PANEL_MARKER = "Match On Field"          # the group box that only a field set panel has


# ------------------------------------------------------------------ parsing (pure, testable)
def _after(children, label, cls, kind=None):
    """First child of class `cls` that comes after the group box titled `label`."""
    seen = False
    for c in children:
        if not seen:
            seen = c["cls"] == "Button" and c.get("kind") == "groupbox" and c["text"] == label
            continue
        if c["cls"] == cls and (kind is None or c.get("kind") == kind):
            return c
    return None


def _order_names(controls):
    """Field set names in ID order, from the main window's Display Settings 'Field Set' dropdown."""
    for i, c in enumerate(controls):
        if c["cls"] == "Static" and c["text"] == "Field Set":
            for nxt in controls[i + 1:i + 3]:
                if "combobox" in nxt["cls"].lower() and nxt.get("items"):
                    return list(nxt["items"])
    return None


def parse_field_sets(controls, order_names=None):
    """controls: dicts with hwnd, parent, cls, text, kind, checked, items, sel, enabled, cid (in window order).
    Returns (field_sets, order_names). Each field set is a dict, sorted by Field Set ID."""
    by_hwnd = {c["hwnd"]: c for c in controls}
    if order_names is None:
        order_names = _order_names(controls)

    panels = []
    for c in controls:
        if c["cls"] == "Button" and c.get("kind") == "groupbox" and c["text"] == PANEL_MARKER:
            if c["parent"] in by_hwnd and c["parent"] not in panels:
                panels.append(c["parent"])

    sets = []
    for p in panels:
        panel = by_hwnd[p]
        kids = [c for c in controls if c["parent"] == p]
        holder = by_hwnd.get(panel["parent"])
        title = holder["text"] if holder and holder.get("parent") == 0 else ""
        open_dialog = "Field Set" in title
        match = _after(kids, "Match On Field", "Static")
        saved = _after(kids, "Saved Match", "Static")
        timer = _after(kids, "Match Timer", "Static")
        combo = _after(kids, "Field", "ComboBox")
        end_early = next((c for c in kids if c["cls"] == "Button" and c["text"] == "End Early"), None)
        mode = next((c["text"] for c in kids if c["cls"] == "Button" and c.get("kind") == "radio"
                     and c.get("checked") == 1 and c["text"] in DISPLAY_MODES), None)
        items = list(combo.get("items") or []) if combo else []
        sel = combo.get("sel", -1) if combo else -1
        field = items[sel] if combo and sel is not None and 0 <= sel < len(items) else None
        if combo and field is None and combo["text"] in items:      # fall back to the box's own text
            field = combo["text"]
        sets.append({
            "panel": p, "cid": panel.get("cid", 0), "name": title if open_dialog else None,
            "dialog_open": open_dialog, "visible": bool(panel.get("visible", True)) and open_dialog,
            "match": (match or {}).get("text", ""), "saved_match": (saved or {}).get("text", ""),
            "timer": (timer or {}).get("text", ""), "fields": items, "field": field,
            "display_mode": mode, "choosing": bool(combo and combo.get("dropped")),
            "running": None if end_early is None or end_early.get("enabled") is None else bool(end_early["enabled"]),
        })

    # Name the panels whose dialog is closed, and number everything in TM's field set order.
    sets.sort(key=lambda s: s["cid"])                     # TM creates the panels in field set order
    named = {s["name"] for s in sets if s["name"]}
    spare = [n for n in (order_names or []) if n not in named]
    for s in sets:
        if not s["name"]:
            s["name"] = spare.pop(0) if spare else "Field set ({})".format(", ".join(s["fields"]) or "no fields")
    if order_names:
        rank = {n: i for i, n in enumerate(order_names)}
        sets.sort(key=lambda s: (rank.get(s["name"], 10_000), s["cid"]))
    next_field_id = 1
    for i, s in enumerate(sets, 1):
        s["field_set_id"] = (order_names.index(s["name"]) + 1) if order_names and s["name"] in order_names else i
        s["field_ids"] = list(range(next_field_id, next_field_id + len(s["fields"])))
        next_field_id += len(s["fields"])
        s["field_id"] = s["field_ids"][s["fields"].index(s["field"])] if s["field"] in s["fields"] else None
    return sets, order_names


def parse_inspector_text(text):
    """Turn tm_window_inspect.py output back into controls (used by the tests)."""
    import ast
    import re
    controls, hwnd = [], 0
    line_re = re.compile(r"^(\s*)([Vh]) id=(-?\d+)\s+class=(\S+)\s+text=('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")(?: \[(.*)\])?$")
    stack = []
    for line in text.splitlines():
        m = re.match(r"WINDOW (.*)  \((VISIBLE|hidden)\)", line)
        if m:
            hwnd += 1
            controls.append({"hwnd": hwnd, "parent": 0, "cls": "top", "text": ast.literal_eval(m.group(1)),
                             "visible": m.group(2) == "VISIBLE", "cid": 0})
            stack = [hwnd]
            continue
        m = line_re.match(line)
        if not m or not stack:
            continue
        depth = (len(m.group(1)) - 2) // 2 + 1
        hwnd += 1
        extra = m.group(6) or ""
        c = {"hwnd": hwnd, "parent": stack[depth - 1], "cls": m.group(4), "text": ast.literal_eval(m.group(5)),
             "visible": m.group(2) == "V", "cid": int(m.group(3)), "enabled": None}
        if extra.startswith("items="):
            im = re.match(r"items=(\[.*\]), selected=(-?\d+)$", extra)
            c["items"], c["sel"] = ast.literal_eval(im.group(1)), int(im.group(2))
        elif extra:
            parts = [p.strip() for p in extra.split(",")]
            c["kind"] = parts[0]
            for p in parts[1:]:
                if p.startswith("checked="):
                    c["checked"] = int(p.split("=")[1])
        del stack[depth:]
        stack.append(hwnd)
        controls.append(c)
    return controls


# ------------------------------------------------------------------ live reading (Windows only)
class WindowsReader:
    RESCAN_SECONDS = 5.0

    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("Reading Tournament Manager only works on Windows.")
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u, k, w = self.user32, self.kernel32, wintypes
        self.ENUM = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        u.EnumWindows.argtypes = [self.ENUM, w.LPARAM]
        u.EnumChildWindows.argtypes = [w.HWND, self.ENUM, w.LPARAM]
        u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        for f in ("IsWindowVisible", "IsWindowEnabled", "IsWindow", "GetDlgCtrlID"):
            getattr(u, f).argtypes = [w.HWND]
        u.GetParent.argtypes = [w.HWND]
        u.GetParent.restype = w.HWND
        u.GetAncestor.argtypes = [w.HWND, w.UINT]
        u.GetAncestor.restype = w.HWND
        u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        u.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT,
                                          ctypes.POINTER(ctypes.c_size_t)]
        u.SendMessageTimeoutW.restype = w.LPARAM
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.OpenProcess.restype = w.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        k.CloseHandle.argtypes = [w.HANDLE]
        self.panels = []
        self.chosen = {}
        self.order_names = None
        self.last_scan = 0.0
        self._exe_cache = {}

    # --- small Win32 helpers (all read-only)
    def _send(self, hwnd, msg, wparam=0, lparam=0):
        res = self.ct.c_size_t(0)
        ok = self.user32.SendMessageTimeoutW(hwnd, msg, wparam, lparam, 0x0002, 300, self.ct.byref(res))
        return res.value if ok else None

    def _text(self, hwnd):
        n = self._send(hwnd, 0x000E)
        if not n or n > 4000:
            return ""
        buf = self.ct.create_unicode_buffer(n + 1)
        self._send(hwnd, 0x000D, n + 1, self.ct.addressof(buf))
        return buf.value

    def _cls(self, hwnd):
        buf = self.ct.create_unicode_buffer(256)
        self.user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def _exe(self, hwnd):
        pid = self.wt.DWORD(0)
        self.user32.GetWindowThreadProcessId(hwnd, self.ct.byref(pid))
        if pid.value in self._exe_cache:
            return self._exe_cache[pid.value]
        path = ""
        h = self.kernel32.OpenProcess(0x1000, False, pid.value)
        if h:
            try:
                buf = self.ct.create_unicode_buffer(1024)
                size = self.wt.DWORD(1024)
                if self.kernel32.QueryFullProcessImageNameW(h, 0, buf, self.ct.byref(size)):
                    path = buf.value
            finally:
                self.kernel32.CloseHandle(h)
        self._exe_cache[pid.value] = path
        return path

    def _enum(self, parent=None):
        found = []
        cb = self.ENUM(lambda h, _: found.append(h) or True)
        if parent is None:
            self.user32.EnumWindows(cb, 0)
        else:
            self.user32.EnumChildWindows(parent, cb, 0)
        return found

    def _control(self, hwnd, parent, with_text=True):
        cls = self._cls(hwnd)
        c = {"hwnd": hwnd, "parent": parent, "cls": cls, "text": self._text(hwnd) if with_text else "",
             "visible": bool(self.user32.IsWindowVisible(hwnd)), "cid": self.user32.GetDlgCtrlID(hwnd),
             "enabled": bool(self.user32.IsWindowEnabled(hwnd))}
        if cls == "Button":
            kinds = {2: "checkbox", 3: "autocheckbox", 4: "radio", 7: "groupbox", 9: "autoradio"}
            c["kind"] = kinds.get(self.user32.GetWindowLongW(hwnd, -16) & 0xF, "push")
            if c["kind"] != "groupbox" and c["kind"] != "push":
                c["checked"] = self._send(hwnd, 0x00F0)
        elif cls == "ComboBox":
            count = self._send(hwnd, 0x0146) or 0
            items = []
            for i in range(min(count, 200)):
                n = self._send(hwnd, 0x0149, i)
                if n is None or n > 1000:
                    items.append("")
                    continue
                buf = self.ct.create_unicode_buffer(n + 1)
                self._send(hwnd, 0x0148, i, self.ct.addressof(buf))
                items.append(buf.value)
            sel = self._send(hwnd, 0x0147)
            c["items"], c["sel"] = items, (-1 if sel is None or sel >= 2 ** 31 else sel)
            c["dropped"] = bool(self._send(hwnd, 0x0157))       # CB_GETDROPPEDSTATE: list is open
        return c

    def _children(self, top):
        """Controls under `top` with their real parents, in window order."""
        out = []
        for h in self._enum(top):
            out.append(self._control(h, self.user32.GetParent(h)))
        return out

    def _tm_tops(self):
        return [h for h in self._enum() if self._exe(h).lower().endswith("\\tm.exe")]

    # --- scanning
    def full_scan(self):
        controls = []
        for top in self._tm_tops():
            controls.append({"hwnd": top, "parent": 0, "cls": "top", "text": self._text(top),
                             "visible": bool(self.user32.IsWindowVisible(top)), "cid": 0})
            controls.extend(self._children(top))
        sets, order = parse_field_sets(controls)
        self.panels = [s["panel"] for s in sets]
        self.order_names = order
        self.last_scan = time.monotonic()
        return keep_chosen_field(sets, self.chosen)

    def read(self):
        """Current state of every field set. Fast path re-reads only the field set panels."""
        if not self.panels or time.monotonic() - self.last_scan > self.RESCAN_SECONDS \
                or not all(self.user32.IsWindow(p) for p in self.panels):
            return self.full_scan()
        controls = []
        for p in self.panels:
            parent = self.user32.GetParent(p)
            is_top = parent and self.user32.GetAncestor(parent, 2) == parent      # GA_ROOT: a top-level window
            controls.append({"hwnd": parent, "parent": 0 if is_top else -1, "cls": "top",
                             "text": self._text(parent), "cid": 0})
            controls.append(self._control(p, parent, with_text=False))
            controls.extend(self._control(h, p) for h in self._enum(p) if self.user32.GetParent(h) == p)
        sets, _ = parse_field_sets(controls, self.order_names)
        return keep_chosen_field(sets, self.chosen)


def keep_chosen_field(sets, memory):
    """While someone has a field set's Field list open on this computer, the list reports whichever item is
    highlighted, before anything is picked. Keep showing the last field that was actually chosen.
    `memory` (a dict kept between reads) remembers that field per field set."""
    for s in sets:
        key = s["name"]
        if s.get("choosing") and key in memory:
            s["field"], s["field_id"] = memory[key]
        elif not s.get("choosing"):
            memory[key] = (s["field"], s["field_id"])
    return sets


class DemoReader:
    """Pretend Tournament Manager for trying the app without TM: two field sets, matches every few seconds."""

    def __init__(self, period=8.0, clock=time.monotonic):
        self.period, self.clock, self.start = period, clock, clock()

    def read(self):
        t = self.clock() - self.start
        n = int(t // self.period)
        phase = (t % self.period) / self.period
        running = 0.25 < phase < 0.85
        sets = []
        for i, (name, fields) in enumerate([("Match Field Set #1", ["Field A", "Field B"]),
                                            ("Match Field Set #2", ["Field C", "Field D"])]):
            k = n // 2 if i == 0 else (n + 1) // 2
            active = i == n % 2
            field = fields[k % 2]
            mode = "In-Match" if active and running else ("Saved Match Results" if active and phase >= 0.85 else "Up Next")
            sets.append({"panel": i + 1, "cid": i, "name": name, "dialog_open": False, "visible": False,
                         "match": f"Q{k + 1}", "saved_match": "", "timer": "1:45" if active and running else "0:15",
                         "fields": fields, "field": field, "display_mode": mode,
                         "running": active and running, "field_set_id": i + 1,
                         "field_ids": [2 * i + 1, 2 * i + 2], "field_id": 2 * i + 1 + fields.index(field)})
        return sets


class UnavailableReader:
    def __init__(self, reason):
        self.reason = reason

    def read(self):
        raise RuntimeError(self.reason)


def make_reader(demo=False):
    if demo:
        return DemoReader()
    try:
        return WindowsReader()
    except RuntimeError as e:
        return UnavailableReader(str(e))
