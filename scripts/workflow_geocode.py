#!/usr/bin/env python3
"""Run-workflow script to geocode and enrich all 652 wine region taxonomy nodes in parallel."""

import json
from pathlib import Path

BATCH_DIR = Path(WORKSPACES[0]) / "data" / "geo_batches"
OUT_PATH = Path(WORKSPACES[0]) / "data" / "geo_regions.json"

SCHEMA = {
    "type": "object",
    "properties": {
        "entries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "lat": {"type": "number"},
                    "lng": {"type": "number"},
                    "tier": {
                        "type": "string",
                        "enum": ["continent", "country", "region", "subregion", "appellation"],
                    },
                    "name_fr": {"type": "string"},
                    "name_en": {"type": "string"},
                    "blurb_fr": {"type": "string"},
                    "blurb_en": {"type": "string"},
                },
                "required": ["path", "lat", "lng", "tier", "name_fr", "name_en", "blurb_fr", "blurb_en"],
            },
        }
    },
    "required": ["entries"],
}


async def geocode_chunk(chunk_name, paths):
    prompt = f"""Geocode and provide bilingual wine metadata for EVERY folder path in this batch ({chunk_name}, {len(paths)} paths).

Rules:
1. You MUST include an entry for EVERY single path in the input list with the EXACT `path` string preserved.
2. `lat` and `lng` must be accurate geographic coordinates for that wine region, appellation, commune, or country (e.g., Saint-Émilion ~44.892, -0.156; Bordeaux ~44.838, -0.579; France ~46.6, 2.2; Châteauneuf-du-Pape ~44.056, 4.831).
   - If a path is a sub-style folder like `Europe/France/Alsace/Gewurztraminer` or `Europe/France/Vin de Table/Rouge`, use the coordinates of its parent wine region (or a distinct slight offset within the region if helpful, e.g., within Alsace).
   - Never use (0, 0). Ensure lat is in [-90, 90] and lng in [-180, 180].
3. `tier`:
   - 1 segment (e.g. `Europe`): `"continent"`
   - 2 segments (e.g. `Europe/France`): `"country"`
   - 3 segments (e.g. `Europe/France/Bordeaux`): `"region"`
   - 4 segments (e.g. `Europe/France/Bordeaux/Médoc`): `"subregion"` (or `"appellation"` if it's a leaf appellation like `Europe/France/Bordeaux/Sauternes`)
   - 5+ segments: `"appellation"`
4. `name_fr` and `name_en`: clean human-readable display name of just that node (e.g. `name_fr`: "Côtes-du-Rhône", `name_en`: "Rhône Valley"; `name_fr`: "États-Unis", `name_en`: "United States"; `name_fr`: "Saint-Émilion", `name_en`: "Saint-Émilion").
5. `blurb_fr` and `blurb_en`: concise 1-sentence (max 140 chars) wine heritage note for continents, countries, regions, and well-known appellations; empty string `""` is fine for minor sub-folders or generic style buckets.

Input paths JSON:
{json.dumps(paths, ensure_ascii=False)}
"""
    res = await agent(
        prompt=prompt,
        schema=SCHEMA,
        role=f"Geocode {chunk_name}",
        type_name="research",
        model="flash",
    )
    return res["entries"]


phase("Load batches")
work_items = []
for batch_file in sorted(BATCH_DIR.glob("*.json")):
    paths = json.loads(batch_file.read_text(encoding="utf-8"))
    if len(paths) > 85:
        mid = len(paths) // 2
        work_items.append((f"{batch_file.stem}_1", paths[:mid]))
        work_items.append((f"{batch_file.stem}_2", paths[mid:]))
    else:
        work_items.append((batch_file.stem, paths))

log(f"Prepared {len(work_items)} parallel geocoding chunks covering {sum(len(p) for _, p in work_items)} nodes.")

phase("Geocode all regions in parallel")
results = await parallel(work_items, lambda item: geocode_chunk(item[0], item[1]))

by_path = {}
for entries in results:
    for e in entries:
        by_path[e["path"]] = {
            "lat": round(float(e["lat"]), 5),
            "lng": round(float(e["lng"]), 5),
            "tier": e["tier"],
            "name_fr": e["name_fr"],
            "name_en": e["name_en"],
            "blurb_fr": e["blurb_fr"],
            "blurb_en": e["blurb_en"],
        }

all_expected = [p for _, paths in work_items for p in paths]
missing = [p for p in all_expected if p not in by_path]
log(f"Geocoded {len(by_path)}/{len(all_expected)} nodes. Missing: {len(missing)}")
if missing:
    log("Missing sample:", missing[:10])

OUT_PATH.write_text(json.dumps(by_path, ensure_ascii=False, indent=2), encoding="utf-8")
log(f"Saved {OUT_PATH}")
