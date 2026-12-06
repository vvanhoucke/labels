/**
 * Cellar Atlas Insights: Vintage Timeline, Top Countries, Styles, Highlights, and Oldest Labels.
 */
import { t } from './i18n.js?v=4';
import { store } from './store.js?v=4';
import { buildLabelCard } from './gallery.js?v=4';
import { openLabelModal } from './modal.js?v=4';

export function renderInsights() {
  if (!store.stats) return;
  const lang = store.state.lang;
  const stats = store.stats;

  // Vintage Timeline
  const tlHost = document.getElementById('atlas-timeline-chart');
  if (tlHost) {
    const decades = stats.decades || [];
    const maxVal = Math.max(1, ...decades.map((d) => d.count));
    tlHost.innerHTML = decades
      .map((d) => {
        const pct = Math.max(4, Math.round((d.count / maxVal) * 100));
        return `
        <button type="button" class="timeline-col" data-decade="${esc(d.key)}">
          <span class="timeline-val">${d.count.toLocaleString()}</span>
          <div class="timeline-bar" style="height:${pct}%"></div>
          <span class="timeline-lbl">${esc(t(lang, `decades.${d.key}`))}</span>
        </button>
      `;
      })
      .join('');
    tlHost.querySelectorAll('.timeline-col').forEach((btn) => {
      btn.addEventListener('click', () => {
        store.setState({
          view: 'gallery',
          mode: 'grid',
          decade: btn.dataset.decade,
          regionId: 'Monde',
        });
      });
    });
  }

  // Top Countries
  const coHost = document.getElementById('atlas-countries-list');
  if (coHost) {
    const countries = (stats.countries || []).slice(0, 10);
    const maxC = Math.max(1, ...countries.map((c) => c.count));
    coHost.innerHTML = countries
      .map((c) => {
        const pct = Math.max(2, Math.round((c.count / maxC) * 100));
        const name = lang === 'fr' ? c.nameFr : c.nameEn;
        return `
        <button type="button" class="bar-row" data-rid="${esc(c.id)}">
          <span>${esc(name)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <span style="text-align:right;font-size:0.82rem;color:var(--text-muted)">${c.count.toLocaleString()}</span>
        </button>
      `;
      })
      .join('');
    coHost.querySelectorAll('.bar-row').forEach((btn) => {
      btn.addEventListener('click', () => {
        store.setState({ view: 'gallery', mode: 'folders', regionId: btn.dataset.rid });
      });
    });
  }

  // Styles Breakdown
  const stHost = document.getElementById('atlas-styles-list');
  if (stHost) {
    const styles = (stats.styles || []).filter((s) => s.count > 0);
    const maxS = Math.max(1, ...styles.map((s) => s.count));
    stHost.innerHTML = styles
      .map((s) => {
        const pct = Math.max(2, Math.round((s.count / maxS) * 100));
        return `
        <button type="button" class="bar-row" data-style="${esc(s.key)}">
          <span>${esc(t(lang, `styles.${s.key}`))}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <span style="text-align:right;font-size:0.82rem;color:var(--text-muted)">${s.count.toLocaleString()}</span>
        </button>
      `;
      })
      .join('');
    stHost.querySelectorAll('.bar-row').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (btn.dataset.style === 'unknown') return;
        store.setState({ view: 'gallery', mode: 'grid', style: btn.dataset.style, regionId: 'Monde' });
      });
    });
  }

  // Curated Highlights
  const hiHost = document.getElementById('atlas-highlights-grid');
  if (hiHost) {
    hiHost.innerHTML = '';
    const hiItems = (stats.highlights || []).map((id) => store.byId.get(id)).filter(Boolean);
    for (const it of hiItems) {
      const card = buildLabelCard(it, lang);
      card.addEventListener('click', () => openLabelModal(it.id, hiItems));
      hiHost.appendChild(card);
    }
  }

  // Oldest Vintages
  const oldHost = document.getElementById('atlas-oldest-grid');
  if (oldHost) {
    oldHost.innerHTML = '';
    const oldItems = (stats.oldest || []).map((id) => store.byId.get(id)).filter(Boolean);
    for (const it of oldItems) {
      const card = buildLabelCard(it, lang);
      card.addEventListener('click', () => openLabelModal(it.id, oldItems));
      oldHost.appendChild(card);
    }
  }
}

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
