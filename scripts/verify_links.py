#!/usr/bin/env python3
"""Verify that all official Gemini prompt optimization URLs in data/catalog.json are reachable."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "catalog.json"


def check_url(entry: dict) -> tuple[str, str, int, str]:
    url = entry["web_url"].split("#")[0]
    try:
        res = subprocess.run(
            ["curl", "-s", "-L", "-I", "--max-time", "12", "-o", os.devnull if "os" in globals() else "NUL", "-w", "%{http_code}", url],
            capture_output=True,
            text=True,
            timeout=15,
        )
        code = int(res.stdout.strip() or 0)
        return entry["id"], url, code, ""
    except Exception as exc:
        return entry["id"], url, 0, str(exc)


def main() -> int:
    import os
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items = catalog.get("resources", []) + catalog.get("portal_only_links", [])
    print(f"Checking {len(items)} official URLs...")

    def _probe(item: dict):
        url = item["web_url"].split("#")[0]
        res = subprocess.run(
            ["curl", "-s", "-L", "--max-time", "12", "-o", os.devnull, "-w", "%{http_code}", url],
            capture_output=True,
            text=True,
        )
        code = int(res.stdout.strip() or 0)
        return item["id"], item["web_url"], code

    ok = 0
    bad = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        for item_id, web_url, code in pool.map(_probe, items):
            if 200 <= code < 400:
                ok += 1
                print(f"[OK {code}] {item_id} -> {web_url}")
            else:
                bad.append((item_id, web_url, code))
                print(f"[WARN {code}] {item_id} -> {web_url}")

    print(f"\nResult: {ok}/{len(items)} reachable.")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
