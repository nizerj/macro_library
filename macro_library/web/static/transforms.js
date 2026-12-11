/* ==========================================================================
   MacrolibTransforms: comparability transformations, unit classification and
   publication-date alignment for the GUI.

   Mirrors the Python library exactly (tests compare both):
     macro_library/indicators/rolling.py   (rebased_100, zscore, yoy_pct,
                                            accum_12m, unit_kind, ...)
     macro_library/timeseries/publication.py (publication dates)
   Points are [{date: Date, value: number}] sorted by date.
   ========================================================================== */
(function () {
    'use strict';

    const TRANSFORMS = ['none', 'rebased_100', 'zscore', 'yoy_pct', 'accum_12m'];
    const LABELS = {
        none: 'Levels (no transformation)',
        rebased_100: 'Rebased (first value = 100)',
        zscore: 'Z-score (standard deviations from the mean)',
        yoy_pct: 'Year-over-year % change',
        accum_12m: '12-month compounded % (for monthly % rates, e.g. inflation)',
        auto: 'Auto: comparable units (per series)'
    };
    const SHORT = { none: 'levels', rebased_100: 'rebased', zscore: 'z-score', yoy_pct: 'YoY %', accum_12m: '12m comp. %' };
    const YOY_BASE_TOLERANCE_DAYS = 92;
    const ACCUM_START_TOLERANCE_DAYS = 31;

    // ---- calendar helpers (integer day numbers: immune to time zones / DST)
    const dayNumber = (d) => Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000);
    const fromDayNumber = (n) => { const u = new Date(n * 86400000); return new Date(u.getUTCFullYear(), u.getUTCMonth(), u.getUTCDate()); };
    const daysInMonth = (y, m) => new Date(Date.UTC(y, m + 1, 0)).getUTCDate();

    /** Same date one year earlier; Feb 29 -> Feb 28 (like pandas DateOffset(years=1)). */
    function oneYearBeforeDay(d) {
        const y = d.getFullYear() - 1, m = d.getMonth();
        return Math.round(Date.UTC(y, m, Math.min(d.getDate(), daysInMonth(y, m))) / 86400000);
    }

    // last index with days[i] <= x, or -1
    function lastAtOrBefore(days, x) {
        let lo = 0, hi = days.length - 1, ans = -1;
        while (lo <= hi) { const mid = (lo + hi) >> 1; if (days[mid] <= x) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
        return ans;
    }

    // ---- transformations ------------------------------------------------
    /** % change vs the last observation on/before one year earlier (within 92 days). */
    function yoyPct(points) {
        const days = points.map(p => dayNumber(p.date));
        return points.map((p, i) => {
            const target = oneYearBeforeDay(p.date);
            const j = lastAtOrBefore(days, target);
            if (j < 0 || target - days[j] > YOY_BASE_TOLERANCE_DAYS) return { date: p.date, value: null };
            const base = points[j].value;
            if (base === 0 || base === null) return { date: p.date, value: null };
            return { date: p.date, value: (p.value - base) / Math.abs(base) * 100 };
        });
    }

    /** Compounded % of a % rate series over (t - 1 year, t]; needs the series to start by then. */
    function accum12m(points) {
        const n = points.length;
        const days = points.map(p => dayNumber(p.date));
        const cum = new Float64Array(n + 1), bad = new Int32Array(n + 1);
        points.forEach((p, i) => {
            const x = p.value / 100;
            const ok = x > -1 && Number.isFinite(x);
            cum[i + 1] = cum[i] + (ok ? Math.log1p(x) : 0);
            bad[i + 1] = bad[i] + (ok ? 0 : 1);
        });
        return points.map((p, i) => {
            const target = oneYearBeforeDay(p.date);
            const lo = lastAtOrBefore(days, target) + 1;         // first observation inside the window
            const covered = n > 0 && days[0] <= target + ACCUM_START_TOLERANCE_DAYS;
            if (!covered || bad[i + 1] - bad[lo] !== 0) return { date: p.date, value: null };
            return { date: p.date, value: Math.expm1(cum[i + 1] - cum[lo]) * 100 };
        });
    }

    /** values: array (nulls allowed). 100 * x / first non-zero value. */
    function rebased100(values) {
        const first = values.find(v => v !== null && v !== undefined && v !== 0);
        if (first === undefined) return values.map(() => null);
        return values.map(v => (v === null || v === undefined ? null : v / first * 100));
    }

    /** values: array (nulls allowed). (x - mean) / sample std. */
    function zscore(values) {
        const xs = values.filter(v => v !== null && v !== undefined && Number.isFinite(v));
        if (xs.length < 2) return values.map(() => null);
        const mean = xs.reduce((a, b) => a + b, 0) / xs.length;
        const sd = Math.sqrt(xs.reduce((a, b) => a + (b - mean) * (b - mean), 0) / (xs.length - 1));
        if (!(sd > 0)) return values.map(() => null);
        return values.map(v => (v === null || v === undefined ? null : (v - mean) / sd));
    }

    // ---- units -----------------------------------------------------------
    function unitKind(unit) {
        const u = String(unit || '').trim().toLowerCase();
        if (!u) return 'unknown';
        if (u.includes('monthly') || u.includes('a.m.') || u.includes('m/m')) return 'rate_monthly';
        if (u.includes('daily') || u.includes('a.d.')) return 'rate_daily';
        if (u.includes('a.a.') || u.includes('12m') || u.includes('yoy') || u.includes('annual')) return 'rate_annual';
        if (u.startsWith('%') || u.includes('percentage point') || u.includes('bps') || u.includes('basis point')) return 'pct_level';
        return 'level';
    }

    function suggestTransform(unit) {
        const kind = unitKind(unit);
        if (kind === 'rate_monthly' || kind === 'rate_daily') return 'accum_12m';
        if (kind === 'level') return 'yoy_pct';
        return 'none';
    }

    function unitFamily(unit, method = 'none') {
        if (method === 'zscore') return 'zscore';
        if (method === 'rebased_100') return 'rebased';
        if (method === 'yoy_pct' || method === 'accum_12m') return 'annual_pct';
        const kind = unitKind(unit);
        if (kind === 'rate_annual') return 'annual_pct';
        if (kind === 'level') return `level:${String(unit || '').trim().toLowerCase()}`;
        return kind;
    }

    function transformedUnit(unit, method) {
        return ({ rebased_100: 'Index (first = 100)', zscore: 'Z-score', yoy_pct: '% YoY', accum_12m: '% 12m compounded' })[method] || unit || '';
    }

    function transformWarning(unit, method, name = '') {
        const kind = unitKind(unit);
        const label = name ? `${name} ` : '';
        if (method === 'accum_12m' && ['rate_annual', 'pct_level', 'level'].includes(kind)) {
            return `${label}(${unit}): 12-month compounding is meant for monthly/daily % rates ` +
                   '(e.g. monthly inflation); the result is not meaningful for this unit.';
        }
        if (method === 'yoy_pct' && ['rate_monthly', 'rate_daily', 'rate_annual', 'pct_level'].includes(kind)) {
            return `${label}(${unit}): the YoY % change of a percentage is rarely meaningful; ` +
                   'use 12-month compounded for monthly % rates or keep annual rates as levels.';
        }
        return null;
    }

    // ---- publication dates (look-ahead prevention) -------------------------
    /** 'D' | 'M' | 'Q' | null from the median spacing of the observations. */
    function inferFrequency(points) {
        if (points.length < 3) return null;
        const gaps = [];
        for (let i = 1; i < Math.min(points.length, 200); i++) gaps.push(dayNumber(points[i].date) - dayNumber(points[i - 1].date));
        gaps.sort((a, b) => a - b);
        const med = gaps[gaps.length >> 1];
        if (med <= 7) return 'D';
        if (med >= 25 && med <= 35) return 'M';
        if (med >= 80 && med <= 100) return 'Q';
        return null;
    }

    function periodEndDay(d, freq) {
        const y = d.getFullYear();
        const m = freq === 'Q' ? Math.floor(d.getMonth() / 3) * 3 + 2 : d.getMonth();
        return Math.round(Date.UTC(y, m, daysInMonth(y, m)) / 86400000);
    }

    const weekday = (dn) => new Date(dn * 86400000).getUTCDay();   // 0 = Sunday

    /** numpy.busday_offset(day, n, roll='forward') with a Mon-Fri week. */
    function businessDayOffset(dn, n) {
        while (weekday(dn) === 0 || weekday(dn) === 6) dn++;
        let left = n;
        while (left > 0) { dn++; if (weekday(dn) !== 0 && weekday(dn) !== 6) left--; }
        return dn;
    }

    /** Date an observation becomes known: end of its month/quarter + lag business days. */
    function publicationDate(date, freq, lagBd) {
        return fromDayNumber(businessDayOffset(periodEndDay(date, freq), lagBd || 0));
    }

    /** Move monthly/quarterly points to their publication dates (daily / unknown: unchanged). */
    function toPublicationDates(points, freq, lagBd) {
        if (freq !== 'M' && freq !== 'Q') return points;
        const out = new Map();
        points.forEach(p => {
            const d = publicationDate(p.date, freq, lagBd);
            out.set(dayNumber(d), { date: d, value: p.value, originalDate: p.originalDate });
        });
        return [...out.keys()].sort((a, b) => a - b).map(k => out.get(k));
    }

    window.MacrolibTransforms = {
        TRANSFORMS, LABELS, SHORT, yoyPct, accum12m, rebased100, zscore,
        unitKind, suggestTransform, unitFamily, transformedUnit, transformWarning,
        inferFrequency, publicationDate, toPublicationDates, dayNumber
    };
})();
