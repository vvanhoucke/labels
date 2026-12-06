/**
 * Interactive MapLibre GL Wine Map backed by OpenFreeMap (zero API key required).
 */
import { CONFIG, getImageUrl } from './config.js?v=4';
import { t } from './i18n.js?v=4';
import { store } from './store.js?v=4';

const QUICK_JUMPS = [
  { id: 'Monde', label: 'World', center: [8, 30], zoom: 1.5 },
  { id: 'Europe', label: 'Europe', center: [6.5, 47.5], zoom: 4.2 },
  { id: 'Europe/France', label: 'France', center: [2.5, 46.6], zoom: 5.2 },
  { id: 'Europe/France/Bordeaux', label: 'Bordeaux', center: [-0.5, 44.85], zoom: 8.2 },
  { id: 'Europe/France/Bourgogne', label: 'Bourgogne', center: [4.7, 47.15], zoom: 8.2 },
  { id: 'Europe/France/Pays de la Loire', label: 'Loire', center: [0.3, 47.35], zoom: 7.2 },
  { id: 'Europe/France/Côtes-du-Rhône', label: 'Rhône', center: [4.8, 44.5], zoom: 7.2 },
  { id: 'Europe/France/Champagne', label: 'Champagne', center: [3.95, 49.05], zoom: 8.2 },
  { id: 'Europe/France/Alsace', label: 'Alsace', center: [7.35, 48.2], zoom: 8.2 },
  { id: 'Europe/Italie', label: 'Italy', center: [11.8, 43.2], zoom: 5.2 },
  { id: 'Europe/Suisse', label: 'Switzerland', center: [7.9, 46.6], zoom: 7.2 },
  { id: 'Europe/Allemagne', label: 'Germany', center: [7.9, 49.6], zoom: 6.2 },
  { id: 'Europe/Espagne', label: 'Spain', center: [-3.5, 40.4], zoom: 5.2 },
  { id: 'Europe/Portugal', label: 'Portugal', center: [-7.8, 40.8], zoom: 6.2 },
];

let map = null;
let markers = [];
let hoverPopup = null;
let currentStyleUrl = '';
let selectedNodeId = 'Europe/France';
let initialized = false;

function getStyleUrl(theme) {
  return theme === 'dark'
    ? 'https://tiles.openfreemap.org/styles/dark'
    : 'https://tiles.openfreemap.org/styles/positron';
}

export function initMap() {
  if (initialized) {
    setTimeout(() => map?.resize(), 60);
    return;
  }
  const container = document.getElementById('wine-map');
  if (!container || typeof maplibregl === 'undefined') return;

  currentStyleUrl = getStyleUrl(store.state.theme);
  map = new maplibregl.Map({
    container,
    style: currentStyleUrl,
    center: CONFIG.MAP_DEFAULT_CENTER,
    zoom: CONFIG.MAP_DEFAULT_ZOOM,
    minZoom: 1.2,
    maxZoom: 12.5,
  });

  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');

  hoverPopup = new maplibregl.Popup({
    closeButton: false,
    closeOnClick: false,
    offset: 18,
  });

  map.on('load', renderMarkers);
  map.on('zoomend', renderMarkers);
  map.on('moveend', renderMarkers);

  renderQuickJumps();
  inspectRegion(selectedNodeId);
  initialized = true;
}

export function updateMapTheme() {
  if (!map) return;
  const nextStyle = getStyleUrl(store.state.theme);
  if (nextStyle !== currentStyleUrl) {
    currentStyleUrl = nextStyle;
    map.setStyle(nextStyle);
  }
}

export function focusRegionOnMap(nodeId) {
  const node = store.getNode(nodeId);
  if (!node) return;
  selectedNodeId = nodeId;
  initMap();
  const zoomByTier = {
    world: 1.5,
    continent: 3.5,
    country: 5.2,
    region: 7.2,
    subregion: 9.0,
    appellation: 10.0,
  };
  const z = zoomByTier[node.tier] || 7.2;
  map?.flyTo({ center: [node.lng, node.lat], zoom: z });
  inspectRegion(nodeId);
}

function renderQuickJumps() {
  const host = document.getElementById('map-jump-buttons');
  if (!host) return;
  host.innerHTML = '';
  for (const j of QUICK_JUMPS) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'jump-btn';
    btn.textContent = j.label;
    btn.addEventListener('click', () => {
      selectedNodeId = j.id;
      map?.flyTo({ center: j.center, zoom: j.zoom });
      inspectRegion(j.id);
    });
    host.appendChild(btn);
  }
}

function visibleTiersForZoom(z) {
  if (z <= 3.5) return new Set(['country']);
  if (z <= 6.2) return new Set(['country', 'region']);
  if (z <= 8.2) return new Set(['region', 'subregion', 'appellation']);
  return new Set(['subregion', 'appellation']);
}

function markerColorForTier(tier) {
  if (tier === 'country' || tier === 'continent') return '#6B1D2A';
  if (tier === 'region') return '#A8844A';
  return '#2D6A4F';
}

function clearMarkers() {
  for (const m of markers) m.remove();
  markers = [];
  hoverPopup?.remove();
}

function renderMarkers() {
  if (!map || !store.taxonomy) return;
  clearMarkers();

  const zoom = map.getZoom();
  const allowedTiers = visibleTiersForZoom(zoom);
  const bounds = map.getBounds();
  const nodes = Object.values(store.taxonomy.nodes);

  const visible = nodes.filter(
    (n) =>
      n.id !== 'Monde' &&
      typeof n.lat === 'number' &&
      typeof n.lng === 'number' &&
      allowedTiers.has(n.tier) &&
      bounds.contains([n.lng, n.lat])
  );

  visible.sort((a, b) => b.count - a.count);
  const capped = visible.slice(0, 140);

  for (const node of capped) {
    const size = Math.max(26, Math.min(54, 20 + Math.sqrt(node.count) * 0.65));
    const color = markerColorForTier(node.tier);
    const label = node.count >= 1000 ? `${(node.count / 1000).toFixed(1)}k` : String(node.count);

    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'wine-marker-icon';
    el.style.width = `${size}px`;
    el.style.height = `${size}px`;
    el.style.background = color;
    el.style.fontSize = `${size > 38 ? 12 : 10}px`;
    el.textContent = label;
    el.setAttribute('aria-label', `${store.getNodeName(node)} (${node.count})`);

    el.addEventListener('mouseenter', () => {
      hoverPopup
        ?.setLngLat([node.lng, node.lat])
        .setText(`${store.getNodeName(node)} (${node.count.toLocaleString()})`)
        .addTo(map);
    });
    el.addEventListener('mouseleave', () => {
      hoverPopup?.remove();
    });
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      selectedNodeId = node.id;
      inspectRegion(node.id);
    });

    const marker = new maplibregl.Marker({ element: el, anchor: 'center' })
      .setLngLat([node.lng, node.lat])
      .addTo(map);
    markers.push(marker);
  }
}

export function inspectRegion(nodeId) {
  const host = document.getElementById('map-region-card');
  if (!host) return;
  const node = store.getNode(nodeId) || store.getNode('Monde');
  if (!node) return;
  const lang = store.state.lang;
  const name = store.getNodeName(node);
  const blurb = store.getNodeBlurb(node);

  const childrenHtml = (node.children || [])
    .slice(0, 18)
    .map((cid) => {
      const ch = store.getNode(cid);
      if (!ch) return '';
      return `<button type="button" class="map-sub-chip" data-cid="${escapeAttr(cid)}">${escapeHtml(
        store.getNodeName(ch)
      )} (${ch.count})</button>`;
    })
    .join('');

  host.innerHTML = `
    ${
      node.coverId
        ? `<div class="map-card-thumb"><img src="${getImageUrl(node.coverId)}" alt="${escapeAttr(name)}" /></div>`
        : ''
    }
    <h3 style="margin:0 0 4px;font-family:var(--font-display);font-size:1.55rem">${escapeHtml(name)}</h3>
    <p style="margin:0 0 8px;font-size:0.82rem;color:var(--text-muted)">${escapeHtml(node.id)} · <strong>${node.count.toLocaleString()}</strong></p>
    ${blurb ? `<p style="margin:0 0 14px;font-size:0.9rem">${escapeHtml(blurb)}</p>` : ''}
    <div style="display:flex;flex-direction:column;gap:8px">
      <button type="button" id="map-explore-btn" class="btn-burgundy">${t(lang, 'mapExploreBtn', {
        n: node.count.toLocaleString(),
      })}</button>
      ${
        node.children?.length
          ? `<button type="button" id="map-zoom-btn" class="btn-outline">${t(lang, 'mapZoomInBtn')}</button>`
          : ''
      }
    </div>
    ${childrenHtml ? `<div class="map-subregions">${childrenHtml}</div>` : ''}
  `;

  host.querySelector('#map-explore-btn')?.addEventListener('click', () => {
    store.setState({
      view: 'gallery',
      mode: 'folders',
      regionId: node.id,
    });
  });

  host.querySelector('#map-zoom-btn')?.addEventListener('click', () => {
    const nextZoom = Math.min(10.5, (map?.getZoom() || 4.5) + 2);
    map?.flyTo({ center: [node.lng, node.lat], zoom: nextZoom });
  });

  host.querySelectorAll('.map-sub-chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      const cid = btn.getAttribute('data-cid');
      focusRegionOnMap(cid);
    });
  });
}

function escapeHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function escapeAttr(s) {
  return escapeHtml(s).replace(/"/g, '&quot;');
}
