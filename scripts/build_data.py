#!/usr/bin/env python3
"""Merge baseline metadata, geocoded regions, and LLM-enriched chunks into compact static JSONs."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = ROOT / "data" / "metadata_baseline.jsonl"
GEO_PATH = ROOT / "data" / "geo_regions.json"
ENRICH_DIR = ROOT / "data" / "enriched_chunks"
OUT_TAXONOMY = ROOT / "data" / "taxonomy.json"
OUT_CATALOG = ROOT / "data" / "catalog.json"
OUT_OCR = ROOT / "data" / "ocr_search.json"
OUT_STATS = ROOT / "data" / "stats.json"


def vintage_to_decade(v):
    if not v:
        return "nv"
    if v < 1970:
        return "pre1970"
    if v < 1980:
        return "1970s"
    if v < 1990:
        return "1980s"
    if v < 2000:
        return "1990s"
    if v < 2010:
        return "2000s"
    return "2010s"


def load_enriched():
    enriched = {}
    if not ENRICH_DIR.exists():
        return enriched
    for p in sorted(ENRICH_DIR.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        for row in data:
            if row and row.get("id"):
                enriched[row["id"]] = row
    return enriched


def clean_str(val):
    if val is None:
        return ""
    s = re.sub(r"\s+", " ", str(val)).strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    return "" if s.lower() in {"null", "none", "n/a", "unknown", '""', "''"} else s


def main():
    geo = json.loads(GEO_PATH.read_text(encoding="utf-8"))
    enriched = load_enriched()
    print(f"Loaded {len(geo)} geocoded nodes and {len(enriched)} LLM-enriched labels.")

    items = []
    ocr_map = {}
    folder_direct_counts = Counter()
    folder_candidates = defaultdict(list)

    with BASELINE_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            b = json.loads(line)
            lid = b["id"]
            e = enriched.get(lid, {})

            producer = clean_str(e.get("producer")) or clean_str(b.get("producer"))
            cuvee = clean_str(e.get("cuvee"))
            vintage = e.get("vintage") if isinstance(e.get("vintage"), int) and 1900 <= e.get("vintage") <= 2015 else b.get("vintage")
            appellation = clean_str(e.get("appellation")) or clean_str(b.get("appellation"))

            # Merge classifications
            cl_set = []
            for c in (e.get("classification") or []) + (b.get("classification") or []):
                cs = clean_str(c)
                if cs and cs not in cl_set:
                    cl_set.append(cs)

            # Style: prefer LLM if valid, else baseline
            valid_styles = {"red", "white", "rose", "sparkling", "sweet", "fortified", "spirit", "cider"}
            e_style = clean_str(e.get("style")).lower()
            style = e_style if e_style in valid_styles else (b.get("style") or "unknown")

            gr_set = []
            for g in (e.get("grapes") or []) + (b.get("grapes") or []):
                gs = clean_str(g)
                if gs and gs not in gr_set:
                    gr_set.append(gs)

            commune = clean_str(e.get("commune")) or clean_str(b.get("commune"))
            note = clean_str(e.get("note")) or clean_str(b.get("note"))
            ocr_text = clean_str(b.get("ocr_text"))

            folder_id = b["folder_path"]
            folder_direct_counts[folder_id] += 1

            # Score for cover thumbnail selection
            cover_score = (
                (4 if producer else 0)
                + (3 if vintage else 0)
                + (2 if cl_set else 0)
                + (2 if note else 0)
                + (1 if len(ocr_text) > 30 else 0)
            )
            folder_candidates[folder_id].append((cover_score, lid))

            entry = {
                "id": lid,
                "f": folder_id,
                "p": producer,
                "cv": cuvee,
                "v": vintage,
                "ap": appellation,
                "cl": cl_set[:4],
                "st": style,
                "gr": gr_set[:4],
                "abv": clean_str(b.get("abv")),
                "vol": clean_str(b.get("volume")),
                "co": commune,
                "bt": clean_str(b.get("bottling")),
                "aw": (b.get("awards") or [])[:3],
                "nt": note,
                "w": b.get("w", 0),
                "h": b.get("h", 0),
                "bg": (b.get("colors") or ["#E8DFD1"])[0],
                "dt": clean_str(b.get("scan_date")),
            }
            # Omit empty strings/lists to keep JSON compact
            compact = {k: v for k, v in entry.items() if v not in ("", None, [])}
            items.append(compact)
            if ocr_text:
                ocr_map[lid] = ocr_text

    # Build taxonomy tree
    nodes = {
        "Monde": {
            "id": "Monde",
            "parentId": None,
            "nameFr": "Monde",
            "nameEn": "World",
            "blurbFr": "Collection complète couvrant six grandes régions viticoles mondiales.",
            "blurbEn": "Complete archive spanning six major winegrowing regions around the world.",
            "lat": 30.0,
            "lng": 8.0,
            "tier": "world",
            "count": 0,
            "directCount": 0,
            "coverId": None,
            "children": [],
        }
    }

    for path, g in sorted(geo.items()):
        parts = path.split("/")
        parent_id = "Monde" if len(parts) == 1 else "/".join(parts[:-1])
        nodes[path] = {
            "id": path,
            "parentId": parent_id,
            "nameFr": g["name_fr"],
            "nameEn": g["name_en"],
            "blurbFr": g.get("blurb_fr", ""),
            "blurbEn": g.get("blurb_en", ""),
            "lat": g["lat"],
            "lng": g["lng"],
            "tier": g["tier"],
            "count": 0,
            "directCount": folder_direct_counts.get(path, 0),
            "coverId": None,
            "children": [],
        }

    for nid, node in nodes.items():
        pid = node["parentId"]
        if pid and pid in nodes:
            nodes[pid]["children"].append(nid)

    # Bottom-up roll-up counts and best cover thumbnail
    depths = sorted(nodes.keys(), key=lambda k: (0 if k == "Monde" else len(k.split("/"))), reverse=True)
    best_cover_score = {}
    for fid, cands in folder_candidates.items():
        cands.sort(key=lambda x: x[0], reverse=True)
        if fid in nodes and cands:
            nodes[fid]["coverId"] = cands[0][1]
            best_cover_score[fid] = cands[0][0]

    for nid in depths:
        node = nodes[nid]
        total = node["directCount"]
        best_id = node["coverId"]
        best_sc = best_cover_score.get(nid, -1)
        for cid in node["children"]:
            ch = nodes[cid]
            total += ch["count"]
            ch_sc = best_cover_score.get(cid, -1)
            if ch["coverId"] and ch_sc > best_sc:
                best_sc = ch_sc
                best_id = ch["coverId"]
        node["count"] = total
        node["coverId"] = best_id
        best_cover_score[nid] = best_sc
        # Sort children by descending label count
        node["children"].sort(key=lambda cid: (-nodes[cid]["count"], nodes[cid]["nameEn"]))

    OUT_TAXONOMY.write_text(
        json.dumps({"rootId": "Monde", "nodes": nodes}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    OUT_CATALOG.write_text(
        json.dumps(
            {
                "fields": {
                    "id": "md5",
                    "f": "folderId",
                    "p": "producer",
                    "cv": "cuvee",
                    "v": "vintage",
                    "ap": "appellation",
                    "cl": "classification",
                    "st": "style",
                    "gr": "grapes",
                    "abv": "abv",
                    "vol": "volume",
                    "co": "commune",
                    "bt": "bottling",
                    "aw": "awards",
                    "nt": "note",
                    "w": "width",
                    "h": "height",
                    "bg": "dominantColor",
                    "dt": "scanDate",
                },
                "items": items,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )

    OUT_OCR.write_text(json.dumps(ocr_map, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Build stats.json
    decade_order = ["pre1970", "1970s", "1980s", "1990s", "2000s", "2010s", "nv"]
    dec_counts = Counter(vintage_to_decade(it.get("v")) for it in items)
    style_counts = Counter(it.get("st", "unknown") for it in items)
    grape_counts = Counter(g for it in items for g in it.get("gr", []))
    class_counts = Counter(c for it in items for c in it.get("cl", []))
    bottling_counts = Counter(it.get("bt") for it in items if it.get("bt"))

    country_nodes = [n for n in nodes.values() if n["tier"] == "country"]
    country_nodes.sort(key=lambda n: -n["count"])

    # Highlights: prefer labels with rich historical notes, famous estates, or diverse regions
    highlight_candidates = []
    for it in items:
        score = 0
        if it.get("nt"):
            score += 6
        if it.get("v") and 1945 <= it["v"] <= 1989:
            score += 3
        if "Grand Cru Classé" in (it.get("cl") or []) or "Premier Grand Cru Classé" in (it.get("cl") or []):
            score += 3
        if it.get("aw"):
            score += 2
        if it.get("p") and it.get("ap") and it.get("v"):
            score += 2
        if not it.get("f", "").startswith("Europe/France"):
            score += 1
        highlight_candidates.append((score, it["id"], it.get("f", "")))

    highlight_candidates.sort(key=lambda x: -x[0])
    highlights = []
    seen_folders = set()
    for _, lid, fid in highlight_candidates:
        if fid in seen_folders and len(highlights) < 12:
            continue
        highlights.append(lid)
        seen_folders.add(fid)
        if len(highlights) >= 12:
            break

    oldest_candidates = [it for it in items if it.get("v") and 1920 <= it["v"] <= 1979]
    oldest_candidates.sort(key=lambda it: (it["v"], -(1 if it.get("p") else 0)))
    oldest = [it["id"] for it in oldest_candidates[:12]]

    stats_payload = {
        "total": len(items),
        "decades": [{"key": k, "count": dec_counts.get(k, 0)} for k in decade_order],
        "styles": [{"key": k, "count": v} for k, v in style_counts.most_common()],
        "countries": [
            {"id": n["id"], "nameFr": n["nameFr"], "nameEn": n["nameEn"], "count": n["count"]}
            for n in country_nodes[:15]
        ],
        "highlights": highlights,
        "oldest": oldest,
        "facets": {
            "grapes": [k for k, _ in grape_counts.most_common(35)],
            "classifications": [k for k, _ in class_counts.most_common(35)],
            "bottlings": [k for k, _ in bottling_counts.most_common()],
        },
    }
    OUT_STATS.write_text(json.dumps(stats_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for p in [OUT_TAXONOMY, OUT_CATALOG, OUT_OCR, OUT_STATS]:
        print(f"Wrote {p.name:16s}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
