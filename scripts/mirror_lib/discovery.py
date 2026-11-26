"""
Multi-source official Google documentation auto-discovery engine (`--discover`),
canonical cross-domain URL normalization (with semantic query-param allowlist),
recursive `.xml` / `.xml.gz` `<sitemapindex>` expansion, truncated GitHub Tree fallback,
retired-model entry gate (`model_lifecycle`), deterministic SHA-256 slug generation,
and prefetched response reuse.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from typing import Any

from .atomic_io import sanitize_filename_stem, sha256_hex
from .http_client import CHUNK_SIZE, HttpClient, HttpResponse, _decompress_stream_chunked
from .markdown_parser import (
    candidate_native_markdown_urls,
    detect_html_corruption,
    validate_notebook_bytes,
    validate_raw_markdown_bytes,
)
from .model_lifecycle import (
    ModelLifecycleRegistry,
    extract_H1_from_markdown_or_notebook,
)

# Generation-agnostic topic matcher covering prompt engineering, optimization, context engineering,
# and dedicated model guides (`guides/gemini-*`, `whats-new-gemini-*`) filtered via `ModelLifecycleRegistry`
PROMPT_TOPIC_RE = re.compile(
    r"(?:"
    r"prompt[-_]?(?:design|strateg|optimiz|engineer|guide|library|gallery|template|api|attack|format|tun|shar|iterat|class|sample|writing|override)|"
    r"(?:write|structure|break[-_]?down|compare|design[-_]?multimodal)[-_]?prompts?|"
    r"(?:zero|few)[-_]?shot|system[-_]?(?:instruct|prompt)|example[-_]?store|dotprompt|gemini[-_]md|"
    r"optimize[-_]?agent|thinking(?:/prompting-guide)?|thought[-_]?signatures|long[-_]?(?:context|decode)|"
    r"context[-_]?(?:compaction|caching|and[-_]?tokens)|structured[-_]?output|"
    r"guardrail|rubric[-_]?metric|metrics[-_]?templates|model[-_]?steering|style[-_]?guide|"
    r"(?:models/)?guides/gemini-[a-z0-9._-]+|whats-new-gemini-[a-z0-9._-]+"
    r")",
    re.IGNORECASE,
)

EXCLUDED_URL_RE = re.compile(
    r"(?:"
    r"\?generate-content=true|\?api-version=v1|[?&]hl=|"
    r"/partner-models/|/open-models/|/maas/|/model-garden/|"
    r"/reference/rest/|/reference/rpc/|/reference/mcp/|/api-reference/|"
    r"/deprecations|/changelog|/release-notes|/terms|/billing|/pricing|/quotas|/rate-limits|"
    r"create-token|count-tokens|/troubleshoot|/oauth|/networking|/access-control|"
    r"/streamlit/|/provisioned-throughput|/tuning/(?:supervised|reinforcement|preference|checkpoints|audio|video|image)"
    r")",
    re.IGNORECASE,
)

# Semantic query parameters that identify distinct pages/resources (must NOT be discarded)
SEMANTIC_QUERY_ALLOWLIST = frozenset(
    {
        "answer",
        "id",
        "p",
        "page",
        "tab",
        "course",
        "template",
        "topic",
        "doc",
        "section",
        "v",
        "q",
    }
)

# Tracking / locale / view-mode query parameters stripped during normalization
NOISE_QUERY_KEYS = frozenset(
    {
        "hl",
        "lang",
        "locale",
        "ref",
        "source",
        "fbclid",
        "gclid",
        "msclkid",
        "authuser",
        "pli",
        "continue",
        "generate-content",
        "api-version",
    }
)
NOISE_QUERY_PREFIXES = ("utm_", "_ga", "_gl")


def _canonicalize_query_params(raw_query: str) -> str:
    """Keep sorted semantic query parameters (`answer`, `id`, etc.) and strip locale/tracking noise."""
    if not raw_query:
        return ""
    kept: list[tuple[str, str]] = []
    for k, v in urllib.parse.parse_qsl(raw_query, keep_blank_values=False):
        k_low = k.strip().lower()
        v_clean = v.strip()
        if not k_low or not v_clean:
            continue
        if k_low in NOISE_QUERY_KEYS or k_low.startswith(NOISE_QUERY_PREFIXES):
            continue
        if k_low in SEMANTIC_QUERY_ALLOWLIST:
            kept.append((k_low, v_clean))
    if not kept:
        return ""
    kept.sort()
    return urllib.parse.urlencode(kept)


def normalize_url_key(url: str) -> str:
    """
    Canonicalize official Google documentation URLs across domain aliases, file suffixes,
    semantic query parameters, and GitHub blob/raw representations for deterministic deduplication.
    """
    raw = str(url).strip()
    if not raw:
        return ""
    parsed = urllib.parse.urlsplit(raw)
    host = (parsed.hostname or "").lower()
    path = parsed.path or "/"

    path = re.sub(r"\.md\.txt$", "", path, flags=re.IGNORECASE)
    path = re.sub(r"\.(?:md|html)$", "", path, flags=re.IGNORECASE)
    path = re.sub(r"/index$", "", path, flags=re.IGNORECASE)
    path = path.rstrip("/") or "/"

    # Cross-domain canonicalization rules
    if host == "ai.google.dev" and path.startswith("/gemini-api/docs"):
        host = "aistudio.google.com"
        path = path.replace("/gemini-api/docs", "/docs", 1)
    elif host == "cloud.google.com":
        if path.startswith("/vertex-ai/generative-ai/docs/learn/prompts/"):
            host = "docs.cloud.google.com"
            slug = path.split("/")[-1]
            path = f"/gemini-enterprise-agent-platform/models/prompts/{slug}"
        elif path.startswith(
            ("/vertex-ai/", "/gemini-enterprise", "/gemini/", "/bigquery/", "/alloydb/", "/apigee/", "/dialogflow/")
        ):
            host = "docs.cloud.google.com"
    elif host == "firebase.google.com" and path.startswith("/docs/vertex-ai/"):
        path = path.replace("/docs/vertex-ai/", "/docs/ai-logic/", 1)
    elif host == "google.github.io" and path.startswith("/adk-docs"):
        host = "adk.dev"
        path = path[len("/adk-docs") :] or "/"
    elif host == "raw.githubusercontent.com":
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 4:
            owner, repo, branch = parts[0], parts[1], parts[2]
            rest = "/".join(parts[3:])
            if owner.lower() == "google" and repo.lower() == "adk-docs" and rest.startswith("docs/"):
                host = "adk.dev"
                sub = re.sub(r"(?:/index)?$", "", rest[len("docs/") :])
                path = f"/{sub}" if sub else "/"
            elif owner.lower() == "google-gemini" and repo.lower() == "gemini-cli" and rest.startswith("docs/"):
                host = "geminicli.com"
                sub = re.sub(r"(?:/index)?$", "", rest[len("docs/") :])
                path = f"/docs/{sub}" if sub else "/docs"
            else:
                host = "github.com"
                path = f"/{owner}/{repo}/blob/{branch}/{rest}"

    canon_query = _canonicalize_query_params(parsed.query)
    base_key = f"https://{host}{path.lower()}"
    return f"{base_key}?{canon_query}" if canon_query else base_key


def slugify_id(prefix: str, url_path: str, *, collision_key: str | None = None) -> str:
    """
    Generate a clean, cross-OS safe, deterministic resource ID.
    If `collision_key` is supplied (on ID collision), appends an 8-char SHA-256 hex suffix
    instead of Python's randomized `hash()`.
    """
    cleaned_path = re.sub(r"\.md\.txt$", "", url_path.strip("/"), flags=re.IGNORECASE)
    cleaned_path = re.sub(r"\.(?:ipynb|md|txt|html)$", "", cleaned_path, flags=re.IGNORECASE)
    segments = [s for s in cleaned_path.split("/") if s and s.lower() != "index"]
    leaf = segments[-1] if segments else "doc"
    slug = re.sub(r"[^a-z0-9]+", "-", leaf.lower()).strip("-") or "doc"
    clean_prefix = re.sub(r"[^a-z0-9-]+", "-", prefix.lower()).strip("-")
    raw_base = f"{clean_prefix}-{slug}" if clean_prefix else slug
    base_id = sanitize_filename_stem(raw_base[:58].rstrip("-") or "doc")
    if collision_key is not None:
        digest = hashlib.sha256(collision_key.encode("utf-8")).hexdigest()[:8]
        return sanitize_filename_stem(f"{base_id}-{digest}")
    return base_id


def infer_category(web_url: str, ext: str = "md", *, default_auto: bool = False) -> str:
    """
    Map an official URL to its canonical `01..08` category based on path prefixes,
    or `09-auto-discovered` when `default_auto=True` / ambiguous.
    """
    if default_auto:
        return "09-auto-discovered"

    u = web_url.lower()
    if ext == "ipynb":
        if "google-gemini/cookbook" in u:
            return "08-notebooks/gemini-cookbook-prompting"
        if "googlecloudplatform/generative-ai" in u:
            return "08-notebooks/vertex-prompt-optimizer"
        return "09-auto-discovered"

    if any(
        p in u
        for p in (
            "/models/prompts/prompt-optimizer",
            "/models/prompts/zero-shot-optimizer",
            "/models/prompts/few-shot-optimizer",
            "/models/prompts/data-driven-optimizer",
            "/models/prompts/ai-powered-prompt-writing",
            "/models/prompts/prompt-iteration",
            "/models/prompts/compare-prompts",
            "/models/prompts/prompt-templates",
            "/models/prompt-sharing",
            "vertexai._genai.prompt",
            "vertexai._genai.types.optimize",
        )
    ):
        return "01-cloud-prompt-optimizer"

    if any(
        p in u
        for p in (
            "adk.dev/",
            "/optimize/",
            "/agent-studio/",
            "/gemini-enterprise-cx/",
            "evaluation",
            "rubric",
            "metrics-templates",
        )
    ):
        return "02-agent-optimization-and-example-store"

    if "aistudio.google.com/" in u or "ai.google.dev/gemini-api/" in u:
        return "04-aistudio-gemini-api-docs"

    if any(
        p in u
        for p in (
            "antigravity.google/",
            "geminicli.com/",
            "/gemini/docs/",
            "/bigquery/docs/",
            "/alloydb/docs/",
            "/apigee/docs/",
            "/dialogflow/cx/",
            "developer.android.com/studio/",
        )
    ):
        return "05-devtools-code-assist-cli-antigravity"

    if any(
        p in u
        for p in (
            "firebase.google.com/",
            "genkit.dev/",
            "developer.chrome.com/",
            "developers.google.com/ml-kit/",
            "gemma.ai/",
        )
    ):
        return "06-firebase-genkit-and-on-device-nano"

    if any(p in u for p in ("workspace.google.com/", "support.google.com/", "skills.google/", "kaggle.com/")):
        return "07-workspace-consumer-and-guides"

    if "docs.cloud.google.com/gemini-enterprise-agent-platform/models/" in u or "docs.cloud.google.com/model-armor/" in u:
        return "03-cloud-prompt-design-strategies"

    return "09-auto-discovered"


def _extract_html_title(html_bytes: bytes) -> str:
    text = html_bytes[:32768].decode("utf-8", errors="replace")
    m = re.search(r"<title[^>]*>(.*?)</title>", text, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return ""
    raw_t = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    clean_t = raw_t.split("|")[0].split(" - ")[0].strip()
    return clean_t


def _collect_llms_txt_proposals(
    client: HttpClient,
    *,
    index_url: str,
    prefix: str,
    strict_filter: bool = True,
) -> list[dict[str, Any]]:
    proposals: list[dict[str, Any]] = []
    resp = client.fetch(index_url, timeout=15.0, retries=2)
    text = resp.body.decode("utf-8", errors="replace")
    for m in re.finditer(r"^\s*-\s*\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]+)\)", text, flags=re.MULTILINE):
        title = re.sub(r"\s+", " ", html.unescape(m.group(1)).replace("\xa0", " ")).strip()
        raw_link = m.group(2).strip()
        full_link = urllib.parse.urljoin(index_url, raw_link)
        if EXCLUDED_URL_RE.search(full_link):
            continue
        if strict_filter and not (PROMPT_TOPIC_RE.search(full_link) or PROMPT_TOPIC_RE.search(title)):
            continue

        if full_link.endswith("/index.md"):
            web_url = full_link[: -len("index.md")]
        else:
            web_url = re.sub(r"\.md(?:\.txt)?$", "", full_link)
        raw_url: str | None = full_link if full_link.endswith((".md", ".md.txt")) else None
        if raw_url is None:
            cands = candidate_native_markdown_urls(web_url)
            raw_url = cands[0] if cands else None
        proposals.append(
            {
                "prefix": prefix,
                "web_url": web_url,
                "raw_url": raw_url,
                "ext": "md",
                "hint_title": title,
            }
        )
    return proposals


def _decode_sitemap_payload(raw_body: bytes, *, url: str, max_bytes: int) -> str:
    """Transparently gunzip `.xml.gz` sitemap files (by magic header `1f 8b` or `.gz` URL suffix)."""
    clean_path = urllib.parse.urlsplit(url).path.lower()
    if raw_body[:2] == b"\x1f\x8b" or clean_path.endswith(".gz"):
        slices = [raw_body[i : i + CHUNK_SIZE] for i in range(0, len(raw_body), CHUNK_SIZE)] or [b""]
        raw_body = _decompress_stream_chunked(slices, "gzip", url=url, max_bytes=max_bytes)
    return raw_body.decode("utf-8", errors="replace")


def _collect_sitemap_proposals(
    client: HttpClient,
    *,
    sitemap_url: str,
    prefix: str,
    max_depth: int = 2,
    max_child_sitemaps: int = 20,
    _depth: int = 0,
    _visited: set[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Parse XML and `.xml.gz` sitemaps, recursively expanding `<sitemapindex>` child sitemaps
    up to `max_depth` with cycle protection.
    """
    visited = _visited if _visited is not None else set()
    norm_sm = sitemap_url.strip()
    if norm_sm in visited or _depth > max_depth:
        return []
    visited.add(norm_sm)

    proposals: list[dict[str, Any]] = []
    resp = client.fetch(norm_sm, timeout=15.0, retries=2)
    xml_text = _decode_sitemap_payload(resp.body, url=resp.final_url or norm_sm, max_bytes=client.max_bytes)

    if "<sitemapindex" in xml_text[:4096].lower():
        child_urls: list[str] = []
        for sm_match in re.finditer(r"<sitemap\b[^>]*>(.*?)</sitemap>", xml_text, flags=re.IGNORECASE | re.DOTALL):
            loc_m = re.search(r"<loc>([^<]+)</loc>", sm_match.group(1), flags=re.IGNORECASE)
            if loc_m:
                child_loc = urllib.parse.urljoin(norm_sm, html.unescape(loc_m.group(1)).strip())
                if child_loc not in visited:
                    child_urls.append(child_loc)
        for child_u in child_urls[:max_child_sitemaps]:
            try:
                proposals.extend(
                    _collect_sitemap_proposals(
                        client,
                        sitemap_url=child_u,
                        prefix=prefix,
                        max_depth=max_depth,
                        max_child_sitemaps=max_child_sitemaps,
                        _depth=_depth + 1,
                        _visited=visited,
                    )
                )
            except Exception:
                continue
        return proposals

    for m in re.finditer(r"<loc>([^<]+)</loc>", xml_text, flags=re.IGNORECASE):
        loc = html.unescape(m.group(1)).strip()
        if EXCLUDED_URL_RE.search(loc):
            continue
        if "/optimize/" in loc or PROMPT_TOPIC_RE.search(loc):
            cands = candidate_native_markdown_urls(loc)
            proposals.append(
                {
                    "prefix": prefix,
                    "web_url": loc,
                    "raw_url": cands[0] if cands else None,
                    "ext": "md",
                    "hint_title": "",
                }
            )
    return proposals


def _collect_cloud_sidebar_proposals(client: HttpClient, seed_url: str) -> list[dict[str, Any]]:
    proposals: list[dict[str, Any]] = []
    resp = client.fetch(seed_url, timeout=15.0, retries=2)
    html_str = resp.body.decode("utf-8", errors="replace")
    for m in re.finditer(
        r'href="(/(?:gemini-enterprise-agent-platform|gemini-enterprise-cx|gemini/docs)/[^"#?\s]+)"',
        html_str,
    ):
        path = m.group(1).rstrip("/")
        full_u = f"https://docs.cloud.google.com{path}"
        if EXCLUDED_URL_RE.search(full_u):
            continue
        if "/models/prompts/" in path or "/optimize/example-store/" in path or PROMPT_TOPIC_RE.search(path):
            proposals.append(
                {
                    "prefix": "auto-cloud",
                    "web_url": full_u,
                    "raw_url": f"{full_u}.md.txt",
                    "ext": "md",
                    "hint_title": "",
                }
            )
    return proposals


def _scan_github_contents_dir(
    client: HttpClient,
    *,
    owner: str,
    repo: str,
    dir_path: str,
    max_depth: int = 3,
    _depth: int = 0,
) -> list[str]:
    """Fallback recursive GitHub Contents API directory walker when root Git Tree is truncated."""
    if _depth > max_depth:
        return []
    clean_dir = dir_path.strip("/")
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{clean_dir}"
    resp = client.fetch(url, timeout=15.0, retries=2)
    entries = json.loads(resp.body.decode("utf-8"))
    if not isinstance(entries, list):
        return []

    found_paths: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        etype = entry.get("type")
        epath = str(entry.get("path", ""))
        if etype == "file" and epath.endswith(".ipynb"):
            found_paths.append(epath)
        elif etype == "dir" and epath:
            try:
                found_paths.extend(
                    _scan_github_contents_dir(
                        client,
                        owner=owner,
                        repo=repo,
                        dir_path=epath,
                        max_depth=max_depth,
                        _depth=_depth + 1,
                    )
                )
            except Exception:
                continue
    return found_paths


def _collect_github_git_tree_proposals(
    client: HttpClient,
    *,
    owner: str,
    repo: str,
    prefix: str,
    path_prefixes: tuple[str, ...],
    warnings_out: list[str] | None = None,
    repo_blob_paths_out: dict[str, set[str]] | None = None,
) -> list[dict[str, Any]]:
    """
    Use GitHub Git Trees API (`?recursive=1`) to scan an entire repository in ONE request.
    If GitHub sets `"truncated": true` on huge repositories, emit a warning and fall back
    to targeted subdirectory Contents API scans so no `.ipynb` is silently missed.
    """
    api_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
    resp = client.fetch(api_url, timeout=20.0, retries=2)
    payload = json.loads(resp.body.decode("utf-8"))
    tree = payload.get("tree", [])
    if not isinstance(tree, list):
        tree = []

    is_truncated = payload.get("truncated") is True
    all_blobs: set[str] = set()
    matched_paths: dict[str, None] = {}
    for node in tree:
        if node.get("type") != "blob":
            continue
        rel_path = str(node.get("path", ""))
        all_blobs.add(rel_path)
        if not rel_path.endswith(".ipynb"):
            continue
        if not rel_path.startswith(path_prefixes) and not (
            rel_path.startswith("gemini/") and PROMPT_TOPIC_RE.search(rel_path)
        ):
            continue
        matched_paths[rel_path] = None

    if not is_truncated and repo_blob_paths_out is not None and all_blobs:
        repo_blob_paths_out[f"{owner.lower()}/{repo.lower()}"] = all_blobs

    if is_truncated:
        msg = (
            f"GitHub Git Tree {owner}/{repo} returned truncated=true; "
            f"executing subdirectory fallback for {', '.join(path_prefixes)}"
        )
        if warnings_out is not None:
            warnings_out.append(msg)
        for sub_dir in path_prefixes:
            try:
                for p in _scan_github_contents_dir(client, owner=owner, repo=repo, dir_path=sub_dir):
                    matched_paths[p] = None
            except Exception as exc:
                if warnings_out is not None:
                    warnings_out.append(f"GitHub fallback scan {owner}/{repo}/{sub_dir} failed: {exc}")

    proposals: list[dict[str, Any]] = []
    for rel_path in matched_paths:
        leaf_name = rel_path.split("/")[-1].replace(".ipynb", "").replace("_", " ").strip()
        web_u = f"https://github.com/{owner}/{repo}/blob/main/{rel_path}"
        raw_u = f"https://raw.githubusercontent.com/{owner}/{repo}/main/{rel_path}"
        proposals.append(
            {
                "prefix": prefix,
                "web_url": web_u,
                "raw_url": raw_u,
                "ext": "ipynb",
                "hint_title": leaf_name,
            }
        )
    return proposals


def _verify_single_proposal(
    client: HttpClient,
    prop: dict[str, Any],
) -> dict[str, Any] | None:
    """
    Concurrently verify reachability, valid content, final redirect URL, and body SHA-256,
    preserving the fetched `HttpResponse` objects to avoid re-downloading during `sync_one()`.
    """
    web_url = prop["web_url"]
    ext = prop["ext"]
    title_en = prop.get("hint_title", "").strip()
    verified_raw_url: str | None = None
    verified_raw_resp: HttpResponse | None = None
    verified_web_resp: HttpResponse | None = None
    body_hash = ""
    final_web_url = web_url
    had_perm_redirect = False
    h1_title = ""
    md_body_preview = ""

    # 1. Try candidate raw URLs first
    raw_candidates: list[str] = []
    if prop.get("raw_url"):
        raw_candidates.append(prop["raw_url"])
    for cand in candidate_native_markdown_urls(web_url):
        if cand not in raw_candidates:
            raw_candidates.append(cand)

    for r_url in raw_candidates:
        try:
            r_resp = client.fetch(r_url, timeout=15.0, retries=2)
            if r_resp.status_code == 200:
                if ext == "ipynb":
                    ok, _ = validate_notebook_bytes(r_resp.body)
                else:
                    ok, _ = validate_raw_markdown_bytes(r_resp.body, r_resp.content_type)
                if ok:
                    verified_raw_url = r_url
                    verified_raw_resp = r_resp
                    body_hash = sha256_hex(r_resp.body)
                    h1_title = extract_H1_from_markdown_or_notebook(r_resp.body, ext)
                    if ext == "md":
                        md_body_preview = r_resp.body[:6144].decode("utf-8", errors="replace")
                        if not title_en and h1_title:
                            title_en = h1_title
                    break
        except Exception:
            continue

    # 2. Verify web_url (needed if title_en still empty or no raw_url succeeded, and to catch cross-domain redirects)
    if not verified_raw_url or not title_en:
        try:
            w_resp = client.fetch(web_url, timeout=15.0, retries=2)
            if w_resp.status_code != 200:
                return None
            final_web_url = w_resp.final_url
            had_perm_redirect = w_resp.had_permanent_redirect
            if ext == "ipynb":
                ok, _ = validate_notebook_bytes(w_resp.body)
                if not ok:
                    return None
                if not h1_title:
                    h1_title = extract_H1_from_markdown_or_notebook(w_resp.body, ext)
            else:
                html_str = w_resp.body.decode("utf-8", errors="replace")
                ok, _ = detect_html_corruption(html_str, final_web_url)
                if not ok:
                    return None
                if not title_en:
                    title_en = _extract_html_title(w_resp.body)
            verified_web_resp = w_resp
            if not body_hash:
                body_hash = sha256_hex(w_resp.body)
        except Exception:
            if not verified_raw_url:
                return None

    if not title_en:
        return None
    title_en = re.sub(r"\s+", " ", title_en.replace("\xa0", " ")).strip()

    return {
        "prefix": prop["prefix"],
        "web_url": web_url,
        "final_url": final_web_url,
        "had_permanent_redirect": had_perm_redirect,
        "raw_url": verified_raw_url,
        "ext": ext,
        "title_en": title_en,
        "h1_title": h1_title,
        "md_body_preview": md_body_preview,
        "body_sha256": body_hash,
        "_prefetched_raw_resp": verified_raw_resp,
        "_prefetched_web_resp": verified_web_resp,
    }


def discover_new_resources(
    client: HttpClient,
    existing_items: list[dict[str, Any]],
    portal_items: list[dict[str, Any]],
    *,
    existing_body_hashes: set[str] | None = None,
    workers: int = 8,
    auto_categorize: bool = False,
    today: str | None = None,
    prefetched_out: dict[str, dict[str, Any]] | None = None,
    lifecycle_registry: ModelLifecycleRegistry | None = None,
    skipped_retired_out: list[dict[str, Any]] | None = None,
    repo_blob_paths_out: dict[str, set[str]] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Scan all official Google documentation indexes, sitemaps, sidebars, and GitHub Git Trees,
    intercept candidates dedicated to retired/shut-down models via `ModelLifecycleRegistry`,
    verify surviving candidates concurrently, and deduplicate by URL alias, redirect target, and body hash.
    Returns `(accepted_new_items, discovery_warnings)`.
    """
    discovered_date = today or date.today().isoformat()
    registry = lifecycle_registry or ModelLifecycleRegistry(today=discovered_date)

    known_keys: set[str] = set()
    known_ids: set[str] = set()
    known_hashes: set[str] = set(existing_body_hashes or set())

    for it in existing_items + portal_items:
        known_keys.add(normalize_url_key(it["web_url"]))
        if it.get("raw_url"):
            known_keys.add(normalize_url_key(it["raw_url"]))
        if it.get("final_url"):
            known_keys.add(normalize_url_key(it["final_url"]))
        known_ids.add(it["id"])

    warnings: list[str] = []
    tree_warnings: list[str] = []
    raw_proposals: list[dict[str, Any]] = []

    collectors = [
        ("AI Studio llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://aistudio.google.com/llms.txt", prefix="auto-aistudio")),
        ("ADK llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://adk.dev/llms.txt", prefix="auto-adk")),
        ("Antigravity llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://antigravity.google/llms.txt", prefix="auto-antigravity")),
        ("Gemini CLI llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://geminicli.com/llms.txt", prefix="auto-geminicli")),
        ("Firebase AI Logic llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://firebase.google.com/docs/ai-logic/llms.txt", prefix="auto-firebase")),
        ("Genkit llms.txt", lambda: _collect_llms_txt_proposals(client, index_url="https://genkit.dev/llms.txt", prefix="auto-genkit")),
        ("ADK sitemap.xml", lambda: _collect_sitemap_proposals(client, sitemap_url="https://adk.dev/sitemap.xml", prefix="auto-adk")),
        ("Antigravity sitemap", lambda: _collect_sitemap_proposals(client, sitemap_url="https://antigravity.google/sitemap-0.xml", prefix="auto-antigravity")),
        ("Gemini CLI sitemap", lambda: _collect_sitemap_proposals(client, sitemap_url="https://geminicli.com/sitemap-0.xml", prefix="auto-geminicli")),
        ("Cloud Prompts sidebar", lambda: _collect_cloud_sidebar_proposals(client, "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer")),
        ("Cloud Optimize sidebar", lambda: _collect_cloud_sidebar_proposals(client, "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent")),
        ("Gemini for Cloud sidebar", lambda: _collect_cloud_sidebar_proposals(client, "https://docs.cloud.google.com/gemini/docs/discover/write-prompts")),
        ("CX Agent Studio sidebar", lambda: _collect_cloud_sidebar_proposals(client, "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction")),
        (
            "GitHub GCP generative-ai tree",
            lambda: _collect_github_git_tree_proposals(
                client,
                owner="GoogleCloudPlatform",
                repo="generative-ai",
                prefix="auto-nb-gcp",
                path_prefixes=("gemini/prompts/",),
                warnings_out=tree_warnings,
                repo_blob_paths_out=repo_blob_paths_out,
            ),
        ),
        (
            "GitHub google-gemini cookbook tree",
            lambda: _collect_github_git_tree_proposals(
                client,
                owner="google-gemini",
                repo="cookbook",
                prefix="auto-nb-cookbook",
                path_prefixes=("examples/prompting/",),
                warnings_out=tree_warnings,
                repo_blob_paths_out=repo_blob_paths_out,
            ),
        ),
    ]

    # Phase 1: Collect candidate links concurrently across all 15 index endpoints
    with ThreadPoolExecutor(max_workers=min(workers, 8)) as pool:
        fut_to_name = {pool.submit(fn): name for name, fn in collectors}
        for fut in as_completed(fut_to_name):
            src_name = fut_to_name[fut]
            try:
                raw_proposals.extend(fut.result())
            except Exception as exc:
                warnings.append(f"{src_name}: {exc}")

    warnings.extend(sorted(tree_warnings))

    # Deterministic pre-filtering, deduplication & STAGE-1 RETIRED-MODEL INTERCEPTION (before network download!)
    pending_by_key: dict[str, dict[str, Any]] = {}
    seen_skipped_keys: set[str] = set()
    for prop in raw_proposals:
        key = normalize_url_key(prop["web_url"])
        if not key or key in known_keys or key in pending_by_key or key in seen_skipped_keys:
            continue
        if prop.get("raw_url") and normalize_url_key(prop["raw_url"]) in known_keys:
            continue

        pre_eval = registry.evaluate_resource(
            {
                "id": "",
                "web_url": prop["web_url"],
                "title_en": prop.get("hint_title", ""),
                "title_zh": "",
            }
        )
        if pre_eval.decision == "prune_retired":
            seen_skipped_keys.add(key)
            if skipped_retired_out is not None:
                skipped_retired_out.append(
                    {
                        "web_url": prop["web_url"],
                        "title_en": prop.get("hint_title", ""),
                        "subject_models": pre_eval.subject_models,
                        "evidence": pre_eval.evidence_code,
                        "reason": pre_eval.reason,
                    }
                )
            continue

        pending_by_key[key] = prop

    if not pending_by_key:
        return [], warnings

    # Phase 2: Concurrently probe and verify all novel candidate links
    ordered_keys = sorted(pending_by_key.keys())
    verified_map: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fut_map = {pool.submit(_verify_single_proposal, client, pending_by_key[k]): k for k in ordered_keys}
        for fut in as_completed(fut_map):
            k = fut_map[fut]
            try:
                res = fut.result()
                if res is not None:
                    verified_map[k] = res
            except Exception:
                pass

    # Phase 3: Deterministic assembly with STAGE-2 RETIRED-MODEL INTERCEPTION (H1, top callout & redirect check)
    accepted: list[dict[str, Any]] = []

    for k in ordered_keys:
        ver = verified_map.get(k)
        if ver is None:
            continue

        post_eval = registry.evaluate_resource(
            {
                "id": "",
                "web_url": ver["web_url"],
                "title_en": ver["title_en"],
                "title_zh": "",
            },
            h1_title=ver.get("h1_title", ""),
            md_body_text=ver.get("md_body_preview", ""),
            had_permanent_redirect=bool(ver.get("had_permanent_redirect")),
            redirect_final_url=ver.get("final_url"),
            other_known_norm_urls=known_keys,
            normalize_url_fn=normalize_url_key,
        )
        if post_eval.decision == "prune_retired":
            if skipped_retired_out is not None:
                skipped_retired_out.append(
                    {
                        "web_url": ver["web_url"],
                        "title_en": ver["title_en"],
                        "subject_models": post_eval.subject_models,
                        "evidence": post_eval.evidence_code,
                        "reason": post_eval.reason,
                    }
                )
            continue

        final_key = normalize_url_key(ver["final_url"])
        if final_key in known_keys:
            continue
        if ver["body_sha256"] and ver["body_sha256"] in known_hashes:
            continue

        parsed_web = urllib.parse.urlsplit(ver["web_url"])
        url_path = parsed_web.path
        candidate_id = slugify_id(ver["prefix"], url_path)
        if candidate_id in known_ids:
            candidate_id = slugify_id(ver["prefix"], url_path, collision_key=k)

        known_keys.add(k)
        known_keys.add(final_key)
        known_ids.add(candidate_id)
        if ver["body_sha256"]:
            known_hashes.add(ver["body_sha256"])

        suggested_cat = infer_category(ver["web_url"], ver["ext"], default_auto=False)
        target_cat = suggested_cat if auto_categorize else "09-auto-discovered"

        if prefetched_out is not None:
            prefetched_out[candidate_id] = {
                "raw_url": ver["raw_url"],
                "raw_resp": ver.get("_prefetched_raw_resp"),
                "web_url": ver["web_url"].split("#")[0],
                "web_resp": ver.get("_prefetched_web_resp"),
            }

        accepted.append(
            {
                "id": candidate_id,
                "cat": target_cat,
                "suggested_cat": suggested_cat,
                "title_zh": f"[自动发现] {ver['title_en']}",
                "title_en": ver["title_en"],
                "web_url": ver["web_url"],
                "raw_url": ver["raw_url"],
                "ext": ver["ext"],
                "discovered_at": discovered_date,
            }
        )

    return accepted, warnings
