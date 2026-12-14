# TM OBS Switcher

Switches **OBS** scenes to follow the **active field** in VEX **Tournament Manager (TM)**. When a match is queued
(or starts) on a field, OBS cuts to that field's scene. Optionally, TM's Audience Display buttons (Rankings, Alliance
Selection, Award Slides, ...) can switch OBS too.

> **Unofficial community tool.** Not affiliated with or endorsed by VEX Robotics, the REC Foundation or the Global
> Robotics and Science Foundation. It reads TM's own windows on the same computer (it does **not** use the TM Public
> API, which needs credentials), and was built by observing TM v2026_27.1.3, so a future TM update could change how
> it works. Always try it with a test TM file before event day, and check with your event's support contact if you
> are unsure whether third-party tools are allowed at your event.

![The app](docs/app.png)

## What it does and doesn't touch

- **Tournament Manager is only read, never changed.** The app reads the text of TM's Field Set Control panels
  (match, timer, selected field, Audience Display button) using standard Windows "get" messages. It never clicks,
  types, queues or starts anything in TM.
- **The Field Set Control windows don't need to stay open.** TM keeps each field set's panel in memory (hidden) when
  its window is closed, and the app reads it from there.
- **Only OBS is changed:** the app sets the Program scene (or the Preview scene when Studio Mode is on, if you choose).
- It must run on the **same Windows computer as Tournament Manager** (the TM server computer). OBS can be on the same
  computer or another one on the network.

## Quick start

1. **OBS:** Tools > WebSocket Server Settings > tick **Enable WebSocket server**. Click **Show Connect Info** for the
   port and password.
2. **Download** `TMOBSSwitcher.exe` from the [latest release](../../releases/latest) and put it in its own folder
   (its `settings.json` is saved next to it).
3. **Run `TMOBSSwitcher.exe`** on the TM computer. The app opens in its own window (Edge or Chrome).
   **Closing that window quits the app.**
4. **1. OBS connection:** enter the host (`localhost` if OBS is on this computer), port and password, then **Connect**.
5. **2. Fields > OBS scenes:** fill the table in one of three ways, then pick an OBS scene for each field:
   - **Fill from Tournament Manager:** reads every field set and field from TM, with Field Set IDs and Field IDs.
   - **Import CSV:** this app's own CSV (from **Export CSV**), or the **Lookup** tab of the
     [TM Display Configurator](https://github.com/18nlubeck/tm-display-configurator) sheet saved as CSV.
   - **Type it in:** just a field name and a scene is enough. The Field Set and ID columns are optional.
6. **Test** next to a row switches OBS to that scene straight away, so you can check each one.
7. Make sure the header button says **Switching is ON**. Queue a match in TM and watch the **Live** section.

**Windows warning:** the app is not code-signed, so SmartScreen may say *"Windows protected your PC"*. Click
**More info > Run anyway**. The source is in this repo and the release is built publicly by GitHub Actions.

**If something goes wrong:** the app writes a log to `%LOCALAPPDATA%\TMOBSSwitcher\app.log`. For TM reading problems,
run `tm_window_inspect.exe` (on the release page) with TM open and attach its `tm_windows.txt` to an issue.

## Matching fields to scenes

| Match fields by | A row matches when... | Use it when |
|---|---|---|
| **Field name** (default) | the Field name equals the field selected in TM (not case-sensitive), and the Field Set name matches too if you filled it in | Most events. Names are what TM shows. |
| **Field ID** | the Field ID equals TM's field ID, and the Field Set ID matches too if you filled it in | You plan by IDs, like the Display Configurator sheet's Lookup tab. |

**How IDs are worked out:** TM's windows show names, not IDs. The app numbers field sets in the order TM lists them
(the Field Set list in TM's Display Settings) and numbers fields 1, 2, 3, ... across field sets in that order.
That matches TM's numbering in the files tested so far (e.g. Field Set 1 = fields 1-2, Field Set 2 = fields 3-4),
but **compare the IDs on the Live section with your TM / Pi display setup before relying on ID matching.**

## When it switches

| Setting | What it does |
|---|---|
| Switch when a match is queued on a field | Switches as soon as a field set's selected field or match changes (default on). |
| Switch when a match starts | Switches when the field set's **End Early** button becomes active (the match timer is running). |
| Audience Display > OBS scenes | When a followed field set's Audience Display button changes, switch to the chosen scene. *(the field's scene)* goes back to that field set's field camera. Blank = don't switch. |
| Wait before switching | Delay after the event. If something newer happens during the wait, the newer one wins. |
| Stay on a scene at least | Minimum time between automatic switches. |
| Follow (Live section) | Untick a field set to ignore it, e.g. when another computer streams that field set. |

The first time the app sees a field set it only records where it is; it switches on the **next** change. Use
**Switch now** in the Live section to jump to a field set's current field. Manual switching in OBS is never undone;
the app only switches when something changes in TM.

## The settings file

`settings.json` next to the app (or `%LOCALAPPDATA%\TMOBSSwitcher\settings.json` if that folder can't be written).
The page saves it automatically, but you can also edit it by hand while the app is closed:

```json
{
  "obs": {"host": "localhost", "port": 4455, "password": "...", "target": "program"},
  "match_by": "name",
  "watch_field_sets": [],
  "fields": [
    {"field_set_id": "1", "field_set": "Match Field Set #1", "field_id": "1", "field": "Field A", "scene": "Cam - Field A", "enabled": true}
  ],
  "display_modes": {"In-Match": "@field", "Rankings": "Rankings", "Alliance Selection": "Alliance Selection"},
  "switching": {"on_queue": true, "on_start": false, "delay_s": 0, "hold_s": 0, "start_enabled": true, "poll_ms": 250}
}
```

`target` is `program` or `preview` (preview only applies when Studio Mode is on). `watch_field_sets` empty = follow
every field set. `"@field"` = the scene of the field that field set is on. The file holds the OBS password, so keep
it out of shared folders and Git (it is in `.gitignore`).

## Status and known limits

- Reading TM was checked against real window output from **TM v2026_27.1.3** with the Field Set dialog open and
  closed (`tests/fixtures`). **Still to confirm on a live event setup:**
  - that a closed Field Set window keeps updating when matches are queued from TM's main window;
  - that a field set whose window has never been opened updates (its field shows "none selected" until it does);
  - that **Switch when a match starts** (End Early becoming active) fires at the right moment;
  - multiple divisions.
- If several TM programs run on the TM computer (extra TM windows or clients), each keeps its own copy of every
  field set. The app shows each field set once (with "(3 copies)" in Live) and follows the copy whose window is
  open, or else the copy that changed most recently.
- Windows only for reading TM (TM itself is Windows-only here). Run with `--demo` to try the app anywhere.
- One OBS per app. For one stream per field set, run one copy per OBS with **Follow** set accordingly.

## Run from source (Python 3.9 or newer; tested on 3.12/3.13)

No packages are needed; the app uses only the Python standard library.

```
python app.py                     # the app (opens its own window; closing it quits)
python app.py --tab               # use a normal browser tab instead of an app window
python app.py --demo              # simulated Tournament Manager, for trying it without TM
python app.py --settings my.json  # another settings file
python tests/fake_obs.py --port 4455 --password secret   # a pretend OBS that prints each switch
python tools/tm_window_inspect.py # dump TM's windows to tm_windows.txt (diagnostics, read-only)
python -m unittest discover tests -v
```

## Building and releasing (maintainers)

Same as the Display Configurator: GitHub Actions (`.github/workflows/build.yml`) builds on a Windows runner.

- **Test build:** Actions tab > *Test and build Windows app* > *Run workflow*. The `.exe` files are under that run's Artifacts.
- **Release:** Releases > *Draft a new release* > new tag such as `v0.1.0` > Publish. The workflow runs the tests,
  builds `TMOBSSwitcher.exe` and `tm_window_inspect.exe`, and attaches them to the release.
- Bump `__version__` in `core.py` before tagging.

## Project layout

```
app.py             local web app (server) and the switching loop
ui_page.py         the app's web page
core.py            settings file, field -> scene matching, switching rules, CSV
tm_reader.py       reads Tournament Manager's field set panels (Windows, read-only)
obs_client.py      minimal OBS WebSocket v5 client (standard library only)
tools/             tm_window_inspect.py diagnostic
tests/             tests, real TM window fixtures, and a pretend OBS server
assets/ docs/      icon and screenshot
```

## License

MIT. See [LICENSE](LICENSE).
