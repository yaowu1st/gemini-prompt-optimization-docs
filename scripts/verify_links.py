#!/usr/bin/env python3
"""Concurrently verify HTTP reachability of all official URLs in data/catalog.json."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "catalog.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GeminiPromptDocsLinkChecker/2.0"


def probe_one(item: dict) -> dict:
    url = item["web_url"].split("#")[0]
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as resp:
                return {"id": item["id"], "url": item["web_url"], "final_url": resp.geturl(), "code": resp.status, "ok": 200 <= resp.status < 400}
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405):
                continue
            return {"id": item["id"], "url": item["web_url"], "final_url": url, "code": e.code, "ok": False}
        except Exception as e:
            if method == "HEAD":
                continue
            return {"id": item["id"], "url": item["web_url"], "final_url": url, "code": 0, "ok": False, "error": str(e)}
    return {"id": item["id"], "url": item["web_url"], "final_url": url, "code": 0, "ok": False}


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify all official Gemini prompt optimization URLs.")
    ap.add_argument("--report", type=Path, help="Optional path to write JSON health report")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items = catalog.get("resources", []) + catalog.get("portal_only_links", [])
    print(f"Verifying {len(items)} official URLs...")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(probe_one, items))

    ok_count = sum(1 for r in results if r["ok"])
    broken = [r for r in results if not r["ok"]]
    for r in results:
        tag = f"OK {r['code']}" if r["ok"] else f"WARN {r['code']}"
        print(f"[{tag:8s}] {r['id']} -> {r['url']}")

    if args.report:
        args.report.write_text(
            json.dumps({"total": len(results), "ok": ok_count, "broken": broken}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(f"\nLink Verification Summary: {ok_count}/{len(results)} reachable.")
    return 0 if not broken else 1


if __name__ == "__main__":
    sys.exit(main())
