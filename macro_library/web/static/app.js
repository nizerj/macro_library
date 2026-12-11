/* ==========================================================================
   MacroSeries Studio - Core Application Logic (macro_library web GUI)

   Data engines, in order of preference:
     'server'     - local Flask server (`macro-lib gui`): full library, disk cache
     'pyodide'    - macro_library running inside this page (Python/WebAssembly),
                    started from the GUI; no terminal needed
     'standalone' - no Python: catalog search + direct BCB downloads only
   An imported data backlog (.zip / .tar.gz) serves series in any mode,
   including fully offline.
   ========================================================================== */
const APP_NAME = 'MacroSeries Studio';
const BACKEND_HOST = 'http://127.0.0.1';
const BACKEND_PORTS = Array.from({ length: 10 }, (_, i) => 5050 + i);   // `macro-lib gui` tries 5050-5059
const PYODIDE_VERSION = '0.27.2';
const PYODIDE_BASE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const AUTOSTART_KEY = 'macrolib.autoStartPyodide';
const BACKEND_KEY = 'macrolib.backendUrl';
const PREFER_BACKLOG_KEY = 'macrolib.preferBacklog';
const USER_DOMAIN = 'User';
const USER_CATEGORY = 'User series';
const BACKLOG_DIRNAME = 'data_backlog';
const BACKLOG_FORMAT = 'macro_library.data_backlog';

const state = {
    mode: 'standalone',           // 'server' | 'pyodide' | 'standalone'
    backendUrl: null,             // URL of the local server, when found
    providers: { bcb: true },     // providers usable by the active engine
    providerNotes: {},            // why a provider is unavailable (from the engine)
    py: null,                     // Pyodide instance
    pyHandle: null,               // Python macrolib_handle(path, params_json)
    pyStarting: null,             // Promise while Pyodide boots
    catalog: [],                  // library catalog time series (from server or bundle)
    userCatalog: [],              // series added by the user (SGS codes, CSV, links)
    userSeries: new Map(),        // user series id -> points
    catalogPending: new Set(),    // ids being downloaded
    backlog: null,                // imported data backlog {manifest, series: Map(id -> points), fileName}
    backlogRun: null,             // running "Run and save" job {cancel}
    diffChoice: { a: null, b: null },   // dataset ids the user picked as Series A / Series B
    views: [],                    // saved combinations
    openViewId: null,             // saved combination currently shown
    lastChart: null,              // what the chart currently shows (for saving a combination)
    datasets: [], // Array of { id, label, rawData: [{date, originalDate, value}], color, yAxisID: 'y'|'y1', visible: true, source, catalogId?, subtitle? }
    chartInstance: null,
    colorIndex: 0,
    colorPalette: [
        '#2563eb', '#dc2626', '#16a34a', '#d97706', '#9333ea',
        '#0891b2', '#be123c', '#059669', '#475569', '#ea580c'
    ]
};

// DOM Elements
const dom = {
    backendBadge: document.getElementById('backendStatusBadge'),
    backendText: document.getElementById('backendStatusText'),
    sgsInput: document.getElementById('sgsInput'),
    sgsStartDate: document.getElementById('sgsStartDate'),
    sgsCustomName: document.getElementById('sgsCustomName'),
    btnAddSeries: document.getElementById('btnAddSeries'),
    fetchProgress: document.getElementById('fetchProgress'),
    progressText: document.getElementById('progressText'),
    csvFileInput: document.getElementById('csvFileInput'),
    dropZone: document.getElementById('dropZone'),
    seriesManagerCard: document.getElementById('seriesManagerCard'),
    seriesListContainer: document.getElementById('seriesListContainer'),
    seriesCount: document.getElementById('seriesCount'),
    btnClearAll: document.getElementById('btnClearAll'),
    controlsCard: document.getElementById('controlsCard'),
    chartCanvas: document.getElementById('mainChart'),
    chartPlaceholder: document.getElementById('chartPlaceholder'),
    btnExportCsv: document.getElementById('btnExportCsv'),
    btnExportPng: document.getElementById('btnExportPng'),
    startDate: document.getElementById('startDate'),
    endDate: document.getElementById('endDate'),
    period: document.getElementById('period'),
    method: document.getElementById('method'),
    displayMode: document.getElementById('displayMode'),
    diffContainer: document.getElementById('diffControlsContainer'),
    seriesA: document.getElementById('seriesA'),
    seriesB: document.getElementById('seriesB'),
    opSymbol: document.getElementById('opSymbol'),
    xAxisFormat: document.getElementById('xAxisFormat'),
    xAxisMode: document.getElementById('xAxisMode'),
    xStep: document.getElementById('xStep'),
    yAxisMode: document.getElementById('yAxisMode'),
    yStep: document.getElementById('yStep'),
    hidePoints: document.getElementById('hidePoints'),
    fillArea: document.getElementById('fillArea'),
    smoothCurves: document.getElementById('smoothCurves'),
    btnResetDates: document.getElementById('btnResetDates'),
    // Python engine card
    engineModeTag: document.getElementById('engineModeTag'),
    engineSummary: document.getElementById('engineSummary'),
    engineActions: document.getElementById('engineActions'),
    btnStartPyodide: document.getElementById('btnStartPyodide'),
    btnRetryServer: document.getElementById('btnRetryServer'),
    autoStartPyodide: document.getElementById('autoStartPyodide'),
    engineProgress: document.getElementById('engineProgress'),
    engineProgressText: document.getElementById('engineProgressText'),
    // Catalog search & selection
    catalogSearch: document.getElementById('catalogSearch'),
    catalogDomain: document.getElementById('catalogDomain'),
    catalogCategory: document.getElementById('catalogCategory'),
    catalogStartDate: document.getElementById('catalogStartDate'),
    catalogList: document.getElementById('catalogList'),
    catalogResultCount: document.getElementById('catalogResultCount'),
    catalogSelectedCount: document.getElementById('catalogSelectedCount'),
    btnCatalogClear: document.getElementById('btnCatalogClear'),
    // Difference / ratio notice
    diffNote: document.getElementById('diffNote'),
    // Data backlog
    backlogFormat: document.getElementById('backlogFormat'),
    btnRunBacklog: document.getElementById('btnRunBacklog'),
    btnCancelBacklog: document.getElementById('btnCancelBacklog'),
    backlogProgress: document.getElementById('backlogProgress'),
    backlogProgressText: document.getElementById('backlogProgressText'),
    backlogScope: document.getElementById('backlogScope'),
    btnImportBacklog: document.getElementById('btnImportBacklog'),
    backlogFileInput: document.getElementById('backlogFileInput'),
    backlogStatus: document.getElementById('backlogStatus'),
    btnClearBacklog: document.getElementById('btnClearBacklog'),
    backlogPreferLocal: document.getElementById('backlogPreferLocal'),
    btnImportBacklogFolder: document.getElementById('btnImportBacklogFolder'),
    backlogFolderInput: document.getElementById('backlogFolderInput'),
    // Comparability: transformation, dual axis, publication dates, notes
    transformMode: document.getElementById('transformMode'),
    transformHelp: document.getElementById('transformHelp'),
    dualAxisAuto: document.getElementById('dualAxisAuto'),
    publicationLags: document.getElementById('publicationLags'),
    chartNotes: document.getElementById('chartNotes'),
    demoBadge: document.getElementById('demoBadge'),
    // Saved combinations
    viewName: document.getElementById('viewName'),
    btnSaveView: document.getElementById('btnSaveView'),
    viewAddToCatalog: document.getElementById('viewAddToCatalog'),
    viewsStorageNote: document.getElementById('viewsStorageNote'),
    viewsList: document.getElementById('viewsList'),
    viewsCount: document.getElementById('viewsCount'),
    btnImportViews: document.getElementById('btnImportViews'),
    btnExportViews: document.getElementById('btnExportViews'),
    viewsFileInput: document.getElementById('viewsFileInput'),
    btnQuickSave: document.getElementById('btnQuickSave'),
    // Included backlog (project folder)
    includedBacklogRow: document.getElementById('includedBacklogRow'),
    btnLoadIncluded: document.getElementById('btnLoadIncluded'),
    includedBacklogInfo: document.getElementById('includedBacklogInfo')
};
const MT = window.MacrolibTransforms;


// Initialize application
window.addEventListener('DOMContentLoaded', async () => {
    setupEventListeners();
    setupCatalogListeners();
    setupEngineListeners();
    setupBacklogListeners();
    setupAnalysisListeners();
    setupViewsListeners();
    dom.seriesA.addEventListener('change', () => { state.diffChoice.a = dom.seriesA.value; });
    dom.seriesB.addEventListener('change', () => { state.diffChoice.b = dom.seriesB.value; });
    const serverUp = await checkBackendHealth();
    await loadCatalog();
    await loadViews();
    if (!serverUp && dom.autoStartPyodide.checked) {
        startBrowserPython();
    }
});

/* ==========================================================================
   Locating the local server (`macro-lib gui` may fall back to ports 5051-5059)
   ========================================================================== */
async function probeBackend(baseUrl, timeoutMs = 1500) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
        const resp = await fetch(`${baseUrl}/api/status`, { method: 'GET', cache: 'no-store', signal: ctrl.signal });
        if (!resp.ok) return null;
        const info = await resp.json();
        return info && info.app === APP_NAME ? info : null;
    } catch (e) {
        return null;   // not running / not ours
    } finally {
        clearTimeout(timer);
    }
}

/** [preferred candidates, port-scan candidates] */
function backendCandidates() {
    const preferred = [];
    if (/^https?:$/.test(window.location.protocol)) preferred.push(window.location.origin);
    const param = new URLSearchParams(window.location.search).get('backend');
    if (param && /^https?:\/\//.test(param)) preferred.push(param.replace(/\/+$/, ''));
    try {
        const last = localStorage.getItem(BACKEND_KEY);
        if (last) preferred.push(last);
    } catch (e) { /* storage unavailable */ }
    const scan = BACKEND_PORTS.map(p => `${BACKEND_HOST}:${p}`).filter(u => !preferred.includes(u));
    return [[...new Set(preferred)], scan];
}

/** Probe the preferred candidates, then the port range; first answer in priority order wins. */
async function findBackend() {
    for (const group of backendCandidates()) {
        if (!group.length) continue;
        const results = await Promise.all(group.map(url => probeBackend(url)));
        const idx = results.findIndex(Boolean);
        if (idx >= 0) {
            try { localStorage.setItem(BACKEND_KEY, group[idx]); } catch (e) { /* ignore */ }
            return { url: group[idx], info: results[idx] };
        }
    }
    return null;
}

/* The local server stops when the last GUI tab is closed: each tab says hello
   (heartbeat) regularly and goodbye when it closes (see web/lifecycle.py). */
const CLIENT_ID = Math.random().toString(36).slice(2) + Date.now().toString(36);
let heartbeatTimer = null;
let heartbeatFailures = 0;

async function sendHeartbeat() {
    if (state.mode !== 'server' || !state.backendUrl) return;
    try {
        const res = await fetch(`${state.backendUrl}/api/heartbeat?client=${CLIENT_ID}`, { cache: 'no-store' });
        heartbeatFailures = res.ok ? 0 : heartbeatFailures + 1;
    } catch (e) {
        heartbeatFailures++;
    }
    if (heartbeatFailures >= 2) {
        stopHeartbeat();
        setEngineMode('standalone');
        notify('The local server is not running any more (it stops when its browser tab is closed). ' +
               'Start it again with start_gui, or keep working in the browser-only mode.', 'warning', { timeout: 0 });
    }
}

function startHeartbeat() {
    if (heartbeatTimer) return;
    heartbeatFailures = 0;
    sendHeartbeat();
    heartbeatTimer = setInterval(sendHeartbeat, 20000);
}

function stopHeartbeat() {
    if (heartbeatTimer) clearInterval(heartbeatTimer);
    heartbeatTimer = null;
}

window.addEventListener('pagehide', () => {
    if (state.mode === 'server' && state.backendUrl && navigator.sendBeacon) {
        navigator.sendBeacon(`${state.backendUrl}/api/goodbye?client=${CLIENT_ID}`);
    }
});
window.addEventListener('pageshow', (e) => {
    if (e.persisted && state.mode === 'server') sendHeartbeat();   // restored from the back/forward cache
});

async function checkBackendHealth() {
    if (state.mode === 'pyodide') return false;   // in-browser Python already active
    const found = await findBackend();
    if (found) {
        state.backendUrl = found.url;
        setEngineMode('server', found.info);
        return true;
    }
    state.backendUrl = null;
    setEngineMode('standalone');
    return false;
}

/* ==========================================================================
   Python Engine: local server, or macro_library inside the browser (Pyodide)
   ========================================================================== */
// Writes the library sources shipped in macrolib_bundle.js into Pyodide's
// virtual filesystem and makes them importable.
const PY_INSTALL_SOURCES = `
import json, os, sys
_root = os.path.abspath("macrolib_src")
for _rel, _src in json.loads(MACROLIB_SOURCES_JSON).items():
    _path = os.path.join(_root, _rel)
    os.makedirs(os.path.dirname(_path), exist_ok=True)
    with open(_path, "w", encoding="utf-8") as _f:
        _f.write(_src)
if _root not in sys.path:
    sys.path.insert(0, _root)
del MACROLIB_SOURCES_JSON
`;

const ENGINE_TEXT = {
    server: {
        tag: 'Local server',
        badge: 'Python backend: connected (cache on)',
        summary: 'Connected to the <code>macro-lib gui</code> server: every library provider and a disk cache.'
    },
    pyodide: {
        tag: 'Python in browser',
        badge: 'Python in the browser (Pyodide)',
        summary: 'The <strong>macro_library</strong> library is running inside this page (Pyodide). ' +
                 'BCB series work; FRED, Yahoo and B3 cannot be read from inside a browser ' +
                 '(use the local server or an imported backlog).'
    },
    standalone: {
        tag: 'No Python',
        badge: 'Standalone web mode (client-side)',
        summary: 'No Python engine running. You can search the catalog, but only BCB series can be downloaded ' +
                 '(or use an imported backlog). Start Python right here, no terminal needed:'
    }
};

function setupEngineListeners() {
    try {
        dom.autoStartPyodide.checked = localStorage.getItem(AUTOSTART_KEY) === '1';
    } catch (e) { /* storage unavailable (e.g. strict file:// settings) */ }

    dom.autoStartPyodide.addEventListener('change', (e) => {
        try { localStorage.setItem(AUTOSTART_KEY, e.target.checked ? '1' : '0'); } catch (err) { /* ignore */ }
    });
    dom.btnStartPyodide.addEventListener('click', () => startBrowserPython());
    dom.btnRetryServer.addEventListener('click', async () => {
        dom.btnRetryServer.disabled = true;
        const up = await checkBackendHealth();
        dom.btnRetryServer.disabled = false;
        if (up) {
            await loadCatalog();
        } else {
            showEngineMessage(`Server not found (ports ${BACKEND_PORTS[0]}-${BACKEND_PORTS[BACKEND_PORTS.length - 1]}). ` +
                'Run <code>macro-lib gui</code> or start Python in the browser.', true);
        }
    });
}

function setEngineMode(mode, info = null) {
    state.mode = mode;
    state.providerNotes = (info && info.provider_notes) || {};
    if (mode === 'server') {
        state.providers = (info && info.providers) || { bcb: true, ipea: true, fred: true, yahoo: true, b3: true };
    } else if (mode === 'pyodide') {
        state.providers = (info && info.providers) || { bcb: true };
    } else {
        state.providers = { bcb: true };   // graph_plotter's direct BCB fetch
    }

    const txt = ENGINE_TEXT[mode];
    dom.backendBadge.className = `status-badge ${mode === 'standalone' ? '' : 'online'} ${mode === 'pyodide' ? 'pyodide' : ''}`.trim();
    dom.backendText.textContent = txt.badge;
    dom.engineModeTag.textContent = txt.tag;
    dom.engineModeTag.className = `mode-tag mode-${mode}`;
    const where = mode === 'server' && state.backendUrl ? ` <span class="engine-url">(${escapeHtml(state.backendUrl)})</span>` : '';
    showEngineMessage(txt.summary + where);
    dom.engineActions.style.display = mode === 'standalone' ? 'flex' : 'none';
    dom.demoBadge.style.display = info && info.demo ? 'inline-flex' : 'none';
    if (mode === 'server') startHeartbeat(); else stopHeartbeat();
    const included = mode === 'server' && info && info.included_backlog;
    dom.includedBacklogRow.style.display = included ? 'flex' : 'none';
    if (included) {
        dom.includedBacklogInfo.textContent = `${included.file} from the project folder (${(included.size / 1048576).toFixed(1)} MB, ${included.modified})`;
    }
    if (dom.viewsStorageNote) {
        dom.viewsStorageNote.textContent = mode === 'server'
            ? ' — in this browser and in macrolib_saved_views.json next to the program'
            : ' — in this browser (export them to keep a copy)';
    }
    renderCatalogList();
    renderBacklogStatus();
}

function showEngineMessage(html, isError = false) {
    dom.engineSummary.innerHTML = html;
    dom.engineSummary.classList.toggle('engine-error', isError);
}

function setEngineBusy(busy, text = '') {
    dom.engineProgress.style.display = busy ? 'flex' : 'none';
    dom.engineProgressText.textContent = text;
    dom.btnStartPyodide.disabled = busy;
    dom.btnRetryServer.disabled = busy;
    if (busy) {
        dom.backendText.textContent = 'Starting Python in the browser...';
    }
}

function loadScript(src) {
    return new Promise((resolve, reject) => {
        const el = document.createElement('script');
        el.src = src;
        el.onload = resolve;
        el.onerror = () => reject(new Error(`could not download ${src} (no internet?)`));
        document.head.appendChild(el);
    });
}

/**
 * Boots Python (Pyodide/WebAssembly) in this page and loads macro_library from
 * macrolib_bundle.js, so the GUI works without a server started in a terminal.
 */
function startBrowserPython() {
    if (state.mode === 'pyodide') return Promise.resolve(true);
    if (state.pyStarting) return state.pyStarting;

    state.pyStarting = (async () => {
        try {
            const bundle = window.MACROLIB_BUNDLE;
            if (!bundle || !bundle.sources || !bundle.sources[bundle.bootstrap]) {
                throw new Error('macrolib_bundle.js was not loaded (create it with `macro-lib build-web`).');
            }
            if (typeof window.loadPyodide !== 'function') {
                setEngineBusy(true, 'Downloading the Python runtime (Pyodide)...');
                await loadScript(`${PYODIDE_BASE_URL}pyodide.js`);
            }
            setEngineBusy(true, 'Starting the Python interpreter...');
            const py = await window.loadPyodide({ indexURL: PYODIDE_BASE_URL });

            setEngineBusy(true, 'Installing pandas and numpy (the first time can take up to 1 min)...');
            await py.loadPackage(['numpy', 'pandas']);
            try {
                await py.runPythonAsync('import numpy, pandas');   // loadPackage only logs failed downloads
            } catch (e) {
                throw new Error('could not download numpy/pandas for the in-browser Python (no internet?). ' +
                                'Use the local server (macro-lib gui) or an imported backlog instead.');
            }

            setEngineBusy(true, 'Loading the macro_library library...');
            py.globals.set('MACROLIB_SOURCES_JSON', JSON.stringify(bundle.sources));
            await py.runPythonAsync(PY_INSTALL_SOURCES);
            await py.runPythonAsync(bundle.sources[bundle.bootstrap]);

            const handle = py.globals.get('macrolib_handle');
            const status = JSON.parse(String(await handle('/api/status', '{}')));
            if (status.status !== 200) throw new Error(status.body && status.body.error);

            state.py = py;
            state.pyHandle = handle;
            setEngineMode('pyodide', status.body);
            return true;
        } catch (err) {
            console.error(err);
            state.pyHandle = null;
            setEngineMode('standalone');
            // Python errors arrive as a whole traceback: the last line is the useful one
            const detail = String(err && err.message ? err.message : err).trim().split('\n').pop();
            showEngineMessage(`Could not start Python in the browser: ${escapeHtml(detail)}`, true);
            return false;
        } finally {
            setEngineBusy(false);
            if (state.mode !== 'pyodide') dom.backendText.textContent = ENGINE_TEXT[state.mode].badge;
            state.pyStarting = null;
        }
    })();
    return state.pyStarting;
}

/**
 * GET an API route on the active Python engine. Same routes and JSON in both
 * engines (macro_library/web/api.py). Throws Error(message) on failure.
 */
async function apiGet(path, params = {}) {
    const clean = {};
    Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') clean[k] = String(v);
    });

    if (state.mode === 'server' && state.backendUrl) {
        const qs = new URLSearchParams(clean).toString();
        const res = await fetch(`${state.backendUrl}${path}${qs ? `?${qs}` : ''}`, { cache: 'no-store' });
        let body = null;
        try { body = await res.json(); } catch (e) { /* non-JSON error page */ }
        if (!res.ok) throw new Error((body && body.error) || `Server error: HTTP ${res.status}`);
        return body;
    }

    if (state.mode === 'pyodide' && state.pyHandle) {
        // The Python call is synchronous (blocks the page): let progress messages paint first.
        await new Promise(r => setTimeout(r, 30));
        const out = JSON.parse(String(await state.pyHandle(path, JSON.stringify(clean))));
        if (out.status >= 400) throw new Error((out.body && out.body.error) || `Error ${out.status}`);
        return out.body;
    }

    throw new Error('No Python engine running: start Python in the browser or run `macro-lib gui`.');
}

/* ==========================================================================
   Catalog: library series + user series (search, selection, identity)
   ========================================================================== */
const FREQ_LABELS = { Daily: 'Daily', Monthly: 'Monthly', Quarterly: 'Quarterly' };
const DOMAIN_LABELS = { National: 'Brazil', International: 'International', User: 'User' };

function setupCatalogListeners() {
    dom.catalogSearch.addEventListener('input', renderCatalogList);
    dom.catalogDomain.addEventListener('change', renderCatalogList);
    dom.catalogCategory.addEventListener('change', renderCatalogList);
    dom.btnCatalogClear.addEventListener('click', () => {
        const before = state.datasets.length;
        state.datasets = state.datasets.filter(d => !d.catalogId);
        if (state.datasets.length !== before) updateUI();
    });
}

async function loadCatalog() {
    let data = null;
    if (state.mode === 'server') {
        try { data = await apiGet('/api/catalog'); } catch (e) { console.warn('Server catalog unavailable:', e); }
    }
    if (!data && window.MACROLIB_BUNDLE) data = window.MACROLIB_BUNDLE.catalog;
    if (!data || !Array.isArray(data.indicators)) {
        dom.catalogList.innerHTML = '<div class="catalog-empty">Catalog unavailable: start <code>macro-lib gui</code> or create <code>macrolib_bundle.js</code> with <code>macro-lib build-web</code>.</div>';
        return;
    }

    // Entries that are not a single time series (e.g. the DI futures curve) are not offered.
    state.catalog = data.indicators
        .filter(it => it.timeseries !== false)
        .map(it => withSearchText({ ...it }));
    state.catalogVocab = { domains: data.domains || ['National', 'International'], categories: data.categories || [] };
    populateCatalogFilters();
    renderCatalogList();
}

function withSearchText(item) {
    item._hay = normalizeText([item.id, item.name, item.code, item.category, item.source_entity,
                               item.primary_metric, item.description].join(' '));
    return item;
}

function allCatalogItems() {
    return [...state.userCatalog, ...state.catalog];
}

function findCatalogItem(id) {
    return allCatalogItems().find(i => i.id === id) || null;
}

function isActive(catalogId) {
    return state.datasets.some(d => d.catalogId === catalogId);
}

function populateCatalogFilters() {
    const items = allCatalogItems();
    const count = (pred) => items.filter(pred).length;
    const vocab = state.catalogVocab || { domains: [], categories: [] };
    const domains = [...vocab.domains, ...(state.userCatalog.length ? [USER_DOMAIN] : [])];
    const categories = [...vocab.categories, ...(state.userCatalog.length ? [USER_CATEGORY] : [])];
    const prevDomain = dom.catalogDomain.value;
    const prevCategory = dom.catalogCategory.value;

    dom.catalogDomain.innerHTML = '';
    dom.catalogDomain.add(new Option(`All (${items.length})`, 'all'));
    domains.forEach(d => dom.catalogDomain.add(new Option(`${DOMAIN_LABELS[d] || d} (${count(i => i.domain === d)})`, d)));

    dom.catalogCategory.innerHTML = '';
    dom.catalogCategory.add(new Option('All categories', 'all'));
    categories.forEach(c => dom.catalogCategory.add(new Option(`${c} (${count(i => i.category === c)})`, c)));

    if ([...dom.catalogDomain.options].some(o => o.value === prevDomain)) dom.catalogDomain.value = prevDomain;
    if ([...dom.catalogCategory.options].some(o => o.value === prevCategory)) dom.catalogCategory.value = prevCategory;
}

function getFilteredCatalog() {
    const terms = normalizeText(dom.catalogSearch.value).split(/\s+/).filter(Boolean);
    const domain = dom.catalogDomain.value;
    const category = dom.catalogCategory.value;
    return allCatalogItems().filter(item => {
        if (domain && domain !== 'all' && item.domain !== domain) return false;
        if (category && category !== 'all' && item.category !== category) return false;
        return terms.every(t => item._hay.includes(t));
    });
}

function hasLocalData(item) {
    return (item.user && state.userSeries.has(item.id)) || Boolean(state.backlog && state.backlog.series.has(item.id));
}

function canFetchLive(item) {
    if (item.user && item.provider === 'local') return false;
    return Boolean(state.providers[item.provider]);
}

function providerAvailability(item) {
    if (canFetchLive(item) || hasLocalData(item)) return { ok: true };
    const note = state.providerNotes[item.provider];
    if (item.user) {
        return { ok: false, short: 'no data', reason: `${item.name}: the data of this series is no longer available; add it again.` };
    }
    if (state.mode === 'standalone') {
        return {
            ok: false, short: 'needs Python engine or backlog',
            reason: `${item.name} comes from ${item.source_entity}: start Python in the browser, run 'macro-lib gui' or import a backlog.`
        };
    }
    if (state.mode === 'pyodide') {
        return {
            ok: false, short: 'needs local server or backlog',
            reason: `${item.name} (${item.source_entity}) cannot be downloaded from inside the browser. ` +
                    `${note ? note + ' ' : ''}Run 'macro-lib gui' or import a backlog.`
        };
    }
    return {
        ok: false, short: 'missing package on server',
        reason: note || `The server lacks the package needed by provider '${item.provider}'.`
    };
}

function renderCatalogList() {
    if (!dom.catalogList) return;
    const selected = new Map(state.datasets.filter(d => d.catalogId).map(d => [d.catalogId, d]));
    dom.catalogSelectedCount.textContent = selected.size;
    if (!state.catalog.length && !state.userCatalog.length) return;

    const items = getFilteredCatalog();
    dom.catalogResultCount.textContent = `${items.length} of ${allCatalogItems().length} series`;

    const scrollTop = dom.catalogList.scrollTop;
    dom.catalogList.innerHTML = '';
    if (items.length === 0) {
        dom.catalogList.innerHTML = '<div class="catalog-empty">No series found.</div>';
        return;
    }

    const frag = document.createDocumentFragment();
    items.forEach(item => {
        const ds = selected.get(item.id);
        const pending = state.catalogPending.has(item.id);
        const avail = providerAvailability(item);
        const inBacklog = Boolean(state.backlog && state.backlog.series.has(item.id));

        const row = document.createElement('label');
        row.className = 'catalog-item' + (item.user ? ' is-user' : '') +
            (ds ? ' is-selected' : '') + (pending ? ' is-loading' : '') + (!avail.ok && !ds ? ' is-disabled' : '');
        row.title = avail.ok ? (item.description || '') : `${avail.reason}\n\n${item.description || ''}`;
        row.dataset.id = item.id;

        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = Boolean(ds) || pending;
        cb.disabled = pending || (!avail.ok && !ds);
        cb.addEventListener('change', () => {
            if (cb.checked) addCatalogSeries(item);
            else removeCatalogSeries(item.id);
        });

        const sub = [item.category, item.source_entity + (item.code ? ` [${item.code}]` : ''), item.primary_metric,
                     FREQ_LABELS[item.frequency] || item.frequency].filter(Boolean).map(escapeHtml).join(' &bull; ');
        const info = document.createElement('div');
        info.className = 'catalog-item-info';
        info.innerHTML = `
            <div class="catalog-item-title">${escapeHtml(item.name)} <span class="catalog-item-id">${escapeHtml(item.id)}</span></div>
            <div class="catalog-item-sub">${sub}</div>
            ${item.user ? '<span class="catalog-item-tag tag-user">user</span>' : ''}
            ${inBacklog ? '<span class="catalog-item-tag tag-backlog">backlog</span>' : ''}
            ${pending ? '<span class="catalog-item-note is-loading">Downloading...</span>' : ''}
            ${!avail.ok && !ds ? `<span class="catalog-item-note">${escapeHtml(avail.short)}</span>` : ''}`;

        row.append(cb, info);
        if (ds) {
            const swatch = document.createElement('span');
            swatch.className = 'catalog-swatch';
            swatch.style.background = ds.color;
            row.append(swatch);
        }
        if (item.user) {
            const del = document.createElement('button');
            del.type = 'button';
            del.className = 'catalog-item-remove';
            del.title = 'Remove this series from the catalog';
            del.innerHTML = '&times;';
            del.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); removeUserSeries(item.id); });
            row.append(del);
        }
        frag.append(row);
    });
    dom.catalogList.append(frag);
    dom.catalogList.scrollTop = scrollTop;
    renderBacklogScope();
}

/**
 * Get the observations of a catalog / user series.
 * preferLocal: use the imported backlog / stored user data before downloading.
 * Returns {points, origin: 'backlog'|'user'|'live', warnings: []}.
 */
async function obtainSeriesPoints(item, start, { preferLocal = true, onProgress = setCatalogProgress } = {}) {
    const startDate = start ? parseHtmlDate(start) : null;
    const fromStart = (pts) => (startDate ? pts.filter(p => p.date >= startDate) : pts);

    if (item.user && item.provider === 'local') {
        const pts = state.userSeries.get(item.id);
        if (!pts) throw new Error('series data not found');
        return { points: pts, origin: 'user', warnings: [] };
    }
    if (preferLocal && state.backlog && state.backlog.series.has(item.id)) {
        return { points: fromStart(state.backlog.series.get(item.id)), origin: 'backlog', warnings: [] };
    }
    if (preferLocal && item.user && state.userSeries.has(item.id)) {
        return { points: state.userSeries.get(item.id), origin: 'user', warnings: [] };
    }
    if (!canFetchLive(item)) throw new Error(providerAvailability(item).reason || 'source unavailable');

    const [y, m, d] = (start || '2001-01-01').split('-');
    const code = item.code;
    if (state.mode === 'standalone') {
        // No Python engine: BCB SGS straight from the browser (client-side chunked fetch)
        const records = await clientSideFetchSGS(code, `${d}/${m}/${y}`, onProgress);
        return { points: recordsToPoints(records), origin: 'live', warnings: [] };
    }
    if (state.mode === 'pyodide') onProgress(`Python (browser): fetching ${item.id}...`);
    const json = item.user
        ? await apiGet('/api/sgs', { code, start })
        : await apiGet('/api/indicator', { id: item.id, start });
    return { points: recordsToPoints(json.data || []), origin: 'live', warnings: json.warnings || [] };
}

async function addCatalogSeries(item, { label = '', start = '' } = {}) {
    if (state.catalogPending.has(item.id)) return;
    if (isActive(item.id)) {
        renderCatalogList();
        return;
    }
    const avail = providerAvailability(item);
    if (!avail.ok) {
        notify(avail.reason, 'warning');
        renderCatalogList();
        return;
    }

    const startIso = start || dom.catalogStartDate.value || '2001-01-01';
    state.catalogPending.add(item.id);
    renderCatalogList();
    setCatalogProgress(`Fetching ${item.name} (${item.id})...`);

    try {
        const prefer = dom.backlogPreferLocal ? dom.backlogPreferLocal.checked : true;
        const { points, origin, warnings } = await obtainSeriesPoints(item, startIso, { preferLocal: prefer });
        if (points.length === 0) {
            notify(`No data returned for ${item.name} (${item.id}) from ${startIso}.`, 'warning');
            return;
        }
        if (item.user && item.provider !== 'local') state.userSeries.set(item.id, points);

        const parts = [item.id, item.primary_metric, item.source_entity].filter(Boolean);
        if (origin === 'backlog') parts.push(`backlog ${formatBacklogDate(state.backlog.manifest.created_at)}`);
        if (warnings.length) parts.push('⚠ cached data, possibly outdated');
        if (warnings.length) console.warn(warnings.join('\n'));

        state.catalogPending.delete(item.id);
        addDatasetToState({
            id: `cat_${item.id}_${Date.now()}`,
            label: label || item.name,
            rawData: points,
            color: state.colorPalette[state.colorIndex % state.colorPalette.length],
            yAxisID: 'y',
            visible: true,
            source: item.user ? 'user' : 'catalog',
            catalogId: item.id,
            subtitle: parts.join(' · ')
        });
    } catch (err) {
        console.error(err);
        notify(`Could not fetch ${item.name} (${item.id}): ${err.message}`, 'error');
    } finally {
        state.catalogPending.delete(item.id);
        setCatalogProgress(state.catalogPending.size ? `Downloading ${state.catalogPending.size} series...` : '');
        renderCatalogList();
    }
}

function removeCatalogSeries(catalogId) {
    state.datasets = state.datasets.filter(d => d.catalogId !== catalogId);
    updateUI();
}

/**
 * Add (or update) a user series in the catalog so it is part of the dataset
 * (searchable, re-selectable, exported in the backlog). Returns the entry.
 */
function registerUserSeries(meta, points) {
    let entry = state.userCatalog.find(u => u.id === meta.id);
    if (!entry) {
        entry = withSearchText({
            domain: USER_DOMAIN,
            category: USER_CATEGORY,
            frequency: '',
            primary_metric: '',
            description: '',
            timeseries: true,
            ...meta,
            user: true
        });
        state.userCatalog.unshift(entry);
        populateCatalogFilters();
    }
    if (points) state.userSeries.set(entry.id, points);
    return entry;
}

function removeUserSeries(id) {
    state.userCatalog = state.userCatalog.filter(u => u.id !== id);
    state.userSeries.delete(id);
    state.datasets = state.datasets.filter(d => d.catalogId !== id);
    populateCatalogFilters();
    updateUI();
}

function setCatalogProgress(text) {
    const el = document.getElementById('catalogProgress');
    el.style.display = text ? 'flex' : 'none';
    document.getElementById('catalogProgressText').textContent = text;
}

/* ==========================================================================
   Data backlog: "Run and save" (download all -> .zip/.tar.gz) and import
   ========================================================================== */
function setupBacklogListeners() {
    try {
        const pref = localStorage.getItem(PREFER_BACKLOG_KEY);
        if (pref !== null) dom.backlogPreferLocal.checked = pref === '1';
    } catch (e) { /* ignore */ }
    dom.backlogPreferLocal.addEventListener('change', (e) => {
        try { localStorage.setItem(PREFER_BACKLOG_KEY, e.target.checked ? '1' : '0'); } catch (err) { /* ignore */ }
    });
    dom.btnRunBacklog.addEventListener('click', runBacklog);
    dom.btnCancelBacklog.addEventListener('click', () => {
        if (state.backlogRun) {
            state.backlogRun.cancel = true;
            dom.backlogProgressText.textContent = 'Cancelling after the current series...';
        }
    });
    dom.btnImportBacklog.addEventListener('click', () => dom.backlogFileInput.click());
    dom.btnImportBacklogFolder.addEventListener('click', () => dom.backlogFolderInput.click());
    dom.backlogFolderInput.addEventListener('change', async (e) => {
        const files = Array.from(e.target.files || []);
        dom.backlogFolderInput.value = '';
        if (files.length) await importBacklogFolder(files);
    });
    dom.backlogFileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        dom.backlogFileInput.value = '';
        if (file) await importBacklog(file);
    });
    dom.btnLoadIncluded.addEventListener('click', async () => {
        dom.btnLoadIncluded.disabled = true;
        try {
            const res = await fetch(`${state.backendUrl}/api/included_backlog`, { cache: 'no-store' });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const files = await MacrolibArchive.readArchive(new Uint8Array(await res.arrayBuffer()));
            await importBacklogFiles(files, 'data_backlog.zip (included)');
        } catch (err) {
            notify(`Could not load the included backlog: ${err.message}`, 'error');
        } finally {
            dom.btnLoadIncluded.disabled = false;
        }
    });
    dom.btnClearBacklog.addEventListener('click', () => {
        state.backlog = null;
        renderBacklogStatus();
        renderCatalogList();
    });
    renderBacklogStatus();
}

function isBacklogArchive(name) {
    return /\.(zip|tgz|tar\.gz|tar)$/i.test(name || '');
}

function formatBacklogDate(iso) {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? String(iso || '?') : d.toLocaleDateString('en-GB');
}

function renderBacklogScope() {
    if (!dom.backlogScope) return;
    const items = allCatalogItems();
    const live = items.filter(canFetchLive).length;
    const local = items.filter(i => !canFetchLive(i) && hasLocalData(i)).length;
    dom.backlogScope.textContent = state.mode === 'server'
        ? `Downloads all ${items.length} series through the local server.`
        : `In this mode, ${live} of ${items.length} series can be downloaded` +
          (local ? ` (+${local} re-used from data already loaded)` : '') +
          '. For all of them, use the local server (macro-lib gui) or the "macro-lib backlog" command.';
}

function renderBacklogStatus() {
    if (!dom.backlogStatus) return;
    renderBacklogScope();
    if (!state.backlog) {
        dom.backlogStatus.innerHTML = 'No backlog imported.';
        dom.btnClearBacklog.style.display = 'none';
        return;
    }
    const m = state.backlog.manifest;
    dom.backlogStatus.innerHTML = `<strong>${state.backlog.series.size}</strong> series from backlog ` +
        `<code>${escapeHtml(state.backlog.fileName)}</code>, created ${escapeHtml(formatBacklogDate(m.updated_at || m.created_at))}` +
        (m.start ? ` (data from ${escapeHtml(m.start)})` : '') + (m.demo ? ' <strong>[DEMO DATA]</strong>' : '') + '.';
    dom.btnClearBacklog.style.display = 'inline';
}

function isoDay(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function pointsToCsv(points) {
    return 'date,value\n' + points.map(p => `${isoDay(p.date)},${p.value}`).join('\n') + '\n';
}

function csvToPoints(text) {
    const lines = text.split(/\r?\n/).filter(l => l.trim());
    const header = (lines.shift() || '').toLowerCase().split(/[,;]/).map(s => s.trim());
    const di = Math.max(0, header.indexOf('date'));
    const vi = header.indexOf('value') >= 0 ? header.indexOf('value') : 1;
    return recordsToPoints(lines.map(l => {
        const c = l.split(/[,;]/);
        return { date: c[di], value: c[vi] };
    }));
}

function backlogFileName(id) {
    return `series/${String(id).replace(/[^A-Za-z0-9_-]/g, '_')}.csv`;
}

function backlogMetadata(item) {
    const meta = {};
    ['id', 'name', 'domain', 'category', 'frequency', 'source_entity', 'primary_metric', 'code', 'provider',
     'description', 'timeseries'].forEach(k => { if (item[k] !== undefined) meta[k] = item[k]; });
    if (item.user) meta.user = true;
    return meta;
}

function backlogReadme() {
    return 'Data backlog - time series exported by macro_library / MacroSeries Studio\n\n' +
        'manifest.json   list of series: id, name, source, unit, status, date range and file\n' +
        'series/*.csv    one series per file: columns date (YYYY-MM-DD) and value (dot decimal)\n\n' +
        'To use it without internet: open the GUI (index.html or `macro-lib gui`) and click\n' +
        '"Import backlog" (choose the .zip / .tar.gz) or "Import folder" (choose this folder).\n';
}

function downloadBytes(bytes, fileName, mime) {
    const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 5000);
}

/**
 * "Run and save": download every series of the dataset (catalog + user
 * series) through the active engine and save data_backlog.zip / .tar.gz.
 */
async function runBacklog() {
    if (state.backlogRun) return;
    const items = allCatalogItems();
    if (!items.length) {
        notify('The catalog is not loaded yet.', 'info');
        return;
    }
    const liveCount = items.filter(canFetchLive).length;
    if (state.mode !== 'server') {
        const msg = `Without the local server, ${liveCount} of ${items.length} series can be downloaded now ` +
            '(the others are included only if their data is already loaded/imported).\n\n' +
            'For a complete backlog use "macro-lib gui" or the "macro-lib backlog" command. Continue anyway?';
        if (!confirm(msg)) return;
    }

    const fmt = dom.backlogFormat.value;
    const start = dom.catalogStartDate.value || '2001-01-01';
    // offline: set after repeated failed downloads with no success, to stop trying the network
    const run = { cancel: false, offline: false, failures: 0, successes: 0 };
    state.backlogRun = run;
    dom.btnRunBacklog.disabled = true;
    dom.btnCancelBacklog.style.display = 'inline-flex';
    dom.backlogProgress.style.display = 'flex';

    const entries = new Array(items.length);
    const files = [];
    let done = 0, next = 0;
    const progress = (text) => {
        if (!run.cancel) dom.backlogProgressText.textContent = `${done}/${items.length} · ${text}`;
    };

    const worker = async () => {
        while (!run.cancel && next < items.length) {
            const k = next++;
            const item = items[k];
            progress(`${item.id}...`);
            const entry = { id: item.id, file: null, status: 'error', count: 0, first: null, last: null, error: null,
                            metadata: backlogMetadata(item) };
            let points = null;
            try {
                if (canFetchLive(item) && run.offline) {
                    entry.error = 'no connection (previous downloads failed)';
                } else if (canFetchLive(item)) {
                    try {
                        const res = await obtainSeriesPoints(item, start, { preferLocal: false, onProgress: (t) => progress(`${item.id}: ${t}`) });
                        points = res.points;
                        if (res.warnings.length) entry.warnings = res.warnings;
                    } finally {
                        if (points && points.length) run.successes++;
                        else if (++run.failures >= 3 && run.successes === 0) run.offline = true;
                    }
                } else if (!hasLocalData(item)) {
                    entry.status = 'skipped';
                    entry.error = providerAvailability(item).reason || 'unavailable in this mode';
                }
            } catch (err) {
                entry.error = err.message;
            }
            if ((!points || !points.length) && hasLocalData(item)) {
                // Re-use data already in the GUI (previous backlog / user series)
                const local = (item.user && state.userSeries.get(item.id)) || state.backlog.series.get(item.id);
                if (local && local.length) {
                    points = local;
                    entry.reused = entry.error ? `download failed (${entry.error}); data re-used` : 'data re-used';
                    entry.error = null;
                }
            }
            if (points && points.length) {
                entry.status = 'ok';
                entry.file = backlogFileName(item.id);
                entry.count = points.length;
                entry.first = isoDay(points[0].date);
                entry.last = isoDay(points[points.length - 1].date);
                files.push({ name: `${BACKLOG_DIRNAME}/${entry.file}`, data: pointsToCsv(points) });
            } else if (entry.status !== 'skipped' && !entry.error) {
                entry.status = 'empty';
            }
            entries[k] = entry;
            done++;
            progress(`${item.id} ${entry.status}`);
        }
    };

    try {
        const workers = state.mode === 'server' ? 3 : 1;
        await Promise.all(Array.from({ length: workers }, worker));
        if (run.cancel) {
            dom.backlogProgressText.textContent = 'Backlog cancelled.';
            return;
        }
        const manifest = {
            format: BACKLOG_FORMAT,
            format_version: 1,
            created_at: new Date().toISOString().replace(/\.\d{3}Z$/, 'Z'),
            generator: `${APP_NAME} (GUI, ${state.mode} mode) / macro_library ${(window.MACROLIB_BUNDLE || {}).version || ''}`.trim(),
            start,
            end: null,
            series: entries
        };
        const all = [
            { name: `${BACKLOG_DIRNAME}/` },
            { name: `${BACKLOG_DIRNAME}/series/` },
            { name: `${BACKLOG_DIRNAME}/manifest.json`, data: JSON.stringify(manifest, null, 1) },
            { name: `${BACKLOG_DIRNAME}/README.txt`, data: backlogReadme() },
            ...(state.views.length ? [{ name: `${BACKLOG_DIRNAME}/views.json`, data: JSON.stringify(viewsFilePayload(state.views), null, 1) }] : []),
            ...files.sort((a, b) => a.name.localeCompare(b.name))
        ];
        dom.backlogProgressText.textContent = 'Compressing...';
        const bytes = fmt === 'tar.gz' ? await MacrolibArchive.buildTarGz(all) : await MacrolibArchive.buildZip(all);
        downloadBytes(bytes, `${BACKLOG_DIRNAME}.${fmt}`, fmt === 'tar.gz' ? 'application/gzip' : 'application/zip');
        const ok = entries.filter(e => e.status === 'ok').length;
        notify(`Backlog saved: ${ok}/${items.length} series in ${BACKLOG_DIRNAME}.${fmt} (check your downloads folder).`, 'success');
        dom.backlogProgressText.textContent = `Backlog saved: ${ok}/${items.length} series in ${BACKLOG_DIRNAME}.${fmt} ` +
            `(${(bytes.length / 1048576).toFixed(1)} MB).`;
    } catch (err) {
        console.error(err);
        dom.backlogProgressText.textContent = `Could not create the backlog: ${err.message}`;
    } finally {
        state.backlogRun = null;
        dom.btnRunBacklog.disabled = false;
        dom.btnCancelBacklog.style.display = 'none';
    }
}

/** Import a backlog folder chosen with the folder picker (data_backlog/ or data_backlog_python/). */
async function importBacklogFolder(fileList) {
    const files = new Map();
    for (const f of fileList) {
        if (f.name.endsWith('.json') || f.name.endsWith('.csv')) {
            files.set(f.webkitRelativePath || f.name, new Uint8Array(await f.arrayBuffer()));
        }
    }
    const root = ((fileList[0].webkitRelativePath || '').split('/')[0]) || 'folder';
    await importBacklogFiles(files, `${root}/`);
}

/** Import a data_backlog .zip / .tar.gz: its series become available offline. */
async function importBacklog(file) {
    try {
        dom.backlogStatus.textContent = `Reading ${file.name}...`;
        const files = await MacrolibArchive.readArchive(new Uint8Array(await file.arrayBuffer()));
        await importBacklogFiles(files, file.name);
    } catch (err) {
        console.error(err);
        dom.backlogStatus.textContent = `Could not import ${file.name}: ${err.message}`;
        notify(`Could not import the backlog: ${err.message}`, 'error');
    }
}

/** files: Map(path -> Uint8Array) from an archive or a folder. */
async function importBacklogFiles(files, sourceName) {
    const file = { name: sourceName };
    try {
        const manifestName = [...files.keys()].find(n => n.split('/').pop() === 'manifest.json');
        if (!manifestName) throw new Error('no manifest.json found (this is not a data backlog).');
        const base = manifestName.slice(0, -'manifest.json'.length);
        const manifest = JSON.parse(MacrolibArchive.decode(files.get(manifestName)));
        if (manifest.format && manifest.format !== BACKLOG_FORMAT) throw new Error(`unknown format: ${manifest.format}`);

        const series = new Map();
        const known = new Set(state.catalog.map(i => i.id));
        (manifest.series || []).forEach(entry => {
            const bytes = entry.file ? files.get(base + entry.file) : null;
            if (!bytes) return;
            const points = csvToPoints(MacrolibArchive.decode(bytes));
            if (!points.length) return;
            if (known.has(entry.id)) {
                series.set(entry.id, points);
            } else {
                // User series (or an id this catalog version does not know): keep it as a user series
                const meta = entry.metadata || { id: entry.id, name: entry.id };
                registerUserSeries({
                    ...meta,
                    id: entry.id,
                    name: meta.name || entry.id,
                    domain: USER_DOMAIN,
                    category: USER_CATEGORY,
                    provider: meta.user && meta.provider === 'bcb' ? 'bcb' : 'local',
                    source_entity: meta.source_entity || 'backlog'
                }, points);
            }
        });
        state.backlog = { manifest, series, fileName: file.name };
        const viewsBytes = files.get(base + 'views.json');
        if (viewsBytes) {
            try { mergeImportedViews(JSON.parse(MacrolibArchive.decode(viewsBytes)), 'the backlog'); } catch (e) { console.warn(e); }
        }
        notify(`Backlog imported: ${series.size} series from ${file.name}. They now work without internet.`, 'success');
        renderBacklogStatus();
        renderCatalogList();
        const userCount = (manifest.series || []).filter(e => e.file && !known.has(e.id)).length;
        dom.backlogStatus.innerHTML += userCount ? ` ${userCount} user series added to the catalog.` : '';
    } catch (err) {
        console.error(err);
        dom.backlogStatus.textContent = `Could not import ${file.name}: ${err.message}`;
        notify(`Could not import the backlog: ${err.message}`, 'error');
    }
}

/* ==========================================================================
   Comparability: transformations, publication dates, dual axis, unit notes
   ========================================================================== */
const FREQ_CODES = { Daily: 'D', Monthly: 'M', Quarterly: 'Q' };
const TRANSFORM_HELP = {
    none: 'Values as published.',
    rebased_100: 'Each series divided by its first value in the period, x100: compares growth paths.',
    zscore: 'Standard deviations from the period mean: compares shapes of series with different units.',
    yoy_pct: '% change vs one year earlier: for price levels, indexes, currency amounts.',
    accum_12m: 'Compounds the last 12 months of a % rate: turns monthly inflation into annual inflation.',
    auto: 'Per series: monthly/daily % rates -> 12-month compounded, levels -> YoY %, annual rates unchanged.'
};

function setupAnalysisListeners() {
    const refreshHelp = () => { dom.transformHelp.textContent = TRANSFORM_HELP[dom.transformMode.value] || ''; };
    refreshHelp();
    dom.transformMode.addEventListener('change', () => { refreshHelp(); updateUI(); });
    dom.dualAxisAuto.addEventListener('change', updateUI);   // re-render to lock / unlock per-series axes
    dom.publicationLags.addEventListener('change', updateChart);
}

function transformOptionsHtml(selected) {
    const global = dom.transformMode.value;
    const opts = [['', `(global: ${MT.SHORT[global] || 'auto'})`]].concat(
        MT.TRANSFORMS.map(t => [t, MT.LABELS[t].split(' (')[0]]), [['auto', 'Auto (by unit)']]);
    return opts.map(([v, l]) => `<option value="${v}" ${v === selected ? 'selected' : ''}>${escapeHtml(l)}</option>`).join('');
}

/** Unit, frequency ('D' | 'M' | 'Q' | null) and publication lag of a loaded series. */
function datasetInfo(ds) {
    const item = ds.catalogId ? findCatalogItem(ds.catalogId) : null;
    if (ds._freq === undefined) ds._freq = (item && FREQ_CODES[item.frequency]) || MT.inferFrequency(ds.rawData);
    const periodic = ds._freq === 'M' || ds._freq === 'Q';
    const lag = item && item.publication_lag_bd !== undefined && item.publication_lag_bd !== null
        ? item.publication_lag_bd : (periodic ? 0 : null);
    return { unit: (item && item.primary_metric) || ds.unit || '', freq: ds._freq, lag };
}

/** Transformation (on own observations) + publication dates for one visible series. */
function prepareSeries(ds) {
    const info = datasetInfo(ds);
    let method = ds.transform || dom.transformMode.value;
    if (method === 'auto') method = MT.suggestTransform(info.unit);
    let pts = ds.rawData;
    if (method === 'yoy_pct') pts = MT.yoyPct(pts).filter(p => p.value !== null);
    if (method === 'accum_12m') pts = MT.accum12m(pts).filter(p => p.value !== null);
    const shifted = dom.publicationLags.checked && (info.freq === 'M' || info.freq === 'Q');
    if (shifted) {
        // values whose (estimated) publication date is still in the future are not known yet
        const today = MT.dayNumber(new Date());
        pts = MT.toPublicationDates(pts, info.freq, info.lag).filter(p => MT.dayNumber(p.date) <= today);
    }
    const family = info.unit ? MT.unitFamily(info.unit, method) : `unknown:${ds.id}`;
    return {
        ds, info, method, pts, shifted, family,
        unit: MT.transformedUnit(info.unit, method),
        warning: method !== 'none' && info.unit ? MT.transformWarning(info.unit, method, ds.label) : null
    };
}

/** dataset id -> 'y' | 'y1': manual choice, or automatic (first unit family left, others right). */
function assignAxes(prepared, auto) {
    const out = new Map();
    if (!auto) {
        prepared.forEach(p => out.set(p.ds.id, p.ds.yAxisID || 'y'));
        return out;
    }
    const leftFamily = prepared.length ? prepared[0].family : null;
    prepared.forEach(p => out.set(p.ds.id, p.family === leftFamily ? 'y' : 'y1'));
    return out;
}

function applyAxisTitles(scales, prepared, axisOf, displayMode, hasAxisY1) {
    const unitsOn = (axis) => [...new Set(prepared.filter(p => axisOf.get(p.ds.id) === axis).map(p => p.unit).filter(Boolean))].join(' | ');
    let left = unitsOn('y');
    if (displayMode === 'difference' || displayMode === 'ratio') {
        const a = prepared.find(p => p.ds.id === dom.seriesA.value);
        const b = prepared.find(p => p.ds.id === dom.seriesB.value);
        if (a && b) {
            if (displayMode === 'ratio') left = 'Ratio A / B';
            else if (a.unit === b.unit) left = `Difference (${a.unit || '?'})`;
            else if (a.family === b.family && a.family === 'annual_pct') left = 'Difference (percentage points)';
            else if (a.family === b.family) left = `Difference (${a.unit})`;
            else left = 'Difference (mixed units)';
        }
    }
    if (scales.y && left) scales.y.title = { display: true, text: left };
    const right = unitsOn('y1');
    if (scales.y1 && hasAxisY1 && right) scales.y1.title = { display: true, text: right };
}

function renderChartNotes(notes) {
    dom.chartNotes.innerHTML = notes.map(n => `<div class="chart-note">${escapeHtml(n)}</div>`).join('');
}

function showComparabilityNote(a, b) {
    dom.diffNote.innerHTML = `&#9888; ${escapeHtml(a.ds.label)} (${escapeHtml(a.unit)}) and ${escapeHtml(b.ds.label)} ` +
        `(${escapeHtml(b.unit)}) are not on the same scale: the difference mixes units. ` +
        '<button type="button" class="link-btn" id="btnMakeComparable">Make comparable (Auto)</button> ' +
        'or use Z-score.';
    document.getElementById('btnMakeComparable').addEventListener('click', () => {
        a.ds.transform = '';
        b.ds.transform = '';
        dom.transformMode.value = 'auto';
        dom.transformMode.dispatchEvent(new Event('change'));
    });
}

/* ==========================================================================
   Saved combinations ("views"): name the current chart, reopen / export later
   ========================================================================== */
const VIEWS_KEY = 'macrolib.savedViews';
const VIEWS_FORMAT = 'macro_library.saved_views';
const VIEW_SETTINGS = ['startDate', 'endDate', 'period', 'method', 'displayMode', 'transformMode', 'xAxisFormat',
                       'xAxisMode', 'xStep', 'yAxisMode', 'yStep', 'hidePoints', 'fillArea', 'smoothCurves',
                       'dualAxisAuto', 'publicationLags'];
const MAX_STORED_VALUES = 60000;   // above this the plotted result is not stored (browser storage is small)

function setupViewsListeners() {
    dom.btnSaveView.addEventListener('click', saveCurrentView);
    dom.viewName.addEventListener('keydown', (e) => { if (e.key === 'Enter') saveCurrentView(); });
    dom.btnQuickSave.addEventListener('click', () => {
        if (!dom.viewName.value) dom.viewName.value = suggestViewName();
        if (window.macrolibOpenCard) window.macrolibOpenCard('viewsCard', '#viewName');
        setTimeout(() => dom.viewName.select(), 120);
    });
    dom.btnExportViews.addEventListener('click', () => {
        if (!state.views.length) { notify('There are no saved combinations yet.', 'info'); return; }
        downloadJson(viewsFilePayload(state.views), 'saved_combinations.json');
    });
    dom.btnImportViews.addEventListener('click', () => dom.viewsFileInput.click());
    dom.viewsFileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        dom.viewsFileInput.value = '';
        if (!file) return;
        try {
            mergeImportedViews(JSON.parse(await file.text()), file.name);
        } catch (err) {
            notify(`Could not import ${file.name}: ${err.message}`, 'error');
        }
    });
}

function viewsFilePayload(views) {
    return { format: VIEWS_FORMAT, format_version: 1, views };
}

function readLocalViews() {
    try { return JSON.parse(localStorage.getItem(VIEWS_KEY) || '[]'); } catch (e) { return []; }
}

/** Union by id; the most recently updated copy wins. */
function mergeViews(...lists) {
    const byId = new Map();
    lists.flat().forEach(v => {
        if (!v || !v.id || !v.name) return;
        const old = byId.get(v.id);
        if (!old || String(v.updated || '') > String(old.updated || '')) byId.set(v.id, v);
    });
    return [...byId.values()].sort((a, b) => String(b.updated || '').localeCompare(String(a.updated || '')));
}

async function loadViews() {
    const local = readLocalViews();
    let serverViews = null;
    if (state.mode === 'server' && state.backendUrl) {
        try {
            const res = await fetch(`${state.backendUrl}/api/views`, { cache: 'no-store' });
            if (res.ok) serverViews = (await res.json()).views || [];
        } catch (e) { console.warn('Saved combinations on the server unavailable:', e); }
    }
    state.views = mergeViews(local, serverViews || []);
    // write back only what changed (no empty file is created just by opening the GUI)
    const toServer = serverViews !== null && JSON.stringify(state.views) !== JSON.stringify(mergeViews(serverViews));
    persistViews({ quiet: true, server: toServer });
    renderViews();
}

function persistViews({ quiet = false, server = true } = {}) {
    try {
        localStorage.setItem(VIEWS_KEY, JSON.stringify(state.views));
    } catch (e) {
        if (!quiet) notify('The browser storage is full: the combinations were kept only for this session. Export them (.json) to keep a copy.', 'warning');
    }
    if (server && state.mode === 'server' && state.backendUrl) {
        fetch(`${state.backendUrl}/api/views`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ views: state.views })
        }).then(res => {
            if (!res.ok && !quiet) notify('The server could not save the combinations file.', 'warning');
        }).catch(() => { /* server gone: the browser copy is kept */ });
    }
}

function mergeImportedViews(payload, source) {
    const incoming = Array.isArray(payload) ? payload : payload && payload.views;
    if (!Array.isArray(incoming)) throw new Error('not a saved-combinations file');
    const before = new Set(state.views.map(v => v.id));
    state.views = mergeViews(state.views, incoming);
    const added = state.views.filter(v => !before.has(v.id)).length;
    persistViews();
    renderViews();
    notify(`${incoming.length} saved combination(s) read from ${source} (${added} new).`, 'success');
}

function suggestViewName() {
    const mode = dom.displayMode.value;
    const a = state.datasets.find(d => d.id === dom.seriesA.value);
    const b = state.datasets.find(d => d.id === dom.seriesB.value);
    if (a && b && mode === 'difference') return `${a.label} − ${b.label}`;
    if (a && b && mode === 'ratio') return `${a.label} / ${b.label}`;
    return state.datasets.filter(d => d.visible).map(d => d.label).slice(0, 3).join(' & ');
}

function describeView(view) {
    const s = view.settings || {};
    const names = Object.fromEntries((view.series || []).map(x => [x.catalogId, x.label]));
    const parts = [];
    if (s.displayMode === 'difference' && s.seriesA && s.seriesB) parts.push(`${names[s.seriesA] || s.seriesA} − ${names[s.seriesB] || s.seriesB}`);
    else if (s.displayMode === 'ratio' && s.seriesA && s.seriesB) parts.push(`${names[s.seriesA] || s.seriesA} / ${names[s.seriesB] || s.seriesB}`);
    else parts.push((view.series || []).map(x => x.label).join(', '));
    const t = s.transformMode && s.transformMode !== 'none' ? (MT.SHORT[s.transformMode] || 'auto transform') : '';
    if (t) parts.push(t);
    if ((view.series || []).some(x => x.transform)) parts.push('per-series transforms');
    if (s.period) parts.push(s.period);
    if (s.publicationLags) parts.push('publication dates');
    return parts.join(' · ');
}

/** Everything needed to rebuild the current chart later. */
function captureView(name, id) {
    const settings = {};
    VIEW_SETTINGS.forEach(k => {
        const el = dom[k];
        if (el) settings[k] = el.type === 'checkbox' ? el.checked : el.value;
    });
    const catalogOf = (dsId) => { const d = state.datasets.find(x => x.id === dsId); return d ? d.catalogId : null; };
    settings.seriesA = catalogOf(dom.seriesA.value);
    settings.seriesB = catalogOf(dom.seriesB.value);

    const series = state.datasets.filter(ds => ds.catalogId).map(ds => {
        const item = findCatalogItem(ds.catalogId);
        const entry = {
            catalogId: ds.catalogId, label: ds.label, color: ds.color, yAxisID: ds.yAxisID,
            visible: ds.visible, transform: ds.transform || ''
        };
        if (item && item.user) {
            entry.meta = backlogMetadata(item);
            // files and links cannot be downloaded again: keep their values
            if (item.provider === 'local') entry.points = (state.userSeries.get(item.id) || ds.rawData).map(p => [isoDay(p.date), p.value]);
        }
        return entry;
    });

    let result = null;
    if (state.lastChart) {
        const size = state.lastChart.keys.length * state.lastChart.datasets.length;
        result = size <= MAX_STORED_VALUES ? JSON.parse(JSON.stringify(state.lastChart)) : null;
    }
    const now = new Date().toISOString();
    const view = { id: id || `view_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`,
                   name, created: now, updated: now, downloadStart: dom.catalogStartDate.value, series, settings, result };
    view.summary = describeView(view);
    return view;
}

function saveCurrentView() {
    if (!state.datasets.length) {
        notify('Plot at least one series first, then save the combination.', 'warning');
        return;
    }
    const name = dom.viewName.value.trim() || suggestViewName();
    const existing = state.views.find(v => v.name.toLowerCase() === name.toLowerCase());
    if (existing && !confirm(`A combination named "${existing.name}" already exists. Replace it?`)) return;

    const view = captureView(name, existing ? existing.id : undefined);
    if (existing) view.created = existing.created;
    state.views = mergeViews(state.views.filter(v => v.id !== view.id), [view]);
    state.openViewId = view.id;
    persistViews();
    renderViews();
    dom.viewName.value = '';
    if (dom.viewAddToCatalog.checked) addViewToCatalog(view, { quiet: true });
    notify(`Saved "${name}"${dom.viewAddToCatalog.checked ? ' and added it to the Series Catalog' : ''}.` +
           (view.result ? '' : ' (The plotted values were too many to store; reopening recalculates them.)'), 'success');
}

function renderViews() {
    dom.viewsCount.textContent = state.views.length;
    if (!state.views.length) {
        dom.viewsList.innerHTML = '<div class="catalog-empty">Nothing saved yet. Build a chart (e.g. Selic minus IPCA), give it a name and click Save.</div>';
        return;
    }
    dom.viewsList.innerHTML = '';
    state.views.forEach(view => {
        const row = document.createElement('div');
        row.className = 'view-item' + (view.id === state.openViewId ? ' is-open' : '');
        row.dataset.id = view.id;
        row.innerHTML = `
            <button class="view-item-main" type="button" title="Open this combination">
                <span class="view-item-title">${escapeHtml(view.name)}</span>
                <span class="view-item-sub">${escapeHtml(view.summary || describeView(view))}</span>
                <span class="view-item-date">Saved ${escapeHtml(formatBacklogDate(view.updated))}${view.result ? '' : ' · values not stored'}</span>
            </button>
            <div class="view-item-actions">
                <button type="button" class="icon-btn sm" data-act="csv" title="Export the plotted values (CSV)">CSV</button>
                <button type="button" class="icon-btn sm" data-act="json" title="Export this combination (.json) to share or back up">JSON</button>
                <button type="button" class="icon-btn sm" data-act="catalog" title="Add the result to the Series Catalog (user series)">+&#8202;Cat</button>
                <button type="button" class="icon-btn sm" data-act="rename" title="Rename">&#9998;</button>
                <button type="button" class="icon-btn sm danger" data-act="delete" title="Delete">&times;</button>
            </div>`;
        row.querySelector('.view-item-main').addEventListener('click', () => openView(view.id));
        row.querySelectorAll('[data-act]').forEach(btn => btn.addEventListener('click', () => viewAction(view.id, btn.dataset.act)));
        dom.viewsList.appendChild(row);
    });
}

function viewAction(id, act) {
    const view = state.views.find(v => v.id === id);
    if (!view) return;
    const slug = normalizeText(view.name).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'combination';
    if (act === 'csv') {
        if (!view.result) { notify('This combination has no stored values: open it, then use Export CSV.', 'info'); return; }
        downloadCsv(view.result.labels, view.result.datasets, `${slug}.csv`);
    } else if (act === 'json') {
        downloadJson(viewsFilePayload([view]), `${slug}.json`);
    } else if (act === 'catalog') {
        addViewToCatalog(view);
    } else if (act === 'rename') {
        const name = prompt('New name for this combination:', view.name);
        if (!name || !name.trim()) return;
        view.name = name.trim().slice(0, 80);
        view.updated = new Date().toISOString();
        persistViews();
        renderViews();
    } else if (act === 'delete') {
        if (!confirm(`Delete the saved combination "${view.name}"?`)) return;
        state.views = state.views.filter(v => v.id !== id);
        if (state.openViewId === id) state.openViewId = null;
        persistViews();
        renderViews();
    }
}

function downloadJson(payload, fileName) {
    downloadBytes(new TextEncoder().encode(JSON.stringify(payload, null, 1)), fileName, 'application/json');
}

/** Bucket key of the chart ("2024-03", "2024-Q1", "2024", "2024-03-15") -> first day. */
function bucketKeyToDate(key) {
    const [y, rest, day] = String(key).split('-');
    if (!rest) return new Date(+y, 0, 1);
    if (rest.startsWith('Q')) return new Date(+y, (parseInt(rest.slice(1), 10) - 1) * 3, 1);
    return new Date(+y, parseInt(rest, 10) - 1, day ? parseInt(day, 10) : 1);
}

/** The plotted result becomes a user series in the catalog (e.g. "Real Interest Rate"). */
function addViewToCatalog(view, { quiet = false } = {}) {
    if (!view.result || !view.result.datasets.length) {
        notify('This combination has no stored values: open it and save it again first.', 'info');
        return;
    }
    const added = [];
    const single = view.result.datasets.length === 1;
    view.result.datasets.forEach(d => {
        const points = view.result.keys.map((k, i) => ({ date: bucketKeyToDate(k), value: d.data[i], originalDate: k }))
            .filter(p => p.value !== null && p.value !== undefined);
        if (!points.length) return;
        const name = single ? view.name : `${view.name} – ${d.label}`;
        registerUserSeries({
            id: userSeriesId('VIEW', name),
            name,
            source_entity: 'Saved combination',
            code: '',
            provider: 'local',
            primary_metric: d.unit || '',
            frequency: ({ monthly: 'Monthly', quarterly: 'Quarterly', daily: 'Daily' })[view.result.period] || '',
            description: `${view.summary || describeView(view)} (saved ${formatBacklogDate(view.updated)})`
        }, points);
        added.push(name);
    });
    renderCatalogList();
    if (!quiet) notify(`Added to the Series Catalog (User series): ${added.join(', ')}.`, 'success');
}

/** Rebuild a saved combination: series (from catalog / backlog / download), their styles and the chart settings. */
async function openView(id) {
    const view = state.views.find(v => v.id === id);
    if (!view || state.viewOpening) return;
    state.viewOpening = true;
    document.body.classList.add('is-busy');
    try {
        state.datasets = [];
        state.diffChoice = { a: null, b: null };
        const s = view.settings || {};
        // settings first (the date window must be set before series are added)
        VIEW_SETTINGS.forEach(k => {
            const el = dom[k];
            if (!el || s[k] === undefined) return;
            if (el.type === 'checkbox') el.checked = Boolean(s[k]); else el.value = s[k];
        });
        updateUI();

        const missing = [];
        for (const entry of view.series || []) {
            let item = findCatalogItem(entry.catalogId);
            if (!item && entry.meta) {
                const pts = entry.points ? entry.points.map(([d, v]) => ({ date: parseDate(d), value: v, originalDate: d })) : null;
                item = registerUserSeries({ ...entry.meta, id: entry.catalogId }, pts);
            }
            if (!item) { missing.push(entry.label); continue; }
            await addCatalogSeries(item, { label: entry.label, start: view.downloadStart });
            const ds = state.datasets.find(d => d.catalogId === entry.catalogId);
            if (!ds) { missing.push(entry.label); continue; }
            Object.assign(ds, { color: entry.color || ds.color, yAxisID: entry.yAxisID || 'y',
                                visible: entry.visible !== false, transform: entry.transform || '' });
        }
        const idOf = (catalogId) => { const d = state.datasets.find(x => x.catalogId === catalogId); return d ? d.id : null; };
        state.diffChoice = { a: idOf(s.seriesA), b: idOf(s.seriesB) };
        // let the controls update their dependent parts (A/B banner, step inputs, help text)
        ['displayMode', 'xAxisMode', 'yAxisMode'].forEach(k => dom[k].dispatchEvent(new Event('change')));
        dom.transformHelp.textContent = TRANSFORM_HELP[dom.transformMode.value] || '';
        updateUI();
        state.openViewId = view.id;
        renderViews();
        if (missing.length) notify(`Opened "${view.name}", but ${missing.length} series could not be loaded: ${missing.join(', ')}.`, 'warning');
        else notify(`Opened "${view.name}".`, 'success', { timeout: 3000 });
    } finally {
        state.viewOpening = false;
        document.body.classList.remove('is-busy');
    }
}

/* ==========================================================================
   Shared helpers
   ========================================================================== */
// Accepts library records {date, value} and raw BCB records {data, valor}.
function recordsToPoints(records) {
    const points = (records || []).map(item => {
        const rawDate = item.date !== undefined ? item.date : item.data;
        const rawValue = item.value !== undefined ? item.value : item.valor;
        const val = parseValue(rawValue);
        const dt = parseDate(rawDate);
        if (val === null || isNaN(dt.getTime())) return null;
        return { originalDate: rawDate, date: dt, value: val };
    }).filter(Boolean);
    points.sort((a, b) => a.date - b.date);
    return points;
}

function normalizeText(s) {
    return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

function escapeHtml(s) {
    return String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, c => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
    ));
}

/** Stable id for user series, e.g. CSV_MINHA_SERIE_VALOR. */
function userSeriesId(prefix, name) {
    const slug = normalizeText(name).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').toUpperCase().slice(0, 48);
    return `${prefix}_${slug || 'SERIE'}`;
}

// Chart colours of the current light / dark theme (ui.js reads them from style.css)
function themeColors() {
    return window.macrolibThemeColors ? window.macrolibThemeColors()
        : { grid: '#e9edf3', text: '#5b6678', tooltip: 'rgba(15, 23, 42, 0.92)', surface: '#ffffff', dark: false };
}
window.addEventListener('macrolib:themechange', () => { if (state.datasets.length) updateChart(); });

// Chart.js / PapaParse, or the offline fallbacks (static/fallbacks.js)
function chartClass() {
    return window.Chart || window.MacrolibMiniChart;
}

function csvParser() {
    return window.Papa || window.MacrolibMiniPapa;
}

/* ==========================================================================
   graph_plotter: series input, CSV import, chart (adapted)
   ========================================================================== */
function setupEventListeners() {
    // Add series button & enter key
    dom.btnAddSeries.addEventListener('click', handleAddSeriesAction);
    dom.sgsInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') handleAddSeriesAction();
    });

    // Quick presets
    document.querySelectorAll('.chip').forEach(chip => {
        chip.addEventListener('click', () => {
            const code = chip.dataset.code;
            const name = chip.dataset.name;
            dom.sgsInput.value = code;
            dom.sgsCustomName.value = name;
            handleAddSeriesAction();
        });
    });

    // Drag & Drop
    dom.dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dom.dropZone.classList.add('dragover');
    });
    dom.dropZone.addEventListener('dragleave', () => dom.dropZone.classList.remove('dragover'));
    dom.dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dom.dropZone.classList.remove('dragover');
        if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
    });
    dom.csvFileInput.addEventListener('change', (e) => {
        if (e.target.files.length) handleFiles(e.target.files);
    });

    // Clear All
    dom.btnClearAll.addEventListener('click', () => {
        if (confirm("Remove all loaded series?")) {
            state.datasets = [];
            updateUI();
        }
    });

    // Controls change events
    [dom.startDate, dom.endDate, dom.period, dom.method, dom.xAxisFormat, 
     dom.hidePoints, dom.fillArea, dom.smoothCurves, dom.seriesA, dom.seriesB]
        .forEach(el => el.addEventListener('change', updateChart));

    dom.displayMode.addEventListener('change', (e) => {
        const isDiff = e.target.value === 'difference';
        const isRatio = e.target.value === 'ratio';
        dom.diffContainer.style.display = (isDiff || isRatio) ? 'flex' : 'none';
        dom.opSymbol.textContent = isRatio ? '÷' : '-';
        updateChart();
    });

    dom.xAxisMode.addEventListener('change', (e) => {
        dom.xStep.style.display = e.target.value === 'custom' ? 'block' : 'none';
        updateChart();
    });
    dom.xStep.addEventListener('input', updateChart);

    dom.yAxisMode.addEventListener('change', (e) => {
        dom.yStep.style.display = e.target.value === 'custom' ? 'block' : 'none';
        updateChart();
    });
    dom.yStep.addEventListener('input', updateChart);

    dom.btnResetDates.addEventListener('click', resetDateScope);
    dom.btnExportCsv.addEventListener('click', exportToCsv);
    dom.btnExportPng.addEventListener('click', exportToPng);
}

/* ==========================================================================
   Adding Series: SGS (BCB) and Web URLs
   ========================================================================== */
async function handleAddSeriesAction() {
    const input = dom.sgsInput.value.trim();
    if (!input) {
        notify("Please type an SGS code (e.g. 432) or a CSV link.", 'warning');
        return;
    }

    const customName = dom.sgsCustomName.value.trim();
    const startDateVal = dom.sgsStartDate.value; // YYYY-MM-DD
    const formattedStartDate = startDateVal ? 
        `${startDateVal.split('-')[2]}/${startDateVal.split('-')[1]}/${startDateVal.split('-')[0]}` : 
        "01/01/2001";

    // Check if input is pure numeric code (BCB SGS)
    if (/^\d+$/.test(input)) {
        const code = parseInt(input);
        await fetchSgsData(code, formattedStartDate, customName);
    } else if (input.startsWith('http://') || input.startsWith('https://')) {
        // URL mode
        await fetchUrlData(input, customName);
    } else {
        notify("Input not recognised. Type only the SGS code number (e.g. 432) or a full URL (https://...).", 'warning');
    }
}

function showProgress(text) {
    dom.fetchProgress.style.display = 'flex';
    dom.progressText.textContent = text;
    dom.btnAddSeries.disabled = true;
}

function hideProgress() {
    dom.fetchProgress.style.display = 'none';
    dom.btnAddSeries.disabled = false;
}

async function fetchSgsData(code, startDate, customName) {
    // Is this series already part of the dataset? (catalog entry with this SGS code, or a user series)
    const catItem = state.catalog.find(i => i.provider === 'bcb' && String(i.code) === String(code));
    const seriesId = catItem ? catItem.id : `SGS_${code}`;
    if (isActive(seriesId)) {
        const known = findCatalogItem(seriesId);
        notify(`SGS series ${code} is already in the active series list (${known ? known.name : seriesId}).`, 'info');
        return;
    }
    const [dd, mm, yyyy] = startDate.split('/');
    if (catItem) {
        // Already in the catalog: select that entry instead of creating a duplicate
        await addCatalogSeries(catItem, { label: customName, start: `${yyyy}-${mm}-${dd}` });
        dom.sgsInput.value = '';
        dom.sgsCustomName.value = '';
        return;
    }

    showProgress(`Requesting series ${code} from the Central Bank...`);

    try {
        let records = [];
        let defaultName = customName || `SGS ${code}`;
        let unit = '';

        if (state.mode !== 'standalone') {
            // Route through macro_library (local server or in-browser Python) with caching
            if (state.mode === 'pyodide') showProgress(`Python (browser): fetching series ${code}...`);
            const json = await apiGet('/api/sgs', { code, start: startDate });
            records = json.data || [];
            if (!customName && json.metadata && json.metadata.name) {
                defaultName = json.metadata.name;
            }
            if (json.metadata && json.metadata.unit && json.metadata.unit !== 'Valor') unit = json.metadata.unit;
        } else {
            // Standalone Client-side chunked fetch directly from BCB SGS API
            showProgress(`Fetching series ${code} directly from the BCB API...`);
            records = await clientSideFetchSGS(code, startDate);
        }

        if (!records || records.length === 0) {
            notify(`No data returned for series ${code}. Check the code and the start date.`, 'warning');
            return;
        }

        // Parse records into standardized series format
        const parsedPoints = recordsToPoints(records);

        // New to the dataset: register it in the catalog as a user series
        const entry = registerUserSeries({
            id: seriesId,
            name: defaultName,
            source_entity: 'BCB SGS',
            code: String(code),
            provider: 'bcb',
            primary_metric: unit,
            description: `SGS series ${code} (Central Bank of Brazil) added by the user.`
        }, parsedPoints);

        addDatasetToState({
            id: `sgs_${code}_${Date.now()}`,
            label: defaultName,
            rawData: parsedPoints,
            color: state.colorPalette[state.colorIndex % state.colorPalette.length],
            yAxisID: 'y',
            visible: true,
            source: 'sgs',
            catalogId: entry.id,
            subtitle: `${entry.id} · SGS ${code}`
        });

        dom.sgsInput.value = '';
        dom.sgsCustomName.value = '';
    } catch (err) {
        console.error(err);
        notify(`Could not fetch series ${code}: ${err.message}`, 'error');
    } finally {
        hideProgress();
    }
}

// Client-side chunking fetcher in 5-year batches to avoid 10-year limit
async function clientSideFetchSGS(code, startDateStr, onProgress = showProgress) {
    const parts = startDateStr.split('/');
    let curDate = new Date(parseInt(parts[2]), parseInt(parts[1]) - 1, parseInt(parts[0]));
    const endDate = new Date();
    const records = [];

    while (curDate <= endDate) {
        let nextDate = new Date(curDate.getFullYear() + 5, curDate.getMonth(), curDate.getDate());
        if (nextDate > endDate) nextDate = endDate;

        const strStart = `${String(curDate.getDate()).padStart(2, '0')}/${String(curDate.getMonth() + 1).padStart(2, '0')}/${curDate.getFullYear()}`;
        const strEnd = `${String(nextDate.getDate()).padStart(2, '0')}/${String(nextDate.getMonth() + 1).padStart(2, '0')}/${nextDate.getFullYear()}`;

        onProgress(`Fetching block ${strStart} to ${strEnd}...`);

        const url = `https://api.bcb.gov.br/dados/serie/bcdata.sgs.${code}/dados?formato=json&dataInicial=${strStart}&dataFinal=${strEnd}`;
        try {
            const resp = await fetch(url);
            if (resp.ok) {
                const data = await resp.json();
                if (Array.isArray(data)) records.push(...data);
            }
        } catch (e) {
            console.warn(`Erro no bloco ${strStart}-${strEnd}:`, e);
        }

        if (nextDate >= endDate) break;
        curDate = new Date(nextDate.getTime() + 86400000);
        await new Promise(r => setTimeout(r, 200)); // anti-flood pause
    }

    // Deduplicate by date
    const seen = new Map();
    records.forEach(r => seen.set(r.data, r.valor));
    return Array.from(seen.entries()).map(([data, valor]) => ({ data, valor }));
}

async function fetchUrlData(targetUrl, customName) {
    showProgress("Fetching data from the URL...");
    try {
        let text = "";
        if (state.mode === 'server') {
            const proxyUrl = `${state.backendUrl}/api/fetch_url?url=${encodeURIComponent(targetUrl)}`;
            const res = await fetch(proxyUrl);
            if (!res.ok) throw new Error(`Proxy error: ${res.statusText}`);
            text = await res.text();
        } else {
            const res = await fetch(targetUrl);
            if (!res.ok) throw new Error(`Request failed: ${res.statusText}`);
            text = await res.text();
        }

        csvParser().parse(text, {
            header: true,
            skipEmptyLines: true,
            complete: (results) => {
                processParsedData([{
                    name: customName || targetUrl.split('/').pop().split('?')[0] || "Web series",
                    data: results.data,
                    fields: results.meta.fields
                }], 'URL');
            }
        });

        dom.sgsInput.value = '';
        dom.sgsCustomName.value = '';
    } catch (err) {
        console.error(err);
        notify(`Could not fetch data from the URL: ${err.message}. If the browser blocked it (CORS), run 'macro-lib gui' to load it without restrictions.`, 'error');
    } finally {
        hideProgress();
    }
}

/* ==========================================================================
   Handling Local CSV Files
   ========================================================================== */
function handleFiles(files) {
    const all = Array.from(files);
    all.filter(f => isBacklogArchive(f.name)).forEach(f => importBacklog(f));   // data_backlog archives
    const fileArray = all.filter(f => !isBacklogArchive(f.name));
    if (fileArray.length === 0) {
        dom.csvFileInput.value = '';
        return;
    }
    let promises = fileArray.map(file => {
        return new Promise((resolve) => {
            csvParser().parse(file, {
                header: true,
                skipEmptyLines: true,
                complete: function(results) {
                    resolve({
                        name: file.name,
                        data: results.data,
                        fields: results.meta.fields
                    });
                }
            });
        });
    });

    Promise.all(promises).then(parsedFiles => {
        processParsedData(parsedFiles, 'CSV');
        dom.csvFileInput.value = '';
    });
}

function processParsedData(parsedFiles, origin = 'CSV') {
    let updatedExisting = false;
    parsedFiles.forEach(fileObj => {
        const fields = fileObj.fields;
        if (!fields || fields.length < 2) return;

        const dateCol = fields[0];

        for (let col = 1; col < fields.length; col++) {
            const valCol = fields[col];

            let points = fileObj.data.map(row => {
                const dateStr = row[dateCol];
                const valStr = row[valCol];
                if (!dateStr || valStr === undefined || valStr === null || valStr === '') return null;

                const val = parseValue(valStr);
                const dt = parseDate(dateStr);
                if (val === null || isNaN(dt.getTime())) return null;

                return { originalDate: dateStr, date: dt, value: val };
            }).filter(Boolean);

            if (points.length === 0) continue;
            points.sort((a, b) => a.date - b.date);

            let baseName = fileObj.name.replace(/\.csv$/i, '');
            let defaultName = fields.length > 2 ? `${baseName} - ${valCol}` : baseName;

            // Register in the catalog as a user series; if it is already there, update it instead of duplicating
            const seriesId = userSeriesId(origin, defaultName);
            const entry = registerUserSeries({
                id: seriesId,
                name: defaultName,
                source_entity: origin === 'URL' ? 'Link (URL)' : 'CSV file',
                code: fileObj.name,
                provider: 'local',
                description: `Series imported from ${origin === 'URL' ? 'a link' : 'a CSV file'}: ${fileObj.name} (column ${valCol}).`
            }, points);
            const existing = state.datasets.find(d => d.catalogId === seriesId);
            if (existing) {
                existing.rawData = points;
                updatedExisting = true;
                continue;
            }

            addDatasetToState({
                id: `csv_${Date.now()}_${Math.random()}`,
                label: defaultName,
                rawData: points,
                color: state.colorPalette[state.colorIndex % state.colorPalette.length],
                yAxisID: 'y',
                visible: true,
                source: origin === 'URL' ? 'url' : 'csv',
                catalogId: entry.id,
                subtitle: `${entry.id} · ${entry.source_entity}`
            });
        }
    });
    if (updatedExisting) updateUI();
    else renderCatalogList();
}

function addDatasetToState(dataset) {
    state.datasets.push(dataset);
    state.colorIndex++;
    updateUI();
}

/* ==========================================================================
   UI Updates & Series Manager Rendering
   ========================================================================== */
function updateUI() {
    const hasData = state.datasets.length > 0;
    dom.seriesManagerCard.style.display = hasData ? 'block' : 'none';
    dom.controlsCard.style.display = hasData ? 'block' : 'none';
    dom.btnExportCsv.style.display = hasData ? 'inline-flex' : 'none';
    dom.btnExportPng.style.display = hasData ? 'inline-flex' : 'none';
    dom.btnQuickSave.style.display = hasData ? 'inline-flex' : 'none';
    if (!hasData) state.lastChart = null;
    dom.chartPlaceholder.style.display = hasData ? 'none' : 'flex';
    dom.seriesCount.textContent = state.datasets.length;

    // Render Series Manager List
    dom.seriesListContainer.innerHTML = '';
    dom.seriesA.innerHTML = '';
    dom.seriesB.innerHTML = '';

    state.datasets.forEach((ds, idx) => {
        // Options for Diff/Ratio (value = dataset id, so hiding a series never shifts the selection)
        dom.seriesA.add(new Option(ds.label, ds.id));
        dom.seriesB.add(new Option(ds.label, ds.id));

        const item = document.createElement('div');
        item.className = 'series-item';
        item.innerHTML = `
            <div class="series-item-header">
                <input type="color" class="series-color" value="${ds.color}">
                <input type="text" class="series-name-input" value="${escapeHtml(ds.label)}">
                <button class="btn-remove-series" title="Remove series">&times;</button>
            </div>
            ${ds.subtitle ? `<div class="series-item-subtitle">${escapeHtml(ds.subtitle)}</div>` : ''}
            <div class="series-item-controls">
                <label class="checkbox-label">
                    <input type="checkbox" class="series-visibility" ${ds.visible ? 'checked' : ''}> Visible
                </label>
                <div class="axis-selector">
                    <span>Axis:</span>
                    <select class="series-axis" ${dom.dualAxisAuto.checked ? 'disabled title="Set automatically by unit (Dual Y axis is on)"' : ''}>
                        <option value="y" ${ds.yAxisID === 'y' ? 'selected' : ''}>Left (Y1)</option>
                        <option value="y1" ${ds.yAxisID === 'y1' ? 'selected' : ''}>Right (Y2)</option>
                    </select>
                </div>
            </div>
            <div class="series-item-controls">
                <div class="axis-selector" title="Transformation for this series (overrides the global Transformation)">
                    <span>Transform:</span>
                    <select class="series-transform">${transformOptionsHtml(ds.transform || '')}</select>
                </div>
            </div>
        `;

        // Item Listeners
        const colorInput = item.querySelector('.series-color');
        const nameInput = item.querySelector('.series-name-input');
        const removeBtn = item.querySelector('.btn-remove-series');
        const visCheck = item.querySelector('.series-visibility');
        const axisSel = item.querySelector('.series-axis');
        const transformSel = item.querySelector('.series-transform');
        transformSel.addEventListener('change', (e) => {
            ds.transform = e.target.value;
            updateChart();
        });

        colorInput.addEventListener('input', (e) => {
            ds.color = e.target.value;
            updateChart();
        });

        nameInput.addEventListener('input', (e) => {
            ds.label = e.target.value || `Series ${idx + 1}`;
            dom.seriesA.options[idx].text = ds.label;
            dom.seriesB.options[idx].text = ds.label;
            updateChart();
        });

        removeBtn.addEventListener('click', () => {
            state.datasets.splice(idx, 1);
            updateUI();
        });

        visCheck.addEventListener('change', (e) => {
            ds.visible = e.target.checked;
            updateChart();
        });

        axisSel.addEventListener('change', (e) => {
            ds.yAxisID = e.target.value;
            updateChart();
        });

        dom.seriesListContainer.appendChild(item);
    });

    // Keep the user's explicit A/B choice across re-renders; defaults: A = 1st series, B = first other series
    const ids = state.datasets.map(d => d.id);
    if (ids.length) {
        dom.seriesA.value = ids.includes(state.diffChoice.a) ? state.diffChoice.a : ids[0];
        const defaultB = ids.find(id => id !== dom.seriesA.value) || ids[0];
        dom.seriesB.value = ids.includes(state.diffChoice.b) ? state.diffChoice.b : defaultB;
    }

    // Keep catalog checkboxes in sync with the loaded series
    renderCatalogList();

    // Set date inputs boundaries automatically
    if (hasData && !dom.startDate.value) {
        resetDateScope();
    } else {
        updateChart();
    }
}

function resetDateScope() {
    if (state.datasets.length === 0) return;
    let minDate = new Date(8640000000000000);
    let maxDate = new Date(-8640000000000000);

    state.datasets.forEach(ds => {
        ds.rawData.forEach(pt => {
            if (pt.date < minDate) minDate = pt.date;
            if (pt.date > maxDate) maxDate = pt.date;
        });
    });

    if (minDate <= maxDate) {
        dom.startDate.value = minDate.toISOString().split('T')[0];
        dom.endDate.value = maxDate.toISOString().split('T')[0];
    }
    updateChart();
}

/* ==========================================================================
   Chart Rendering & Time Series Transformations
   ========================================================================== */
function updateChart() {
    if (state.datasets.length === 0) {
        if (state.chartInstance) {
            state.chartInstance.destroy();
            state.chartInstance = null;
        }
        return;
    }

    const period = dom.period.value;
    const method = dom.method.value;
    const displayMode = dom.displayMode.value;
    const hidePoints = dom.hidePoints.checked;
    const fillArea = dom.fillArea.checked;
    const smoothCurves = dom.smoothCurves.checked;
    const tension = smoothCurves ? 0.25 : 0;

    const startDate = parseHtmlDate(dom.startDate.value, false);
    const endDate = parseHtmlDate(dom.endDate.value, true);

    // 1. Collect all distinct timestamp keys across visible datasets
    const keysSet = new Set();
    const visibleDatasets = state.datasets.filter(d => d.visible);

    if (visibleDatasets.length === 0) {
        if (state.chartInstance) {
            state.chartInstance.destroy();
            state.chartInstance = null;
        }
        renderChartNotes([]);
        return;
    }

    // Per series: transformation on its own observations + publication-date alignment
    const prepared = visibleDatasets.map(prepareSeries);
    const pointsOf = new Map(prepared.map(p => [p.ds.id, p.pts]));
    const axisOf = assignAxes(prepared, dom.dualAxisAuto.checked);

    visibleDatasets.forEach(ds => {
        pointsOf.get(ds.id).forEach(row => {
            if (startDate && row.date < startDate) return;
            if (endDate && row.date > endDate) return;

            const key = getBucketKey(row.date, period);
            keysSet.add(key);
        });
    });

    const sortedKeys = Array.from(keysSet).sort();
    const displayLabels = sortedKeys.map(k => formatBucketKey(k, dom.xAxisFormat.value, period));
    // small markers; none on dense charts (they would hide the lines)
    const basePointRadius = hidePoints || sortedKeys.length > 400 ? 0 : ((period === 'daily' || period === 'original') ? 1 : 2);

    // Check if secondary Y-axis is utilized
    let hasAxisY1 = false;

    // 2. Aggregate data values for each dataset
    let chartDatasets = prepared.map(({ ds, method: tMethod }) => {
        const axis = axisOf.get(ds.id);
        if (axis === 'y1') hasAxisY1 = true;
        const src = pointsOf.get(ds.id);

        const grouped = {};
        src.forEach(row => {
            if (startDate && row.date < startDate) return;
            if (endDate && row.date > endDate) return;

            const key = getBucketKey(row.date, period);
            if (!grouped[key]) grouped[key] = [];
            grouped[key].push(row);
        });

        let values = sortedKeys.map(key => {
            const group = grouped[key];
            if (!group || group.length === 0) {
                if (method === 'firstHalf') {
                    const targetDate = getTargetDateForBucket(key, period);
                    if (src.length > 0 && targetDate < src[0].date) return null;
                    return getValueAtDateBinary(src, targetDate);
                }
                return null;
            }

            if (method === 'average') {
                const sum = group.reduce((acc, p) => acc + p.value, 0);
                return sum / group.length;
            } else if (method === 'sum') {
                return group.reduce((acc, p) => acc + p.value, 0);
            } else if (method === 'last') {
                return group[group.length - 1].value;
            } else if (method === 'first') {
                return group[0].value;
            } else if (method === 'firstHalf') {
                const targetDate = getTargetDateForBucket(key, period);
                return getValueAtDateBinary(src, targetDate);
            }
            return group[group.length - 1].value;
        });

        // Window-relative transformations (on the aggregated values shown)
        if (tMethod === 'rebased_100') values = MT.rebased100(values);
        if (tMethod === 'zscore') values = MT.zscore(values);

        return {
            label: tMethod === 'none' ? ds.label : `${ds.label} [${MT.SHORT[tMethod]}]`,
            data: values,
            borderColor: ds.color,
            backgroundColor: fillArea ? `${ds.color}22` : 'transparent',
            borderWidth: 2,
            pointRadius: basePointRadius,
            pointHoverRadius: basePointRadius + 3,
            spanGaps: true,
            fill: fillArea,
            tension: tension,
            yAxisID: axis
        };
    });
    const notes = prepared.filter(p => p.warning).map(p => p.warning);
    const rightFamilies = new Set(prepared.filter(p => axisOf.get(p.ds.id) === 'y1').map(p => p.family));
    if (dom.dualAxisAuto.checked && rightFamilies.size > 1 && displayMode === 'normal') {
        notes.push('More than two different units: the right axis mixes them. A transformation (Auto or Z-score) puts them on a comparable scale.');
    }
    if (dom.publicationLags.checked) {
        const shifted = prepared.filter(p => p.shifted).map(p => p.ds.label);
        if (shifted.length) notes.push(`Plotted from publication dates (end of period + release lag): ${shifted.join(', ')}.`);
    }

    // 3. Handle Difference or Ratio Operations
    dom.diffNote.textContent = '';
    if (displayMode === 'difference' || displayMode === 'ratio') {
        // Map the chosen dataset ids to their position among the *visible* (plotted) series
        const idxA = visibleDatasets.findIndex(d => d.id === dom.seriesA.value);
        const idxB = visibleDatasets.findIndex(d => d.id === dom.seriesB.value);
        const hidden = [[idxA, 'A'], [idxB, 'B']].filter(([i]) => i < 0).map(([, n]) => n);
        if (hidden.length && dom.seriesA.value && dom.seriesB.value) {
            dom.diffNote.textContent = `Series ${hidden.join(' and ')} is hidden: tick "Visible" to compute the ` +
                `${displayMode === 'ratio' ? 'ratio' : 'difference'}. Showing the individual series.`;
        }

        if (idxA >= 0 && idxB >= 0) {
            const dsA = chartDatasets[idxA];
            const dsB = chartDatasets[idxB];
            const isRatio = displayMode === 'ratio';
            const famA = prepared[idxA].family, famB = prepared[idxB].family;
            if (!isRatio && famA !== famB && !famA.startsWith('unknown') && !famB.startsWith('unknown')) {
                showComparabilityNote(prepared[idxA], prepared[idxB]);
            }

            const computedData = sortedKeys.map((_, i) => {
                const valA = dsA.data[i];
                const valB = dsB.data[i];
                if (valA === null || valB === null) return null;
                if (isRatio) {
                    return valB !== 0 ? (valA / valB) : null;
                }
                return valA - valB;
            });

            chartDatasets = [{
                label: isRatio ? `Ratio (${dsA.label} / ${dsB.label})` : `Difference (${dsA.label} - ${dsB.label})`,
                data: computedData,
                borderColor: dsA.borderColor,
                backgroundColor: fillArea ? `${dsA.borderColor}26` : 'transparent',
                borderWidth: 2.5,
                pointRadius: basePointRadius,
                spanGaps: true,
                fill: fillArea,
                tension: tension,
                yAxisID: 'y'
            }];
            hasAxisY1 = false;
        }
    }

    // 4. Configure Scales (X and Dual Y Axes)
    const theme = themeColors();
    const xConfig = {
        grid: { color: theme.grid },
        ticks: { autoSkip: true, maxTicksLimit: 20 }
    };

    if (dom.xAxisMode.value === 'all') {
        xConfig.ticks = { autoSkip: false };
    } else if (dom.xAxisMode.value === 'custom') {
        const step = parseInt(dom.xStep.value) || 1;
        xConfig.ticks = {
            autoSkip: false,
            callback: function(val, index) {
                return index % step === 0 ? this.getLabelForValue(val) : '';
            }
        };
    }

    const scalesConfig = {
        x: xConfig,
        y: {
            type: 'linear',
            display: true,
            position: 'left',
            grid: { color: theme.grid },
            ticks: {}
        }
    };

    if (dom.yAxisMode.value === 'custom') {
        scalesConfig.y.ticks.stepSize = parseFloat(dom.yStep.value) || 2;
    }

    if (hasAxisY1) {
        scalesConfig.y1 = {
            type: 'linear',
            display: true,
            position: 'right',
            grid: { drawOnChartArea: false }, // avoid grid overlapping
            ticks: {}
        };
    }

    applyAxisTitles(scalesConfig, prepared, axisOf, displayMode, hasAxisY1);
    renderChartNotes(notes);
    renderChart(displayLabels, chartDatasets, scalesConfig);
    // What is on screen, in a form that can be saved as a combination
    const leftTitle = scalesConfig.y && scalesConfig.y.title ? scalesConfig.y.title.text : '';
    state.lastChart = {
        period,
        keys: sortedKeys,
        labels: displayLabels,
        displayMode,
        datasets: chartDatasets.map((d, i) => ({
            label: d.label,
            unit: displayMode === 'normal' && prepared[i] ? prepared[i].unit : leftTitle,
            data: d.data.map(v => (v === null || v === undefined || !Number.isFinite(v) ? null : +v.toPrecision(12)))
        }))
    };
}

function renderChart(labels, datasets, scalesConfig) {
    const ctx = dom.chartCanvas.getContext('2d');
    if (state.chartInstance) {
        state.chartInstance.destroy();
    }

    const ChartImpl = chartClass();
    const theme = themeColors();
    if (ChartImpl.defaults) {
        // Chart.js: ticks, axis titles and legend text follow the theme
        ChartImpl.defaults.color = theme.text;
        ChartImpl.defaults.borderColor = theme.grid;
        ChartImpl.defaults.font.family = getComputedStyle(document.body).fontFamily;
    }
    state.chartInstance = new ChartImpl(ctx, {
        type: 'line',
        data: { labels, datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            scales: scalesConfig,
            plugins: {
                tooltip: {
                    enabled: true,
                    backgroundColor: theme.tooltip,
                    padding: 10,
                    titleFont: { size: 12, weight: 'bold' },
                    bodyFont: { size: 12 },
                    cornerRadius: 6
                },
                legend: {
                    position: 'top',
                    labels: {
                        color: theme.text,
                        usePointStyle: true,
                        boxWidth: 8,
                        padding: 14,
                        font: { size: 12, weight: 600 }
                    }
                }
            }
        }
    });
}

/* ==========================================================================
   Utility Functions: Dates & Binary Search
   ========================================================================== */
function getBucketKey(d, period) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');

    if (period === 'annual') return `${y}`;
    if (period === 'quarterly') {
        const q = Math.floor(d.getMonth() / 3) + 1;
        return `${y}-Q${q}`;
    }
    if (period === 'monthly') return `${y}-${m}`;
    return `${y}-${m}-${day}`;
}

function formatBucketKey(k, formatMode, period) {
    const parts = k.split('-');
    const y = parts[0];

    if (parts[1] && parts[1].startsWith('Q')) {
        return `${parts[1]}/${y}`;
    }

    const m = parts[1] || "01";
    const d = parts[2] || "01";

    if (formatMode === 'monthly') return `${m}/${y}`;
    if (formatMode === 'annual') return y;
    if (formatMode === 'daily') return `${d}/${m}/${y}`;

    // Auto fallback
    if (period === 'annual') return y;
    if (period === 'monthly') return `${m}/${y}`;
    return `${d}/${m}/${y}`;
}

function getTargetDateForBucket(key, period) {
    const parts = key.split('-');
    if (period === 'monthly') return new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, 15);
    if (period === 'annual') return new Date(parseInt(parts[0]), 5, 30);
    return new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2]));
}

function parseDate(dateStr) {
    if (!dateStr) return new Date(NaN);
    const str = dateStr.toString().trim();
    const slashParts = str.split('/');
    if (slashParts.length === 3) {
        return new Date(parseInt(slashParts[2]), parseInt(slashParts[1]) - 1, parseInt(slashParts[0]));
    } else if (slashParts.length === 2) {
        return new Date(parseInt(slashParts[1]), parseInt(slashParts[0]) - 1, 1);
    }

    const dashParts = str.split('-');
    if (dashParts.length === 3) {
        return new Date(parseInt(dashParts[0]), parseInt(dashParts[1]) - 1, parseInt(dashParts[2].substring(0, 2)));
    } else if (dashParts.length === 2) {
        return new Date(parseInt(dashParts[0]), parseInt(dashParts[1]) - 1, 1);
    }

    if (/^\d{4}$/.test(str)) {
        return new Date(parseInt(str), 0, 1);
    }
    return new Date(str);
}

function parseHtmlDate(dStr, isEnd = false) {
    if (!dStr) return null;
    const p = dStr.split('-');
    return isEnd ? new Date(p[0], p[1] - 1, p[2], 23, 59, 59) : new Date(p[0], p[1] - 1, p[2]);
}

function parseValue(valStr) {
    if (typeof valStr === 'number') return valStr;
    if (!valStr) return null;
    let s = valStr.toString().trim();

    const hasComma = s.includes(',');
    const hasDot = s.includes('.');
    if (hasComma && hasDot) {
        const lastComma = s.lastIndexOf(',');
        const lastDot = s.lastIndexOf('.');
        s = lastComma > lastDot ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '');
    } else if (hasComma) {
        s = s.replace(',', '.');
    }
    const val = parseFloat(s);
    return isNaN(val) ? null : val;
}

// Binary search O(log N) for nearest chronological value
function getValueAtDateBinary(rawData, targetDate) {
    if (rawData.length === 0) return null;
    let low = 0;
    let high = rawData.length - 1;
    let ans = rawData[0].value;

    while (low <= high) {
        let mid = Math.floor((low + high) / 2);
        if (rawData[mid].date <= targetDate) {
            ans = rawData[mid].value;
            low = mid + 1;
        } else {
            high = mid - 1;
        }
    }
    return ans;
}

/* ==========================================================================
   Export Actions: CSV and High-Res PNG
   ========================================================================== */
function exportToCsv() {
    if (!state.chartInstance?.data?.labels?.length) {
        notify("There is no chart data to export.", 'info');
        return;
    }

    downloadCsv(state.chartInstance.data.labels, state.chartInstance.data.datasets,
        `macroseries_export_${new Date().toISOString().split('T')[0]}.csv`);
}

/** CSV with ';' separators and decimal commas (opens directly in Excel with Brazilian/European settings). */
function downloadCsv(labels, datasets, fileName) {
    const headerRow = `Date;` + datasets.map(d => `"${String(d.label).replace(/"/g, '""')}"`).join(";");
    const rows = labels.map((lbl, i) => {
        const cells = [`"${lbl}"`];
        datasets.forEach(d => {
            const v = d.data[i];
            cells.push(v === null || v === undefined ? "" : v.toString().replace('.', ','));
        });
        return cells.join(";");
    });

    const csvContent = [headerRow, ...rows].join("\r\n") + "\r\n";
    const blob = new Blob(["\ufeff" + csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function exportToPng() {
    if (!state.chartInstance) {
        notify("There is no chart to export.", 'info');
        return;
    }

    const canvas = dom.chartCanvas;
    const exportCanvas = document.createElement('canvas');
    exportCanvas.width = canvas.width;
    exportCanvas.height = canvas.height;
    const ctx = exportCanvas.getContext('2d');

    // Solid white background
    ctx.fillStyle = themeColors().surface;   // follows light / dark mode
    ctx.fillRect(0, 0, exportCanvas.width, exportCanvas.height);

    // Draw current chart
    ctx.drawImage(canvas, 0, 0);

    const url = exportCanvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = `macroseries_chart_${new Date().toISOString().split('T')[0]}.png`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}
