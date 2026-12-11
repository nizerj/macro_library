/* ==========================================================================
   MacroSeries Studio - interface helpers (no data logic here):
   dark / light theme, collapsible side menu + icon rail, collapsible
   sections, notifications (window.notify), keyboard shortcuts, full-screen
   chart. Preferences are remembered in localStorage.
   ========================================================================== */
(function () {
    'use strict';

    const root = document.documentElement;
    const THEME_KEY = 'macrolib.theme';
    const SIDEBAR_KEY = 'macrolib.sidebarCollapsed';
    const CARDS_KEY = 'macrolib.collapsedCards';
    const store = {
        get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
        set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
    };
    const $ = (id) => document.getElementById(id);
    const narrowQuery = window.matchMedia ? window.matchMedia('(max-width: 900px)') : { matches: false, addEventListener() {} };

    /* ------------------------------------------------------------------
       Notifications: non-blocking replacement for alert()
       ------------------------------------------------------------------ */
    function notify(message, type = 'info', options = {}) {
        const container = $('toastContainer');
        if (!container) { console.log(`[${type}] ${message}`); return null; }
        const el = document.createElement('div');
        el.className = `toast toast-${type}`;
        el.setAttribute('role', type === 'error' ? 'alert' : 'status');
        el.innerHTML = '<div class="toast-message"></div><button class="toast-close" type="button" aria-label="Dismiss">&times;</button>';
        el.querySelector('.toast-message').textContent = String(message);
        const close = () => {
            if (!el.isConnected) return;
            el.classList.add('leaving');
            setTimeout(() => el.remove(), 200);
        };
        el.querySelector('.toast-close').addEventListener('click', close);
        container.appendChild(el);
        while (container.children.length > 4) container.firstChild.remove();
        const ms = options.timeout !== undefined ? options.timeout
            : ({ error: 12000, warning: 9000, success: 5000 }[type] || 6000);
        if (ms > 0) setTimeout(close, ms);
        return el;
    }
    window.notify = notify;

    /* ------------------------------------------------------------------
       Theme
       ------------------------------------------------------------------ */
    function setTheme(theme, persist) {
        root.setAttribute('data-theme', theme);
        if (persist) store.set(THEME_KEY, theme);
        window.dispatchEvent(new CustomEvent('macrolib:themechange', { detail: theme }));
    }

    /** Chart colours of the current theme (read from the CSS tokens). */
    window.macrolibThemeColors = function () {
        const cs = getComputedStyle(root);
        const v = (name, fallback) => (cs.getPropertyValue(name).trim() || fallback);
        return {
            grid: v('--chart-grid', '#e9edf3'),
            text: v('--chart-text', '#5b6678'),
            tooltip: v('--chart-tooltip', 'rgba(15, 23, 42, 0.92)'),
            surface: v('--surface', '#ffffff'),
            dark: root.getAttribute('data-theme') === 'dark'
        };
    };

    $('btnTheme').addEventListener('click', () => {
        setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
    });
    if (window.matchMedia) {
        // follow the system setting until the user picks a theme
        window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
            if (!store.get(THEME_KEY)) setTheme(e.matches ? 'dark' : 'light', false);
        });
    }

    /* ------------------------------------------------------------------
       Side menu (collapsible; drawer on narrow screens)
       ------------------------------------------------------------------ */
    function isCollapsed() { return root.classList.contains('sidebar-collapsed'); }

    function setSidebar(collapsed, persist = true) {
        root.classList.toggle('sidebar-collapsed', collapsed);
        $('btnToggleSidebar').setAttribute('aria-expanded', String(!collapsed));
        if (persist && !narrowQuery.matches) store.set(SIDEBAR_KEY, collapsed ? '1' : '0');
        // charts resize with their container; the simplified chart listens to window resize
        setTimeout(() => window.dispatchEvent(new Event('resize')), 240);
    }
    window.macrolibToggleSidebar = () => setSidebar(!isCollapsed());

    $('btnToggleSidebar').addEventListener('click', () => setSidebar(!isCollapsed()));
    $('sidebarBackdrop').addEventListener('click', () => setSidebar(true, false));
    if (narrowQuery.matches) setSidebar(true, false);          // drawer starts closed on phones
    narrowQuery.addEventListener('change', (e) => {
        setSidebar(e.matches ? true : store.get(SIDEBAR_KEY) === '1', false);
    });
    $('btnToggleSidebar').setAttribute('aria-expanded', String(!isCollapsed()));

    /* ------------------------------------------------------------------
       Collapsible sections
       ------------------------------------------------------------------ */
    let collapsedCards = new Set();
    try { collapsedCards = new Set(JSON.parse(store.get(CARDS_KEY) || '[]')); } catch (e) { /* ignore */ }

    function setCardCollapsed(card, collapsed, persist = true) {
        card.classList.toggle('collapsed', collapsed);
        const toggle = card.querySelector('.card-toggle');
        if (toggle) toggle.setAttribute('aria-expanded', String(!collapsed));
        if (persist && card.id) {
            if (collapsed) collapsedCards.add(card.id); else collapsedCards.delete(card.id);
            store.set(CARDS_KEY, JSON.stringify([...collapsedCards]));
        }
        if (!collapsed) setTimeout(() => window.dispatchEvent(new Event('resize')), 50);
    }

    document.querySelectorAll('.card.collapsible').forEach(card => {
        if (collapsedCards.has(card.id)) setCardCollapsed(card, true, false);
        const toggle = card.querySelector('.card-toggle');
        if (toggle) toggle.addEventListener('click', () => setCardCollapsed(card, !card.classList.contains('collapsed')));
    });

    /** Show a side-menu section: open the menu, expand the section, scroll to it. */
    function openCard(id, focusSelector) {
        const card = $(id);
        if (!card) return;
        if (isCollapsed()) setSidebar(false, !narrowQuery.matches);
        setCardCollapsed(card, false);
        setTimeout(() => {
            card.scrollIntoView({ behavior: 'smooth', block: 'start' });
            if (focusSelector) {
                const el = card.querySelector(focusSelector);
                if (el) el.focus({ preventScroll: true });
            }
        }, isCollapsed() ? 0 : 60);
    }
    window.macrolibOpenCard = openCard;

    /* ------------------------------------------------------------------
       Icon rail (visible when the side menu is collapsed)
       ------------------------------------------------------------------ */
    const rail = $('sidebarRail');
    const badgeSources = { catalogCard: 'catalogSelectedCount', seriesManagerCard: 'seriesCount' };
    const railButtons = [];
    document.querySelectorAll('#sidebar .card.collapsible').forEach(card => {
        const icon = card.querySelector('.card-icon');
        const title = (card.querySelector('.card-toggle h3') || {}).textContent || card.id;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'rail-btn';
        btn.title = title;
        btn.setAttribute('aria-label', title);
        if (icon) btn.appendChild(icon.cloneNode(true));
        const badge = document.createElement('span');
        badge.className = 'rail-badge';
        btn.appendChild(badge);
        btn.addEventListener('click', () => openCard(card.id));
        rail.appendChild(btn);
        railButtons.push({ btn, card, badge, source: badgeSources[card.id] ? $(badgeSources[card.id]) : null });
    });

    function refreshRail() {
        railButtons.forEach(({ btn, card, badge, source }) => {
            btn.disabled = card.style.display === 'none';
            const count = source ? source.textContent.trim() : '';
            badge.textContent = count && count !== '0' ? count : '';
        });
    }
    const observer = new MutationObserver(refreshRail);
    railButtons.forEach(({ card, source }) => {
        observer.observe(card, { attributes: true, attributeFilter: ['style'] });
        if (source) observer.observe(source, { childList: true, characterData: true, subtree: true });
    });
    refreshRail();

    /* ------------------------------------------------------------------
       Full-screen chart, empty-state shortcuts
       ------------------------------------------------------------------ */
    const chartCard = $('chartCard');
    const fsButton = $('btnFullscreen');
    if (!chartCard.requestFullscreen) {
        fsButton.style.display = 'none';
    } else {
        fsButton.addEventListener('click', () => {
            if (document.fullscreenElement) document.exitFullscreen();
            else chartCard.requestFullscreen().catch(() => notify('Full screen is not available here.', 'warning'));
        });
        document.addEventListener('fullscreenchange', () => setTimeout(() => window.dispatchEvent(new Event('resize')), 60));
    }
    $('btnEmptySearch').addEventListener('click', () => openCard('catalogCard', '#catalogSearch'));
    $('btnEmptyBacklog').addEventListener('click', () => {
        openCard('backlogCard');
        $('backlogFileInput').click();
    });
    $('dropZone').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('csvFileInput').click(); }
    });

    /* ------------------------------------------------------------------
       Keyboard shortcuts:  /  search the catalog,  [  toggle the side menu
       ------------------------------------------------------------------ */
    document.addEventListener('keydown', (e) => {
        const t = e.target;
        const typing = t && (t.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName));
        if (e.key === 'Escape' && typing) { t.blur(); return; }
        if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.key === '/') {
            e.preventDefault();
            openCard('catalogCard', '#catalogSearch');
        } else if (e.key === '[') {
            e.preventDefault();
            setSidebar(!isCollapsed());
        }
    });
})();
