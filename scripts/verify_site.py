#!/usr/bin/env python3
"""Verify data integrity, subpath-safe URLs, disk sizes, and metadata extraction coverage."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dir_size_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main():
    errors = []

    tax = json.loads((ROOT / "data" / "taxonomy.json").read_text(encoding="utf-8"))
    cat = json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))
    ocr = json.loads((ROOT / "data" / "ocr_search.json").read_text(encoding="utf-8"))
    stats = json.loads((ROOT / "data" / "stats.json").read_text(encoding="utf-8"))

    items = cat["items"]
    nodes = tax["nodes"]
    print(f"Catalog items: {len(items)}, Taxonomy nodes: {len(nodes)}, OCR entries: {len(ocr)}")

    if len(items) != 8449:
        errors.append(f"Expected 8449 items, found {len(items)}")

    missing_images = []
    invalid_folders = []
    jpeg_magic_bad = []

    cov = {
        "ocr": 0,
        "producer": 0,
        "vintage": 0,
        "appellation": 0,
        "classification": 0,
        "grapes": 0,
        "abv": 0,
        "vol": 0,
        "commune": 0,
        "bottling": 0,
        "awards": 0,
        "style": 0,
        "note": 0,
    }

    for it in items:
        lid = it["id"]
        img_path = ROOT / "images" / lid[:2] / f"{lid}.jpg"
        if not img_path.exists() or img_path.stat().st_size == 0:
            missing_images.append(str(img_path))
        else:
            with img_path.open("rb") as fh:
                hdr = fh.read(2)
            if hdr != b"\xff\xd8":
                jpeg_magic_bad.append(str(img_path))

        if it.get("f") not in nodes:
            invalid_folders.append(it.get("f"))

        if lid in ocr and ocr[lid]:
            cov["ocr"] += 1
        if it.get("p"):
            cov["producer"] += 1
        if it.get("v"):
            cov["vintage"] += 1
        if it.get("ap"):
            cov["appellation"] += 1
        if it.get("cl"):
            cov["classification"] += 1
        if it.get("gr"):
            cov["grapes"] += 1
        if it.get("abv"):
            cov["abv"] += 1
        if it.get("vol"):
            cov["vol"] += 1
        if it.get("co"):
            cov["commune"] += 1
        if it.get("bt"):
            cov["bottling"] += 1
        if it.get("aw"):
            cov["awards"] += 1
        if it.get("st") and it["st"] != "unknown":
            cov["style"] += 1
        if it.get("nt"):
            cov["note"] += 1

    if missing_images:
        errors.append(f"Missing/empty images: {len(missing_images)} e.g. {missing_images[:5]}")
    if jpeg_magic_bad:
        errors.append(f"Invalid JPEG magic bytes: {len(jpeg_magic_bad)} e.g. {jpeg_magic_bad[:5]}")
    if invalid_folders:
        errors.append(f"Invalid folder IDs: {len(invalid_folders)} e.g. {invalid_folders[:5]}")

    # Check for root-absolute URLs in web source files
    abs_url_re = re.compile(r"""(?:src|href|fetch)\s*\(\s*['"]/(?:images|data|css|js|assets)/|(?:src|href)=['"]/(?:images|data|css|js|assets)/""")
    for fpath in [ROOT / "index.html", *(ROOT / "css").glob("*.css"), *(ROOT / "js").glob("*.js")]:
        txt = fpath.read_text(encoding="utf-8")
        if abs_url_re.search(txt):
            errors.append(f"Root-absolute asset URL found in {fpath.name}")

    if not (ROOT / ".nojekyll").exists():
        errors.append("Missing .nojekyll file")

    # Size report
    images_mb = dir_size_bytes(ROOT / "images") / (1024 * 1024)
    assets_mb = dir_size_bytes(ROOT / "assets") / (1024 * 1024) if (ROOT / "assets").exists() else 0.0
    data_mb = sum(
        (ROOT / "data" / fn).stat().st_size for fn in ["taxonomy.json", "catalog.json", "ocr_search.json", "stats.json"]
    ) / (1024 * 1024)
    code_mb = (
        (ROOT / "index.html").stat().st_size + dir_size_bytes(ROOT / "css") + dir_size_bytes(ROOT / "js")
    ) / (1024 * 1024)
    total_site_mb = images_mb + assets_mb + data_mb + code_mb

    print("\n--- Disk Footprint (Published Site) ---")
    print(f"  images/ (8,449 JPEGs): {images_mb:.2f} MB")
    if assets_mb:
        print(f"  assets/: {assets_mb:.2f} MB")
    print(f"  data/ (published JSONs): {data_mb:.2f} MB")
    print(f"  html/css/js: {code_mb:.3f} MB")
    print(f"  TOTAL PUBLISHED SITE: {total_site_mb:.2f} MB (GitHub Pages limit: ~1024 MB)")

    print("\n--- Metadata Coverage ---")
    for k, v in cov.items():
        print(f"  {k:16s}: {v:5d} / {len(items)} ({v / len(items) * 100:.1f}%)")

    if errors:
        print("\nVERIFICATION FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print("\nALL CHECKS PASSED!")


if __name__ == "__main__":
    main()
