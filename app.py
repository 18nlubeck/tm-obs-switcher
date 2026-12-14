"""
TM OBS Switcher - switches OBS scenes to follow the active field in VEX Tournament Manager.

Starts a small web page on THIS computer only (127.0.0.1) and opens it in its own window
(the same way as the TM Display Configurator Tool). Tournament Manager is only READ, never changed.

    python app.py                  # opens its own window; closing the window quits the app
    python app.py --tab            # use a normal browser tab instead of an app window
    python app.py --no-open        # don't open anything, just print the address
    python app.py --keep-running   # don't quit when the window closes (stop with Ctrl+C)
    python app.py --settings PATH  # use another settings file (default: settings.json next to the app)
    python app.py --demo           # pretend Tournament Manager, for trying the app without TM

On Windows most people use the TMOBSSwitcher.exe built from this file.
"""
import argparse
import collections
import json
import logging
import os
import select
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import core
import tm_reader
from obs_client import OBSClient, OBSError
from ui_page import PAGE

APP_ID = "tm-obs-switcher"
APP_TITLE = "TM OBS Switcher"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
MAX_BODY = 2_000_000
DEFAULT_PORT = 8775


# ----------------------------------------------------- logging and messages
def log_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    folder = os.path.join(base, "TMOBSSwitcher")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "app.log")


def setup_logging():
    try:
        logging.basicConfig(filename=log_path(), level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
    except OSError:
        pass


def say(message):
    logging.info(message)
    try:
        print(message)
    except (OSError, ValueError, AttributeError):     # windowed .exe has no console
        pass


def show_error(message):
    logging.error(message)
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, APP_TITLE, 0x10)
            return
        except Exception:
            pass
    print(message)


# ------------------------------------------------------------------ the switching engine
class Runtime:
    """Polls Tournament Manager, decides on switches and talks to OBS. Runs in its own thread."""
    OBS_RETRY_S = 5.0
    OBS_REFRESH_S = 2.0

    def __init__(self, settings_path, reader, clock=time.monotonic):
        self.settings_path = settings_path
        self.settings = core.load_settings(settings_path)
        self.reader = reader
        self.clock = clock
        self.lock = threading.RLock()
        self.switcher = core.Switcher(self.settings, clock)
        self.enabled = self.settings["switching"]["start_enabled"]
        self.field_sets = []
        self.tm_error = None
        self.obs = None
        self.obs_status = {"connected": False, "error": None, "scenes": [], "current": None,
                           "preview": None, "studio": False, "version": None}
        self.obs_next_try = 0.0
        self.obs_next_refresh = 0.0
        self.log = collections.deque(maxlen=300)
        self.log_id = 0
        self.stopping = False
        self._make_obs()

    # --- activity log
    def note(self, text, kind="info"):
        with self.lock:
            self.log_id += 1
            self.log.append({"id": self.log_id, "t": time.strftime("%H:%M:%S") + f".{int(time.time() * 10) % 10}", "text": text, "kind": kind})
        logging.info("%s: %s", kind, text)

    # --- settings
    def save_settings(self, data):
        with self.lock:
            old_obs = self.settings["obs"]
            self.settings = core.save_settings(self.settings_path, data)
            self.switcher.update_settings(self.settings)
            if self.settings["obs"] != old_obs:
                self._make_obs()
            return self.settings

    def _make_obs(self):
        if self.obs:
            self.obs.close()
        o = self.settings["obs"]
        self.obs = OBSClient(o["host"], o["port"], o["password"])
        self.obs_status.update(connected=False, error=None)
        self.obs_next_try = 0.0

    # --- OBS
    def obs_connect(self):
        """Connect (if needed) and refresh what OBS is showing. Never raises."""
        try:
            obs = self.obs
            with obs.lock:
                fresh = not obs.connected
                if fresh:
                    obs.connect()
            if fresh:
                self.note(f"Connected to OBS at {obs.host}:{obs.port}", "ok")
            st = self.obs_status
            st["scenes"] = obs.scenes()
            st["studio"] = obs.studio_mode()
            st["current"] = obs.current_scene()
            st["preview"] = obs.current_scene(preview=True) if st["studio"] else None
            st.update(connected=True, error=None, version=obs.version)
        except OBSError as e:
            was = self.obs_status["connected"]
            self.obs_status.update(connected=False, error=str(e))
            if was:
                self.note(f"OBS: {e}", "bad")
        self.obs_next_refresh = self.clock() + self.OBS_REFRESH_S
        self.obs_next_try = self.clock() + self.OBS_RETRY_S
        return dict(self.obs_status)

    def switch(self, scene, reason):
        """Switch OBS now. Returns (ok, message)."""
        with self.lock:
            if not self.obs.connected:
                self.obs_connect()
            if not self.obs_status["connected"]:
                msg = f"{reason}: can't switch to '{scene}', OBS isn't connected"
                self.note(msg, "bad")
                return False, msg
            preview = self.settings["obs"]["target"] == "preview" and self.obs_status["studio"]
            where = "preview" if preview else "program"
            try:
                if self.obs.current_scene(preview=preview) == scene:
                    self.note(f"{reason}: OBS {where} is already on '{scene}'")
                    return True, "already on that scene"
                self.obs.set_scene(scene, preview=preview)
            except OBSError as e:
                self.note(f"{reason}: switching to '{scene}' failed: {e}", "bad")
                self.obs_status.update(error=str(e), connected=self.obs.connected)
                return False, str(e)
            self.obs_status["preview" if preview else "current"] = scene
            self.note(f"{reason}: OBS {where} -> '{scene}'", "ok")
            return True, "switched"

    # --- the loop
    def step(self):
        with self.lock:
            try:
                sets = self.reader.read()
                if self.tm_error:
                    self.note("Reading Tournament Manager again", "ok")
                self.tm_error = None if sets else "Tournament Manager is not running (no field sets found)."
            except Exception as e:                       # TM closed mid-read, not Windows, ...
                sets = []
                if str(e) != self.tm_error:
                    logging.exception("reading TM")
                self.tm_error = str(e)
            self.field_sets = sets
            action, notes = self.switcher.tick(sets)
            if not self.enabled:
                self.switcher.pending = None
                for n in notes:
                    self.note(f"(switching is off) {n}", "muted")
                action = None
            else:
                for n in notes:
                    self.note(n)
            now = self.clock()
            check_obs = (self.obs_status["connected"] and now >= self.obs_next_refresh) or \
                (not self.obs_status["connected"] and now >= self.obs_next_try)
        if check_obs:                    # outside the lock: a slow OBS must not freeze the page
            self.obs_connect()
        if action:
            self.switch(action["scene"], action["reason"])

    def run(self):
        while not self.stopping:
            started = time.monotonic()
            try:
                self.step()
            except Exception:
                logging.exception("switcher loop")
            time.sleep(max(0.02, self.settings["switching"]["poll_ms"] / 1000 - (time.monotonic() - started)))

    # --- what the page shows
    def state(self, since=0):
        with self.lock:
            scenes = self.obs_status["scenes"] if self.obs_status["connected"] else None
            sets = []
            for fs in self.field_sets:
                item = {k: fs.get(k) for k in ("field_set_id", "name", "visible", "match", "saved_match", "timer",
                                               "field", "field_id", "fields", "field_ids", "display_mode", "running", "choosing", "copies")}
                item["scene"] = core.scene_for_field(self.settings, fs)
                item["watched"] = self.switcher.watched(fs)
                sets.append(item)
            pending = self.switcher.pending
            return {
                "version": core.__version__, "enabled": self.enabled, "settings_path": self.settings_path,
                "field_sets": sets, "tm_error": self.tm_error, "obs": dict(self.obs_status),
                "problems": core.check_fields(self.settings, scenes),
                "pending": None if not pending else {"scene": pending["scene"], "reason": pending["reason"],
                                                      "in": max(0.0, pending["due"] - self.clock())},
                "log": [e for e in self.log if e["id"] > since],
            }


# ----------------------------------------------------- quitting when the window closes
class Lifecycle:
    """Quits the app when its window is closed (same approach as the TM Display Configurator Tool)."""
    GRACE = 5
    STARTUP_WAIT = 120

    def __init__(self, clock=time.time):
        self.clock = clock
        self.open = {}
        self.started = clock()
        self.had_session = False
        self.empty_since = None
        self.stopping = False
        self.lock = threading.Lock()

    def connect(self, sid):
        with self.lock:
            self.open[sid] = self.open.get(sid, 0) + 1
            self.had_session = True
            self.empty_since = None

    def disconnect(self, sid):
        with self.lock:
            self.open[sid] = self.open.get(sid, 1) - 1
            if self.open[sid] <= 0:
                self.open.pop(sid, None)

    def should_exit(self):
        with self.lock:
            now = self.clock()
            if self.open:
                self.empty_since = None
                return False
            if not self.had_session:
                return now - self.started > self.STARTUP_WAIT
            if self.empty_since is None:
                self.empty_since = now
            return now - self.empty_since >= self.GRACE


# ------------------------------------------------- opening the window / one copy only
def find_app_browser():
    candidates = []
    if sys.platform.startswith("win"):
        for key in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
            root = os.environ.get(key)
            if root:
                candidates += [os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"),
                               os.path.join(root, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        candidates = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    else:
        candidates = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def open_window(url, as_tab=False):
    exe = None if as_tab else find_app_browser()
    if exe:
        try:
            subprocess.Popen([exe, f"--app={url}", "--window-size=1300,950"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            logging.exception("could not start %s", exe)
    return webbrowser.open(url)


_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))    # never via a system proxy


def _local_call(url, data=None, timeout=0.6):
    req = urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json", "X-TM": "1"})
    with _LOCAL.open(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def _ping(port):
    try:
        info = _local_call(f"http://127.0.0.1:{port}/api/ping")
        if info.get("app") == APP_ID:
            return port, info.get("version")
    except (OSError, ValueError, urllib.error.URLError):
        pass
    return None


def find_running(port):
    ports = range(port, port + 20)
    with ThreadPoolExecutor(max_workers=len(ports)) as pool:
        for hit in pool.map(_ping, ports):
            if hit:
                return hit
    return None


def stop_running(port):
    base = f"http://127.0.0.1:{port}"
    try:
        _local_call(base + "/api/quit", {}, timeout=2)
    except (OSError, ValueError, urllib.error.URLError):
        pass
    for _ in range(40):
        time.sleep(0.1)
        if not _ping(port):
            return True
    return False


# ---------------------------------------------------------------- API actions
def api_state(data, server):
    try:
        since = int(data.get("since", 0))
    except (TypeError, ValueError):
        since = 0
    return server.runtime.state(since)


def api_settings(data, server):
    rt = server.runtime
    with rt.lock:
        return {"settings": rt.settings, "path": rt.settings_path, "display_modes": core.DISPLAY_MODES,
                "field_scene": core.FIELD_SCENE}


def api_save(data, server):
    try:
        saved = server.runtime.save_settings(data.get("settings"))
    except OSError as e:
        return {"error": f"Could not save the settings file: {e}"}
    return {"settings": saved}


def api_obs_connect(data, server):
    rt = server.runtime
    with rt.lock:
        rt._make_obs()
        status = rt.obs_connect()
    return {"obs": status}


def api_tm_fields(data, server):
    rt = server.runtime
    with rt.lock:
        try:
            if hasattr(rt.reader, "full_scan"):
                sets = rt.reader.full_scan()
            else:
                sets = rt.reader.read()
        except Exception as e:
            return {"error": str(e)}
        if not sets:
            return {"error": "No field sets found. Is Tournament Manager open on this computer?"}
        return {"rows": core.rows_from_tm(sets, rt.settings["fields"]),
                "field_sets": [s["name"] for s in sets]}


def api_csv_parse(data, server):
    try:
        return {"rows": core.fields_from_csv(str(data.get("text", "")))}
    except (ValueError, IndexError) as e:
        return {"error": str(e)}


def api_csv_export(data, server):
    rows = core.normalize({"fields": data.get("rows", [])})["fields"]
    return {"text": core.fields_to_csv(rows)}


def api_enable(data, server):
    rt = server.runtime
    with rt.lock:
        rt.enabled = bool(data.get("enabled"))
        rt.switcher.pending = None
        rt.note("Switching turned ON" if rt.enabled else "Switching turned OFF", "ok" if rt.enabled else "muted")
    return {"enabled": rt.enabled}


def api_switch(data, server):
    scene = str(data.get("scene") or "").strip()
    if not scene:
        return {"ok": False, "error": "No scene given."}
    ok, msg = server.runtime.switch(scene, str(data.get("reason") or "Manual test"))
    return {"ok": ok, "message": msg}


def api_quit(data, server):
    server.lifecycle.stopping = True
    server.runtime.stopping = True
    threading.Timer(0.3, server.shutdown).start()
    return {"ok": True}


ROUTES = {"/api/state": api_state, "/api/settings": api_settings, "/api/save": api_save,
          "/api/obs/connect": api_obs_connect, "/api/tm/fields": api_tm_fields,
          "/api/csv/parse": api_csv_parse, "/api/csv/export": api_csv_export,
          "/api/enable": api_enable, "/api/switch": api_switch, "/api/quit": api_quit}


# ------------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "TMOBSSwitcher"

    def log_message(self, *args):
        pass

    def _host_ok(self):
        return (self.headers.get("Host") or "").rsplit(":", 1)[0] in ALLOWED_HOSTS

    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json; charset=utf-8")

    def _events(self):
        sid = (parse_qs(urlparse(self.path).query).get("sid") or ["?"])[0][:64]
        lifecycle = self.server.lifecycle
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        lifecycle.connect(sid)
        try:
            while not lifecycle.stopping:
                self.wfile.write(b": open\n\n")
                self.wfile.flush()
                if select.select([self.connection], [], [], 1.0)[0] and not self.connection.recv(1024):
                    break
        except OSError:
            pass
        finally:
            lifecycle.disconnect(sid)

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"error": "forbidden"})
        if self.path.startswith("/api/events"):
            return self._events()
        if self.path == "/api/ping":
            return self._json(200, {"app": APP_ID, "version": core.__version__})
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE.replace("__VERSION__", core.__version__), "text/html; charset=utf-8")
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-TM") != "1":
            return self._json(403, {"error": "forbidden"})
        route = ROUTES.get(self.path)
        if route is None:
            return self._json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._json(413, {"error": "file too large"})
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("expected an object")
        except ValueError:
            return self._json(400, {"error": "bad request"})
        try:
            self._json(200, route(data, self.server))
        except Exception as e:
            logging.exception("error handling %s", self.path)
            self._json(500, {"error": f"internal error: {e}"})


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def make_server(runtime, port=DEFAULT_PORT, patience=0.0):
    srv, last = None, None
    deadline = time.time() + patience
    while srv is None:
        try:
            srv = Server(("127.0.0.1", port), Handler)
        except OSError as e:
            last = e
            if time.time() >= deadline:
                break
            time.sleep(0.1)
    for p in range(port + 1, port + 20):
        if srv is not None:
            break
        try:
            srv = Server(("127.0.0.1", p), Handler)
        except OSError as e:
            last = e
    if srv is None:
        raise last
    srv.lifecycle = Lifecycle()
    srv.runtime = runtime
    return srv


def main(argv=None):
    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--settings", help="settings file (default: settings.json next to the app)")
    ap.add_argument("--demo", action="store_true", help="pretend Tournament Manager (no TM needed)")
    ap.add_argument("--no-open", action="store_true", help="don't open a window")
    ap.add_argument("--tab", action="store_true", help="use a normal browser tab instead of an app window")
    ap.add_argument("--keep-running", action="store_true", help="don't quit when the window is closed")
    args = ap.parse_args(argv)
    setup_logging()

    replacing = False
    running = find_running(args.port)
    if running:
        port, version = running
        url = f"http://127.0.0.1:{port}/"
        if version == core.__version__:
            say(f"{APP_TITLE} is already running at {url}")
            if not args.no_open and not open_window(url, args.tab):
                show_error(f"The app is running. Open this address in your browser:\n{url}")
            return
        say(f"Replacing the older copy (v{version}) with v{core.__version__}")
        replacing = stop_running(port)

    settings_path = os.path.abspath(args.settings) if args.settings else core.default_settings_path()
    runtime = Runtime(settings_path, tm_reader.make_reader(args.demo))
    runtime.note(f"{APP_TITLE} v{core.__version__} started. Settings: {settings_path}")
    if args.demo:
        runtime.note("DEMO MODE: Tournament Manager is simulated", "warn")
    srv = make_server(runtime, args.port, patience=3.0 if replacing else 0.0)
    threading.Thread(target=runtime.run, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    say(f"{APP_TITLE} v{core.__version__}")
    say(f"Running at {url}")
    say("Press Ctrl+C to stop." if args.keep_running else "Closing the window quits the app.")
    if not args.no_open:
        def _open():
            if not open_window(url, args.tab):
                show_error(f"The app is running, but no browser could be opened.\nOpen this address yourself:\n{url}")
        threading.Timer(0.6, _open).start()
    if not args.keep_running:
        def _watch():
            while True:
                time.sleep(1)
                if srv.lifecycle.should_exit():
                    say("Window closed - quitting.")
                    srv.lifecycle.stopping = True
                    runtime.stopping = True
                    srv.shutdown()
                    return
        threading.Thread(target=_watch, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        runtime.stopping = True
        runtime.obs.close()
        srv.server_close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("fatal error")
        show_error(f"The app hit a problem and has to close.\n\nDetails were saved to:\n{log_path()}")
        sys.exit(1)
