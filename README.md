# Macro Library & MacroSeries Studio

Download, compare and chart **123 macroeconomic and market time series** — Brazil
(Central Bank/BCB, Ipeadata, B3) and international (FRED, Yahoo Finance) — from a
web interface (**MacroSeries Studio**) or from the terminal, **with or without internet**.

- **GUI**: search the catalog, plot series, compare them (difference, ratio, dual axis,
  transformations that make different units comparable), import CSVs, export CSV/PNG.
- **Terminal (Python)**: fetch series, compute spreads and rolling statistics, and keep
  every download in a readable folder, `data_backlog_python`.
- **Offline**: save everything once into a *data backlog* file and use it on a machine
  without internet.
- **Tests**: one command checks everything, no internet needed.

> ### Quickest start
> Install Python (section 1), then in a terminal in this folder run **`./first_start.sh`**
> (macOS/Linux; Windows: double-click **`first_start.bat`**).
> It creates the environment, installs everything, runs the tests and opens the GUI.
> Real data for offline use is included: **`data_backlog.zip`**.

---

## Contents

1. [Before you start: install Python](#1-before-you-start-install-python)
2. [One-time setup](#2-one-time-setup)
3. [Using the GUI](#3-using-the-gui)
4. [Comparing series with different units](#4-comparing-series-with-different-units)
5. [Working offline (e.g. a VM without internet)](#5-working-offline-eg-a-vm-without-internet)
6. [Terminal (Python) commands](#6-terminal-python-commands)
7. [Using it from your own Python code](#7-using-it-from-your-own-python-code)
8. [Running the tests](#8-running-the-tests)
9. [Troubleshooting](#9-troubleshooting)
10. [Project layout and settings](#10-project-layout-and-settings)

---

## 1. Before you start: install Python

You need **Python 3.10 or newer** (3.12 recommended).

| System  | How |
|---------|-----|
| Windows | Download from <https://www.python.org/downloads/> and run the installer. **Tick “Add python.exe to PATH”** on the first screen. |
| macOS   | Download the macOS installer from <https://www.python.org/downloads/> and run it. |
| Linux   | Usually installed. On Debian/Ubuntu also run `sudo apt install python3 python3-venv`. |

**How to open a terminal in the project folder** (needed only for the terminal commands):

- **Windows**: open the project folder in File Explorer, click the address bar, type `cmd` and press Enter.
- **macOS**: open *Terminal*, type `cd ` (with a space), drag the project folder into the window, press Enter.
- **Linux**: right-click inside the folder → *Open in Terminal*.

> The project folder is the one that contains `README.md`, `setup.bat` and `setup.sh`.

---

## 2. One-time setup

**Easiest: `first_start.sh`** does the whole process in one go — creates `.venv`, installs
everything, runs the tests, then opens the GUI:

| System        | Do this |
|---------------|---------|
| macOS / Linux | In a terminal in the project folder: `./first_start.sh` |
| Windows       | Double-click **`first_start.bat`** (same steps) |

If the terminal answers *“Permission denied”* (copying the project can remove the
permission to run scripts), use `bash first_start.sh` instead — it works either way.

Options: `--skip-tests` (faster), `--demo` (sample data), `--reinstall`, `--no-gui`,
`--no-browser`. Running it again later is safe: it skips what is already done. If the
installation is not possible (no Python 3.10+, or no internet and no `wheelhouse`), it opens
the browser-only version instead and explains what to do.

**Or step by step** with the setup scripts:

The setup creates a folder called **`.venv`** — a private Python environment for this
project — and installs everything into it. Nothing else on your computer is changed.
Delete `.venv` at any time to undo it.

| System        | Do this |
|---------------|---------|
| Windows       | Double-click **`setup.bat`**. |
| macOS / Linux | In a terminal in the project folder: `./setup.sh` |

It needs internet **once** and takes a few minutes. When it prints **“Setup complete.”**
you are ready. (For a machine without internet, see [section 5](#5-working-offline-eg-a-vm-without-internet).)

> Why isn't `.venv` included in the project? It contains files specific to one computer
> (operating system, Python version, folder path), so it cannot be copied between
> machines. The setup script builds the right one on each machine.

---

## 3. Using the GUI

### Start it

| System        | Do this |
|---------------|---------|
| Windows       | Double-click **`start_gui.bat`** |
| macOS / Linux | `./start_gui.sh` |

Your browser opens **MacroSeries Studio** (address `http://127.0.0.1:5050`). A terminal
window stays open in the background while you use it. **When you close the GUI's browser
tab, the program stops and its terminal window closes** (on Windows; on macOS/Linux the
terminal shows that it stopped). Reloading the page does not stop it, and with several GUI
tabs open it waits for the last one. To keep it running anyway: `start_gui --keep-running`
(then stop it with `Ctrl+C`).

> **Haven't run the setup yet?** `start_gui` then opens the *browser-only version* straight
> away (catalog, BCB series, CSV files, data backlogs, Python in the browser) and the
> terminal window explains how to run the one-time setup for the full version.

Other ways:

- **Try it with sample data, no internet:** `start_gui.bat --demo` / `./start_gui.sh --demo`.
  Everything works on built-in *synthetic* data; a yellow **DEMO DATA** badge reminds you it is not real.
- **Without installing anything:** double-click `macro_library/web/static/index.html`.
  You can search the catalog, download Central Bank (BCB) series, import CSVs and data
  backlogs, and click **“▶ Start Python in the browser”** to run the library inside the page
  (needs internet the first time; FRED/Yahoo/B3 are not possible from inside a browser).

### A quick tour

**Interface basics**

| Control | What it does |
|---------|--------------|
| ☰ button (top left) or the `[` key | Folds the left menu into a slim bar of icons, giving the chart the whole width. Click an icon to jump back to that section. (On a phone the menu slides in and out.) |
| Click a section's title | Folds / unfolds that section |
| ☾ / ☀ button (top right) | Dark / light mode. The first time, it follows your computer's setting. |
| `/` key | Jumps to the catalog search box |
| ⛶ button (on the chart) | Full-screen chart (`Esc` to leave) |
| CSV / PNG buttons (top right) | Export the chart's data or picture |

Messages appear for a few seconds at the bottom right. Theme, folded sections and the
menu state are remembered the next time you open the GUI.

The left column, top to bottom:

| Card | What it does |
|------|--------------|
| **Python Engine** | Shows where data comes from: *Local server* (full), *Python in browser*, or *No Python*. |
| **Series Catalog** | Search by name/code/description, filter by region and category, set **Download data from**, tick a series to plot it (untick to remove). Series added by you (SGS codes, CSV files, links) appear here too, tagged **user**. |
| **Saved Combinations** | Name the current chart and save it (e.g. *Real Interest Rate* = Selic − IPCA); reopen, export or add it to the catalog later. See below. |
| **Data Backlog (offline)** | **▶ Run and save** downloads every series into `data_backlog.zip` (or `.tar.gz`). **Import backlog** / **Import folder** loads a backlog; its series then work without internet (tagged **backlog**). With `start_gui`, **▶ Load included backlog** loads the project's own `data_backlog.zip` in one click. |
| **Add Series (SGS / Link)** | Type a Central Bank SGS code (e.g. `432`) or paste a link to a CSV. Quick buttons for common series. A code that already exists in the catalog selects that entry instead of duplicating it. |
| **Import CSV Files** | Click or drag CSV files (first column = date, other columns = values; comma or semicolon). |
| **Active Series** | For each plotted series: colour, name, visible, axis (left/right) and its own **Transform**. |

Below the chart, **Aggregation & Display Settings**: dates, frequency (daily/monthly/…),
aggregation rule, **Display mode** (individual series, difference A − B, ratio A / B),
**Transformation**, axis formats, **Dual Y axis (auto by unit)** and **Align by publication
date**.

---

### Saving a combination (e.g. the real interest rate)

1. Tick **Selic Over** and **IPCA Mensal** in the catalog.
2. Set **Display mode** to **Difference (A − B)** and click **Make comparable (Auto)**
   (IPCA becomes 12-month inflation, so the result is Selic minus inflation).
3. Click **Save combination** above the chart (or use the **Saved Combinations** section),
   type a name — *Real Interest Rate* — and click **Save**. Tick *“Also add the result to the
   Series Catalog”* to also get it as a series you can plot with others.

Every saved combination appears in the **Saved Combinations** list:

| Action | What it does |
|--------|--------------|
| Click its name | Reopens it exactly as saved: series, colours, axes, transformations, dates and chart settings (series come from the backlog or are downloaded again) |
| **CSV** | Exports the plotted values (e.g. the real interest rate over time) |
| **JSON** | Exports the combination itself, to share it or keep a backup; **Import (.json)** reads it back (also in another browser or computer) |
| **+Cat** | Adds the result to the Series Catalog as a *user series* |
| ✎ / × | Rename / delete |

Saving again under the same name replaces the old version. Where they are kept: in the
browser, and — when the GUI runs through `start_gui` / `first_start` — also in the file
**`macrolib_saved_views.json`** in the project folder, so they are still there with another
browser or port. **Run and save** puts them inside the data backlog too, so they travel with
the data to an offline machine.

## 4. Comparing series with different units

Subtracting an **annual** policy rate (Selic, “% a.a.”) and a **monthly** inflation rate
(IPCA, “% monthly”) gives a meaningless number. The GUI warns you and can fix it:

1. Tick **Selic Over** and **IPCA Mensal** in the catalog.
2. Set **Display mode** to **Difference (A − B)**. A warning appears: *not on the same scale*.
3. Click **Make comparable (Auto)**. IPCA is converted to **12-month compounded %**, so the
   difference is now Selic minus 12-month inflation, in percentage points.

**Transformations** (menu *Transformation*, or per series in *Active Series*):

| Option | What it shows | Use it for |
|--------|---------------|------------|
| Levels (none) | Values as published | Series in the same unit |
| Rebased (first = 100) | Each series ÷ its first value × 100 | Growth paths of prices, indexes, currencies |
| Z-score | Distance from the period mean, in standard deviations | Shapes of series with totally different units |
| Year-over-year % | % change vs one year earlier | Price levels, indexes, currency amounts |
| 12-month compounded % | The last 12 months compounded | Monthly % rates such as inflation (turns them into annual rates) |
| Auto: comparable units | Picks per series: monthly/daily % rates → 12-month compounded, levels → YoY %, annual rates unchanged | Quick, sensible default when mixing units |

Also useful:

- **Dual Y axis (auto by unit)**: series with a different unit move to the right-hand axis;
  axis titles show the units.
- **Align by publication date (no look-ahead)**: monthly data are dated at the *start* of the
  month they describe, but are published weeks later (January's IPCA comes out around
  February 10). With this option each value is plotted from the date it became public, so a
  comparison never uses information that was not yet known.

The same logic is available in Python and in the `/api/series` endpoint (see below).

---

## 5. Working offline (e.g. a VM without internet)

**On a computer with internet** (same operating system and Python version as the offline one):

1. Run the setup (section 2).
2. Save all the data, either way:
   - GUI: **Data Backlog → ▶ Run and save** → you get `data_backlog.zip`, or
   - terminal: `macro-lib backlog` → you get the folder `data_backlog_python` and `data_backlog_python.zip`.
3. Download the packages for an offline install: double-click `prepare_offline_install.bat`
   (Windows) or run `./prepare_offline_install.sh`. This creates a `wheelhouse` folder.
4. Copy the **whole project folder** (with `wheelhouse` and the backlog file) to the offline machine.

> The project already includes **`data_backlog.zip`** (real data, 119 series from 2001).
> Copying the project folder is enough if that data is recent enough for you.

**On the offline machine:**

1. Run the setup (section 2) — it finds `wheelhouse` and installs without internet.
2. Start the GUI (`start_gui.bat` / `./start_gui.sh`), or simply open
   `macro_library/web/static/index.html`.
3. In **Data Backlog**, click **▶ Load included backlog** (with `start_gui`), or **Import backlog**
   and choose the `.zip` / `.tar.gz` (or **Import folder** and choose `data_backlog_python`).
   All its series — and any saved combinations it contains — now work offline.

The chart libraries (Chart.js, PapaParse) are included in `macro_library/web/static/vendor`,
so charts work offline. If you ever need to refresh them: `macro-lib vendor-web --force` (with internet).

---

## 6. Terminal (Python) commands

First **activate** the environment in a terminal opened in the project folder
(you must do this once per terminal window):

| System        | Command |
|---------------|---------|
| Windows       | `.venv\Scripts\activate` |
| macOS / Linux | `source .venv/bin/activate` |

Your prompt now starts with `(.venv)`. Then:

| Command | What it does |
|---------|--------------|
| `macro-lib catalog` | List all catalog series. Options: `--search selic`, `--domain national`, `--category "Monetary Policy"` |
| `macro-lib fetch SELIC_OVER,IPCA` | Download up to 3 series (from `--start`, default 2023-01-01), print them aligned with rolling means and the spread A − B, and **save them into `data_backlog_python`** |
| `macro-lib fetch SELIC_OVER,IPCA --transform auto` | Same, with comparable units (see section 4). Per series: `--transform IPCA:accum_12m`. Options: `--no-lags`, `--no-backlog`, `--all-columns`, `--rows 20` |
| `macro-lib backlog` | Download **all** 123 series into `data_backlog_python` and pack `data_backlog_python.zip`. Options: `--start 2010-01-01`, `--format tar.gz` or `dir`, `--ids SELIC_OVER,CDI`, `--out D:\data` |
| `macro-lib gui` | Start the GUI (`--port 5070`, `--no-browser`, `--demo`) |
| `macro-lib selftest` | Offline self-test (section 8) |
| `macro-lib vendor-web` | Re-download the chart libraries used by the GUI |
| `macro-lib build-web` | Regenerate `static/macrolib_bundle.js` after changing the library's Python code |

Add **`--demo`** to `fetch`, `backlog` or `gui` to use the built-in sample data (no internet).

### The `data_backlog_python` folder

Every `fetch` and `backlog` run stores what it downloaded in **`data_backlog_python`**
(in the folder where you ran the command; set the environment variable
`MACRO_LIB_BACKLOG_DIR` to use another place):

```
data_backlog_python/
  manifest.json        list of series: name, source, unit, status, first/last date
  README.txt
  series/SELIC_OVER.csv  (columns: date,value)
  series/IPCA.csv
  ...
```

- New runs **merge** into it: older data is kept and new data is added.
- A failed download never deletes data already there (it is noted as `last_error` in the manifest).
- Demo runs (`--demo`) write to `data_backlog_python_demo` instead, so fake data never mixes with real data.
- The CSV files open in Excel; the folder (or its `.zip`) can be imported in the GUI.

---

## 7. Using it from your own Python code

```python
from macro_library import DataEngine, RollingEngine, TimeSeriesHarmonizer

engine = DataEngine()                      # uses a disk cache (~/.cache/macro_library)
df = engine.fetch_multiple(["SELIC_OVER", "IPCA"], start_date="2020-01-01")

# Make the units comparable: IPCA monthly % -> 12-month compounded %
df = RollingEngine.accum_12m(df, ["IPCA"])        # adds IPCA_ACCUM_12M
df = RollingEngine.yoy_pct(df, ["SELIC_OVER"])    # adds SELIC_OVER_YOY_PCT (any frequency)
df = RollingEngine.zscore(df)                     # adds <col>_ZSCORE for every column
df = RollingEngine.rebased_100(df, ["IPCA"])      # adds IPCA_REBASED_100
# (all accept Polars DataFrames too: pass as_polars=True to get Polars back)

# Align on business days without look-ahead: monthly data appear on their publication date
daily = TimeSeriesHarmonizer().align_to_daily(df)
```

The GUI's server exposes the same as JSON, e.g.
`http://127.0.0.1:5050/api/series?indicators=SELIC_OVER,IPCA&start=2020-01-01&transform=auto`
(`transform` = `none`, `rebased_100`, `zscore`, `yoy_pct`, `accum_12m`, `auto`, or per series
like `IPCA:accum_12m`; `lags=0` turns publication-date alignment off). The response includes
the units of each series and warnings when a difference mixes units.

---

## 8. Running the tests

| System        | Do this |
|---------------|---------|
| Windows       | Double-click **`run_tests.bat`** |
| macOS / Linux | `./run_tests.sh` |

No internet is needed. It runs two things and ends with **“ALL TESTS PASSED”**:

1. **The offline self-test** (`macro-lib selftest`): runs the real program on built-in
   *mock-up data* — the data sources receive fake answers in exactly the format the real
   websites use — and checks, step by step, with a `[PASS]`/`[FAIL]` line each:
   the catalog; all data sources; the cache (refresh and offline fallback); the
   transformations; publication dates; `macro-lib fetch` creating and updating
   `data_backlog_python`; `macro-lib backlog` with all series; the GUI's server.
2. **The unit tests** (`pytest`, in the `tests` folder): about 60 detailed tests. A few
   compare the GUI's JavaScript with the Python results; they need Node.js and are skipped
   automatically if it is not installed.

To run only the self-test and keep its output files for a look: `macro-lib selftest --keep`.

---

## 9. Troubleshooting

| Problem | Solution |
|---------|----------|
| *“Permission denied”* when running a `.sh` script (macOS/Linux) | Run it through bash, e.g. `bash first_start.sh` or `bash start_gui.sh`, or make the scripts runnable once: `chmod +x *.sh`. |
| *“Python was not found”* (Windows) | Reinstall Python and tick **“Add python.exe to PATH”**. |
| *“Could not create .venv”* (Linux) | `sudo apt install python3-venv`, then run the setup again. |
| *“No internet connection … no 'wheelhouse' folder”* | Follow [section 5](#5-working-offline-eg-a-vm-without-internet). |
| `macro-lib` is “not recognized / command not found” | Activate the environment first (section 6), or use `.venv\Scripts\macro-lib` / `.venv/bin/macro-lib`. |
| The GUI says the local server is not running any more | It stops when its browser tab is closed. Start it again with `start_gui` (or use `--keep-running`). |
| The browser does not open | Open `http://127.0.0.1:5050` yourself. If that port was busy, the terminal shows the port it used (5051, 5052, …). Without the setup, the terminal shows the address of the browser-only version. |
| The layout looks odd / a section is missing | A section may be folded: click its title. The ☰ button (or `[`) brings the left menu back. |
| A series is greyed out in the catalog | Hover over it to see why (e.g. FRED cannot be read from inside a browser: use `start_gui` or a backlog). |
| A series shows “⚠ cached data, possibly outdated” | The data source could not be reached; the last saved data is shown instead. |
| A test says `macrolib_bundle.js is outdated` | You changed the library's Python code: run `macro-lib build-web`. |
| Something else | Run `run_tests` — the `[FAIL]` lines say which part is broken. |

---

## 10. Project layout and settings

```
README.md                    this file
first_start.sh / .bat       does everything: .venv + install + tests + GUI
data_backlog.zip             included real data for offline use (import it in the GUI)
setup.bat / setup.sh         one-time setup (.venv)
start_gui.bat / .sh          start the GUI
run_tests.bat / .sh          run all tests
prepare_offline_install.*    download packages for an offline machine (wheelhouse)
pyproject.toml               package definition (name, dependencies, macro-lib command)
macro_library/
  data/                      data sources (BCB, Ipeadata, B3, FRED, Yahoo), catalog, cache
  indicators/                RollingEngine (rolling stats, transformations), inflation, rates, ...
  timeseries/                calendar, harmonizer, publication dates
  backlog.py                 data backlog format (data_backlog / data_backlog_python)
  demo.py                    built-in mock-up data (--demo, self-test)
  selftest.py                offline self-test
  cli.py                     the macro-lib command
  web/                       GUI server (Flask), shared API, in-browser Python bootstrap
  web/static/                the GUI itself (index.html, app.js, ...) and vendor/ libraries
tests/                       unit tests (pytest)
graph_plotter/               the original stand-alone plotter this GUI is based on
```

Optional settings (environment variables):

| Variable | Default | Meaning |
|----------|---------|---------|
| `MACRO_LIB_CACHE_DIR` | `~/.cache/macro_library` | Where downloaded data is cached |
| `MACRO_LIB_CACHE_MAX_AGE_HOURS` | `12` | After how long “up to today” data is downloaded again |
| `MACRO_LIB_TIMEOUT` | `20` | Seconds to wait for a data source |
| `MACRO_LIB_BACKLOG_DIR` | current folder | Where `data_backlog_python` is created |
| `MACRO_LIB_VIEWS_FILE` | `macrolib_saved_views.json` (current folder) | Where the GUI server keeps the saved combinations |
| `MACRO_LIB_INCLUDED_BACKLOG` | `data_backlog.zip` in the project folder | Backlog offered by “Load included backlog” |
| `MACRO_LIB_GUI_IDLE_GRACE` | `8` | Seconds the server waits after the last GUI tab closed before stopping |

**Good to know**

- Publication lags are approximations of the usual release calendars (business days after
  the end of the month/quarter): IPCA 10, IPCA-15 15, IGP-M 1, IBC-Br 35, current account 25;
  other monthly/quarterly series become available at the end of their period.
- From inside a browser, only sources that allow it (CORS) can be read: BCB works,
  FRED/Yahoo/B3 do not. The local server (`start_gui`) or a data backlog has no such limit.
- The B3 DI futures *curve* is in the library catalog (124 entries) but not offered as a
  time series in the GUI or in backlogs (123 series): building it requires one download
  per day. Use `B3DIProvider` in Python for curves.
