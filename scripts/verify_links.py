#!/usr/bin/env python3
"""
Dual-channel (`web_url` + `raw_url`) concurrent link health, soft-404, permanent redirect (`301`/`308`),
and orphan mirror verifier powered by the shared Keep-Alive `HttpClient`.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from mirror_lib.atomic_io import atomic_write_json
from mirror_lib.discovery import normalize_url_key
from mirror_lib.http_client import HttpClient, HttpFetchError
from mirror_lib.markdown_parser import detect_html_corruption
from sync_mirrors import find_orphan_mirrors

ROOT = SCRIPT_DIR.parent
CATALOG_PATH = ROOT / "data" / "catalog.json"
SOURCES_PATH = ROOT / "data" / "sources.json"


def _probe_url(client: HttpClient, url: str) -> dict[str, Any]:
    clean_url = url.split("#")[0]
    for method in ("HEAD", "GET"):
        try:
            resp = client.fetch(clean_url, method=method, timeout=15.0, retries=2)
            # If GET returned HTML, also check for HTTP-200 soft-404 or auth wall
            if method == "GET" and "html" in resp.content_type.lower():
                html_str = resp.body[:16384].decode("utf-8", errors="replace")
                ok_html, reason = detect_html_corruption(html_str, resp.final_url)
                if not ok_html:
                    return {
                        "url": url,
                        "final_url": resp.final_url,
                        "code": resp.status_code,
                        "ok": False,
                        "is_transient": False,
                        "permanent_redirect": False,
                        "error": reason,
                    }

            perm_drift = resp.had_permanent_redirect and (
                normalize_url_key(resp.final_url) != normalize_url_key(clean_url)
            )
            return {
                "url": url,
                "final_url": resp.final_url,
                "code": resp.status_code,
                "ok": 200 <= resp.status_code < 400,
                "is_transient": False,
                "permanent_redirect": perm_drift,
                "redirect_chain": resp.redirect_chain,
            }
        except HttpFetchError as exc:
            if method == "HEAD" and exc.status_code in (400, 403, 405, 501):
                continue
            return {
                "url": url,
                "final_url": exc.final_url,
                "code": exc.status_code or 0,
                "ok": False,
                "is_transient": exc.is_transient,
                "permanent_redirect": False,
                "error": str(exc),
            }
        except Exception as exc:
            if method == "HEAD":
                continue
            return {
                "url": url,
                "final_url": clean_url,
                "code": 0,
                "ok": False,
                "is_transient": True,
                "permanent_redirect": False,
                "error": str(exc),
            }

    return {"url": url, "final_url": clean_url, "code": 0, "ok": False, "is_transient": False, "permanent_redirect": False}


def verify_entry(client: HttpClient, item: dict[str, Any], *, check_raw: bool = True) -> dict[str, Any]:
    web_res = _probe_url(client, item["web_url"])
    raw_res: dict[str, Any] | None = None
    if check_raw and item.get("raw_url"):
        raw_res = _probe_url(client, item["raw_url"])

    overall_ok = web_res["ok"] and (raw_res["ok"] if raw_res is not None else True)
    return {
        "id": item["id"],
        "web": web_res,
        "raw": raw_res,
        "ok": overall_ok,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify official Gemini prompt optimization URLs (web + raw channels).")
    ap.add_argument("--report", type=Path, default=None, help="Optional path to write JSON health report")
    ap.add_argument("--web-only", action="store_true", help="Skip checking raw_url endpoints")
    ap.add_argument("--workers", type=int, default=12, help="Concurrent worker threads (default: 12)")
    args = ap.parse_args(argv)

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items = catalog.get("resources", []) + catalog.get("portal_only_links", [])
    check_raw = not args.web_only
    print(f"Verifying {len(items)} official entries (dual_channel_raw={check_raw}, workers={args.workers})...")

    with HttpClient(max_per_host=4) as client:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            results = list(pool.map(lambda it: verify_entry(client, it, check_raw=check_raw), items))

    ok_count = sum(1 for r in results if r["ok"])
    broken = [r for r in results if not r["ok"]]
    permanent_broken = [
        r
        for r in broken
        if (not r["web"]["ok"] and not r["web"]["is_transient"])
        or (r["raw"] is not None and not r["raw"]["ok"] and not r["raw"]["is_transient"])
    ]
    transient_broken = [r for r in broken if r not in permanent_broken]
    redirect_drifts = [r for r in results if r["web"].get("permanent_redirect")]

    for r in results:
        w = r["web"]
        raw = r["raw"]
        raw_tag = ""
        if raw is not None:
            raw_tag = f" | raw:{raw['code']}" if raw["ok"] else f" | raw:ERR({raw['code']})"
        drift_tag = f" [301-> {w['final_url']}]" if w.get("permanent_redirect") else ""
        status_label = f"OK {w['code']}" if r["ok"] else f"WARN {w['code']}"
        print(f"[{status_label:8s}] {r['id']} -> {w['url']}{raw_tag}{drift_tag}")

    orphans: list[str] = []
    if SOURCES_PATH.exists():
        sources_data = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
        all_res = sources_data.get("curated_resources", []) + sources_data.get("discovered_resources", [])
        orphans = find_orphan_mirrors(ROOT, all_res)

    summary_payload = {
        "total": len(results),
        "ok": ok_count,
        "broken_total": len(broken),
        "permanent_broken": permanent_broken,
        "transient_broken": transient_broken,
        "redirect_drifts": [
            {"id": r["id"], "from": r["web"]["url"], "to": r["web"]["final_url"]} for r in redirect_drifts
        ],
        "orphan_files": orphans,
    }
    if args.report:
        atomic_write_json(args.report, summary_payload)

    print(
        f"\nLink Verification Summary: {ok_count}/{len(results)} OK | "
        f"permanent_errors={len(permanent_broken)} | transient_errors={len(transient_broken)} | "
        f"301_drifts={len(redirect_drifts)} | orphans={len(orphans)}"
    )
    return 0 if not permanent_broken else 1


if __name__ == "__main__":
    sys.exit(main())
