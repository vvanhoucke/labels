# Éthylabélophile — Wine Label Archive

Modern interactive static wine label archive preserving a collection of **8,449 wine & spirits labels** across **608 geographic folders** collected over 30+ years.

Intended publishing URL: **`https://vvanhoucke.github.io/labels/`**

## Features
- **Interactive World Wine Map** (MapLibre GL + OpenFreeMap): Progressive zoom from countries (`Europe`, `France`, `Suisse`, `Italie`, `Allemagne`, `Espagne`, `Portugal`, `Amérique`, …) down to major wine regions and individual appellations, with no API key required.
- **Region Folder Browser & Faceted Label Gallery**: Browse the original `Monde/` hierarchy or search/filter all 8,449 labels by region, wine style, vintage decade, grape varietal, classification, bottling type, awards, and full-text OCR content (accent-insensitive).
- **Rich Wine Metadata & High-Res Zoom Viewer**: Extracted producer, cuvée, vintage, appellation, classification, style, varietals, ABV, bottle volume, commune, bottling, awards, and full OCR transcription.
- **Cellar Atlas**: Interactive vintage timeline, top countries & styles breakdown, curated highlights, and oldest vintages.
- **Bilingual (EN / FR)** and **Parchemin (Light) / Cave (Dark)** themes.

## Local Preview

Test under the exact `/labels/` subpath or directly at root:

```bash
python3 -m http.server 8765
# Open http://127.0.0.1:8765/
```

## Hosting

See [HOSTING.md](./HOSTING.md) for GitHub Pages deployment instructions and alternative image hosting options (Cloudflare R2, Cloudflare Pages, Backblaze B2).
