#!/usr/bin/env python3
"""Build all ~680 taxonomy tree nodes and group them into 7 geographic batches for geocoding."""

import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_PATH = ROOT / "scripts" / "archive_source" / "list"
OUT_DIR = ROOT / "data" / "geo_batches"


def slugify(path: str) -> str:
    return path


def main():
    raw_lines = [line.strip().strip('"') for line in LIST_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    nodes = set()
    for raw in raw_lines:
        nfc = unicodedata.normalize("NFC", raw)
        parts = nfc.split("/")
        # parts[0] is "Monde", parts[-1] is filename
        folder_parts = parts[1:-1]
        for i in range(1, len(folder_parts) + 1):
            nodes.add("/".join(folder_parts[:i]))

    sorted_nodes = sorted(nodes)
    print(f"Total taxonomy nodes (continent -> leaf appellation): {len(sorted_nodes)}")

    batches = {
        "bordeaux": [],
        "loire": [],
        "bourgogne_beaujolais_champagne": [],
        "rhone_sud_provence_languedoc": [],
        "alsace_jura_france_other": [],
        "europe_other": [],
        "world_other": [],
    }

    for n in sorted_nodes:
        if n.startswith("Europe/France/Bordeaux"):
            batches["bordeaux"].append(n)
        elif n.startswith("Europe/France/Pays de la Loire"):
            batches["loire"].append(n)
        elif (
            n.startswith("Europe/France/Bourgogne")
            or n.startswith("Europe/France/Beaujolais")
            or n.startswith("Europe/France/Champagne")
        ):
            batches["bourgogne_beaujolais_champagne"].append(n)
        elif (
            n.startswith("Europe/France/Côtes-du-Rhône")
            or n.startswith("Europe/France/Provence")
            or n.startswith("Europe/France/Languedoc-Roussillon")
            or n.startswith("Europe/France/Sud-Ouest")
            or n.startswith("Europe/France/Corse")
        ):
            batches["rhone_sud_provence_languedoc"].append(n)
        elif n.startswith("Europe/France"):
            batches["alsace_jura_france_other"].append(n)
        elif n.startswith("Europe"):
            batches["europe_other"].append(n)
        else:
            batches["world_other"].append(n)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, items in batches.items():
        (OUT_DIR / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  Batch {name:32s}: {len(items):3d} nodes")


if __name__ == "__main__":
    main()
