/**
 * Accessible Label Detail Modal with Zoom, Structured Wine Metadata, OCR Text, and Related Labels.
 */
import { getImageUrl } from './config.js?v=4';
import { t } from './i18n.js?v=4';
import { store } from './store.js?v=4';

let activeList = [];
let activeId = null;
let zoomLevel = 1;
let lastFocused = null;
let onNavigateToMap = null;

export function initModal(mapHandler) {
  onNavigateToMap = mapHandler;
  const backdrop = document.getElementById('label-modal');

  document.getElementById('modal-close')?.addEventListener('click', closeLabelModal);
  document.getElementById('modal-prev')?.addEventListener('click', () => stepModal(-1));
  document.getElementById('modal-next')?.addEventListener('click', () => stepModal(1));

  document.getElementById('zoom-in-btn')?.addEventListener('click', () => setZoom(zoomLevel + 0.4));
  document.getElementById('zoom-out-btn')?.addEventListener('click', () => setZoom(zoomLevel - 0.4));
  document.getElementById('zoom-reset-btn')?.addEventListener('click', () => setZoom(1));
  document.getElementById('modal-img')?.addEventListener('click', () => {
    setZoom(zoomLevel > 1.05 ? 1 : 2.0);
  });

  backdrop?.addEventListener('click', (e) => {
    if (e.target === backdrop) closeLabelModal();
  });

  document.addEventListener('keydown', (e) => {
    if (backdrop?.hidden) return;
    if (e.key === 'Escape') closeLabelModal();
    else if (e.key === 'ArrowLeft') stepModal(-1);
    else if (e.key === 'ArrowRight') stepModal(1);
  });
}

function setZoom(val) {
  zoomLevel = Math.max(1, Math.min(3.5, val));
  const img = document.getElementById('modal-img');
  if (img) {
    img.style.transform = `scale(${zoomLevel})`;
    img.style.cursor = zoomLevel > 1 ? 'zoom-out' : 'zoom-in';
  }
}

export function openLabelModal(id, listContext = null) {
  const item = store.byId.get(id);
  if (!item) return;

  if (!activeId) {
    lastFocused = document.activeElement;
  }

  activeId = id;
  if (Array.isArray(listContext) && listContext.length) {
    activeList = listContext;
  } else if (!activeList.length) {
    activeList = store.items;
  }

  store.setState({ modalId: id }, 'modal');
  renderModalContent(item);

  const backdrop = document.getElementById('label-modal');
  backdrop.hidden = false;
  document.body.style.overflow = 'hidden';
  document.getElementById('modal-close')?.focus();
}

export function closeLabelModal() {
  const backdrop = document.getElementById('label-modal');
  if (!backdrop || backdrop.hidden) return;
  backdrop.hidden = true;
  document.body.style.overflow = '';
  activeId = null;
  store.setState({ modalId: null }, 'modal');
  if (lastFocused && typeof lastFocused.focus === 'function') {
    lastFocused.focus();
  }
}

function stepModal(delta) {
  if (!activeList.length || !activeId) return;
  const idx = activeList.findIndex((it) => it.id === activeId);
  if (idx < 0) return;
  const nextIdx = (idx + delta + activeList.length) % activeList.length;
  openLabelModal(activeList[nextIdx].id, activeList);
}

export function refreshModalIfOpen() {
  if (!activeId) return;
  const item = store.byId.get(activeId);
  if (item) renderModalContent(item);
}

function renderModalContent(item) {
  const lang = store.state.lang;
  setZoom(1);

  const img = document.getElementById('modal-img');
  const titleText = item.p || item.cv || item.ap || item.f;
  img.src = getImageUrl(item.id);
  img.alt = titleText;

  document.getElementById('modal-title').textContent = titleText;
  document.getElementById('modal-subtitle').textContent = [item.cv, item.ap, item.v]
    .filter(Boolean)
    .join(' · ');

  // Badges
  const badges = [];
  if (item.v) badges.push(`<span class="pill" style="background:var(--accent);color:#fff">${item.v}</span>`);
  if (item.st && item.st !== 'unknown') {
    badges.push(`<span class="pill pill-style-${esc(item.st)}">${esc(t(lang, `styles.${item.st}`))}</span>`);
  }
  for (const c of item.cl || []) {
    badges.push(`<span class="pill">${esc(c)}</span>`);
  }
  document.getElementById('modal-badges').innerHTML = badges.join('');

  // Structured metadata rows
  const rows = [
    ['modalProducer', item.p],
    ['modalCuvee', item.cv],
    ['modalVintage', item.v],
    ['modalAppellation', item.ap],
    ['modalClassification', (item.cl || []).join(', ')],
    ['modalStyle', item.st && item.st !== 'unknown' ? t(lang, `styles.${item.st}`) : ''],
    ['modalGrapes', (item.gr || []).join(', ')],
    ['modalAbv', item.abv],
    ['modalVolume', item.vol],
    ['modalCommune', item.co],
    ['modalBottling', item.bt],
    ['modalAwards', (item.aw || []).join(', ')],
    ['modalNote', item.nt],
    ['modalScanDate', item.dt],
    ['modalArchivePath', item.f],
  ];

  const metaGrid = document.getElementById('modal-meta-grid');
  metaGrid.innerHTML = rows
    .filter(([, val]) => val !== undefined && val !== null && String(val).trim() !== '')
    .map(
      ([labelKey, val]) => `
      <div class="meta-item">
        <dt>${esc(t(lang, labelKey))}</dt>
        <dd>${esc(val)}</dd>
      </div>
    `
    )
    .join('');

  // Actions
  document.getElementById('modal-map-btn').onclick = () => {
    closeLabelModal();
    if (onNavigateToMap) onNavigateToMap(item.f);
  };

  document.getElementById('modal-folder-btn').onclick = () => {
    closeLabelModal();
    store.setState({
      view: 'gallery',
      mode: 'folders',
      regionId: item.f,
      query: '',
      style: '',
      decade: '',
      grape: '',
      classification: '',
      bottling: '',
      awardsOnly: false,
    });
  };

  const copyBtn = document.getElementById('modal-copy-btn');
  copyBtn.textContent = t(lang, 'modalCopyLink');
  copyBtn.onclick = () => {
    navigator.clipboard?.writeText(window.location.href).then(() => {
      copyBtn.textContent = t(lang, 'modalCopied');
      setTimeout(() => {
        copyBtn.textContent = t(lang, 'modalCopyLink');
      }, 1500);
    });
  };

  // OCR text
  const ocrText = store.getOcrText(item.id);
  document.getElementById('modal-ocr-text').textContent =
    ocrText || (store.ocrReady ? t(lang, 'modalOcrEmpty') : t(lang, 'searchLoadingOcr'));

  // Related labels (same folder first, then same appellation)
  const related = [];
  for (const cand of store.items) {
    if (cand.id === item.id) continue;
    if (cand.f === item.f || (item.ap && cand.ap === item.ap)) {
      related.push(cand);
      if (related.length >= 4) break;
    }
  }
  const relWrap = document.getElementById('modal-related-wrap');
  const relList = document.getElementById('modal-related-list');
  if (related.length) {
    relWrap.hidden = false;
    relList.innerHTML = related
      .map(
        (r) => `
      <button type="button" class="related-thumb" data-rid="${esc(r.id)}" title="${esc(r.p || r.ap)}">
        <img src="${getImageUrl(r.id)}" alt="${esc(r.p || r.ap)}" loading="lazy" />
      </button>
    `
      )
      .join('');
    relList.querySelectorAll('.related-thumb').forEach((btn) => {
      btn.addEventListener('click', () => openLabelModal(btn.dataset.rid, activeList));
    });
  } else {
    relWrap.hidden = true;
  }
}

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
