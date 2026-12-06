/**
 * Client-side catalog store, accent-insensitive search, multi-facet filtering, and hash router.
 */

export function normalizeText(str) {
  if (!str) return '';
  return String(str)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export function vintageToDecade(v) {
  if (!v) return 'nv';
  if (v < 1970) return 'pre1970';
  if (v < 1980) return '1970s';
  if (v < 1990) return '1980s';
  if (v < 2000) return '1990s';
  if (v < 2010) return '2000s';
  return '2010s';
}

export const store = {
  taxonomy: null,
  stats: null,
  items: [],
  byId: new Map(),
  ocrById: null,
  ocrReady: false,

  state: {
    view: 'gallery',
    mode: 'folders', // 'folders' | 'grid'
    lang: 'en',
    theme: 'light',
    regionId: 'Monde',
    query: '',
    style: '',
    decade: '',
    grape: '',
    classification: '',
    bottling: '',
    awardsOnly: false,
    sort: 'region',
    modalId: null,
  },

  listeners: new Set(),

  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  },

  emit(reason = 'state') {
    for (const fn of this.listeners) {
      fn(this.state, reason);
    }
  },

  setState(patch, reason = 'state') {
    Object.assign(this.state, patch);
    this.syncHash();
    this.emit(reason);
  },

  async init() {
    this.readHash();
    const [taxRes, statsRes, catRes] = await Promise.all([
      fetch('./data/taxonomy.json'),
      fetch('./data/stats.json'),
      fetch('./data/catalog.json'),
    ]);
    if (!taxRes.ok || !statsRes.ok || !catRes.ok) {
      throw new Error('Failed to load archive data files.');
    }
    this.taxonomy = await taxRes.json();
    this.stats = await statsRes.json();
    const cat = await catRes.json();
    this.items = cat.items || [];

    for (let i = 0; i < this.items.length; i++) {
      const it = this.items[i];
      it._idx = i;
      it._search = normalizeText(
        [
          it.p,
          it.cv,
          it.v,
          it.ap,
          it.f,
          it.co,
          it.nt,
          ...(it.cl || []),
          ...(it.gr || []),
          ...(it.aw || []),
        ].join(' ')
      );
      this.byId.set(it.id, it);
    }

    this.emit('ready');

    // Hydrate full OCR text asynchronously after first paint
    fetch('./data/ocr_search.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((ocrMap) => {
        if (!ocrMap) return;
        this.ocrById = ocrMap;
        for (const it of this.items) {
          const txt = ocrMap[it.id];
          if (txt) {
            it._ocrNorm = normalizeText(txt);
          }
        }
        this.ocrReady = true;
        this.emit('ocrReady');
      })
      .catch(() => {});
  },

  readHash() {
    const raw = window.location.hash.replace(/^#/, '');
    if (!raw) return;
    const params = new URLSearchParams(raw);
    if (params.has('view')) this.state.view = params.get('view') || 'gallery';
    if (params.has('mode')) this.state.mode = params.get('mode') || 'folders';
    if (params.has('lang')) this.state.lang = params.get('lang') === 'fr' ? 'fr' : 'en';
    if (params.has('region')) this.state.regionId = params.get('region') || 'Monde';
    if (params.has('q')) this.state.query = params.get('q') || '';
    if (params.has('style')) this.state.style = params.get('style') || '';
    if (params.has('decade')) this.state.decade = params.get('decade') || '';
    if (params.has('grape')) this.state.grape = params.get('grape') || '';
    if (params.has('class')) this.state.classification = params.get('class') || '';
    if (params.has('bottling')) this.state.bottling = params.get('bottling') || '';
    if (params.has('awards')) this.state.awardsOnly = params.get('awards') === '1';
    if (params.has('sort')) this.state.sort = params.get('sort') || 'region';
    if (params.has('label')) this.state.modalId = params.get('label') || null;
  },

  syncHash() {
    const p = new URLSearchParams();
    if (this.state.view !== 'gallery') p.set('view', this.state.view);
    if (this.state.mode !== 'folders') p.set('mode', this.state.mode);
    if (this.state.lang !== 'en') p.set('lang', this.state.lang);
    if (this.state.regionId && this.state.regionId !== 'Monde') p.set('region', this.state.regionId);
    if (this.state.query) p.set('q', this.state.query);
    if (this.state.style) p.set('style', this.state.style);
    if (this.state.decade) p.set('decade', this.state.decade);
    if (this.state.grape) p.set('grape', this.state.grape);
    if (this.state.classification) p.set('class', this.state.classification);
    if (this.state.bottling) p.set('bottling', this.state.bottling);
    if (this.state.awardsOnly) p.set('awards', '1');
    if (this.state.sort !== 'region') p.set('sort', this.state.sort);
    if (this.state.modalId) p.set('label', this.state.modalId);
    const next = p.toString();
    const targetHash = next ? `#${next}` : '#';
    if (window.location.hash !== targetHash) {
      history.replaceState(null, '', targetHash);
    }
  },

  hasActiveFacetOrSearch() {
    const s = this.state;
    return Boolean(
      s.query.trim() ||
        s.style ||
        s.decade ||
        s.grape ||
        s.classification ||
        s.bottling ||
        s.awardsOnly
    );
  },

  getNode(id) {
    return this.taxonomy?.nodes?.[id || 'Monde'] || null;
  },

  getNodeName(node) {
    if (!node) return '';
    return this.state.lang === 'fr' ? node.nameFr : node.nameEn;
  },

  getNodeBlurb(node) {
    if (!node) return '';
    return this.state.lang === 'fr' ? node.blurbFr : node.blurbEn;
  },

  matchesRegion(itemFolderId, regionId) {
    if (!regionId || regionId === 'Monde') return true;
    return itemFolderId === regionId || itemFolderId.startsWith(regionId + '/');
  },

  getFilteredItems() {
    const s = this.state;
    const tokens = normalizeText(s.query).split(/\s+/).filter(Boolean);

    const out = [];
    for (const it of this.items) {
      if (!this.matchesRegion(it.f, s.regionId)) continue;
      if (s.style && it.st !== s.style) continue;
      if (s.decade && vintageToDecade(it.v) !== s.decade) continue;
      if (s.grape && !(it.gr || []).includes(s.grape)) continue;
      if (s.classification && !(it.cl || []).includes(s.classification)) continue;
      if (s.bottling && it.bt !== s.bottling) continue;
      if (s.awardsOnly && !(it.aw && it.aw.length)) continue;

      if (tokens.length) {
        let ok = true;
        for (const tok of tokens) {
          const inCore = it._search.includes(tok);
          const inOcr = it._ocrNorm ? it._ocrNorm.includes(tok) : false;
          if (!inCore && !inOcr) {
            ok = false;
            break;
          }
        }
        if (!ok) continue;
      }
      out.push(it);
    }

    if (s.sort === 'vintage-asc') {
      out.sort((a, b) => (a.v || 9999) - (b.v || 9999) || a._idx - b._idx);
    } else if (s.sort === 'vintage-desc') {
      out.sort((a, b) => (b.v || 0) - (a.v || 0) || a._idx - b._idx);
    } else if (s.sort === 'producer') {
      out.sort((a, b) => (a.p || 'zzz').localeCompare(b.p || 'zzz'));
    } else if (s.sort === 'random') {
      // Deterministic-ish per call shuffle
      for (let i = out.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [out[i], out[j]] = [out[j], out[i]];
      }
    }
    return out;
  },

  getOcrText(id) {
    return this.ocrById?.[id] || '';
  },
};
