"""Shared logic for TM OBS Switcher: the settings file, field -> scene lookup, and the switching rules."""
import copy
import csv
import io
import json
import os
import sys
import time

__version__ = "0.1.1"

FIELD_SCENE = "@field"          # display-mode value meaning "the scene of the field this field set is on"
DISPLAY_MODES = ["None", "Logo", "Up Next", "In-Match", "Saved Match Results", "Schedule", "Rankings",
                 "Skills Rankings", "Alliance Selection", "Elim Bracket", "Award Slides", "Inspection"]
FIELD_KEYS = ["field_set_id", "field_set", "field_id", "field", "scene", "enabled"]
CSV_COLUMNS = ["Field Set ID", "Field Set", "Field ID", "Field", "OBS Scene"]

DEFAULT_SETTINGS = {
    "obs": {"host": "localhost", "port": 4455, "password": "", "target": "program"},
    "match_by": "name",                       # "name" (Field name) or "id" (Field ID)
    "watch_field_sets": [],                   # names to follow; empty = all field sets
    "fields": [],
    "display_modes": {m: "" for m in DISPLAY_MODES},
    "switching": {"on_queue": True, "on_start": False, "delay_s": 0.0, "hold_s": 0.0,
                  "start_enabled": True, "poll_ms": 250},
}


# ------------------------------------------------------------------ settings file
def app_folder():
    """Folder of the .exe (or of this script when run from source)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def default_settings_path():
    here = os.path.join(app_folder(), "settings.json")
    try:
        if os.path.exists(here):
            with open(here, "a", encoding="utf-8"):
                pass
            return here
        with open(here, "w", encoding="utf-8") as f:       # can we create files next to the app?
            f.write("{}")
        return here
    except OSError:
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".config")
        folder = os.path.join(base, "TMOBSSwitcher")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "settings.json")


def _num(v, default, lo=None, hi=None, cast=float):
    try:
        v = cast(v)
    except (TypeError, ValueError):
        return default
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return v


def _text(v):
    return "" if v is None else str(v).strip()


def normalize(data):
    """Any dict (from the file or the page) -> complete, well-typed settings. Unknown keys are dropped."""
    s = copy.deepcopy(DEFAULT_SETTINGS)
    if not isinstance(data, dict):
        return s
    obs = data.get("obs") if isinstance(data.get("obs"), dict) else {}
    s["obs"]["host"] = _text(obs.get("host")) or "localhost"
    s["obs"]["port"] = _num(obs.get("port"), 4455, 1, 65535, int)
    s["obs"]["password"] = "" if obs.get("password") is None else str(obs.get("password"))
    s["obs"]["target"] = "preview" if obs.get("target") == "preview" else "program"
    s["match_by"] = "id" if data.get("match_by") == "id" else "name"
    watch = data.get("watch_field_sets")
    s["watch_field_sets"] = [_text(w) for w in watch if _text(w)] if isinstance(watch, list) else []
    rows = data.get("fields") if isinstance(data.get("fields"), list) else []
    s["fields"] = []
    for r in rows[:500]:
        if not isinstance(r, dict):
            continue
        row = {k: _text(r.get(k)) for k in FIELD_KEYS if k != "enabled"}
        row["enabled"] = r.get("enabled") not in (False, "false", "no", "No", 0, "0")
        if any(row[k] for k in ("field_set_id", "field_set", "field_id", "field", "scene")):
            s["fields"].append(row)
    modes = data.get("display_modes") if isinstance(data.get("display_modes"), dict) else {}
    s["display_modes"] = {m: _text(modes.get(m)) for m in DISPLAY_MODES}
    sw = data.get("switching") if isinstance(data.get("switching"), dict) else {}
    d = DEFAULT_SETTINGS["switching"]
    s["switching"] = {
        "on_queue": bool(sw.get("on_queue", d["on_queue"])),
        "on_start": bool(sw.get("on_start", d["on_start"])),
        "delay_s": _num(sw.get("delay_s"), 0.0, 0.0, 60.0),
        "hold_s": _num(sw.get("hold_s"), 0.0, 0.0, 600.0),
        "start_enabled": bool(sw.get("start_enabled", d["start_enabled"])),
        "poll_ms": _num(sw.get("poll_ms"), 250, 100, 2000, int),
    }
    return s


def load_settings(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read().strip()
        data = json.loads(text) if text else {}
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as e:
        raise ValueError(f"Could not read the settings file {path}: {e}")
    return normalize(data)


def save_settings(path, settings):
    settings = normalize(settings)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)
    return settings


# ------------------------------------------------------------------ checks
def _key(v):
    return _text(v).casefold()


def check_fields(settings, obs_scenes=None):
    """One problem string (or "") per field row, in order."""
    by = settings["match_by"]
    seen = {}
    problems = []
    for r in settings["fields"]:
        p = ""
        if by == "name" and not r["field"]:
            p = "Needs a Field name (matching by name)"
        elif by == "id" and not r["field_id"]:
            p = "Needs a Field ID (matching by ID)"
        elif by == "id" and not r["field_id"].isdigit():
            p = "Field ID must be a number"
        elif r["field_set_id"] and not r["field_set_id"].isdigit():
            p = "Field Set ID must be a number"
        elif not r["scene"]:
            p = "Pick an OBS scene"
        elif obs_scenes is not None and r["scene"] not in obs_scenes:
            p = "This scene isn't in OBS"
        if not p and r["enabled"]:
            k = (_key(r["field_set"] if by == "name" else r["field_set_id"]),
                 _key(r["field"] if by == "name" else r["field_id"]))
            if k in seen:
                p = f"Same field as row {seen[k] + 1}"
            else:
                seen[k] = len(problems)
        problems.append(p)
    return problems


def scene_for_field(settings, fs):
    """OBS scene for the field a field set is on, or None. fs: a field set dict from tm_reader."""
    by = settings["match_by"]
    for r in settings["fields"]:
        if not r["enabled"] or not r["scene"]:
            continue
        if by == "name":
            if not fs.get("field") or _key(r["field"]) != _key(fs["field"]):
                continue
            if r["field_set"] and _key(r["field_set"]) != _key(fs.get("name")):
                continue
        else:
            if fs.get("field_id") is None or r["field_id"] != str(fs["field_id"]):
                continue
            if r["field_set_id"] and r["field_set_id"] != str(fs.get("field_set_id")):
                continue
        return r["scene"]
    return None


def rows_from_tm(field_sets, existing=None):
    """Field rows for every field TM knows about, keeping scenes already chosen for the same field."""
    old = {}
    for r in existing or []:
        old.setdefault(_key(r.get("field")), r)
    rows = []
    for fs in field_sets:
        for name, fid in zip(fs["fields"], fs["field_ids"]):
            prev = old.get(_key(name), {})
            rows.append({"field_set_id": str(fs["field_set_id"]), "field_set": fs["name"], "field_id": str(fid),
                         "field": name, "scene": prev.get("scene", ""), "enabled": prev.get("enabled", True)})
    return rows


# ------------------------------------------------------------------ CSV in / out
def fields_to_csv(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for r in rows:
        w.writerow([r["field_set_id"], r["field_set"], r["field_id"], r["field"], r["scene"]])
    return out.getvalue()


def _norm_header(h):
    return "".join(ch for ch in _text(h).lower() if ch.isalnum())


def fields_from_csv(text):
    """Reads this app's own CSV, or the Lookup tab of the TM Display Configurator sheet saved as CSV
    (Field Name / Field Set ID / Field ID table, plus the Field Set Name / Field Set ID table)."""
    text = text.lstrip("﻿")
    grid = [row for row in csv.reader(io.StringIO(text))]
    for hi, header in enumerate(grid[:10]):
        h = [_norm_header(c) for c in header]
        names = [i for i, c in enumerate(h) if c in ("field", "fieldname")]
        if names:
            break
    else:
        raise ValueError("No 'Field' or 'Field Name' column found in this file.")
    fcol = names[0]

    def col(options, near=None):
        hits = [i for i, c in enumerate(h) if c in options]
        if not hits:
            return None
        if near is None:
            return hits[0]
        return min(hits, key=lambda i: (abs(i - near), i < near))     # closest, preferring the right side

    fid = col(("fieldid",), fcol)
    fsid = col(("fieldsetid",), fcol)
    fsname = col(("fieldset", "fieldsetname"), fcol)
    scene = col(("obsscene", "scene"), fcol)
    # Display Configurator Lookup tab: a separate Field Set Name -> Field Set ID table.
    set_names = {}
    lname = col(("fieldsetname",))
    if lname is not None and lname + 1 < len(h) and h[lname + 1] == "fieldsetid":
        for row in grid[hi + 1:]:
            if len(row) > lname + 1 and _text(row[lname]) and _text(row[lname + 1]):
                set_names[_text(row[lname + 1])] = _text(row[lname])
        if fsname == lname:
            fsname = None

    def cell(row, i):
        return _text(row[i]) if i is not None and i < len(row) else ""

    rows = []
    for row in grid[hi + 1:]:
        field = cell(row, fcol)
        if not field:
            continue
        set_id = cell(row, fsid)
        rows.append({"field_set_id": set_id, "field_set": cell(row, fsname) or set_names.get(set_id, ""),
                     "field_id": cell(row, fid), "field": field, "scene": cell(row, scene), "enabled": True})
    if not rows:
        raise ValueError("The file has a Field column but no fields under it.")
    return rows


# ------------------------------------------------------------------ switching rules
class Switcher:
    """Turns field set changes into 'switch OBS to this scene' decisions.

    Call tick(field_sets) every poll. It returns (action, notes): action is None or
    {"scene", "reason"} when OBS should switch now; notes are log lines."""

    def __init__(self, settings, clock=time.monotonic):
        self.settings = settings
        self.clock = clock
        self.prev = {}
        self.pending = None
        self.last_switch_at = None
        self.last_scene = None

    def update_settings(self, settings):
        self.settings = settings
        self.pending = None

    def watched(self, fs):
        names = self.settings["watch_field_sets"]
        return not names or _key(fs["name"]) in {_key(n) for n in names}

    def request(self, scene, reason, now=None):
        now = self.clock() if now is None else now
        sw = self.settings["switching"]
        due = now + sw["delay_s"]
        if self.last_switch_at is not None and sw["hold_s"] > 0:
            due = max(due, self.last_switch_at + sw["hold_s"])
        self.pending = {"scene": scene, "reason": reason, "due": due}
        wait = due - now
        return f"{reason} -> '{scene}'" + (f" in {wait:.1f}s" if wait > 0.05 else "")

    def switch_to_field(self, fs, why, now=None):
        scene = scene_for_field(self.settings, fs)
        if not scene:
            key = fs.get("field") if self.settings["match_by"] == "name" else f"Field ID {fs.get('field_id')}"
            return f"{why}: no OBS scene set for {key or 'an unknown field'}"
        return self.request(scene, why, now)

    def tick(self, field_sets):
        now = self.clock()
        notes = []
        sw = self.settings["switching"]
        for fs in field_sets:
            cur = (fs.get("field"), fs.get("match"), bool(fs.get("running")), fs.get("display_mode"))
            old = self.prev.get(fs["name"])
            self.prev[fs["name"]] = cur
            if old is None or not self.watched(fs):
                continue                               # first look at a field set only records where it is
            label = fs["name"]
            if sw["on_queue"] and cur[0] and (cur[0], cur[1]) != (old[0], old[1]):
                notes.append(self.switch_to_field(fs, f"{label}: {cur[1] or 'match'} queued on {cur[0]}", now))
            if cur[3] != old[3] and cur[3]:
                target = self.settings["display_modes"].get(cur[3], "")
                if target == FIELD_SCENE:
                    notes.append(self.switch_to_field(fs, f"{label}: audience display {cur[3]}", now))
                elif target:
                    notes.append(self.request(target, f"{label}: audience display {cur[3]}", now))
            if sw["on_start"] and cur[2] and not old[2]:
                notes.append(self.switch_to_field(fs, f"{label}: {cur[1] or 'match'} started on {cur[0]}", now))
        action = None
        if self.pending and now >= self.pending["due"]:
            action = {"scene": self.pending["scene"], "reason": self.pending["reason"]}
            self.pending = None
            self.last_switch_at = now
            self.last_scene = action["scene"]
        return action, notes
