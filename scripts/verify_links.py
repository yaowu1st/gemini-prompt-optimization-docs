#!/usr/bin/env python3
"""
Dual-channel (`web_url` + `raw_url`) concurrent link health, HTTP-200 soft-404 / meta-refresh /
auth-wall inspector, permanent redirect (`301`/`308`) self-healer, and orphan mirror verifier.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from mirror_lib.atomic_io import atomic_write_json
from mirror_lib.discovery import normalize_url_key
from mirror_lib.http_client import HttpClient, HttpFetchError
from mirror_lib.markdown_parser import detect_html_corruption, detect_url_corruption
from render_readme import render_all
from sync_mirrors import (
    _decode_html_bytes,
    _nontrivial_url_identity,
    _rewrite_mirror_frontmatter_for_healed_item,
    find_orphan_mirrors,
)

ROOT = SCRIPT_DIR.parent
BINARY_DOC_EXTENSIONS = (".pdf", ".zip", ".tar.gz", ".mp4", ".png", ".jpg", ".jpeg", ".webp")


def _probe_url(client: HttpClient, url: str, *, channel: str = "web") -> dict[str, Any]:
    """
    Probe reachability and content validity of `url`.
    Eliminates the `HEAD 200` Soft-404 / auth-wall blind spot by:
    1. Always checking `detect_url_corruption(resp.final_url)` on every response (including `HEAD`).
    2. Using `HEAD` first ONLY for explicit binary/PDF assets (and upgrading to `GET` if `HEAD`
       returns `text/html` or fails with `400/403/405/501`); for HTML/Markdown/Notebook endpoints,
       performing `GET` directly so HTTP-200 Soft-404s, `<meta http-equiv="refresh">` stubs,
       CAPTCHA pages, and raw-HTML disguises are 100% caught.
    """
    clean_url = url.split("#")[0]
    url_path_lower = urllib.parse.urlsplit(clean_url).path.lower()
    methods = ("HEAD", "GET") if url_path_lower.endswith(BINARY_DOC_EXTENSIONS) else ("GET",)

    for method in methods:
        try:
            resp = client.fetch(clean_url, method=method, timeout=15.0, retries=2)

            ok_u, url_reason = detect_url_corruption(resp.final_url)
            if not ok_u:
                return {
                    "url": url,
                    "final_url": resp.final_url,
                    "code": resp.status_code,
                    "ok": False,
                    "is_transient": False,
                    "permanent_redirect": False,
                    "error": url_reason,
                }

            ctype = resp.content_type.lower()
            if method == "HEAD":
                # If a binary URL unexpectedly returned text/html (or omitted Content-Type), inspect via GET!
                if "html" in ctype or not ctype:
                    continue
            else:
                head_bytes = resp.body.lstrip()[:64].lower()
                looks_like_html = (
                    "html" in ctype
                    or head_bytes.startswith((b"<!doctype html", b"<html", b"<head", b"<body"))
                )
                if channel == "raw" and looks_like_html:
                    return {
                        "url": url,
                        "final_url": resp.final_url,
                        "code": resp.status_code,
                        "ok": False,
                        "is_transient": False,
                        "permanent_redirect": False,
                        "error": f"raw_endpoint_returned_html ({resp.content_type or 'sniffed'})",
                    }
                if looks_like_html:
                    html_str = _decode_html_bytes(resp.body[:32768], resp.content_type)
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
                _nontrivial_url_identity(resp.final_url) != _nontrivial_url_identity(clean_url)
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
    web_res = _probe_url(client, item["web_url"], channel="web")
    raw_res: dict[str, Any] | None = None
    if check_raw and item.get("raw_url"):
        raw_res = _probe_url(client, item["raw_url"], channel="raw")

    overall_ok = web_res["ok"] and (raw_res["ok"] if raw_res is not None else True)
    return {
        "id": item["id"],
        "web": web_res,
        "raw": raw_res,
        "ok": overall_ok,
    }


def _apply_redirect_fixes(
    root: Path,
    results: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Atomically heal permanent `301`/`308` drifted URLs across `sources.json`, `catalog.json`, mirrors, and `README.md`."""
    sources_path = root / "data" / "sources.json"
    catalog_path = root / "data" / "catalog.json"
    if not sources_path.exists():
        return []

    sources_data = json.loads(sources_path.read_text(encoding="utf-8"))
    catalog_data = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else None
    cat_res_map = (
        {r["id"]: r for r in catalog_data.get("resources", [])}
        if isinstance(catalog_data, dict)
        else {}
    )
    cat_portal_map = (
        {p["id"]: p for p in catalog_data.get("portal_only_links", [])}
        if isinstance(catalog_data, dict)
        else {}
    )

    all_src_entries = (
        sources_data.get("curated_resources", [])
        + sources_data.get("discovered_resources", [])
        + sources_data.get("portal_only_links", [])
    )
    src_by_id = {it["id"]: it for it in all_src_entries if isinstance(it, dict) and "id" in it}
    known_norm = {
        normalize_url_key(it["web_url"]): it["id"]
        for it in all_src_entries
        if isinstance(it, dict) and it.get("web_url")
    }

    healed: list[dict[str, str]] = []
    for r in results:
        if not r["ok"]:
            continue
        iid = r["id"]
        src_item = src_by_id.get(iid)
        if src_item is None:
            continue

        w = r["web"]
        if w.get("permanent_redirect") and w.get("final_url"):
            orig_u = src_item["web_url"]
            frag = orig_u.split("#", 1)[1] if "#" in orig_u else ""
            new_u = f"{w['final_url']}#{frag}" if frag and "#" not in w["final_url"] else w["final_url"]
            owner = known_norm.get(normalize_url_key(new_u))
            if owner in (None, iid) and new_u != orig_u:
                src_item["web_url"] = new_u
                known_norm[normalize_url_key(new_u)] = iid
                healed.append({"id": iid, "field": "web_url", "from": orig_u, "to": new_u})
                if iid in cat_res_map:
                    cat_res_map[iid]["web_url"] = new_u
                    _rewrite_mirror_frontmatter_for_healed_item(root, src_item, cat_res_map[iid])
                elif iid in cat_portal_map:
                    cat_portal_map[iid]["web_url"] = new_u

    if healed:
        atomic_write_json(sources_path, sources_data)
        if isinstance(catalog_data, dict):
            atomic_write_json(catalog_path, catalog_data)
            render_all(root)

    return healed


def run_link_verification(
    *,
    root: Path = ROOT,
    check_raw: bool = True,
    fix_redirects: bool = False,
    report_path: Path | None = None,
    workers: int = 12,
    client: HttpClient | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run concurrent dual-channel link verification with optional `301`/`308` redirect self-healing."""
    catalog_path = root / "data" / "catalog.json"
    sources_path = root / "data" / "sources.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    items = catalog.get("resources", []) + catalog.get("portal_only_links", [])
    print(f"Verifying {len(items)} official entries (dual_channel_raw={check_raw}, workers={workers})...")

    owns_client = client is None
    http_client = client if client is not None else HttpClient(max_per_host=4)
    try:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            results = list(pool.map(lambda it: verify_entry(http_client, it, check_raw=check_raw), items))
        telemetry = http_client.get_telemetry_summary()
    finally:
        if owns_client:
            http_client.close()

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

    healed_redirects: list[dict[str, str]] = []
    if fix_redirects and redirect_drifts:
        healed_redirects = _apply_redirect_fixes(root, results)

    orphans: list[str] = []
    if sources_path.exists():
        sources_data = json.loads(sources_path.read_text(encoding="utf-8"))
        all_res = sources_data.get("curated_resources", []) + sources_data.get("discovered_resources", [])
        orphans = find_orphan_mirrors(root, all_res)

    summary_payload = {
        "total": len(results),
        "ok": ok_count,
        "broken_total": len(broken),
        "permanent_broken": permanent_broken,
        "transient_broken": transient_broken,
        "redirect_drifts": [
            {"id": r["id"], "from": r["web"]["url"], "to": r["web"]["final_url"]} for r in redirect_drifts
        ],
        "healed_redirects": healed_redirects,
        "orphan_files": orphans,
        "domain_telemetry": telemetry,
    }
    if report_path:
        atomic_write_json(report_path, summary_payload)

    print(
        f"\nLink Verification Summary: {ok_count}/{len(results)} OK | "
        f"permanent_errors={len(permanent_broken)} | transient_errors={len(transient_broken)} | "
        f"301_drifts={len(redirect_drifts)} | healed={len(healed_redirects)} | orphans={len(orphans)}"
    )
    return (0 if not permanent_broken else 1), summary_payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify official Gemini prompt optimization URLs (web + raw channels).")
    ap.add_argument("--report", type=Path, default=None, help="Optional path to write JSON health report")
    ap.add_argument("--web-only", action="store_true", help="Skip checking raw_url endpoints")
    ap.add_argument("--fix-redirects", action="store_true", help="Atomically update 301/308 drifted URLs in sources.json and catalog.json")
    ap.add_argument("--workers", type=int, default=12, help="Concurrent worker threads (default: 12)")
    args = ap.parse_args(argv)

    code, _ = run_link_verification(
        root=ROOT,
        check_raw=not args.web_only,
        fix_redirects=args.fix_redirects,
        report_path=args.report,
        workers=max(1, args.workers),
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
