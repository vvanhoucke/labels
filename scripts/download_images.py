#!/usr/bin/env python3
"""Download all 8,449 wine label images from Google Drive into sharded directories."""

import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_PATH = ROOT / "scripts" / "archive_source" / "list"
DRIVE_JSON_PATH = ROOT / "scripts" / "archive_source" / "static_images_all.json"
IMAGES_DIR = ROOT / "images"
MANIFEST_PATH = ROOT / "scripts" / "ocr_manifest.json"


def build_jobs():
    """Match raw list lines via MD5 to Drive file IDs and expected sizes."""
    raw_lines = [line.strip().strip('"') for line in LIST_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    drive_items = json.loads(DRIVE_JSON_PATH.read_text(encoding="utf-8"))
    by_name = {item["name"]: (item["id"], int(item.get("size", 0))) for item in drive_items}

    jobs = []
    seen = set()
    for raw_line in raw_lines:
        h = hashlib.md5(raw_line.encode("utf-8")).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        filename = f"{h}.jpg"
        if filename not in by_name:
            raise KeyError(f"Missing Drive file for {raw_line} ({filename})")
        file_id, expected_size = by_name[filename]
        out_path = IMAGES_DIR / h[:2] / filename
        jobs.append((h, file_id, expected_size, out_path, raw_line))
    return jobs


def download_one(job):
    """Download a single JPEG if missing or mismatched in size, with retries."""
    h, file_id, expected_size, out_path, _ = job
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and expected_size > 0 and out_path.stat().st_size == expected_size:
        return "skipped", h

    tmp_path = out_path.with_suffix(".tmp")
    for attempt in range(1, 5):
        if tmp_path.exists():
            tmp_path.unlink()
        proc = subprocess.run(
            ["gdrive", "readonly", "download", file_id, "--out", str(tmp_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if proc.returncode == 0 and tmp_path.exists() and tmp_path.stat().st_size > 0:
            if expected_size == 0 or tmp_path.stat().st_size == expected_size:
                os.replace(tmp_path, out_path)
                return "downloaded", h
        time.sleep(min(12.0, 1.5 * (2 ** (attempt - 1))))

    if tmp_path.exists():
        tmp_path.unlink()
    return "failed", h


def main():
    jobs = build_jobs()
    print(f"Prepared {len(jobs)} image jobs (unique MD5 hashes).")

    downloaded = 0
    skipped = 0
    failed = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(download_one, job): job for job in jobs}
        for idx, fut in enumerate(as_completed(futures), 1):
            status, h = fut.result()
            if status == "downloaded":
                downloaded += 1
            elif status == "skipped":
                skipped += 1
            else:
                failed.append(h)
            if idx % 500 == 0 or idx == len(jobs):
                print(
                    f"Progress: {idx}/{len(jobs)} | downloaded={downloaded} skipped={skipped} failed={len(failed)}",
                    flush=True,
                )

    if failed:
        print(f"ERROR: {len(failed)} downloads failed: {failed[:10]}", file=sys.stderr)
        sys.exit(1)

    manifest = [{"id": h, "path": str(out_path)} for h, _, _, out_path, _ in jobs]
    MANIFEST_PATH.write_text(json.dumps(manifest), encoding="utf-8")

    total_bytes = sum(out_path.stat().st_size for _, _, _, out_path, _ in jobs)
    print(f"All {len(jobs)} images verified! Total size: {total_bytes / (1024 * 1024):.1f} MB")
    print(f"Wrote OCR manifest to {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
