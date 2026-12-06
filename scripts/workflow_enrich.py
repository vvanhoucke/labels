#!/usr/bin/env python3
"""Run-workflow script: parallel LLM metadata enrichment over all 8,449 wine labels in checkpointed waves."""

import json
from pathlib import Path

ROOT = Path(WORKSPACES[0])
BASELINE_PATH = ROOT / "data" / "metadata_baseline.jsonl"
CHUNKS_DIR = ROOT / "data" / "enriched_chunks"
CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

BATCH_SIZE = 100
WAVE_CONCURRENCY = 8

SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "producer": {"type": "string"},
                    "cuvee": {"type": "string"},
                    "vintage": {"type": ["integer", "null"]},
                    "appellation": {"type": "string"},
                    "classification": {"type": "array", "items": {"type": "string"}},
                    "style": {
                        "type": "string",
                        "enum": ["red", "white", "rose", "sparkling", "sweet", "fortified", "spirit", "cider", "unknown"],
                    },
                    "grapes": {"type": "array", "items": {"type": "string"}},
                    "commune": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": [
                    "id",
                    "producer",
                    "cuvee",
                    "vintage",
                    "appellation",
                    "classification",
                    "style",
                    "grapes",
                    "commune",
                    "note",
                ],
            },
        }
    },
    "required": ["labels"],
}


async def enrich_chunk(chunk_idx, records):
    compact_in = [
        {
            "id": r["id"],
            "folder": r["folder_path"],
            "base_producer": r.get("producer") or "",
            "base_vintage": r.get("vintage"),
            "base_style": r.get("style") or "unknown",
            "ocr": [l["t"] for l in (r.get("ocr_lines") or [])[:14]],
        }
        for r in records
    ]

    prompt = f"""You are a sommelier & archival wine cataloger. Clean and enrich structured metadata for these {len(compact_in)} wine/spirits labels (chunk {chunk_idx:03d}) using ONLY the folder path and OCR lines provided.

Rules:
- Return an entry for EVERY `id` in the input array, preserving `id` verbatim.
- `producer`: Estate / Château / Domaine / Maison / Cooperative / Brand name (fix minor OCR typos like `CHATEAU` -> `Château`, `COTE` -> `Côte`, remove trailing noise like `75cl`). Empty string `""` if none is identifiable.
- `cuvee`: Specific wine cuvée/sub-title if distinct from producer & appellation (e.g. `"Cuvée Prestige"`, `"Les Caillottes"`, `"Cuvée Réservée"`), else `""`.
- `vintage`: Integer harvest year 1900–2015 if printed on the label; `null` for non-vintage or if only a historical founding date appears (e.g. `1676`, `Fondée en 1842`).
- `appellation`: Clean official appellation/DO/AOC name (e.g. `"Bordeaux"`, `"Saint-Émilion Grand Cru"`, `"Muscadet de Sèvre et Maine"`).
- `classification`: Array of official mentions (`"Grand Cru"`, `"Grand Cru Classé"`, `"1er Cru"`, `"Cru Bourgeois"`, `"Brut"`, `"Millésimé"`, `"Vieilles Vignes"`, `"Sur Lie"`, `"Vendanges Tardives"`, `"Reserva"`, `"Spätlese"`, etc.).
- `style`: One of `red`, `white`, `rose`, `sparkling`, `sweet`, `fortified`, `spirit`, `cider`, `unknown`. Use both label text and wine appellation knowledge (e.g. Sauternes -> `sweet`, Brouilly/Pauillac/Chinon -> `red`, Sancerre/Muscadet/Chablis/Gewurztraminer -> `white`, Champagne/Crémant -> `sparkling`, Porto/Madère -> `fortified`).
- `grapes`: Array of varietals explicitly mentioned or strictly defining the appellation (e.g. `["Gewurztraminer"]` for `Alsace/Gewurztraminer`).
- `commune`: Clean town/village & postal code or department if present in OCR (e.g. `"Gironde-sur-Dropt (33190)"` or `"Odenas (Rhône)"`), else `""`.
- `note`: Short 1-sentence historical/commemorative/artistic note ONLY when genuinely notable from the label text (e.g. `"Official Bordeaux for the French Revolution Bicentennial, artwork by Folon"` or `"Mention of 1676 estate heritage"`), else `""`. Never invent facts.

Input labels JSON:
{json.dumps(compact_in, ensure_ascii=False)}
"""
    res = await agent(
        prompt=prompt,
        schema=SCHEMA,
        role=f"Enrich labels chunk {chunk_idx:03d}",
        type_name="research",
        model="flash_lite",
    )
    out_file = CHUNKS_DIR / f"chunk_{chunk_idx:03d}.json"
    out_file.write_text(json.dumps(res["labels"], ensure_ascii=False), encoding="utf-8")
    return len(res["labels"])


phase("Prepare label chunks")
all_records = []
with BASELINE_PATH.open("r", encoding="utf-8") as fh:
    for line in fh:
        if line.strip():
            all_records.append(json.loads(line))

chunks = []
for i in range(0, len(all_records), BATCH_SIZE):
    chunk_idx = i // BATCH_SIZE
    out_file = CHUNKS_DIR / f"chunk_{chunk_idx:03d}.json"
    if out_file.exists():
        continue
    chunks.append((chunk_idx, all_records[i : i + BATCH_SIZE]))

log(f"Total labels: {len(all_records)}. Remaining chunks to enrich: {len(chunks)}")

phase("Enrich chunks in checkpointed waves")
total_enriched = 0
for w in range(0, len(chunks), WAVE_CONCURRENCY):
    wave = chunks[w : w + WAVE_CONCURRENCY]
    log(f"Starting wave {w // WAVE_CONCURRENCY + 1} ({len(wave)} chunks)...")
    counts = await parallel(wave, lambda item: enrich_chunk(item[0], item[1]))
    total_enriched += sum(counts)
    log(f"Wave {w // WAVE_CONCURRENCY + 1} complete. Enriched {sum(counts)} labels (total this run: {total_enriched}).")
