/**
 * Region Folder Explorer + Faceted Label Grid with incremental chunked rendering.
 */
import { CONFIG, getImageUrl } from './config.js?v=4';
import { t } from './i18n.js?v=4';
import { store } from './store.js?v=4';
import { openLabelModal } from './modal.js?v=4';
import { focusRegionOnMap } from './map.js?v=4';

let currentRendered = 0;
let currentFiltered = [];

export function initGallery(onOpenMap) {
  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      store.setState({ mode: btn.dataset.mode });
    });
  });

  document.getElementById('load-more-btn')?.addEventListener('click', () => {
    appendLabelChunk();
  });

  document.getElementById('empty-reset-btn')?.addEventListener('click', () => {
    resetAllFilters();
  });

  document.getElementById('reset-filters-btn')?.addEventListener('click', () => {
    resetAllFilters();
  });

  const bindSelect = (id, key) => {
    document.getElementById(id)?.addEventListener('change', (e) => {
      store.setState({ [key]: e.target.value });
    });
  };
  bindSelect('filter-region', 'regionId');
  bindSelect('filter-style', 'style');
  bindSelect('filter-decade', 'decade');
  bindSelect('filter-grape', 'grape');
  bindSelect('filter-class', 'classification');
  bindSelect('filter-bottling', 'bottling');
  bindSelect('sort-select', 'sort');

  document.getElementById('filter-awards')?.addEventListener('change', (e) => {
    store.setState({ awardsOnly: e.target.checked });
  });

  renderGallery(onOpenMap);
}

export function resetAllFilters() {
  store.setState({
    regionId: 'Monde',
    query: '',
    style: '',
    decade: '',
    grape: '',
    classification: '',
    bottling: '',
    awardsOnly: false,
    sort: 'region',
  });
}

export function populateFilterOptions() {
  if (!store.taxonomy || !store.stats) return;
  const lang = store.state.lang;

  // Region dropdown: Monde + Continents + Countries + Top-level French Regions
  const regionSel = document.getElementById('filter-region');
  if (regionSel) {
    const opts = [`<option value="Monde">${t(lang, 'filterAllRegions')}</option>`];
    const root = store.getNode('Monde');
    for (const cid of root?.children || []) {
      const c = store.getNode(cid);
      if (!c) continue;
      opts.push(`<option value="${esc(c.id)}">${esc(store.getNodeName(c))} (${c.count})</option>`);
      for (const coId of c.children || []) {
        const co = store.getNode(coId);
        if (!co) continue;
        opts.push(`<option value="${esc(co.id)}">&nbsp;&nbsp;${esc(store.getNodeName(co))} (${co.count})</option>`);
        if (co.id === 'Europe/France') {
          for (const regId of co.children || []) {
            const reg = store.getNode(regId);
            if (!reg) continue;
            opts.push(
              `<option value="${esc(reg.id)}">&nbsp;&nbsp;&nbsp;&nbsp;${esc(store.getNodeName(reg))} (${reg.count})</option>`
            );
          }
        }
      }
    }
    regionSel.innerHTML = opts.join('');
    if (![...regionSel.options].some((o) => o.value === store.state.regionId)) {
      const curNode = store.getNode(store.state.regionId);
      if (curNode) {
        const extra = document.createElement('option');
        extra.value = curNode.id;
        extra.textContent = `${store.getNodeName(curNode)} (${curNode.count})`;
        regionSel.appendChild(extra);
      }
    }
    regionSel.value = store.state.regionId;
  }

  const styleSel = document.getElementById('filter-style');
  if (styleSel) {
    const styleKeys = ['red', 'white', 'rose', 'sparkling', 'sweet', 'fortified', 'spirit', 'cider'];
    styleSel.innerHTML =
      `<option value="">${t(lang, 'allOption')}</option>` +
      styleKeys.map((k) => `<option value="${k}">${esc(t(lang, `styles.${k}`))}</option>`).join('');
    styleSel.value = store.state.style;
  }

  const decSel = document.getElementById('filter-decade');
  if (decSel) {
    const decKeys = ['pre1970', '1970s', '1980s', '1990s', '2000s', '2010s', 'nv'];
    decSel.innerHTML =
      `<option value="">${t(lang, 'allOption')}</option>` +
      decKeys.map((k) => `<option value="${k}">${esc(t(lang, `decades.${k}`))}</option>`).join('');
    decSel.value = store.state.decade;
  }

  const fillFacet = (id, list, current) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML =
      `<option value="">${t(lang, 'allOption')}</option>` +
      (list || []).map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
    el.value = current;
  };

  fillFacet('filter-grape', store.stats.facets?.grapes, store.state.grape);
  fillFacet('filter-class', store.stats.facets?.classifications, store.state.classification);
  fillFacet('filter-bottling', store.stats.facets?.bottlings, store.state.bottling);

  const sortSel = document.getElementById('sort-select');
  if (sortSel) {
    sortSel.innerHTML = `
      <option value="region">${esc(t(lang, 'sortRegion'))}</option>
      <option value="vintage-asc">${esc(t(lang, 'sortVintageAsc'))}</option>
      <option value="vintage-desc">${esc(t(lang, 'sortVintageDesc'))}</option>
      <option value="producer">${esc(t(lang, 'sortProducer'))}</option>
      <option value="random">${esc(t(lang, 'sortRandom'))}</option>
    `;
    sortSel.value = store.state.sort;
  }

  const awEl = document.getElementById('filter-awards');
  if (awEl) awEl.checked = store.state.awardsOnly;
}

export function renderGallery(onOpenMap) {
  if (!store.taxonomy) return;
  const s = store.state;
  const lang = s.lang;

  populateFilterOptions();

  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.classList.toggle('is-active', btn.dataset.mode === s.mode);
  });

  currentFiltered = store.getFilteredItems();
  const countEl = document.getElementById('live-count-status');
  if (countEl) {
    countEl.textContent = `${t(lang, 'showingCount', { n: currentFiltered.length.toLocaleString() })} ${t(
      lang,
      'ofTotal',
      { total: store.items.length.toLocaleString() }
    )}`;
  }

  renderActiveChips();

  const folderBrowser = document.getElementById('folder-browser');
  const showFolders = s.mode === 'folders' && !store.hasActiveFacetOrSearch();

  let displayItems = currentFiltered;
  if (showFolders) {
    folderBrowser.hidden = false;
    displayItems = renderFolderBrowser(onOpenMap);
  } else {
    folderBrowser.hidden = true;
  }

  currentRendered = 0;
  currentFiltered = displayItems;
  const grid = document.getElementById('labels-grid');
  grid.innerHTML = '';

  const emptyEl = document.getElementById('empty-state');
  if (showFolders) {
    emptyEl.hidden = true;
  } else {
    emptyEl.hidden = displayItems.length > 0;
  }

  appendLabelChunk();
}

function renderFolderBrowser(onOpenMap) {
  const s = store.state;
  const lang = s.lang;
  const node = store.getNode(s.regionId) || store.getNode('Monde');

  // Breadcrumbs
  const crumbsEl = document.getElementById('breadcrumbs');
  const chain = [];
  let cur = node;
  while (cur) {
    chain.unshift(cur);
    cur = cur.parentId ? store.getNode(cur.parentId) : null;
  }
  crumbsEl.innerHTML = chain
    .map((n, idx) => {
      const isLast = idx === chain.length - 1;
      return `<button type="button" class="crumb-btn ${isLast ? 'is-current' : ''}" data-rid="${esc(
        n.id
      )}">${esc(store.getNodeName(n))}</button>`;
    })
    .join('<span aria-hidden="true">›</span>');

  crumbsEl.querySelectorAll('.crumb-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      store.setState({ regionId: btn.dataset.rid });
    });
  });

  // Region banner
  const bannerEl = document.getElementById('region-banner');
  const blurb = store.getNodeBlurb(node);
  if (node.id !== 'Monde') {
    bannerEl.hidden = false;
    bannerEl.innerHTML = `
      <div>
        <h3>${esc(store.getNodeName(node))} · ${node.count.toLocaleString()}</h3>
        ${blurb ? `<p>${esc(blurb)}</p>` : ''}
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" id="banner-map-btn" class="btn-outline">${t(lang, 'modalShowOnMap')}</button>
        ${
          node.children?.length
            ? `<button type="button" id="banner-all-btn" class="btn-burgundy">${t(lang, 'mapExploreBtn', {
                n: node.count.toLocaleString(),
              })}</button>`
            : ''
        }
      </div>
    `;
    bannerEl.querySelector('#banner-map-btn')?.addEventListener('click', () => {
      if (onOpenMap) onOpenMap(node.id);
      else focusRegionOnMap(node.id);
    });
    bannerEl.querySelector('#banner-all-btn')?.addEventListener('click', () => {
      store.setState({ mode: 'grid' });
    });
  } else {
    bannerEl.hidden = true;
  }

  // Subfolders grid
  const subWrap = document.getElementById('subfolders-wrap');
  const subGrid = document.getElementById('subfolders-grid');
  const children = (node.children || []).map((id) => store.getNode(id)).filter(Boolean);

  if (children.length > 0) {
    subWrap.hidden = false;
    subGrid.innerHTML = children
      .map(
        (ch) => `
      <button type="button" class="folder-card" data-rid="${esc(ch.id)}">
        <div class="folder-thumb">
          ${ch.coverId ? `<img src="${getImageUrl(ch.coverId)}" alt="${esc(store.getNodeName(ch))}" loading="lazy" />` : ''}
        </div>
        <div class="folder-card-body">
          <span class="folder-name">${esc(store.getNodeName(ch))}</span>
          <span class="folder-count">${ch.count.toLocaleString()}</span>
        </div>
      </button>
    `
      )
      .join('');
    subGrid.querySelectorAll('.folder-card').forEach((card) => {
      card.addEventListener('click', () => {
        store.setState({ regionId: card.dataset.rid });
      });
    });
  } else {
    subWrap.hidden = true;
    subGrid.innerHTML = '';
  }

  // Direct labels in this folder (or all items if leaf)
  const directItems = store.items.filter((it) => it.f === node.id);
  const labelsWrap = document.getElementById('folder-labels-wrap');
  labelsWrap.hidden = directItems.length === 0;
  return directItems;
}

function appendLabelChunk() {
  const grid = document.getElementById('labels-grid');
  const loadMoreWrap = document.getElementById('load-more-wrap');
  const loadMoreBtn = document.getElementById('load-more-btn');
  const lang = store.state.lang;

  const slice = currentFiltered.slice(currentRendered, currentRendered + CONFIG.PAGE_SIZE);
  const frag = document.createDocumentFragment();

  for (const it of slice) {
    const card = buildLabelCard(it, lang);
    frag.appendChild(card);
  }
  grid.appendChild(frag);
  currentRendered += slice.length;

  const remaining = currentFiltered.length - currentRendered;
  if (remaining > 0) {
    loadMoreWrap.hidden = false;
    loadMoreBtn.textContent = t(lang, 'loadMore', { rem: remaining.toLocaleString() });
  } else {
    loadMoreWrap.hidden = true;
  }
}

export function buildLabelCard(it, lang) {
  const card = document.createElement('button');
  card.type = 'button';
  card.className = 'label-card';
  const title = it.p || it.cv || it.ap || it.f.split('/').pop();
  const app = it.ap || it.f.split('/').slice(-1)[0];
  const styleLabel = it.st && it.st !== 'unknown' ? t(lang, `styles.${it.st}`) : '';

  card.innerHTML = `
    <div class="label-mat">
      <img src="${getImageUrl(it.id)}" alt="${esc(title)}" loading="lazy" />
      ${it.v ? `<span class="label-vintage-tag">${it.v}</span>` : ''}
    </div>
    <div class="label-card-body">
      <div class="label-producer">${esc(title)}</div>
      <div class="label-appellation">${esc(app)}</div>
      <div class="label-badges-row">
        ${styleLabel ? `<span class="pill pill-style-${esc(it.st)}">${esc(styleLabel)}</span>` : ''}
        ${it.cl?.[0] ? `<span class="pill">${esc(it.cl[0])}</span>` : ''}
      </div>
    </div>
  `;
  card.addEventListener('click', () => {
    openLabelModal(it.id, currentFiltered);
  });
  return card;
}

function renderActiveChips() {
  const host = document.getElementById('active-filter-chips');
  if (!host) return;
  const s = store.state;
  const lang = s.lang;
  const chips = [];

  if (s.regionId && s.regionId !== 'Monde') {
    const n = store.getNode(s.regionId);
    chips.push({ key: 'regionId', val: 'Monde', label: `${t(lang, 'filterRegion')}: ${store.getNodeName(n) || s.regionId}` });
  }
  if (s.query) chips.push({ key: 'query', val: '', label: `"${s.query}"` });
  if (s.style) chips.push({ key: 'style', val: '', label: t(lang, `styles.${s.style}`) });
  if (s.decade) chips.push({ key: 'decade', val: '', label: t(lang, `decades.${s.decade}`) });
  if (s.grape) chips.push({ key: 'grape', val: '', label: s.grape });
  if (s.classification) chips.push({ key: 'classification', val: '', label: s.classification });
  if (s.bottling) chips.push({ key: 'bottling', val: '', label: s.bottling });
  if (s.awardsOnly) chips.push({ key: 'awardsOnly', val: false, label: t(lang, 'filterAwardsOnly') });

  if (!chips.length) {
    host.hidden = true;
    host.innerHTML = '';
    return;
  }

  host.hidden = false;
  host.innerHTML = chips
    .map(
      (c, i) => `<button type="button" class="filter-chip" data-idx="${i}">${esc(c.label)} <span aria-hidden="true">✕</span></button>`
    )
    .join('');

  host.querySelectorAll('.filter-chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      const ch = chips[Number(btn.dataset.idx)];
      store.setState({ [ch.key]: ch.val });
    });
  });
}

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
