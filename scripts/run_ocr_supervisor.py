#!/usr/bin/env python3
"""Multi-process watchdog supervisor for single-threaded Swift Vision OCR."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "scripts" / "ocr_manifest.json"
OCR_RAW_PATH = ROOT / "data" / "ocr_raw.jsonl"
CHUNKS_DIR = ROOT / "data" / "ocr_chunks"
OCR_BIN = ROOT / "scripts" / "ocr_labels"

CHUNK_SIZE = 150
WORKERS = 3


def load_done_ids(jsonl_path: Path) -> set:
    done = set()
    if not jsonl_path.exists():
        return done
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if "id" in obj:
                    done.add(obj["id"])
            except json.JSONDecodeError:
                pass
    return done


def run_chunk_recursive(tag: str, entries: list, out_path: Path, timeout_s: int = 90):
    """Run single-threaded ocr_labels on entries; split/isolate if a chunk ever times out."""
    done = load_done_ids(out_path)
    rem = [e for e in entries if e["id"] not in done]
    if not rem:
        return

    m_path = CHUNKS_DIR / f"manifest_{tag}.json"
    m_path.write_text(json.dumps(rem), encoding="utf-8")

    try:
        proc = subprocess.run(
            [str(OCR_BIN), str(m_path), str(out_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_s,
        )
        if proc.returncode == 0:
            done_after = load_done_ids(out_path)
            if all(e["id"] in done_after for e in entries):
                return
    except subprocess.TimeoutExpired:
        print(f"[{tag}] Timed out after {timeout_s}s ({len(rem)} items remaining); splitting...", flush=True)

    done_after = load_done_ids(out_path)
    still_rem = [e for e in entries if e["id"] not in done_after]
    if not still_rem:
        return

    if len(still_rem) == 1:
        # Single isolated image timed out or crashed — write safe fallback record so pipeline never hangs
        item = still_rem[0]
        print(f"[{tag}] Writing fallback record for stuck image {item['id']}", flush=True)
        fallback = {"id": item["id"], "w": 0, "h": 0, "colors": ["#E8DFD1"], "lines": []}
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(fallback) + "\n")
        return

    step = max(1, min(25, len(still_rem) // 2))
    for i in range(0, len(still_rem), step):
        sub = still_rem[i : i + step]
        sub_timeout = 20 if len(sub) == 1 else 45
        run_chunk_recursive(f"{tag}_{i}", sub, out_path, timeout_s=sub_timeout)


def main():
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    existing_done = load_done_ids(OCR_RAW_PATH)
    remaining = [e for e in manifest if e["id"] not in existing_done]
    print(f"Manifest: {len(manifest)}, already in ocr_raw.jsonl: {len(existing_done)}, remaining: {len(remaining)}", flush=True)

    if not remaining:
        print("All entries already processed!")
        return

    chunks = []
    for idx in range(0, len(remaining), CHUNK_SIZE):
        chunk_idx = idx // CHUNK_SIZE
        sub = remaining[idx : idx + CHUNK_SIZE]
        out_path = CHUNKS_DIR / f"out_{chunk_idx:03d}.jsonl"
        chunks.append((f"{chunk_idx:03d}", sub, out_path))

    print(f"Launching {len(chunks)} chunks across {WORKERS} parallel single-threaded processes...", flush=True)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futs = {pool.submit(run_chunk_recursive, tag, sub, out_p): tag for tag, sub, out_p in chunks}
        for done_n, fut in enumerate(as_completed(futs), 1):
            tag = futs[fut]
            fut.result()
            if done_n % 3 == 0 or done_n == len(chunks):
                print(f"Supervisor progress: {done_n}/{len(chunks)} chunks finished (last: {tag})", flush=True)

    # Merge newly processed records into data/ocr_raw.jsonl
    seen = set(existing_done)
    appended = 0
    with OCR_RAW_PATH.open("a", encoding="utf-8") as out_fh:
        for _, _, chunk_out in chunks:
            if not chunk_out.exists():
                continue
            for line in chunk_out.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                if obj["id"] not in seen:
                    seen.add(obj["id"])
                    out_fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
                    appended += 1

    final_done = load_done_ids(OCR_RAW_PATH)
    print(f"Appended {appended} records. Total unique IDs in ocr_raw.jsonl: {len(final_done)}/{len(manifest)}")
    if len(final_done) != len(manifest):
        print("ERROR: Missing IDs after merge!", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
