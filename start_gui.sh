#!/usr/bin/env bash
# Starts the MacroSeries Studio GUI and opens it in the browser. It stops by itself when the
# GUI's browser tab is closed (or press Ctrl+C).
# Extra options are passed on, e.g.:  ./start_gui.sh --demo   (built-in sample data, no internet)
#
# Without the one-time setup (./setup.sh) the browser-only version is opened instead.
cd "$(dirname "$0")"

# MACROLIB_BROWSER_ONLY=1 forces the browser-only version (used by first_start.sh when installing failed)
if [ -x .venv/bin/python ] && [ -z "${MACROLIB_BROWSER_ONLY:-}" ]; then
    exec .venv/bin/python -m macro_library.cli gui "$@"
fi

PAGE="$(pwd)/macro_library/web/static/index.html"
cat <<MSG
==========================================================================
 MacroSeries Studio - browser-only version (the setup has not been run)
==========================================================================
 Opening: $PAGE

 What works now, without any setup:
   - search the series catalog, plot and compare series
   - download Central Bank of Brazil (BCB) series, import CSV files
   - import a data backlog (.zip / .tar.gz / folder) - works offline
   - "Start Python in the browser" (needs internet the first time)

 For the full version (every data source incl. FRED and Yahoo, disk cache,
 the terminal commands and the tests), run the one-time setup:

     ./setup.sh          (needs internet once; see README.md, section 2)

 and then start the GUI again with ./start_gui.sh
==========================================================================
MSG
if [ "$#" -gt 0 ]; then
    echo " Note: the options '$*' need the full version; they were ignored."
fi

if command -v xdg-open >/dev/null 2>&1 && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    xdg-open "$PAGE" >/dev/null 2>&1 &
elif [ "$(uname -s)" = "Darwin" ]; then
    open "$PAGE"
elif command -v wslview >/dev/null 2>&1; then
    wslview "$PAGE"
else
    echo " Could not open a browser automatically."
fi
echo " If no browser window opens, paste this address into your browser:"
echo "     file://$PAGE"
exit 0
