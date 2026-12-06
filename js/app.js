/**
 * Application entry point: coordinates views, i18n, theme, search, and deep links.
 */
import { t } from './i18n.js?v=4';
import { store } from './store.js?v=4';
import { initGallery, renderGallery } from './gallery.js?v=4';
import { initMap, focusRegionOnMap, updateMapTheme } from './map.js?v=4';
import { initModal, openLabelModal, refreshModalIfOpen } from './modal.js?v=4';
import { renderInsights } from './insights.js?v=4';

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  updateMapTheme();
}

function applyTranslations(lang) {
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.getAttribute('data-i18n');
    const txt = t(lang, key);
    if (txt && txt !== key) el.textContent = txt;
  });

  const searchInput = document.getElementById('global-search');
  if (searchInput) {
    searchInput.placeholder = t(lang, 'searchPlaceholder');
  }

  const ocrPill = document.getElementById('ocr-status-pill');
  if (ocrPill) {
    ocrPill.textContent = store.ocrReady ? t(lang, 'searchReadyOcr') : t(lang, 'searchLoadingOcr');
  }

  document.querySelectorAll('.lang-btn').forEach((btn) => {
    btn.classList.toggle('is-active', btn.dataset.lang === lang);
  });
}

function switchView(view) {
  const views = ['gallery', 'map', 'atlas'];
  const active = views.includes(view) ? view : 'gallery';

  for (const v of views) {
    const sec = document.getElementById(`view-${v}`);
    if (sec) {
      sec.hidden = v !== active;
      sec.classList.toggle('is-active', v === active);
    }
  }

  document.querySelectorAll('.nav-tab').forEach((tab) => {
    tab.classList.toggle('is-active', tab.dataset.view === active);
  });

  const hero = document.getElementById('hero-banner');
  if (hero) {
    hero.hidden = active === 'map';
  }

  if (active === 'map') {
    initMap();
  } else if (active === 'atlas') {
    renderInsights();
  }
}

function openMapAtRegion(regionId) {
  store.setState({ view: 'map' });
  setTimeout(() => focusRegionOnMap(regionId || 'Europe/France'), 50);
}

async function boot() {
  // Restore saved theme
  const savedTheme = localStorage.getItem('labels_theme');
  if (savedTheme === 'dark' || savedTheme === 'light') {
    store.state.theme = savedTheme;
  }
  applyTheme(store.state.theme);

  // Navigation tabs
  document.querySelectorAll('.nav-tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      store.setState({ view: tab.dataset.view });
    });
  });

  document.getElementById('brand-home')?.addEventListener('click', (e) => {
    e.preventDefault();
    store.setState({ view: 'gallery', mode: 'folders', regionId: 'Monde' });
  });

  // Language switch
  document.querySelectorAll('.lang-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      store.setState({ lang: btn.dataset.lang });
    });
  });

  // Theme switch
  document.getElementById('theme-toggle')?.addEventListener('click', () => {
    const next = store.state.theme === 'dark' ? 'light' : 'dark';
    localStorage.setItem('labels_theme', next);
    store.setState({ theme: next });
    applyTheme(next);
  });

  // Global search (debounced)
  const searchInput = document.getElementById('global-search');
  const clearBtn = document.getElementById('search-clear');
  let searchTimer = null;

  searchInput?.addEventListener('input', (e) => {
    const val = e.target.value;
    if (clearBtn) clearBtn.hidden = !val;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      const patch = { query: val };
      if (store.state.view !== 'gallery') patch.view = 'gallery';
      store.setState(patch);
    }, 160);
  });

  clearBtn?.addEventListener('click', () => {
    if (searchInput) searchInput.value = '';
    clearBtn.hidden = true;
    store.setState({ query: '' });
  });

  // Surprise Me
  document.getElementById('surprise-btn')?.addEventListener('click', () => {
    if (!store.items.length) return;
    const pool = store.getFilteredItems();
    const list = pool.length ? pool : store.items;
    const pick = list[Math.floor(Math.random() * list.length)];
    openLabelModal(pick.id, list);
  });

  initModal(openMapAtRegion);

  store.subscribe((state, reason) => {
    applyTranslations(state.lang);
    switchView(state.view);

    if (searchInput && searchInput.value !== state.query) {
      searchInput.value = state.query;
      if (clearBtn) clearBtn.hidden = !state.query;
    }

    if (reason === 'ready') {
      initGallery(openMapAtRegion);
      renderInsights();
      if (state.modalId) {
        openLabelModal(state.modalId, store.getFilteredItems());
      }
      return;
    }

    if (reason === 'ocrReady') {
      refreshModalIfOpen();
      if (state.query) renderGallery(openMapAtRegion);
      return;
    }

    if (reason !== 'modal') {
      renderGallery(openMapAtRegion);
      if (state.view === 'atlas') renderInsights();
      refreshModalIfOpen();
    }
  });

  await store.init();
}

boot().catch((err) => {
  console.error(err);
  const el = document.getElementById('live-count-status');
  if (el) el.textContent = 'Error loading archive data.';
});
