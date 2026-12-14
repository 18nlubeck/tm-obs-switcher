"""Run from the repo folder:  python -m unittest discover tests -v"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import app        # noqa: E402
import core       # noqa: E402
import tm_reader  # noqa: E402
from fake_obs import FakeOBS            # noqa: E402
from obs_client import OBSClient, OBSError  # noqa: E402


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return tm_reader.parse_inspector_text(f.read())


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def fs(name="Match Field Set #1", field="Field A", match="Q1", running=False, mode="Up Next", set_id=1, field_id=1):
    return {"name": name, "field": field, "match": match, "running": running, "display_mode": mode,
            "field_set_id": set_id, "field_id": field_id, "fields": [field], "field_ids": [field_id]}


def settings(**kw):
    s = core.normalize({"fields": [{"field": "Field A", "scene": "Cam A", "field_id": "1"},
                                   {"field": "Field B", "scene": "Cam B", "field_id": "2"}]})
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(s.get(k), dict):
            s[k].update(v)
        else:
            s[k] = v
    return s


# ------------------------------------------------------------------ reading TM
class ReaderTests(unittest.TestCase):
    """Uses real tm_window_inspect.py output from TM v2026_27.1.3."""

    def test_dialog_open(self):
        sets, order = tm_reader.parse_field_sets(fixture("dialog_open.txt"))
        self.assertEqual(order, ["Match Field Set #1", "Match Field Set #2", "Skills Field Set #1", "Skills Field Set #2"])
        self.assertEqual([s["name"] for s in sets], order)
        one = sets[0]
        self.assertEqual((one["match"], one["timer"], one["field"], one["display_mode"]), ("P0", "0:15", "Main Field", "In-Match"))
        self.assertTrue(one["visible"])
        self.assertEqual((one["field_set_id"], one["field_id"], one["fields"]), (1, 1, ["Main Field", "Field B"]))
        self.assertEqual([s["field_ids"] for s in sets], [[1, 2], [3, 4], [5], [6]])
        self.assertIsNone(sets[1]["field"])               # never-opened field set: nothing selected

    def test_dialog_closed_is_still_read(self):
        sets, _ = tm_reader.parse_field_sets(fixture("dialog_closed.txt"))
        one = sets[0]
        self.assertEqual(one["name"], "Match Field Set #1")      # named from the Display Settings list
        self.assertFalse(one["visible"])
        self.assertEqual((one["match"], one["field"], one["display_mode"], one["field_id"]), ("P0", "Main Field", "In-Match", 1))

    def test_without_field_set_list_uses_creation_order(self):
        controls = [c for c in fixture("dialog_closed.txt") if not (c["cls"] == "Static" and c["text"] == "Field Set")]
        sets, order = tm_reader.parse_field_sets(controls)
        self.assertIsNone(order)
        self.assertEqual(sets[0]["name"], "Field set (Main Field, Field B)")
        self.assertEqual([s["field_set_id"] for s in sets], [1, 2, 3, 4])

    def test_open_field_list_keeps_last_chosen_field(self):
        controls = fixture("dialog_open.txt")
        combo = next(c for c in controls if c.get("items") == ["Main Field", "Field B"])
        memory = {}
        sets, _ = tm_reader.parse_field_sets(controls, memory=memory)
        self.assertEqual(sets[0]["field"], "Main Field")
        combo.update(sel=1, text="Field B", dropped=True)       # list open, "Field B" only highlighted
        sets, _ = tm_reader.parse_field_sets(controls, memory=memory)
        self.assertTrue(sets[0]["choosing"])
        self.assertEqual((sets[0]["field"], sets[0]["field_id"]), ("Main Field", 1))
        combo.update(dropped=False)                             # "Field B" picked, list closed
        sets, _ = tm_reader.parse_field_sets(controls, memory=memory)
        self.assertEqual((sets[0]["field"], sets[0]["field_id"]), ("Field B", 2))

    @staticmethod
    def three_tm_programs():
        """The same TM windows as seen in three TM programs on one computer (different processes)."""
        base = fixture("dialog_closed.txt")
        out = []
        for n, pid in enumerate((100, 200, 300)):
            for c in base:
                c = dict(c, hwnd=c["hwnd"] + 10_000 * n, pid=pid)
                if c["parent"]:
                    c["parent"] += 10_000 * n
                out.append(c)
        return out

    def test_copies_from_several_tm_programs_are_merged(self):
        controls = self.three_tm_programs()
        memory = {}
        sets, _ = tm_reader.parse_field_sets(controls, memory=memory, now=1.0)
        self.assertEqual([s["name"] for s in sets],
                         ["Match Field Set #1", "Match Field Set #2", "Skills Field Set #1", "Skills Field Set #2"])
        self.assertEqual([s["field_ids"] for s in sets], [[1, 2], [3, 4], [5], [6]])     # not 1..18
        self.assertEqual(sets[0]["copies"], 3)
        # The copy in the second program changes (it got the news first): follow that one.
        combo = next(c for c in controls if c.get("items") == ["Main Field", "Field B"] and c["pid"] == 200)
        combo.update(sel=1, text="Field B")
        sets, _ = tm_reader.parse_field_sets(controls, memory=memory, now=2.0)
        self.assertEqual((sets[0]["field"], sets[0]["field_id"], sets[0]["pid"]), ("Field B", 2, 200))

    def test_open_window_copy_wins(self):
        controls = fixture("dialog_open.txt") + [dict(c, hwnd=c["hwnd"] + 10_000, pid=9,
                                                    parent=c["parent"] + 10_000 if c["parent"] else 0)
                                               for c in fixture("dialog_closed.txt")]
        sets, _ = tm_reader.parse_field_sets(controls)
        self.assertTrue(sets[0]["visible"])
        self.assertEqual(len(sets), 4)

    def test_demo_reader_shape(self):
        sets = tm_reader.DemoReader().read()
        self.assertEqual(len(sets), 2)
        self.assertIn("field_id", sets[0])


# ------------------------------------------------------------------ switching rules
class SwitcherTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def sw(self, **kw):
        return core.Switcher(settings(**kw), self.clock)

    def test_first_look_does_not_switch(self):
        s = self.sw()
        self.assertEqual(s.tick([fs()]), (None, []))

    def test_queued_switches_to_field_scene(self):
        s = self.sw()
        s.tick([fs()])
        action, notes = s.tick([fs(field="Field B", match="Q2", field_id=2)])
        self.assertEqual(action["scene"], "Cam B")
        self.assertIn("Q2 queued on Field B", notes[0])

    def test_start_only(self):
        s = self.sw(switching={"on_queue": False, "on_start": True})
        s.tick([fs()])
        self.assertIsNone(s.tick([fs(field="Field B", match="Q2")])[0])
        self.assertEqual(s.tick([fs(field="Field B", match="Q2", running=True)])[0]["scene"], "Cam B")

    def test_delay_and_hold(self):
        s = self.sw(switching={"delay_s": 2.0, "hold_s": 10.0})
        s.tick([fs()])
        self.assertIsNone(s.tick([fs(field="Field B", match="Q2")])[0])
        self.clock.t += 2.0
        self.assertEqual(s.tick([fs(field="Field B", match="Q2")])[0]["scene"], "Cam B")
        self.clock.t += 1.0
        self.assertIsNone(s.tick([fs(field="Field A", match="Q3")])[0])          # held
        self.clock.t += 9.0
        self.assertEqual(s.tick([fs(field="Field A", match="Q3")])[0]["scene"], "Cam A")

    def test_latest_event_wins(self):
        s = self.sw(switching={"delay_s": 1.0})
        a, b = fs(), fs(name="Match Field Set #2", field="Field B", field_id=2, set_id=2)
        s.tick([a, b])
        s.tick([fs(match="Q2"), b])
        self.clock.t += 0.5
        s.tick([fs(match="Q2"), fs(name="Match Field Set #2", field="Field B", match="Q3", field_id=2, set_id=2)])
        self.clock.t += 1.0
        self.assertEqual(s.tick([])[0]["scene"], "Cam B")

    def test_display_modes(self):
        modes = {m: "" for m in core.DISPLAY_MODES}
        modes.update({"Rankings": "Ranks", "In-Match": core.FIELD_SCENE})
        s = self.sw(display_modes=modes, switching={"on_queue": False})
        s.tick([fs()])
        self.assertEqual(s.tick([fs(mode="Rankings")])[0]["scene"], "Ranks")
        self.assertEqual(s.tick([fs(mode="In-Match")])[0]["scene"], "Cam A")
        self.assertIsNone(s.tick([fs(mode="Logo")])[0])                         # blank = don't switch

    def test_unwatched_field_set_is_ignored(self):
        s = self.sw(watch_field_sets=["Match Field Set #2"])
        s.tick([fs()])
        self.assertIsNone(s.tick([fs(field="Field B", match="Q2")])[0])

    def test_match_by_id_and_field_set_filter(self):
        st = settings(match_by="id")
        st["fields"] = [{"field_set_id": "2", "field_set": "", "field_id": "1", "field": "", "scene": "X", "enabled": True},
                        {"field_set_id": "", "field_set": "", "field_id": "1", "field": "", "scene": "Y", "enabled": True}]
        self.assertEqual(core.scene_for_field(st, fs(field_id=1, set_id=1)), "Y")
        self.assertEqual(core.scene_for_field(st, fs(field_id=1, set_id=2)), "X")

    def test_name_match_is_case_insensitive_and_respects_field_set(self):
        st = settings()
        st["fields"] = [{"field_set_id": "", "field_set": "Skills Field Set #1", "field_id": "", "field": "main field",
                         "scene": "S", "enabled": True},
                        {"field_set_id": "", "field_set": "", "field_id": "", "field": "MAIN FIELD", "scene": "M", "enabled": True}]
        self.assertEqual(core.scene_for_field(st, fs(field="Main Field")), "M")
        self.assertEqual(core.scene_for_field(st, fs(name="Skills Field Set #1", field="Main Field")), "S")

    def test_disabled_rows_and_missing_scene_note(self):
        st = settings()
        st["fields"][1]["enabled"] = False
        s = core.Switcher(st, self.clock)
        s.tick([fs()])
        action, notes = s.tick([fs(field="Field B", match="Q2")])
        self.assertIsNone(action)
        self.assertIn("no OBS scene set for Field B", notes[0])


# ------------------------------------------------------------------ settings and CSV
class SettingsTests(unittest.TestCase):
    def test_normalize_fills_defaults_and_drops_junk(self):
        s = core.normalize({"obs": {"port": "99999"}, "match_by": "x", "fields": [{"field": " A ", "scene": "S"}, {}, "bad"],
                            "switching": {"delay_s": "-3", "poll_ms": 5}})
        self.assertEqual(s["obs"]["port"], 65535)
        self.assertEqual(s["match_by"], "name")
        self.assertEqual(len(s["fields"]), 1)
        self.assertEqual(s["fields"][0]["field"], "A")
        self.assertEqual((s["switching"]["delay_s"], s["switching"]["poll_ms"]), (0.0, 100))

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "settings.json")
            core.save_settings(p, settings())
            self.assertEqual(core.load_settings(p), settings())
            with open(p, "w") as f:
                f.write("{not json")
            with self.assertRaises(ValueError):
                core.load_settings(p)

    def test_checks(self):
        st = settings()
        st["fields"].append(dict(st["fields"][0]))
        st["fields"].append({"field_set_id": "", "field_set": "", "field_id": "", "field": "C", "scene": "", "enabled": True})
        self.assertEqual(core.check_fields(st, ["Cam A"]), ["", "This scene isn't in OBS", "Same field as row 1", "Pick an OBS scene"])
        st["match_by"] = "id"
        st["fields"][3]["field_id"] = "x"
        self.assertEqual(core.check_fields(st)[3], "Field ID must be a number")

    def test_rows_from_tm_keeps_chosen_scenes(self):
        sets, _ = tm_reader.parse_field_sets(fixture("dialog_open.txt"))
        rows = core.rows_from_tm(sets, [{"field": "Field B", "scene": "Cam B", "enabled": False}])
        self.assertEqual([r["field"] for r in rows], ["Main Field", "Field B", "Field C", "Field D", "SC Field #1", "SC Field #2"])
        self.assertEqual((rows[1]["scene"], rows[1]["enabled"], rows[1]["field_id"]), ("Cam B", False, "2"))
        self.assertEqual(rows[4]["field_set"], "Skills Field Set #1")

    def test_csv_round_trip(self):
        rows = settings()["fields"]
        back = core.fields_from_csv(core.fields_to_csv(rows))
        self.assertEqual([(r["field"], r["scene"], r["field_id"]) for r in back], [(r["field"], r["scene"], r["field_id"]) for r in rows])

    def test_display_configurator_lookup_csv(self):
        text = ("Lookup tables - fill in once per event,,,,,,,,,,,\n"
                "Blue cells...,,,,,,,,,,,\n"
                "Server Name,Server IP,Password (optional),,Field Set Name,Field Set ID,,Field Name,Field Set ID,Field ID,,Pit Display Name\n"
                "TM Server 1,10.0.0.20,,,Division 1,1,,Field A,1,1,,Pit 1\n"
                ",,,,Division 2,2,,Field B,1,2,,Pit 2\n"
                ",,,,Skills 1,3,,Field C,2,3,,Pit 3\n"
                ",,,,,,,Skills 2,4,6,,\n")
        rows = core.fields_from_csv(text)
        self.assertEqual([(r["field"], r["field_set_id"], r["field_id"], r["field_set"]) for r in rows],
                         [("Field A", "1", "1", "Division 1"), ("Field B", "1", "2", "Division 1"),
                          ("Field C", "2", "3", "Division 2"), ("Skills 2", "4", "6", "")])

    def test_csv_without_field_column(self):
        with self.assertRaises(ValueError):
            core.fields_from_csv("a,b\n1,2\n")


# ------------------------------------------------------------------ OBS
class OBSTests(unittest.TestCase):
    def setUp(self):
        self.obs = FakeOBS(password="pw", scenes=["A", "B"]).start()

    def tearDown(self):
        self.obs.stop()

    def test_connect_list_and_switch(self):
        c = OBSClient("127.0.0.1", self.obs.port, "pw")
        self.assertEqual(c.scenes(), ["A", "B"])
        c.set_scene("B")
        self.assertEqual(c.current_scene(), "B")
        with self.assertRaises(OBSError):
            c.set_scene("Missing")
        self.assertEqual(c.current_scene(), "B")          # still connected after a refused request
        c.close()

    def test_passwords(self):
        with self.assertRaisesRegex(OBSError, "rejected the password"):
            OBSClient("127.0.0.1", self.obs.port, "wrong").scenes()
        with self.assertRaisesRegex(OBSError, "needs a password"):
            OBSClient("127.0.0.1", self.obs.port, "").scenes()

    def test_unreachable(self):
        with self.assertRaisesRegex(OBSError, "Can't reach OBS"):
            OBSClient("127.0.0.1", 1, "").scenes()

    def test_preview_in_studio_mode(self):
        self.obs.studio = True
        c = OBSClient("127.0.0.1", self.obs.port, "pw")
        self.assertTrue(c.studio_mode())
        c.set_scene("B", preview=True)
        self.assertEqual((self.obs.preview, self.obs.program), ("B", "A"))


# ------------------------------------------------------------------ the whole app
class ScriptedReader:
    def __init__(self):
        self.sets = [fs()]

    def read(self):
        return [dict(s) for s in self.sets]


class AppTests(unittest.TestCase):
    def setUp(self):
        self.obs = FakeOBS(password="pw", scenes=["Cam A", "Cam B", "Ranks"]).start()
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "settings.json")
        st = settings(obs={"host": "127.0.0.1", "port": self.obs.port, "password": "pw"})
        core.save_settings(self.path, st)
        self.reader = ScriptedReader()
        self.rt = app.Runtime(self.path, self.reader)
        self.srv = app.make_server(self.rt, 8900)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.rt.obs.close()
        self.obs.stop()
        self.tmp.cleanup()

    def post(self, path, body=None, headers=None):
        h = {"Content-Type": "application/json", "X-TM": "1"}
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=json.dumps(body or {}).encode(), headers=h)
        with app._LOCAL.open(req, timeout=5) as r:
            return json.loads(r.read())

    def test_switches_obs_when_tm_changes(self):
        self.rt.step()                                       # first look + connect to OBS
        self.assertTrue(self.rt.obs_status["connected"])
        self.reader.sets = [fs(field="Field B", match="Q2", field_id=2)]
        self.rt.step()
        self.assertEqual(self.obs.switches, [("program", "Cam B")])
        st = self.post("/api/state")
        self.assertEqual(st["field_sets"][0]["scene"], "Cam B")
        self.assertTrue(any("OBS program -> 'Cam B'" in e["text"] for e in st["log"]))

    def test_switching_off_does_nothing(self):
        self.post("/api/enable", {"enabled": False})
        self.rt.step()
        self.reader.sets = [fs(field="Field B", match="Q2", field_id=2)]
        self.rt.step()
        self.assertEqual(self.obs.switches, [])

    def test_save_and_manual_switch(self):
        r = self.post("/api/save", {"settings": settings(obs={"host": "127.0.0.1", "port": self.obs.port, "password": "pw"},
                                                         match_by="id")})
        self.assertEqual(r["settings"]["match_by"], "id")
        self.assertEqual(core.load_settings(self.path)["match_by"], "id")
        self.assertTrue(self.post("/api/switch", {"scene": "Ranks"})["ok"])
        self.assertEqual(self.obs.program, "Ranks")
        self.assertFalse(self.post("/api/switch", {"scene": "Nope"})["ok"])

    def test_requests_from_other_pages_are_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/state", headers={"X-TM": "0"})
        self.assertEqual(e.exception.code, 403)
        req = urllib.request.Request(self.base + "/api/ping", headers={"Host": "evil.example"})
        with self.assertRaises(urllib.error.HTTPError):
            app._LOCAL.open(req, timeout=5)

    def test_page_and_ping(self):
        with app._LOCAL.open(self.base + "/api/ping", timeout=5) as r:
            self.assertEqual(json.loads(r.read())["app"], app.APP_ID)
        with app._LOCAL.open(self.base + "/", timeout=5) as r:
            self.assertIn(b"TM OBS Switcher", r.read())

    def test_tm_not_running(self):
        self.reader.sets = []
        self.rt.step()
        self.assertIn("not running", self.post("/api/state")["tm_error"])


if __name__ == "__main__":
    unittest.main()
