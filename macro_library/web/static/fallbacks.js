/* ==========================================================================
   Offline fallbacks for MacroSeries Studio.

   Used only when Chart.js / PapaParse are neither in static/vendor/ (see
   `macro-lib vendor-web`) nor reachable on their CDN, e.g. on a machine
   without internet. They implement just the subset the app uses.
   ========================================================================== */
(function () {
    'use strict';

    /* ------------------------------------------------------------------
       MiniChart: line chart with left/right Y axes (Chart.js-like API:
       new MiniChart(ctx, {type, data: {labels, datasets}, options}),
       .data, .options, .destroy(), .getLabelForValue()).
       ------------------------------------------------------------------ */
    const FONT = '12px -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';

    function niceStep(range, targetTicks) {
        const raw = range / Math.max(1, targetTicks);
        const mag = Math.pow(10, Math.floor(Math.log10(raw)));
        const norm = raw / mag;
        const nice = norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10;
        return nice * mag;
    }

    function axisRange(datasets, fromZero) {
        let min = Infinity, max = -Infinity;
        datasets.forEach(ds => ds.data.forEach(v => {
            if (v !== null && v !== undefined && Number.isFinite(v)) {
                if (v < min) min = v;
                if (v > max) max = v;
            }
        }));
        if (!Number.isFinite(min)) return null;
        if (fromZero) { min = Math.min(min, 0); max = Math.max(max, 0); }
        if (Math.abs(max - min) < 1e-12) { min -= 1; max += 1; }
        return { min, max };
    }

    function buildTicks(range, stepSize) {
        const step = stepSize && stepSize > 0 ? stepSize : niceStep(range.max - range.min, 6);
        const lo = Math.floor(range.min / step) * step;
        const hi = Math.ceil(range.max / step) * step;
        const ticks = [];
        for (let v = lo; v <= hi + step / 2 && ticks.length < 200; v += step) ticks.push(+v.toFixed(10));
        return { min: lo, max: hi, ticks, step };
    }

    function fmt(v, step) {
        const decimals = step >= 1 ? 0 : Math.min(6, Math.ceil(-Math.log10(step)));
        return v.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    }

    class MiniChart {
        constructor(ctx, config) {
            this.ctx = ctx;
            this.canvas = ctx.canvas;
            this.config = config;
            this.data = config.data;
            this.options = config.options || {};
            this.hoverIndex = null;
            this._onResize = () => this.draw();
            this._onMove = (e) => this._hover(e);
            this._onLeave = () => { this.hoverIndex = null; this.draw(); };
            window.addEventListener('resize', this._onResize);
            this.canvas.addEventListener('mousemove', this._onMove);
            this.canvas.addEventListener('mouseleave', this._onLeave);
            this.draw();
        }

        destroy() {
            window.removeEventListener('resize', this._onResize);
            this.canvas.removeEventListener('mousemove', this._onMove);
            this.canvas.removeEventListener('mouseleave', this._onLeave);
            this.ctx.setTransform(1, 0, 0, 1, 0, 0);
            this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        }

        getLabelForValue(v) { return this.data.labels[v]; }

        _hover(e) {
            if (!this.layout) return;
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const { left, width } = this.layout;
            const n = this.data.labels.length;
            if (n === 0 || x < left - 5 || x > left + width + 5) {
                this.hoverIndex = null;
            } else {
                this.hoverIndex = Math.max(0, Math.min(n - 1, Math.round((x - left) / width * (n - 1))));
            }
            this.draw();
        }

        draw() {
            const canvas = this.canvas;
            const parent = canvas.parentElement;
            const W = Math.max(200, parent ? parent.clientWidth : canvas.clientWidth || 600);
            const H = Math.max(160, parent ? parent.clientHeight : canvas.clientHeight || 300);
            const dpr = window.devicePixelRatio || 1;
            canvas.width = Math.round(W * dpr);
            canvas.height = Math.round(H * dpr);
            canvas.style.width = `${W}px`;
            canvas.style.height = `${H}px`;
            const ctx = this.ctx;
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, W, H);
            ctx.font = FONT;
            const theme = window.macrolibThemeColors ? window.macrolibThemeColors()
                : { grid: '#e9edf3', text: '#5b6678', tooltip: 'rgba(15, 23, 42, 0.92)' };

            const labels = this.data.labels || [];
            const datasets = this.data.datasets || [];
            const scales = this.options.scales || {};

            // Legend (top, wrapping)
            let lx = 10, ly = 8;
            const legendItems = datasets.map(ds => {
                const w = 14 + ctx.measureText(ds.label).width + 18;
                if (lx + w > W - 10) { lx = 10; ly += 18; }
                const item = { x: lx, y: ly, ds };
                lx += w;
                return item;
            });
            const legendH = ly + 22;
            legendItems.forEach(({ x, y, ds }) => {
                ctx.fillStyle = ds.borderColor;
                ctx.beginPath();
                ctx.arc(x + 5, y + 6, 4, 0, Math.PI * 2);
                ctx.fill();
                ctx.fillStyle = theme.text;
                ctx.fillText(ds.label, x + 14, y + 10);
            });

            const left = datasets.filter(d => (d.yAxisID || 'y') === 'y');
            const right = datasets.filter(d => d.yAxisID === 'y1');
            const rangeL = axisRange(left.length ? left : datasets, false);
            const rangeR = right.length ? axisRange(right, false) : null;
            if (!rangeL || labels.length === 0) {
                ctx.fillStyle = theme.text;
                ctx.textAlign = 'center';
                ctx.fillText('No data in this period.', W / 2, H / 2);
                ctx.textAlign = 'left';
                return;
            }
            const yStep = scales.y && scales.y.ticks ? scales.y.ticks.stepSize : undefined;
            const tL = buildTicks(rangeL, yStep);
            const tR = rangeR ? buildTicks(rangeR) : null;

            const labelW = (t) => Math.max(...t.ticks.map(v => ctx.measureText(fmt(v, t.step)).width));
            const titleL = scales.y && scales.y.title && scales.y.title.display ? scales.y.title.text : '';
            const titleR = tR && scales.y1 && scales.y1.title && scales.y1.title.display ? scales.y1.title.text : '';
            const padL = 14 + labelW(tL) + (titleL ? 18 : 0);
            const padR = (tR ? 14 + labelW(tR) : 16) + (titleR ? 18 : 0);
            const plot = { left: padL, top: legendH + 6, width: W - padL - padR, height: H - legendH - 6 - 44 };
            this.layout = plot;
            const n = labels.length;
            const xAt = (i) => plot.left + (n <= 1 ? plot.width / 2 : i / (n - 1) * plot.width);
            const yAt = (v, t) => plot.top + plot.height - (v - t.min) / (t.max - t.min) * plot.height;

            // Grid + Y ticks
            ctx.strokeStyle = theme.grid;
            ctx.lineWidth = 1;
            ctx.fillStyle = theme.text;
            ctx.textAlign = 'right';
            tL.ticks.forEach(v => {
                const y = yAt(v, tL);
                ctx.beginPath(); ctx.moveTo(plot.left, y); ctx.lineTo(plot.left + plot.width, y); ctx.stroke();
                ctx.fillText(fmt(v, tL.step), plot.left - 6, y + 4);
            });
            if (tR) {
                ctx.textAlign = 'left';
                tR.ticks.forEach(v => ctx.fillText(fmt(v, tR.step), plot.left + plot.width + 6, yAt(v, tR) + 4));
            }

            // Axis titles (units), rotated along the Y axes
            const drawTitle = (text, x) => {
                ctx.save();
                ctx.translate(x, plot.top + plot.height / 2);
                ctx.rotate(-Math.PI / 2);
                ctx.textAlign = 'center';
                ctx.fillStyle = theme.text;
                ctx.fillText(text, 0, 0);
                ctx.restore();
            };
            if (titleL) drawTitle(titleL, 12);
            if (titleR) drawTitle(titleR, W - 6);

            // X labels: honour autoSkip:false / custom callback, else skip to avoid overlap
            const xTicks = (scales.x && scales.x.ticks) || {};
            const text = (i) => (typeof xTicks.callback === 'function' ? xTicks.callback.call(this, i, i) : labels[i]) || '';
            const maxW = Math.max(...labels.slice(0, 50).map(l => ctx.measureText(String(l)).width)) + 12;
            const every = xTicks.autoSkip === false ? 1 : Math.max(1, Math.ceil(n * maxW / plot.width));
            ctx.textAlign = 'center';
            for (let i = 0; i < n; i += every) {
                const t = text(i);
                if (t) ctx.fillText(t, xAt(i), plot.top + plot.height + 16);
            }

            // Series
            datasets.forEach(ds => {
                const t = ds.yAxisID === 'y1' && tR ? tR : tL;
                const pts = [];
                ds.data.forEach((v, i) => { if (v !== null && v !== undefined && Number.isFinite(v)) pts.push([xAt(i), yAt(v, t)]); });
                if (!pts.length) return;
                if (ds.fill) {
                    ctx.fillStyle = ds.backgroundColor || `${ds.borderColor}22`;
                    ctx.beginPath();
                    ctx.moveTo(pts[0][0], plot.top + plot.height);
                    pts.forEach(([x, y]) => ctx.lineTo(x, y));
                    ctx.lineTo(pts[pts.length - 1][0], plot.top + plot.height);
                    ctx.closePath();
                    ctx.fill();
                }
                ctx.strokeStyle = ds.borderColor;
                ctx.lineWidth = ds.borderWidth || 2;
                ctx.beginPath();
                pts.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
                ctx.stroke();
                if (ds.pointRadius > 0 && pts.length <= 600) {
                    ctx.fillStyle = ds.borderColor;
                    pts.forEach(([x, y]) => { ctx.beginPath(); ctx.arc(x, y, ds.pointRadius, 0, Math.PI * 2); ctx.fill(); });
                }
            });

            // Hover read-out
            if (this.hoverIndex !== null) {
                const i = this.hoverIndex;
                const x = xAt(i);
                ctx.strokeStyle = theme.text;
                ctx.setLineDash([4, 4]);
                ctx.beginPath(); ctx.moveTo(x, plot.top); ctx.lineTo(x, plot.top + plot.height); ctx.stroke();
                ctx.setLineDash([]);
                const lines = [String(labels[i])].concat(datasets.map(ds => {
                    const v = ds.data[i];
                    return `${ds.label}: ${v === null || v === undefined ? '—' : v.toLocaleString('en-US', { maximumFractionDigits: 4 })}`;
                }));
                const boxW = Math.max(...lines.map(l => ctx.measureText(l).width)) + 16;
                const boxH = lines.length * 16 + 10;
                const bx = Math.min(x + 10, W - boxW - 4);
                ctx.fillStyle = theme.tooltip;
                ctx.fillRect(bx, plot.top + 4, boxW, boxH);
                ctx.textAlign = 'left';
                lines.forEach((l, k) => {
                    ctx.fillStyle = k === 0 ? '#ffffff' : (datasets[k - 1].borderColor || '#e2e8f0');
                    ctx.fillText(l, bx + 8, plot.top + 20 + k * 16);
                });
            }

            ctx.fillStyle = theme.text;
            ctx.textAlign = 'right';
            ctx.fillText('Simplified chart (Chart.js unavailable: run "macro-lib vendor-web" once with internet)', W - 8, H - 6);
            ctx.textAlign = 'left';
        }
    }

    /* ------------------------------------------------------------------
       MiniPapa: CSV parsing with header row, ',' ';' tab or '|' delimiter,
       quoted fields. Papa.parse(fileOrText, {header, skipEmptyLines, complete}).
       ------------------------------------------------------------------ */
    function detectDelimiter(text) {
        const firstLine = text.split(/\r?\n/, 1)[0] || '';
        let best = ',', bestCount = -1;
        [',', ';', '\t', '|'].forEach(d => {
            let count = 0, inQ = false;
            for (const ch of firstLine) {
                if (ch === '"') inQ = !inQ;
                else if (ch === d && !inQ) count++;
            }
            if (count > bestCount) { best = d; bestCount = count; }
        });
        return best;
    }

    function parseRows(text, delim) {
        const rows = [];
        let row = [], field = '', inQ = false;
        for (let i = 0; i < text.length; i++) {
            const ch = text[i];
            if (inQ) {
                if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
                else if (ch === '"') inQ = false;
                else field += ch;
            } else if (ch === '"') {
                inQ = true;
            } else if (ch === delim) {
                row.push(field); field = '';
            } else if (ch === '\n' || ch === '\r') {
                if (ch === '\r' && text[i + 1] === '\n') i++;
                row.push(field); rows.push(row); row = []; field = '';
            } else {
                field += ch;
            }
        }
        if (field !== '' || row.length) { row.push(field); rows.push(row); }
        return rows;
    }

    const MiniPapa = {
        parse(input, opts = {}) {
            const run = (raw) => {
                const text = String(raw).replace(/^\ufeff/, '');
                const delimiter = detectDelimiter(text);
                let rows = parseRows(text, delimiter);
                if (opts.skipEmptyLines) rows = rows.filter(r => !(r.length === 1 && r[0].trim() === ''));
                let result;
                if (opts.header) {
                    const fields = (rows.shift() || []).map(f => f.trim());
                    const data = rows.map(r => {
                        const o = {};
                        fields.forEach((f, k) => { o[f] = r[k] !== undefined ? r[k] : ''; });
                        return o;
                    });
                    result = { data, errors: [], meta: { fields, delimiter } };
                } else {
                    result = { data: rows, errors: [], meta: { delimiter } };
                }
                if (typeof opts.complete === 'function') opts.complete(result);
                return result;
            };
            if (typeof input === 'string') return run(input);
            return input.text().then(run);
        }
    };

    window.MacrolibMiniChart = MiniChart;
    window.MacrolibMiniPapa = MiniPapa;
})();
