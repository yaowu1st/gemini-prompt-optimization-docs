#!/usr/bin/env python3
"""
Production incremental crawler, native-Markdown resolver, strict offline integrity gate,
retired-model lifecycle pruner (with blast-radius circuit breaker), redirect/raw-URL
self-healer, and zero-duplicate-download auto-discovery orchestrator.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from mirror_lib.atomic_io import (
    atomic_write_bytes,
    atomic_write_json,
    build_frontmatter,
    extract_markdown_body_bytes,
    is_safe_relative_mirror_path,
    sha256_hex,
)
from mirror_lib.discovery import discover_new_resources, normalize_url_key
from mirror_lib.http_client import HttpClient, HttpFetchError, HttpResponse
from mirror_lib.markdown_parser import (
    candidate_native_markdown_urls,
    convert_html_to_markdown,
    detect_html_corruption,
    detect_url_corruption,
    is_suspicious_shrinkage,
    validate_extracted_markdown,
    validate_notebook_bytes,
    validate_raw_markdown_bytes,
)
from mirror_lib.model_lifecycle import (
    ModelLifecycleRegistry,
    extract_H1_from_markdown_or_notebook,
)
from render_readme import VALID_CATEGORY_KEYS, build_expected_outputs, render_all

ROOT = SCRIPT_DIR.parent
VALID_EXTENSIONS = frozenset({"md", "ipynb", "txt"})
DEFAULT_MAX_PRUNE_COUNT = 5
DEFAULT_MAX_PRUNE_RATIO = 0.05
DEFAULT_PERMANENT_FAILURE_THRESHOLD = 2


def _decode_html_bytes(data: bytes, content_type: str = "") -> str:
    """Decode HTML bytes honoring HTTP `charset=` or `<meta charset>` with safe UTF-8 fallback."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")

    declared = ""
    m_ct = re.search(r"charset\s*=\s*['\"]?([a-zA-Z0-9._-]+)", content_type or "", flags=re.IGNORECASE)
    if m_ct:
        declared = m_ct.group(1).strip()
    if not declared:
        m_meta = re.search(rb"<meta\b[^>]*charset\s*=\s*['\"]?([a-zA-Z0-9._-]+)", data[:2048], flags=re.IGNORECASE)
        if m_meta:
            declared = m_meta.group(1).decode("ascii", errors="ignore").strip()

    if declared and declared.lower() not in ("utf-8", "utf8"):
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            try:
                return data.decode(declared, errors="replace")
            except LookupError:
                return data.decode("utf-8", errors="replace")

    return data.decode("utf-8", errors="replace")


def _nontrivial_url_identity(url: str) -> str:
    """Normalize trivial trailing-slash / `?hl=` differences while keeping host & path distinct."""
    parsed = urllib.parse.urlsplit(url.strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "/").rstrip("/") or "/"
    kept_q = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() != "hl" and not k.lower().startswith("utm_")
    ]
    q_str = urllib.parse.urlencode(sorted(kept_q))
    return f"{parsed.scheme.lower() or 'https'}://{host}{path}" + (f"?{q_str}" if q_str else "")


def find_orphan_mirrors(root: Path, all_resources: list[dict[str, Any]]) -> list[str]:
    """Identify files under `mirrors/` that are not referenced by any entry in `sources.json`."""
    mirrors_dir = root / "mirrors"
    if not mirrors_dir.exists():
        return []
    expected = {
        f"mirrors/{r['cat']}/{r['id']}.{r['ext']}"
        for r in all_resources
        if isinstance(r, dict) and r.get("cat") and r.get("id") and r.get("ext")
    }
    actual = {p.relative_to(root).as_posix() for p in mirrors_dir.rglob("*") if p.is_file()}
    return sorted(actual - expected)


def validate_sources_schema(sources_data: Any) -> list[dict[str, Any]]:
    """
    Validate `data/sources.json` schema, legal category/extension enums, cross-OS path safety,
    global ID uniqueness, and normalized `web_url` uniqueness.
    """
    errors: list[dict[str, Any]] = []
    if not isinstance(sources_data, dict):
        return [{"id": "__sources__", "issue": "sources_root_not_object", "path": "data/sources.json"}]

    sections = (
        ("curated_resources", True),
        ("discovered_resources", True),
        ("portal_only_links", False),
    )
    seen_ids: dict[str, str] = {}
    seen_url_keys: dict[str, str] = {}

    for sec_name, requires_ext in sections:
        items = sources_data.get(sec_name, [])
        if not isinstance(items, list):
            errors.append({"id": f"__{sec_name}__", "issue": f"{sec_name}_not_list", "path": "data/sources.json"})
            continue

        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(
                    {"id": f"{sec_name}[{idx}]", "issue": "entry_not_object", "path": "data/sources.json"}
                )
                continue

            req_keys = ("id", "cat", "title_zh", "title_en", "web_url") + (("ext",) if requires_ext else ())
            missing = [k for k in req_keys if not isinstance(item.get(k), str) or not str(item.get(k)).strip()]
            item_id = str(item.get("id") or f"{sec_name}[{idx}]").strip()
            if missing:
                errors.append(
                    {
                        "id": item_id,
                        "issue": f"missing_required_fields ({','.join(missing)})",
                        "path": "data/sources.json",
                    }
                )
                continue

            if item_id in seen_ids:
                errors.append(
                    {
                        "id": item_id,
                        "issue": f"duplicate_id (conflicts with {seen_ids[item_id]})",
                        "path": "data/sources.json",
                    }
                )
            else:
                seen_ids[item_id] = sec_name

            cat = item["cat"].strip()
            if cat not in VALID_CATEGORY_KEYS:
                errors.append(
                    {"id": item_id, "issue": f"invalid_category ({cat})", "path": "data/sources.json"}
                )

            web_url = item["web_url"].strip()
            parsed_w = urllib.parse.urlsplit(web_url)
            if parsed_w.scheme.lower() not in ("http", "https") or not parsed_w.hostname:
                errors.append(
                    {"id": item_id, "issue": f"invalid_web_url ({web_url})", "path": "data/sources.json"}
                )
            else:
                norm_u = normalize_url_key(web_url)
                dedup_key = f"{norm_u}#{parsed_w.fragment.lower()}" if parsed_w.fragment else norm_u
                if dedup_key in seen_url_keys:
                    errors.append(
                        {
                            "id": item_id,
                            "issue": f"duplicate_normalized_web_url (conflicts with {seen_url_keys[dedup_key]})",
                            "path": "data/sources.json",
                        }
                    )
                else:
                    seen_url_keys[dedup_key] = item_id

            if requires_ext:
                ext = item["ext"].strip()
                if ext not in VALID_EXTENSIONS:
                    errors.append(
                        {"id": item_id, "issue": f"invalid_ext ({ext})", "path": "data/sources.json"}
                    )
                rel_p = f"mirrors/{cat}/{item_id}.{ext}"
                safe_ok, safe_reason = is_safe_relative_mirror_path(rel_p)
                if not safe_ok:
                    errors.append(
                        {"id": item_id, "issue": f"unsafe_mirror_path ({safe_reason})", "path": rel_p}
                    )

    return errors


def verify_local_integrity(
    root: Path,
    sources_data: dict[str, Any],
    catalog_data: dict[str, Any],
    *,
    check_rendered_files: bool = True,
) -> dict[str, Any]:
    """
    Strict offline `--check` gate verifying:
    1. `data/sources.json` schema, categories, path safety, unique `id` & unique `web_url`
    2. Mirror file existence, byte size, full-file `sha256`, AND frontmatter-stripped `body_sha256`
    3. `.ipynb` JSON schema & `.md` UTF-8 + YAML frontmatter integrity
    4. `README.md` & `data/catalog.csv` byte-for-byte synchronization with `data/catalog.json`
    5. Zero untracked orphan files under `mirrors/`
    """
    errors: list[dict[str, Any]] = validate_sources_schema(sources_data)

    curated = sources_data.get("curated_resources", []) if isinstance(sources_data, dict) else []
    discovered = sources_data.get("discovered_resources", []) if isinstance(sources_data, dict) else []
    all_resources = [
        r
        for r in (curated if isinstance(curated, list) else []) + (discovered if isinstance(discovered, list) else [])
        if isinstance(r, dict) and r.get("id") and r.get("cat") and r.get("ext")
    ]
    cat_map = {
        r["id"]: r
        for r in (catalog_data.get("resources", []) if isinstance(catalog_data, dict) else [])
        if isinstance(r, dict) and "id" in r
    }

    if isinstance(catalog_data, dict) and len(cat_map) != len(all_resources):
        extra_in_cat = sorted(set(cat_map.keys()) - {r["id"] for r in all_resources})
        for eid in extra_in_cat:
            errors.append({"id": eid, "issue": "stale_entry_in_catalog_not_in_sources", "path": "data/catalog.json"})

    checked = 0
    for item in all_resources:
        checked += 1
        item_id = item["id"]
        rel_path = f"mirrors/{item['cat']}/{item_id}.{item['ext']}"
        disk_path = root / rel_path
        meta = cat_map.get(item_id)

        if meta is None:
            errors.append({"id": item_id, "issue": "missing_in_catalog_json", "path": rel_path})
            continue
        if not disk_path.exists():
            errors.append({"id": item_id, "issue": "missing_file_on_disk", "path": rel_path})
            continue

        raw_bytes = disk_path.read_bytes()
        actual_size = len(raw_bytes)
        actual_sha = sha256_hex(raw_bytes)

        if meta.get("bytes") != actual_size:
            errors.append(
                {
                    "id": item_id,
                    "issue": f"byte_size_mismatch (catalog={meta.get('bytes')}, disk={actual_size})",
                    "path": rel_path,
                }
            )
        if meta.get("sha256") != actual_sha:
            errors.append({"id": item_id, "issue": "sha256_mismatch", "path": rel_path})

        body_bytes = extract_markdown_body_bytes(raw_bytes) if item["ext"] == "md" else raw_bytes
        actual_body_sha = sha256_hex(body_bytes)
        expected_body_sha = meta.get("body_sha256")
        if not expected_body_sha or expected_body_sha != actual_body_sha:
            errors.append(
                {
                    "id": item_id,
                    "issue": f"body_sha256_mismatch (catalog={expected_body_sha}, disk={actual_body_sha})",
                    "path": rel_path,
                }
            )

        if item["ext"] == "ipynb":
            ok, reason = validate_notebook_bytes(raw_bytes)
            if not ok:
                errors.append({"id": item_id, "issue": reason, "path": rel_path})
        elif item["ext"] == "md":
            try:
                text = raw_bytes.decode("utf-8")
            except UnicodeDecodeError as exc:
                errors.append({"id": item_id, "issue": f"invalid_utf8 ({exc})", "path": rel_path})
                continue
            if not text.startswith("---\n") or "\n---\n" not in text[4:]:
                errors.append({"id": item_id, "issue": "missing_yaml_frontmatter", "path": rel_path})

    if check_rendered_files and isinstance(catalog_data, dict) and catalog_data.get("resources") is not None:
        expected_csv, expected_readme = build_expected_outputs(catalog_data)
        csv_path = root / "data" / "catalog.csv"
        readme_path = root / "README.md"
        if not csv_path.exists() or csv_path.read_bytes() != expected_csv:
            errors.append(
                {
                    "id": "__catalog_csv__",
                    "issue": "catalog_csv_out_of_sync_with_catalog_json",
                    "path": "data/catalog.csv",
                }
            )
        if not readme_path.exists() or readme_path.read_bytes() != expected_readme:
            errors.append(
                {
                    "id": "__readme__",
                    "issue": "readme_out_of_sync_with_catalog_json",
                    "path": "README.md",
                }
            )

    orphans = find_orphan_mirrors(root, all_resources)
    return {
        "checked_count": checked,
        "error_count": len(errors),
        "errors": errors,
        "orphan_files": orphans,
        "ok": len(errors) == 0 and len(orphans) == 0,
    }


def _preserve_cached_etag(
    *,
    content_changed: bool,
    prev_meta: dict[str, Any] | None,
    new_etag: str | None,
    new_last_modified: str | None,
) -> tuple[str | None, str | None]:
    """
    Prevent dynamic per-request weak ETags (`W/"..."` session nonces on SSR sites)
    from causing noisy `catalog.json` diffs when body SHA-256 did not change.
    """
    prev_etag = (prev_meta or {}).get("etag")
    prev_lm = (prev_meta or {}).get("last_modified")
    if not content_changed and prev_meta is not None:
        if prev_etag is not None or prev_lm is not None:
            return prev_etag, prev_lm
    return new_etag, new_last_modified


def _extract_local_lifecycle_signals(root: Path, item: dict[str, Any]) -> tuple[str, str]:
    """Read H1 heading and page-top lead text from an existing local mirror file on disk."""
    ext = item.get("ext", "")
    if not ext or not item.get("cat") or not item.get("id"):
        return "", ""
    p = root / f"mirrors/{item['cat']}/{item['id']}.{ext}"
    if not p.exists():
        return "", ""
    try:
        raw = p.read_bytes()
    except OSError:
        return "", ""
    body = extract_markdown_body_bytes(raw) if ext == "md" else raw
    h1 = extract_H1_from_markdown_or_notebook(body, ext)
    md_head = body[:6144].decode("utf-8", errors="replace") if ext == "md" else ""
    return h1, md_head


def _is_github_blob_confirmed_missing(item: dict[str, Any], repo_blob_paths: dict[str, set[str]]) -> bool:
    """Return True if `item` is a GitHub `main` blob whose repo tree was scanned in full and lacks the path."""
    if not repo_blob_paths:
        return False
    parsed = urllib.parse.urlsplit(str(item.get("web_url", "")))
    if (parsed.hostname or "").lower() != "github.com":
        return False
    parts = [seg for seg in (parsed.path or "").split("/") if seg]
    if len(parts) >= 5 and parts[2] == "blob" and parts[3] in ("main", "master"):
        repo_key = f"{parts[0].lower()}/{parts[1].lower()}"
        blobs = repo_blob_paths.get(repo_key)
        if blobs is not None:
            rel_blob = "/".join(parts[4:])
            return rel_blob not in blobs
    return False


def sync_one(
    client: HttpClient,
    item: dict[str, Any],
    prev_meta: dict[str, Any] | None,
    *,
    root: Path = ROOT,
    force: bool = False,
    today: str,
    prefetched: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Sync a single documentation or notebook resource with:
    1. Prefetched response reuse (zero duplicate HTTP downloads during `--discover`)
    2. Native Markdown auto-probing (`.md.txt` / `.md` / raw GitHub) before HTML fallback
    3. Conditional HTTP `304 Not Modified` + deterministic `body_sha256` zero-diff comparison
    4. Anti-corruption guards & lifecycle signal capture (H1, lead text, redirects, consecutive 404s)
    5. Atomic disk writes (`os.replace`) and transient vs permanent failure classification
    """
    rel_path = f"mirrors/{item['cat']}/{item['id']}.{item['ext']}"
    prev_perm_fails = int((prev_meta or {}).get("consecutive_permanent_failures") or 0)
    safe_ok, safe_reason = is_safe_relative_mirror_path(rel_path)
    if not safe_ok:
        return {
            "id": item["id"],
            "cat": item["cat"],
            "title_zh": item["title_zh"],
            "title_en": item["title_en"],
            "web_url": item["web_url"],
            "raw_url": item.get("raw_url"),
            "ext": item["ext"],
            "local_path": rel_path,
            "source_mode": None,
            "status": "failed",
            "bytes": 0,
            "sha256": "",
            "body_sha256": "",
            "etag": None,
            "last_modified": None,
            "archived_at": today,
            "consecutive_permanent_failures": prev_perm_fails,
            "sync_action": "failed",
            "error_kind": "permanent_error",
            "diagnostic": f"unsafe_mirror_path ({safe_reason})",
            "redirect_drift": None,
            "resolved_raw_url": None,
            "had_permanent_redirect": False,
            "final_web_url": None,
            "h1_title": "",
            "md_head_text": "",
        }

    out_path = root / rel_path
    has_local = out_path.exists() and out_path.stat().st_size > 80
    local_bytes = out_path.read_bytes() if has_local else b""
    local_body_bytes = (extract_markdown_body_bytes(local_bytes) if item["ext"] == "md" else local_bytes) if has_local else b""
    prev_body_bytes_len = len(local_body_bytes)
    cached_h1 = extract_H1_from_markdown_or_notebook(local_body_bytes, item["ext"]) if has_local else ""
    cached_md_head = local_body_bytes[:6144].decode("utf-8", errors="replace") if (has_local and item["ext"] == "md") else ""

    prev_sha = (prev_meta or {}).get("body_sha256") or (prev_meta or {}).get("sha256") or ""
    prev_archived_at = (prev_meta or {}).get("archived_at") or today
    prev_mode = (prev_meta or {}).get("source_mode")

    record: dict[str, Any] = {
        "id": item["id"],
        "cat": item["cat"],
        "title_zh": item["title_zh"],
        "title_en": item["title_en"],
        "web_url": item["web_url"],
        "raw_url": item.get("raw_url"),
        "ext": item["ext"],
        "local_path": rel_path,
        "source_mode": prev_mode,
        "status": "failed",
        "bytes": len(local_bytes) if has_local else 0,
        "sha256": sha256_hex(local_bytes) if has_local else (prev_meta or {}).get("sha256", ""),
        "body_sha256": prev_sha,
        "etag": (prev_meta or {}).get("etag"),
        "last_modified": (prev_meta or {}).get("last_modified"),
        "archived_at": prev_archived_at,
        "consecutive_permanent_failures": 0,
        # Transient runtime diagnostics (stripped before writing catalog.json)
        "sync_action": "failed",
        "error_kind": None,
        "diagnostic": None,
        "redirect_drift": None,
        "resolved_raw_url": None,
        "had_permanent_redirect": False,
        "final_web_url": None,
        "h1_title": cached_h1,
        "md_head_text": cached_md_head,
    }

    raw_candidates: list[str] = []
    if item.get("raw_url"):
        raw_candidates.append(item["raw_url"])
    if item["ext"] == "md":
        for cand in candidate_native_markdown_urls(item["web_url"]):
            if cand not in raw_candidates:
                raw_candidates.append(cand)

    last_failure_transient = False
    last_failure_msg = ""

    # ========================================================================
    # PATH 1: Native Raw Markdown / Jupyter Notebook / Plain Text
    # ========================================================================
    for idx, cand_raw_url in enumerate(raw_candidates):
        is_primary_raw = (item.get("raw_url") == cand_raw_url) or (idx == 0 and prev_mode == "raw_markdown_or_ipynb")
        use_cond = has_local and not force and prev_mode == "raw_markdown_or_ipynb" and is_primary_raw
        try:
            pre_raw: HttpResponse | None = (
                prefetched.get("raw_resp")
                if (prefetched and prefetched.get("raw_url") == cand_raw_url and prefetched.get("raw_resp") is not None)
                else None
            )
            if pre_raw is not None:
                resp = pre_raw
            else:
                resp = client.fetch(
                    cand_raw_url,
                    etag=(prev_meta or {}).get("etag") if use_cond else None,
                    last_modified=(prev_meta or {}).get("last_modified") if use_cond else None,
                    retries=3 if is_primary_raw else 1,
                    timeout=22.0 if is_primary_raw else 10.0,
                )

            if resp.had_permanent_redirect and _nontrivial_url_identity(resp.final_url) != _nontrivial_url_identity(cand_raw_url):
                record["had_permanent_redirect"] = True
                record["final_web_url"] = re.sub(r"\.md(?:\.txt)?$", "", resp.final_url)

            if resp.status_code == 304 and has_local:
                record["status"] = "ok"
                record["sync_action"] = "not_modified_304"
                record["etag"] = (prev_meta or {}).get("etag") or resp.etag
                record["last_modified"] = (prev_meta or {}).get("last_modified") or resp.last_modified
                if not item.get("raw_url"):
                    record["resolved_raw_url"] = cand_raw_url
                return record

            data = resp.body
            if item["ext"] == "ipynb":
                valid, reason = validate_notebook_bytes(data)
            elif item["ext"] == "md":
                valid, reason = validate_raw_markdown_bytes(data, resp.content_type)
            else:
                valid, reason = (len(data) >= 80, "ok" if len(data) >= 80 else "text_too_short")

            if not valid:
                if item.get("raw_url") == cand_raw_url:
                    last_failure_msg = f"raw_validation_failed ({reason})"
                continue

            record["h1_title"] = extract_H1_from_markdown_or_notebook(data, item["ext"]) or cached_h1
            if item["ext"] == "md":
                record["md_head_text"] = data[:6144].decode("utf-8", errors="replace")

            same_mode = prev_mode == "raw_markdown_or_ipynb"
            if has_local and not force and is_suspicious_shrinkage(prev_body_bytes_len, len(data), same_source_mode=same_mode):
                # Allow legitimate retirement evaluation if upstream became a short retirement tombstone,
                # otherwise protect healthy mirror via shrinkage guard!
                record["status"] = "ok"
                record["sync_action"] = "shrunk_guarded"
                record["error_kind"] = "shrinkage_guard"
                record["diagnostic"] = f"Rejected suspicious shrinkage from {prev_body_bytes_len}B to {len(data)}B on {cand_raw_url}"
                return record

            new_body_sha = sha256_hex(data)
            content_changed = (new_body_sha != prev_sha) or not has_local
            archived_date = today if (content_changed and prev_sha and same_mode) else prev_archived_at

            if item["ext"] == "md":
                effective_raw_for_fm = item.get("raw_url") or cand_raw_url
                final_bytes = (
                    build_frontmatter(item, archived_date, "official_markdown", raw_source_url=effective_raw_for_fm)
                    + data
                )
            else:
                final_bytes = data

            new_file_sha = sha256_hex(final_bytes)
            if not has_local or sha256_hex(local_bytes) != new_file_sha:
                atomic_write_bytes(out_path, final_bytes)
                record["sync_action"] = "updated" if has_local else "created"
            else:
                record["sync_action"] = "unchanged_hash"

            kept_etag, kept_lm = _preserve_cached_etag(
                content_changed=(record["sync_action"] in ("created", "updated")),
                prev_meta=prev_meta,
                new_etag=resp.etag,
                new_last_modified=resp.last_modified,
            )
            if not item.get("raw_url"):
                record["resolved_raw_url"] = cand_raw_url
            record.update(
                {
                    "source_mode": "raw_markdown_or_ipynb",
                    "status": "ok",
                    "bytes": len(final_bytes),
                    "sha256": new_file_sha,
                    "body_sha256": new_body_sha,
                    "etag": kept_etag,
                    "last_modified": kept_lm,
                    "archived_at": archived_date,
                    "consecutive_permanent_failures": 0,
                }
            )
            return record

        except HttpFetchError as exc:
            if item.get("raw_url") == cand_raw_url:
                last_failure_transient = exc.is_transient
                last_failure_msg = f"raw_http_error ({exc})"
            continue
        except Exception as exc:
            if item.get("raw_url") == cand_raw_url:
                last_failure_transient = True
                last_failure_msg = f"raw_unexpected_error ({exc})"
            continue

    # ========================================================================
    # PATH 2: Fallback Web URL (DOM Extraction / Direct Download)
    # ========================================================================
    clean_web = item["web_url"].split("#")[0]
    use_web_cond = has_local and not force and prev_mode in ("html_extracted", "direct_download")
    try:
        pre_web: HttpResponse | None = (
            prefetched.get("web_resp")
            if (prefetched and prefetched.get("web_url") == clean_web and prefetched.get("web_resp") is not None)
            else None
        )
        if pre_web is not None:
            resp = pre_web
        else:
            resp = client.fetch(
                clean_web,
                etag=(prev_meta or {}).get("etag") if use_web_cond else None,
                last_modified=(prev_meta or {}).get("last_modified") if use_web_cond else None,
            )

        ok_final_u, _ = detect_url_corruption(resp.final_url)
        if (
            ok_final_u
            and resp.had_permanent_redirect
            and _nontrivial_url_identity(resp.final_url) != _nontrivial_url_identity(clean_web)
        ):
            frag = item["web_url"].split("#", 1)[1] if "#" in item["web_url"] else ""
            target_healed = f"{resp.final_url}#{frag}" if frag and "#" not in resp.final_url else resp.final_url
            record["redirect_drift"] = {"from": item["web_url"], "to": target_healed}
            record["had_permanent_redirect"] = True
            record["final_web_url"] = resp.final_url

        if resp.status_code == 304 and has_local:
            record["status"] = "ok"
            record["sync_action"] = "not_modified_304"
            record["etag"] = (prev_meta or {}).get("etag") or resp.etag
            record["last_modified"] = (prev_meta or {}).get("last_modified") or resp.last_modified
            return record

        data = resp.body
        if item["ext"] in ("ipynb", "txt"):
            if item["ext"] == "ipynb":
                valid, reason = validate_notebook_bytes(data)
                if not valid:
                    raise HttpFetchError(f"Invalid notebook payload: {reason}", url=clean_web, is_transient=False)
                record["h1_title"] = extract_H1_from_markdown_or_notebook(data, "ipynb") or cached_h1
            elif len(data) < 80:
                raise HttpFetchError("Direct text payload too short", url=clean_web, is_transient=False)

            same_mode = prev_mode == "direct_download"
            if has_local and not force and is_suspicious_shrinkage(prev_body_bytes_len, len(data), same_source_mode=same_mode):
                record["status"] = "ok"
                record["sync_action"] = "shrunk_guarded"
                record["error_kind"] = "shrinkage_guard"
                record["diagnostic"] = f"Rejected suspicious shrinkage from {prev_body_bytes_len}B to {len(data)}B"
                return record

            new_sha = sha256_hex(data)
            if not has_local or sha256_hex(local_bytes) != new_sha:
                atomic_write_bytes(out_path, data)
                record["sync_action"] = "updated" if has_local else "created"
            else:
                record["sync_action"] = "unchanged_hash"

            kept_etag, kept_lm = _preserve_cached_etag(
                content_changed=(record["sync_action"] in ("created", "updated")),
                prev_meta=prev_meta,
                new_etag=resp.etag,
                new_last_modified=resp.last_modified,
            )
            record.update(
                {
                    "source_mode": "direct_download",
                    "status": "ok",
                    "bytes": len(data),
                    "sha256": new_sha,
                    "body_sha256": new_sha,
                    "etag": kept_etag,
                    "last_modified": kept_lm,
                    "consecutive_permanent_failures": 0,
                }
            )
            return record

        html_str = _decode_html_bytes(data, resp.content_type)
        ok_html, reason_html = detect_html_corruption(html_str, resp.final_url)
        if not ok_html:
            raise HttpFetchError(
                reason_html, url=clean_web, status_code=resp.status_code, is_transient=False, final_url=resp.final_url
            )

        extracted_md = convert_html_to_markdown(html_str, base_url=resp.final_url)
        ok_md, reason_md = validate_extracted_markdown(extracted_md)
        if not ok_md:
            raise HttpFetchError(
                reason_md, url=clean_web, status_code=resp.status_code, is_transient=False, final_url=resp.final_url
            )

        record["h1_title"] = extract_H1_from_markdown_or_notebook(extracted_md.encode("utf-8"), "md") or cached_h1
        record["md_head_text"] = extracted_md[:6144]

        md_body = f"> 原文官方链接：{item['web_url']}\n\n{extracted_md}\n"
        body_bytes = md_body.encode("utf-8")

        same_mode = prev_mode == "html_extracted"
        if has_local and not force and is_suspicious_shrinkage(prev_body_bytes_len, len(body_bytes), same_source_mode=same_mode):
            record["status"] = "ok"
            record["sync_action"] = "shrunk_guarded"
            record["error_kind"] = "shrinkage_guard"
            record["diagnostic"] = f"Rejected suspicious HTML extraction shrinkage from {prev_body_bytes_len}B to {len(body_bytes)}B"
            return record

        new_body_sha = sha256_hex(body_bytes)
        content_changed = (new_body_sha != prev_sha) or not has_local
        archived_date = today if (content_changed and prev_sha and same_mode) else prev_archived_at
        final_bytes = build_frontmatter(item, archived_date, "html_extracted_snapshot") + body_bytes
        new_file_sha = sha256_hex(final_bytes)

        if not has_local or sha256_hex(local_bytes) != new_file_sha:
            atomic_write_bytes(out_path, final_bytes)
            record["sync_action"] = "updated" if has_local else "created"
        else:
            record["sync_action"] = "unchanged_hash"

        kept_etag, kept_lm = _preserve_cached_etag(
            content_changed=(record["sync_action"] in ("created", "updated")),
            prev_meta=prev_meta,
            new_etag=resp.etag,
            new_last_modified=resp.last_modified,
        )
        record.update(
            {
                "source_mode": "html_extracted",
                "status": "ok",
                "bytes": len(final_bytes),
                "sha256": new_file_sha,
                "body_sha256": new_body_sha,
                "etag": kept_etag,
                "last_modified": kept_lm,
                "archived_at": archived_date,
                "consecutive_permanent_failures": 0,
            }
        )
        return record

    except HttpFetchError as exc:
        is_trans = exc.is_transient or last_failure_transient
        err_kind = "transient_error" if is_trans else "permanent_error"
        diag = f"{exc} (final_url={exc.final_url})"
        if last_failure_msg:
            diag = f"{last_failure_msg}; {diag}"
    except Exception as exc:
        is_trans = True
        err_kind = "transient_error"
        diag = str(exc)

    # Track consecutive permanent failures (404 / 410 / Soft-404) for Evidence D while preserving transient blips
    record["error_kind"] = err_kind
    record["diagnostic"] = diag
    if err_kind == "permanent_error":
        record["consecutive_permanent_failures"] = prev_perm_fails + 1
    else:
        record["consecutive_permanent_failures"] = prev_perm_fails

    if has_local:
        record["status"] = "ok"
        record["sync_action"] = "kept_cached_on_error"
    return record


CATALOG_PERSISTED_FIELDS = (
    "id",
    "cat",
    "title_zh",
    "title_en",
    "web_url",
    "raw_url",
    "ext",
    "local_path",
    "source_mode",
    "status",
    "bytes",
    "sha256",
    "body_sha256",
    "etag",
    "last_modified",
    "archived_at",
)


def clean_catalog_record(raw_rec: dict[str, Any]) -> dict[str, Any]:
    """
    Produce a deterministic field-ordered dictionary for `data/catalog.json`.
    Only writes `consecutive_permanent_failures` when `> 0` so healthy entries suffer zero schema churn.
    """
    out = {k: raw_rec.get(k) for k in CATALOG_PERSISTED_FIELDS}
    consec = int(raw_rec.get("consecutive_permanent_failures") or 0)
    if consec > 0:
        out["consecutive_permanent_failures"] = consec
    return out


def _rewrite_mirror_frontmatter_for_healed_item(
    root: Path,
    item: dict[str, Any],
    rec: dict[str, Any],
) -> None:
    """Keep `.md` frontmatter and `catalog.json` hashes synchronized when `--fix-redirects` updates `web_url`."""
    if item.get("ext") != "md":
        return
    disk_path = root / rec["local_path"]
    if not disk_path.exists():
        return
    raw_disk = disk_path.read_bytes()
    body_bytes = extract_markdown_body_bytes(raw_disk)
    if rec.get("source_mode") == "html_extracted":
        body_text = body_bytes.decode("utf-8", errors="replace")
        body_text = re.sub(r"^> 原文官方链接：[^\n]+\n", f"> 原文官方链接：{item['web_url']}\n", body_text, count=1)
        body_bytes = body_text.encode("utf-8")
        fm_type = "html_extracted_snapshot"
        fm_raw = None
    else:
        fm_type = "official_markdown"
        fm_raw = item.get("raw_url") or rec.get("resolved_raw_url")
    new_final = build_frontmatter(item, rec["archived_at"], fm_type, raw_source_url=fm_raw) + body_bytes
    if new_final != raw_disk:
        atomic_write_bytes(disk_path, new_final)
    rec["bytes"] = len(new_final)
    rec["sha256"] = sha256_hex(new_final)
    rec["body_sha256"] = sha256_hex(body_bytes)


def _delete_mirror_file_cleanly(root: Path, item: dict[str, Any]) -> None:
    """Delete local mirror file for a retired resource and prune empty nested sub-folders safely."""
    ext = item.get("ext")
    cat = item.get("cat")
    iid = item.get("id")
    if not (ext and cat and iid):
        return
    target = root / f"mirrors/{cat}/{iid}.{ext}"
    target.unlink(missing_ok=True)
    # Only remove empty nested subdirectories (e.g., under 08-notebooks/x if empty), preserving mirrors/ root
    mirrors_root = root / "mirrors"
    parent = target.parent
    while parent != mirrors_root and mirrors_root in parent.parents:
        try:
            if any(parent.iterdir()):
                break
            parent.rmdir()
            parent = parent.parent
        except OSError:
            break


def _compute_prune_blast_limit(total_entries: int, *, max_count: int, max_ratio: float) -> int:
    """Compute blast-radius circuit-breaker cap (min of `max_count` and `max_ratio * total_entries`, floor 2 for tiny test repos)."""
    if total_entries >= 40:
        ratio_cap = max(1, int(total_entries * max_ratio))
    else:
        ratio_cap = max(2, int(total_entries * max_ratio))
    return min(max_count, ratio_cap)


def run_sync_pipeline(
    *,
    root: Path = ROOT,
    discover: bool = False,
    auto_categorize: bool = False,
    force: bool = False,
    dry_run: bool = False,
    prune_retired: bool = True,
    force_prune: bool = False,
    max_prune_count: int = DEFAULT_MAX_PRUNE_COUNT,
    max_prune_ratio: float = DEFAULT_MAX_PRUNE_RATIO,
    permanent_failure_threshold: int = DEFAULT_PERMANENT_FAILURE_THRESHOLD,
    fix_redirects: bool = False,
    backfill_raw_urls: bool = False,
    only_filter: str | None = None,
    category_filter: str | None = None,
    check_only: bool = False,
    report_json: Path | None = None,
    workers: int = 10,
    client: HttpClient | None = None,
    lifecycle_registry: ModelLifecycleRegistry | None = None,
    fetch_live_lifecycle: bool = True,
    today_override: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Execute strict integrity check, lifecycle-gated discovery, atomic retirement pruning, and incremental sync."""
    t_start = time.monotonic()
    sources_path = root / "data" / "sources.json"
    catalog_path = root / "data" / "catalog.json"

    if not sources_path.exists():
        print(f"ERROR: Missing {sources_path}", file=sys.stderr)
        return 1, {"error": f"Missing {sources_path}"}

    sources_data = json.loads(sources_path.read_text(encoding="utf-8"))
    prev_catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {}

    if check_only:
        check_report = verify_local_integrity(root, sources_data, prev_catalog)
        if report_json:
            atomic_write_json(report_json, check_report)
        print(
            f"LOCAL INTEGRITY CHECK: checked={check_report['checked_count']} | "
            f"errors={check_report['error_count']} | orphans={len(check_report['orphan_files'])}"
        )
        for err in check_report["errors"]:
            print(f"  [ERROR] {err['id']}: {err['issue']} ({err['path']})")
        for orph in check_report["orphan_files"]:
            print(f"  [ORPHAN] {orph}")
        return (0 if check_report["ok"] else 1), check_report

    curated: list[dict[str, Any]] = list(sources_data.get("curated_resources", []))
    discovered: list[dict[str, Any]] = list(sources_data.get("discovered_resources", []))
    portal_only: list[dict[str, Any]] = list(sources_data.get("portal_only_links", []))
    prev_map: dict[str, dict[str, Any]] = {r["id"]: r for r in prev_catalog.get("resources", [])}
    existing_hashes = {r["body_sha256"] for r in prev_map.values() if r.get("body_sha256")}

    today = today_override or date.today().isoformat()
    owns_client = client is None
    http_client = client if client is not None else HttpClient(max_per_host=4)

    newly_found: list[dict[str, Any]] = []
    discovery_warnings: list[str] = []
    skipped_retired_candidates: list[dict[str, Any]] = []
    repo_blob_paths: dict[str, set[str]] = {}
    prefetched_cache: dict[str, dict[str, Any]] = {}
    telemetry_summary: list[dict[str, Any]] = []

    try:
        # 1. Initialize Authoritative Model Lifecycle Registry (live official feeds + verified baseline)
        if lifecycle_registry is not None:
            registry = lifecycle_registry
        elif prune_retired or discover:
            registry = ModelLifecycleRegistry.from_official_feeds(
                http_client,
                today=today,
                fetch_live=fetch_live_lifecycle,
            )
            discovery_warnings.extend(registry.warnings)
        else:
            registry = ModelLifecycleRegistry(today=today)

        # 2. Optional Auto-Discovery with Retired-Model Entry Interception
        if discover:
            print("Scanning official Google indexes, sitemaps, sidebars & GitHub trees...")
            newly_found, disc_warns = discover_new_resources(
                http_client,
                curated + discovered,
                portal_only,
                existing_body_hashes=existing_hashes,
                workers=min(workers, 8),
                auto_categorize=auto_categorize,
                today=today,
                prefetched_out=prefetched_cache,
                lifecycle_registry=registry,
                skipped_retired_out=skipped_retired_candidates,
                repo_blob_paths_out=repo_blob_paths,
            )
            discovery_warnings.extend(disc_warns)
            for w in discovery_warnings:
                print(f"  [Discovery/Lifecycle warn] {w}")
            if skipped_retired_candidates:
                print(f"  [LIFECYCLE GATE] Intercepted {len(skipped_retired_candidates)} retired-model candidate(s) at discovery gate.")
            if newly_found:
                print(f"\n[DISCOVERY] Found {len(newly_found)} brand-new active official resource(s):")
                for nf in newly_found:
                    print(f"  + {nf['id']} ({nf['cat']}): {nf['title_en']} -> {nf['web_url']}")
                if not dry_run:
                    discovered.extend(newly_found)
                    sources_data["discovered_resources"] = discovered
                    atomic_write_json(sources_path, sources_data)
            else:
                print("[DISCOVERY] 0 new unindexed active pages found — catalog is 100% up to date.")

        all_resources = curated + discovered

        selected_resources = all_resources
        selected_portals = portal_only
        if only_filter:
            needle = only_filter.lower()
            selected_resources = [
                r for r in selected_resources if needle in r["id"].lower() or needle in r["web_url"].lower()
            ]
            selected_portals = [
                p for p in selected_portals if needle in p["id"].lower() or needle in p["web_url"].lower()
            ]
        if category_filter:
            cat_needle = category_filter.lower()
            selected_resources = [r for r in selected_resources if r["cat"].lower().startswith(cat_needle)]
            selected_portals = [p for p in selected_portals if p["cat"].lower().startswith(cat_needle)]

        # 3. `--dry-run` Preview (evaluates existing resources against live lifecycle registry with ZERO disk writes!)
        if dry_run:
            dry_prune_preview: list[dict[str, Any]] = []
            dry_upcoming_preview: list[dict[str, Any]] = []
            if prune_retired:
                for it in selected_resources + selected_portals:
                    h1_loc, md_loc = _extract_local_lifecycle_signals(root, it)
                    consec_prev = int((prev_map.get(it["id"]) or {}).get("consecutive_permanent_failures") or 0)
                    ev = registry.evaluate_resource(
                        it,
                        h1_title=h1_loc,
                        md_body_text=md_loc,
                        consecutive_permanent_failures=consec_prev,
                        permanent_failure_threshold=permanent_failure_threshold,
                        confirmed_github_tree_missing=_is_github_blob_confirmed_missing(it, repo_blob_paths),
                    )
                    if ev.decision == "prune_retired":
                        dry_prune_preview.append(
                            {
                                "id": it["id"],
                                "web_url": it["web_url"],
                                "subject_models": ev.subject_models,
                                "evidence": ev.evidence_code,
                                "reason": ev.reason,
                            }
                        )
                    elif ev.decision == "deprecated_upcoming":
                        dry_upcoming_preview.append(
                            {
                                "id": it["id"],
                                "web_url": it["web_url"],
                                "subject_models": ev.subject_models,
                                "shutdown_date": ev.shutdown_date,
                                "replacement": ev.replacement,
                            }
                        )

            telemetry_summary = http_client.get_telemetry_summary()
            elapsed = round(time.monotonic() - t_start, 2)
            dry_report = {
                "mode": "dry_run",
                "selected_count": len(selected_resources),
                "newly_discovered": newly_found,
                "skipped_retired_candidates": skipped_retired_candidates,
                "would_prune_retired_items": dry_prune_preview,
                "deprecated_upcoming_items": dry_upcoming_preview,
                "discovery_warnings": discovery_warnings,
                "live_lifecycle_sources": registry.live_sources_loaded,
                "domain_telemetry": telemetry_summary,
                "elapsed_seconds": elapsed,
            }
            if report_json:
                atomic_write_json(report_json, dry_report)
            print(
                f"[DRY-RUN] Would sync {len(selected_resources)} resource(s) | "
                f"new_active={len(newly_found)} | blocked_retired_discovery={len(skipped_retired_candidates)} | "
                f"would_prune_retired={len(dry_prune_preview)} | upcoming_deprecations={len(dry_upcoming_preview)}."
            )
            for dp in dry_prune_preview:
                print(f"  [DRY-RUN PRUNE] {dp['id']} ({dp['evidence']}): {dp['reason']}")
            for up in dry_upcoming_preview:
                print(f"  [UPCOMING DEPRECATION] {up['id']} -> shutdown={up['shutdown_date']} (replace={up['replacement']})")
            return 0, dry_report

        if not selected_resources and not selected_portals:
            print("No resources matched the given `--only` / `--category` filter.", file=sys.stderr)
            return 1, {"error": "no_matching_resources"}

        print(
            f"\nSyncing {len(selected_resources)}/{len(all_resources)} official resources "
            f"(force={force}, prune_retired={prune_retired}, workers={workers})..."
        )

        synced_by_id: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_map = {
                pool.submit(
                    sync_one,
                    http_client,
                    item,
                    prev_map.get(item["id"]),
                    root=root,
                    force=force,
                    today=today,
                    prefetched=prefetched_cache.get(item["id"]),
                ): item
                for item in selected_resources
            }
            for fut in as_completed(fut_map):
                res = fut.result()
                synced_by_id[res["id"]] = res
                print(f"[{res['status'].upper():4s} | {res['sync_action']:20s}] {res['id']} ({res['bytes']} bytes)")

        telemetry_summary = http_client.get_telemetry_summary()
    finally:
        if owns_client:
            http_client.close()

    # ========================================================================
    # 4. RETIRED-MODEL EVALUATION & ATOMIC PRUNING (Strictly BEFORE --fix-redirects!)
    # ========================================================================
    prune_candidates: list[dict[str, Any]] = []
    deprecated_upcoming_items: list[dict[str, Any]] = []
    pruned_retired_items: list[dict[str, Any]] = []
    blocked_prune_candidates: list[dict[str, Any]] = []
    prune_circuit_breaker_tripped = False
    sources_mutated = False

    norm_url_by_id = {
        it["id"]: normalize_url_key(it["web_url"])
        for it in (curated + discovered + portal_only)
        if it.get("web_url")
    }

    for item in selected_resources:
        iid = item["id"]
        rec = synced_by_id.get(iid)
        if rec is None:
            continue
        other_norms = {u for k_id, u in norm_url_by_id.items() if k_id != iid and u}
        ev = registry.evaluate_resource(
            item,
            h1_title=rec.get("h1_title") or "",
            md_body_text=rec.get("md_head_text") or "",
            had_permanent_redirect=bool(rec.get("had_permanent_redirect")),
            redirect_final_url=rec.get("final_web_url"),
            other_known_norm_urls=other_norms,
            normalize_url_fn=normalize_url_key,
            consecutive_permanent_failures=int(rec.get("consecutive_permanent_failures") or 0),
            permanent_failure_threshold=permanent_failure_threshold,
            confirmed_github_tree_missing=_is_github_blob_confirmed_missing(item, repo_blob_paths),
        )
        if ev.decision == "prune_retired" and prune_retired:
            prune_candidates.append(
                {
                    "id": iid,
                    "web_url": item["web_url"],
                    "cat": item["cat"],
                    "ext": item.get("ext"),
                    "subject_models": ev.subject_models,
                    "evidence": ev.evidence_code,
                    "reason": ev.reason,
                }
            )
        elif ev.decision == "deprecated_upcoming":
            deprecated_upcoming_items.append(
                {
                    "id": iid,
                    "web_url": item["web_url"],
                    "subject_models": ev.subject_models,
                    "shutdown_date": ev.shutdown_date,
                    "replacement": ev.replacement,
                }
            )

    for p_item in selected_portals:
        pid = p_item["id"]
        ev_p = registry.evaluate_resource(p_item)
        if ev_p.decision == "prune_retired" and prune_retired:
            prune_candidates.append(
                {
                    "id": pid,
                    "web_url": p_item["web_url"],
                    "cat": p_item["cat"],
                    "ext": None,
                    "subject_models": ev_p.subject_models,
                    "evidence": ev_p.evidence_code,
                    "reason": ev_p.reason,
                }
            )
        elif ev_p.decision == "deprecated_upcoming":
            deprecated_upcoming_items.append(
                {
                    "id": pid,
                    "web_url": p_item["web_url"],
                    "subject_models": ev_p.subject_models,
                    "shutdown_date": ev_p.shutdown_date,
                    "replacement": ev_p.replacement,
                }
            )

    blocked_prune_ids: set[str] = set()
    if prune_candidates:
        total_pool_count = len(curated) + len(discovered) + len(portal_only)
        blast_limit = _compute_prune_blast_limit(
            total_pool_count, max_count=max_prune_count, max_ratio=max_prune_ratio
        )
        if len(prune_candidates) > blast_limit and not force_prune:
            prune_circuit_breaker_tripped = True
            blocked_prune_candidates = prune_candidates
            blocked_prune_ids = {c["id"] for c in blocked_prune_candidates}
            print(
                f"\n[CIRCUIT BREAKER] Refusing to auto-prune {len(prune_candidates)} resources "
                f"(exceeds safety cap of {blast_limit} for {total_pool_count} total entries). "
                f"Re-run with `--force-prune` after manual verification!",
                file=sys.stderr,
            )
            for bc in blocked_prune_candidates:
                print(f"  [BLOCKED PRUNE] {bc['id']} ({bc['evidence']}): {bc['reason']}", file=sys.stderr)
        else:
            pruned_ids = {c["id"] for c in prune_candidates}
            pruned_retired_items = prune_candidates
            for pc in pruned_retired_items:
                _delete_mirror_file_cleanly(root, pc)
                synced_by_id.pop(pc["id"], None)
                print(f"  [PRUNED RETIRED] {pc['id']} ({pc['evidence']}): {pc['reason']}")

            curated = [r for r in curated if r["id"] not in pruned_ids]
            discovered = [r for r in discovered if r["id"] not in pruned_ids]
            portal_only = [p for p in portal_only if p["id"] not in pruned_ids]
            all_resources = curated + discovered
            sources_data["curated_resources"] = curated
            sources_data["discovered_resources"] = discovered
            sources_data["portal_only_links"] = portal_only
            sources_mutated = True

    # ========================================================================
    # 5. Optional Self-Healing of Surviving Resources (`--fix-redirects` / `--backfill-raw-urls`)
    # ========================================================================
    healed_redirects: list[dict[str, str]] = []
    backfilled_raws: list[dict[str, str]] = []

    if fix_redirects or backfill_raw_urls:
        existing_norm_urls = {
            normalize_url_key(it["web_url"]): it["id"]
            for it in (curated + discovered + portal_only)
            if it.get("web_url")
        }
        for item in all_resources:
            iid = item["id"]
            if iid in blocked_prune_ids:
                continue
            rec = synced_by_id.get(iid)
            if rec is None or rec["status"] != "ok":
                continue

            # Even if `--no-prune-retired` was passed, NEVER heal a redirect onto `/deprecations` or a duplicate guide!
            if fix_redirects and rec.get("redirect_drift"):
                ev_guard = registry.evaluate_resource(
                    item,
                    had_permanent_redirect=True,
                    redirect_final_url=rec.get("final_web_url") or rec["redirect_drift"]["to"],
                    other_known_norm_urls={u for u, owner in existing_norm_urls.items() if owner != iid},
                    normalize_url_fn=normalize_url_key,
                )
                if ev_guard.evidence_code == "C:retirement_redirect":
                    continue

            item_healed = False
            if fix_redirects and rec.get("redirect_drift"):
                old_u = rec["redirect_drift"]["from"]
                new_u = rec["redirect_drift"]["to"]
                owner_id = existing_norm_urls.get(normalize_url_key(new_u))
                if owner_id in (None, iid) and item["web_url"] != new_u:
                    item["web_url"] = new_u
                    rec["web_url"] = new_u
                    existing_norm_urls[normalize_url_key(new_u)] = iid
                    healed_redirects.append({"id": iid, "field": "web_url", "from": old_u, "to": new_u})
                    sources_mutated = True
                    item_healed = True

            if backfill_raw_urls and not item.get("raw_url") and rec.get("resolved_raw_url"):
                resolved_r = rec["resolved_raw_url"]
                item["raw_url"] = resolved_r
                rec["raw_url"] = resolved_r
                backfilled_raws.append({"id": iid, "raw_url": resolved_r})
                sources_mutated = True
                item_healed = True

            if item_healed:
                _rewrite_mirror_frontmatter_for_healed_item(root, item, rec)

    if sources_mutated:
        sources_data["curated_resources"] = curated
        sources_data["discovered_resources"] = discovered
        sources_data["portal_only_links"] = portal_only
        atomic_write_json(sources_path, sources_data)

    merged_raw_results: list[dict[str, Any]] = []
    for item in all_resources:
        iid = item["id"]
        if iid in synced_by_id:
            merged_raw_results.append(synced_by_id[iid])
        elif iid in prev_map:
            preserved = dict(prev_map[iid])
            preserved["sync_action"] = "skipped_by_filter"
            merged_raw_results.append(preserved)

    active_results = list(synced_by_id.values())
    stats = {
        "total_registered": len(all_resources),
        "total_synced": len(active_results),
        "newly_discovered": len(newly_found),
        "pruned_retired": len(pruned_retired_items),
        "skipped_retired_discovery": len(skipped_retired_candidates),
        "deprecated_upcoming": len(deprecated_upcoming_items),
        "created": sum(1 for r in active_results if r["sync_action"] == "created"),
        "updated": sum(1 for r in active_results if r["sync_action"] == "updated"),
        "not_modified_304": sum(1 for r in active_results if r["sync_action"] == "not_modified_304"),
        "unchanged_hash": sum(1 for r in active_results if r["sync_action"] == "unchanged_hash"),
        "shrunk_guarded": sum(1 for r in active_results if r["sync_action"] == "shrunk_guarded"),
        "kept_cached_on_error": sum(1 for r in active_results if r["sync_action"] == "kept_cached_on_error"),
        "failed": sum(1 for r in active_results if r["status"] != "ok"),
    }

    permanent_issues = [
        {"id": r["id"], "url": r["web_url"], "diagnostic": r["diagnostic"]}
        for r in active_results
        if r.get("error_kind") == "permanent_error"
    ]
    transient_warnings = [
        {"id": r["id"], "url": r["web_url"], "diagnostic": r["diagnostic"]}
        for r in active_results
        if r.get("error_kind") == "transient_error"
    ]
    guarded_items = [
        {"id": r["id"], "url": r["web_url"], "diagnostic": r["diagnostic"]}
        for r in active_results
        if r["sync_action"] == "shrunk_guarded"
    ]
    redirect_drifts = [
        {"id": r["id"], "from": r["redirect_drift"]["from"], "to": r["redirect_drift"]["to"]}
        for r in active_results
        if r.get("redirect_drift") and not fix_redirects
    ]
    updated_items = [
        {"id": r["id"], "title_zh": r["title_zh"], "url": r["web_url"], "action": r["sync_action"], "bytes": r["bytes"]}
        for r in active_results
        if r["sync_action"] in ("created", "updated")
    ]
    orphan_files = find_orphan_mirrors(root, all_resources)

    any_content_change = (
        bool(newly_found)
        or bool(pruned_retired_items)
        or stats["created"] > 0
        or stats["updated"] > 0
        or sources_mutated
    )
    last_updated = (
        today
        if any_content_change
        else prev_catalog.get("last_content_updated_at", prev_catalog.get("generated_at", today))
    )

    clean_records = [clean_catalog_record(r) for r in merged_raw_results]
    new_catalog = {
        "last_content_updated_at": last_updated,
        "total_mirrored_files": sum(1 for r in clean_records if r["status"] == "ok"),
        "total_portal_links": len(portal_only),
        "total_entries": len(clean_records) + len(portal_only),
        "resources": clean_records,
        "portal_only_links": portal_only,
    }

    # Only touch catalog.json / README.md / catalog.csv if serialized bytes actually differ!
    serialized_catalog = json.dumps(new_catalog, ensure_ascii=False, indent=2) + "\n"
    if not catalog_path.exists() or catalog_path.read_text(encoding="utf-8") != serialized_catalog:
        atomic_write_json(catalog_path, new_catalog)

    render_all(root)

    elapsed = round(time.monotonic() - t_start, 2)
    report = {
        "stats": stats,
        "elapsed_seconds": elapsed,
        "newly_discovered_items": newly_found,
        "pruned_retired_items": pruned_retired_items,
        "skipped_retired_candidates": skipped_retired_candidates,
        "deprecated_upcoming_items": deprecated_upcoming_items,
        "prune_circuit_breaker_tripped": prune_circuit_breaker_tripped,
        "blocked_prune_candidates": blocked_prune_candidates,
        "updated_items": updated_items,
        "healed_redirects": healed_redirects,
        "backfilled_raw_urls": backfilled_raws,
        "permanent_issues": permanent_issues,
        "transient_warnings": transient_warnings,
        "guarded_items": guarded_items,
        "redirect_drifts": redirect_drifts,
        "discovery_warnings": discovery_warnings,
        "live_lifecycle_sources": registry.live_sources_loaded,
        "orphan_files": orphan_files,
        "domain_telemetry": telemetry_summary,
    }
    if report_json:
        atomic_write_json(report_json, report)

    print(
        f"\nSYNC SUMMARY ({elapsed}s): synced={stats['total_synced']} | discovered={stats['newly_discovered']} | "
        f"pruned_retired={stats['pruned_retired']} | blocked_retired_disc={stats['skipped_retired_discovery']} | "
        f"upcoming_dep={stats['deprecated_upcoming']} | created={stats['created']} | updated={stats['updated']} | "
        f"304={stats['not_modified_304']} | unchanged={stats['unchanged_hash']} | guarded={stats['shrunk_guarded']} | "
        f"cached_fallback={stats['kept_cached_on_error']} | failed={stats['failed']} | orphans={len(orphan_files)}"
    )
    if deprecated_upcoming_items:
        print(f"  [~] Upcoming model deprecations ({len(deprecated_upcoming_items)}):")
        for up in deprecated_upcoming_items:
            print(f"      - {up['id']}: {up['subject_models']} -> shutdown={up['shutdown_date']} (replace={up['replacement']})")
    if healed_redirects:
        print(f"  [+] Self-healed redirects ({len(healed_redirects)}) in sources.json")
    if backfilled_raws:
        print(f"  [+] Backfilled native raw_urls ({len(backfilled_raws)}) in sources.json")
    if permanent_issues:
        print(f"  [!] Permanent upstream issues ({len(permanent_issues)}):")
        for pi in permanent_issues:
            print(f"      - {pi['id']}: {pi['diagnostic']}")
    if redirect_drifts:
        print(f"  [!] Permanent redirect drifts ({len(redirect_drifts)}):")
        for rd in redirect_drifts:
            print(f"      - {rd['id']}: {rd['from']} -> {rd['to']}")
    if orphan_files:
        print(f"  [!] Orphan files in mirrors/ ({len(orphan_files)}): {', '.join(orphan_files)}")

    if prune_circuit_breaker_tripped:
        return 2, report
    exit_code = 1 if (stats["total_synced"] > 0 and stats["failed"] == stats["total_synced"]) else 0
    return exit_code, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sync, auto-discover & lifecycle-prune official Gemini prompt optimization docs.")
    ap.add_argument("--discover", action="store_true", help="Scan official sitemaps/llms.txt/GitHub trees for newly published active docs")
    ap.add_argument("--auto-categorize", action="store_true", help="Route newly discovered pages into 01..08 when path prefix is unambiguous")
    ap.add_argument("--force", action="store_true", help="Bypass HTTP ETag/Last-Modified cache headers and shrinkage guards")
    ap.add_argument("--dry-run", action="store_true", help="Preview discovery, retired-model pruning, and upcoming deprecations without modifying disk")
    prune_group = ap.add_mutually_exclusive_group()
    prune_group.add_argument("--prune-retired", dest="prune_retired", action="store_true", default=True, help="Enable automatic pruning of dedicated docs for retired/shut-down models (default: enabled)")
    prune_group.add_argument("--no-prune-retired", dest="prune_retired", action="store_false", help="Temporarily skip pruning retired model entries")
    ap.add_argument("--force-prune", action="store_true", help="Confirm pruning even when count exceeds blast-radius circuit breaker cap")
    ap.add_argument("--fix-redirects", action="store_true", help="Atomically update non-retired 301/308 drifted web_urls in sources.json")
    ap.add_argument("--backfill-raw-urls", action="store_true", help="Persist auto-probed native .md.txt/.md raw_urls into sources.json")
    ap.add_argument("--only", type=str, default=None, help="Sync only resources matching ID or URL substring")
    ap.add_argument("--category", type=str, default=None, help="Sync only resources whose category starts with prefix (e.g. 01, 08-notebooks)")
    ap.add_argument("--check", action="store_true", help="Offline verification of local mirrors, SHA-256/body_sha256, sources schema, README/CSV sync, and orphans")
    ap.add_argument("--report-json", type=Path, default=None, help="Write structured JSON execution report to path")
    ap.add_argument("--workers", type=int, default=10, help="Concurrent worker threads (default: 10)")
    args = ap.parse_args(argv)

    code, _ = run_sync_pipeline(
        root=ROOT,
        discover=args.discover,
        auto_categorize=args.auto_categorize,
        force=args.force,
        dry_run=args.dry_run,
        prune_retired=args.prune_retired,
        force_prune=args.force_prune,
        fix_redirects=args.fix_redirects,
        backfill_raw_urls=args.backfill_raw_urls,
        only_filter=args.only,
        category_filter=args.category,
        check_only=args.check,
        report_json=args.report_json,
        workers=max(1, args.workers),
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
