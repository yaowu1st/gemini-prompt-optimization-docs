#!/usr/bin/env python3
"""
Enterprise-grade incremental crawler & auto-discovery engine for official Google Gemini
Prompt Design, Prompt Engineering, and Automated Prompt Optimization documentation.

Key capabilities:
1. Auto-Discovery (`--discover`): Scans official indexes, sitemaps, sidebars, and GitHub trees
   (AI Studio `llms.txt`, Google Cloud `/models/prompts/` & `/optimize/`, ADK `sitemap.xml`,
   Antigravity docs, Gemini CLI docs, and `GoogleCloudPlatform/generative-ai` + `google-gemini/cookbook`)
   to automatically detect newly published prompt engineering / optimization pages and notebooks.
2. Incremental Sync (`ETag` / `Last-Modified` + `SHA-256`): Sends conditional HTTP requests (`304 Not Modified`)
   and compares body `SHA-256` hashes so unchanged files never rewrite metadata or pollute Git history.
3. Resilient Networking: Per-host concurrency semaphores, exponential backoff with jitter on `429`/`5xx`/timeouts,
   and safe preservation of existing local mirrors if an upstream endpoint temporarily fails.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SOURCES_PATH = DATA_DIR / "sources.json"
CATALOG_PATH = DATA_DIR / "catalog.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "GeminiPromptDocsSync/2.0"
)

# Per-domain rate-limiting semaphores to avoid triggering 429 rate limits
HOST_LOCKS: dict[str, threading.Semaphore] = {}
HOST_LOCKS_GUARD = threading.Lock()


def get_host_semaphore(url: str, max_per_host: int = 4) -> threading.Semaphore:
    host = urllib.parse.urlparse(url).netloc.lower()
    with HOST_LOCKS_GUARD:
        if host not in HOST_LOCKS:
            limit = 2 if "api.github.com" in host else max_per_host
            HOST_LOCKS[host] = threading.Semaphore(limit)
        return HOST_LOCKS[host]


class ArticleHTMLToMarkdown(HTMLParser):
    """Lightweight, zero-dependency HTML-to-Markdown converter with table, heading, list, link, and code support."""

    IGNORE_TAGS = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "button", "form"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.in_ignore = 0
        self.in_pre = False
        self.in_code = False
        self.in_table_row = False
        self.row_cells: list[str] = []
        self.current_cell: list[str] = []
        self.in_cell = False
        self.table_row_idx = 0
        self.link_Stack: list[str | None] = []
        self.chunks: list[str] = []

    def _emit(self, text: str) -> None:
        if self.in_cell:
            self.current_cell.append(text)
        else:
            self.chunks.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        cls = attrs_dict.get("class", "").lower()
        if tag in self.IGNORE_TAGS:
            self.in_ignore += 1
            return
        if self.in_ignore > 0:
            return

        if tag in ("h1", "h2", "h3", "h4", "h5"):
            level = int(tag[1])
            self._emit(f"\n\n{'#' * level} ")
        elif tag == "li":
            self._emit("\n- ")
        elif tag in ("p", "div", "section", "article"):
            if not self.in_pre and not self.in_cell:
                self._emit("\n\n")
        elif tag == "br":
            self._emit(" " if self.in_cell else "\n")
        elif tag == "pre":
            self.in_pre = True
            self._emit("\n\n```\n")
        elif tag == "code":
            self.in_code = True
            if not self.in_pre:
                self._emit("`")
        elif tag in ("strong", "b") and not self.in_pre:
            self._emit("**")
        elif tag == "tr":
            self.in_table_row = True
            self.row_cells = []
        elif tag in ("th", "td") and self.in_table_row:
            self.in_cell = True
            self.current_cell = []
        elif tag == "a" and not self.in_pre:
            href = attrs_dict.get("href", "").strip()
            if href and not href.startswith(("javascript:", "#")):
                href = urllib.parse.urljoin(self.base_url, href)
                self.link_Stack.append(href)
                self._emit("[")
            else:
                self.link_Stack.append(None)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.in_ignore > 0:
            if tag in self.IGNORE_TAGS:
                self.in_ignore -= 1
            return

        if tag == "pre":
            self.in_pre = False
            self._emit("\n```\n\n")
        elif tag == "code":
            if not self.in_pre:
                self._emit("`")
            self.in_code = False
        elif tag in ("strong", "b") and not self.in_pre:
            self._emit("**")
        elif tag in ("h1", "h2", "h3", "h4", "h5"):
            self._emit("\n\n")
        elif tag in ("th", "td") and self.in_cell:
            cell_txt = re.sub(r"\s+", " ", "".join(self.current_cell)).strip().replace("|", "\\|")
            self.row_cells.append(cell_txt)
            self.in_cell = False
        elif tag == "tr" and self.in_table_row:
            if any(self.row_cells):
                self.chunks.append("\n| " + " | ".join(self.row_cells) + " |")
                if self.table_row_idx == 0:
                    self.chunks.append("\n| " + " | ".join(["---"] * len(self.row_cells)) + " |")
                self.table_row_idx += 1
            self.in_table_row = False
        elif tag == "table":
            self.table_row_idx = 0
            self.chunks.append("\n\n")
        elif tag == "a" and self.link_Stack:
            href = self.link_Stack.pop()
            if href:
                self._emit(f"]({href})")

    def handle_data(self, data: str) -> None:
        if self.in_ignore > 0:
            return
        if self.in_pre:
            self._emit(data)
        else:
            cleaned = re.sub(r"[ \t\r\n]+", " ", data)
            self._emit(cleaned)

    def get_markdown(self) -> str:
        raw = "".join(self.chunks)
        raw = re.sub(r"\[\s*\]\([^)]+\)", "", raw)
        raw = re.sub(r"`\s*```", "```", raw)
        raw = re.sub(r"```\s*`", "```", raw)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def http_fetch(
    url: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
    timeout: int = 25,
    retries: int = 3,
    extra_headers: dict[str, str] | None = None,
) -> dict:
    """Fetch URL with conditional headers, per-host throttling, and exponential backoff."""
    headers = {"User-Agent": USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    gh_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not gh_token and ("api.github.com" in url or "raw.githubusercontent.com" in url):
        try:
            import subprocess
            res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=3)
            if res.returncode == 0 and res.stdout.strip():
                gh_token = res.stdout.strip()
                os.environ["GH_TOKEN"] = gh_token
        except Exception:
            pass
    if gh_token and ("api.github.com" in url or "raw.githubusercontent.com" in url):
        headers["Authorization"] = f"Bearer {gh_token}"

    sem = get_host_semaphore(url)
    last_err: Exception | None = None

    for attempt in range(retries):
        try:
            with sem:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = resp.read()
                    return {
                        "status_code": resp.status,
                        "final_url": resp.geturl(),
                        "body": body,
                        "etag": resp.headers.get("ETag"),
                        "last_modified": resp.headers.get("Last-Modified"),
                        "content_type": resp.headers.get("Content-Type", ""),
                    }
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return {
                    "status_code": 304,
                    "final_url": url,
                    "body": b"",
                    "etag": e.headers.get("ETag") or etag,
                    "last_modified": e.headers.get("Last-Modified") or last_modified,
                    "content_type": "",
                }
            last_err = e
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                retry_after = e.headers.get("Retry-After")
                wait = float(retry_after) if (retry_after and retry_after.isdigit()) else (1.5 * (2**attempt) + random.uniform(0.1, 0.6))
                time.sleep(min(wait, 15.0))
                continue
            raise
        except Exception as e:
            last_err = e
            if attempt < retries - 1:
                time.sleep(1.2 * (2**attempt) + random.uniform(0.1, 0.5))
                continue
            raise

    raise RuntimeError(f"Exhausted retries for {url}: {last_err}")


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def build_frontmatter(item: dict, archived_at: str, source_type: str, include_raw: bool = False) -> bytes:
    lines = [
        "---",
        f'title_zh: "{item["title_zh"].replace(chr(34), chr(39))}"',
        f'title_en: "{item["title_en"].replace(chr(34), chr(39))}"',
        f'official_url: "{item["web_url"]}"',
    ]
    if include_raw and item.get("raw_url"):
        lines.append(f'raw_source_url: "{item["raw_url"]}"')
    lines.extend(
        [
            f'archived_at: "{archived_at}"',
            f'source_type: "{source_type}"',
            "---",
            "",
            "",
        ]
    )
    return "\n".join(lines).encode("utf-8")


def extract_article_html(html_str: str) -> str:
    for pattern in (
        r'<div[^>]*class="[^"]*devsite-article-body[^"]*"[^>]*>(.*?)</div>\s*</article>',
        r"<article[^>]*>(.*?)</article>",
        r"<main[^>]*>(.*?)</main>",
    ):
        m = re.search(pattern, html_str, flags=re.DOTALL | re.IGNORECASE)
        if m and len(m.group(1)) > 200:
            return m.group(1)
    return html_str


def sync_one(item: dict, prev_meta: dict | None, *, force: bool = False, today: str) -> dict:
    out_dir = ROOT / "mirrors" / item["cat"]
    out_dir.mkdir(parents=True, exist_ok=True)
    rel_path = f"mirrors/{item['cat']}/{item['id']}.{item['ext']}"
    out_path = ROOT / rel_path

    has_local = out_path.exists() and out_path.stat().st_size > 80
    prev_sha = (prev_meta or {}).get("body_sha256") or (prev_meta or {}).get("sha256")
    prev_archived_at = (prev_meta or {}).get("archived_at", today)

    res_record = {
        "id": item["id"],
        "cat": item["cat"],
        "title_zh": item["title_zh"],
        "title_en": item["title_en"],
        "web_url": item["web_url"],
        "raw_url": item.get("raw_url"),
        "ext": item["ext"],
        "local_path": rel_path,
        "source_mode": (prev_meta or {}).get("source_mode"),
        "status": "failed",
        "sync_action": "failed",
        "bytes": out_path.stat().st_size if has_local else 0,
        "sha256": (prev_meta or {}).get("sha256", ""),
        "body_sha256": prev_sha or "",
        "etag": (prev_meta or {}).get("etag"),
        "last_modified": (prev_meta or {}).get("last_modified"),
        "archived_at": prev_archived_at,
    }

    # 1. Preferred path: Raw official Markdown / Notebook / TXT
    if item.get("raw_url"):
        try:
            use_cond = has_local and not force and (prev_meta or {}).get("source_mode") == "raw_markdown_or_ipynb"
            resp = http_fetch(
                item["raw_url"],
                etag=(prev_meta or {}).get("etag") if use_cond else None,
                last_modified=(prev_meta or {}).get("last_modified") if use_cond else None,
            )
            if resp["status_code"] == 304 and has_local:
                res_record["status"] = "ok"
                res_record["sync_action"] = "not_modified_304"
                if not res_record["sha256"]:
                    res_record["sha256"] = sha256_hex(out_path.read_bytes())
                return res_record

            data: bytes = resp["body"]
            if (
                resp["status_code"] == 200
                and len(data) > 80
                and b"<!doctype html>" not in data[:300].lower()
                and b"<html" not in data[:300].lower()
            ):
                new_body_sha = sha256_hex(data)
                content_changed = (new_body_sha != prev_sha) or not has_local
                archived_date = today if (content_changed and prev_sha) else prev_archived_at

                if item["ext"] == "md":
                    final_bytes = build_frontmatter(item, archived_date, "official_markdown", include_raw=True) + data
                else:
                    final_bytes = data

                if content_changed or force or not has_local:
                    # Only rewrite disk if actual bytes changed
                    if not has_local or sha256_hex(out_path.read_bytes()) != sha256_hex(final_bytes):
                        out_path.write_bytes(final_bytes)
                        res_record["sync_action"] = "updated" if has_local else "created"
                    else:
                        res_record["sync_action"] = "unchanged_hash"
                else:
                    res_record["sync_action"] = "unchanged_hash"

                res_record.update(
                    {
                        "source_mode": "raw_markdown_or_ipynb",
                        "status": "ok",
                        "bytes": out_path.stat().st_size,
                        "sha256": sha256_hex(out_path.read_bytes()),
                        "body_sha256": new_body_sha,
                        "etag": resp.get("etag"),
                        "last_modified": resp.get("last_modified"),
                        "archived_at": archived_date,
                    }
                )
                return res_record
        except Exception as exc:
            res_record["raw_err"] = str(exc)

    # 2. Fallback path: Web URL HTML extraction / direct download
    try:
        clean_web = item["web_url"].split("#")[0]
        use_cond = has_local and not force and (prev_meta or {}).get("source_mode") in ("html_extracted", "direct_download")
        resp = http_fetch(
            clean_web,
            etag=(prev_meta or {}).get("etag") if use_cond else None,
            last_modified=(prev_meta or {}).get("last_modified") if use_cond else None,
        )
        if resp["status_code"] == 304 and has_local:
            res_record["status"] = "ok"
            res_record["sync_action"] = "not_modified_304"
            if not res_record["sha256"]:
                res_record["sha256"] = sha256_hex(out_path.read_bytes())
            return res_record

        data = resp["body"]
        if resp["status_code"] == 200 and len(data) > 100:
            if item["ext"] in ("ipynb", "txt"):
                new_body_sha = sha256_hex(data)
                if not has_local or sha256_hex(out_path.read_bytes()) != new_body_sha:
                    out_path.write_bytes(data)
                    res_record["sync_action"] = "updated" if has_local else "created"
                else:
                    res_record["sync_action"] = "unchanged_hash"
                res_record.update(
                    {
                        "source_mode": "direct_download",
                        "status": "ok",
                        "bytes": out_path.stat().st_size,
                        "sha256": new_body_sha,
                        "body_sha256": new_body_sha,
                        "etag": resp.get("etag"),
                        "last_modified": resp.get("last_modified"),
                    }
                )
                return res_record

            html_str = data.decode("utf-8", errors="replace")
            article_html = extract_article_html(html_str)
            parser = ArticleHTMLToMarkdown(base_url=clean_web)
            parser.feed(article_html)
            md_body = f"> 原文官方链接：{item['web_url']}\n\n" + parser.get_markdown() + "\n"
            body_bytes = md_body.encode("utf-8")
            new_body_sha = sha256_hex(body_bytes)

            content_changed = (new_body_sha != prev_sha) or not has_local
            archived_date = today if (content_changed and prev_sha) else prev_archived_at
            final_bytes = build_frontmatter(item, archived_date, "html_extracted_snapshot", include_raw=False) + body_bytes

            if content_changed or not has_local:
                if not has_local or sha256_hex(out_path.read_bytes()) != sha256_hex(final_bytes):
                    out_path.write_bytes(final_bytes)
                    res_record["sync_action"] = "updated" if has_local else "created"
                else:
                    res_record["sync_action"] = "unchanged_hash"
            else:
                res_record["sync_action"] = "unchanged_hash"

            res_record.update(
                {
                    "source_mode": "html_extracted",
                    "status": "ok",
                    "bytes": out_path.stat().st_size,
                    "sha256": sha256_hex(out_path.read_bytes()),
                    "body_sha256": new_body_sha,
                    "etag": resp.get("etag"),
                    "last_modified": resp.get("last_modified"),
                    "archived_at": archived_date,
                }
            )
            return res_record
    except Exception as exc:
        res_record["web_err"] = str(exc)

    # 3. Graceful degradation: keep existing valid mirror if upstream had a transient outage
    if has_local:
        res_record["status"] = "ok"
        res_record["sync_action"] = "kept_cached_on_error"
        if not res_record["sha256"]:
            res_record["sha256"] = sha256_hex(out_path.read_bytes())
    return res_record


# ============================================================================
# AUTO-DISCOVERY ENGINE (`--discover`)
# ============================================================================

PROMPT_KEYWORDS_STRICT = re.compile(
    r"(?:prompt[-_]?(?:design|strateg|optimiz|engineer|guide|library|gallery|template|api|attack|format|tun|shar|iterat|class)|"
    r"(?:zero|few)[-_]?shot|system[-_]?instruct|example[-_]?store|dotprompt|gemini[-_]md|optimize[-_]?agent)",
    re.IGNORECASE,
)

EXCLUDED_URL_PATTERNS = re.compile(
    r"(?:\?generate-content=true|\?api-version=v1|/partner-models/|/reference/rest/|/reference/rpc/|/reference/mcp/|"
    r"/deprecations|/changelog|/release-notes|/terms|/billing|/pricing|/quotas|/rate-limits|"
    r"create-token|count-tokens|/api-reference/|/models/open-models/use-gemma)",
    re.IGNORECASE,
)


def normalize_url_key(url: str) -> str:
    u = url.strip().split("#")[0].split("?")[0].rstrip("/")
    u = re.sub(r"\.md(?:\.txt)?$", "", u)
    u = u.replace("https://ai.google.dev/gemini-api/docs/", "https://aistudio.google.com/docs/")
    u = u.replace("https://cloud.google.com/vertex-ai/generative-ai/docs/learn/prompts/", "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/")
    return u.lower()


def slugify_id(prefix: str, url_path: str) -> str:
    slug = re.sub(r"\.(?:ipynb|md|txt|html)$", "", url_path.strip("/").split("/")[-1])
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    return f"{prefix}-{slug}"[:68]


def fetch_page_title(url: str) -> str:
    try:
        resp = http_fetch(url, timeout=12, retries=2)
        if resp["status_code"] == 200:
            text = resp["body"].decode("utf-8", errors="replace")
            m = re.search(r"<title>([^<]+)</title>", text, flags=re.IGNORECASE)
            if m:
                t = html.unescape(m.group(1)).split("|")[0].split(" - ")[0].strip()
                if t and "404" not in t and "not found" not in t.lower():
                    return t
    except Exception:
        pass
    return ""


def discover_new_resources(existing_items: list[dict], portal_items: list[dict]) -> list[dict]:
    """Scan official Google documentation indexes & GitHub repos for newly published prompt optimization docs."""
    known_keys: set[str] = set()
    known_ids: set[str] = set()
    for it in existing_items + portal_items:
        known_keys.add(normalize_url_key(it["web_url"]))
        if it.get("raw_url"):
            known_keys.add(normalize_url_key(it["raw_url"]))
        known_ids.add(it["id"])

    candidates: list[dict] = []

    def _propose(prefix: str, web_url: str, raw_url: str | None, ext: str, hint_title: str = "") -> None:
        if EXCLUDED_URL_PATTERNS.search(web_url):
            return
        key = normalize_url_key(web_url)
        if key in known_keys:
            return
        item_id = slugify_id(prefix, urllib.parse.urlparse(web_url).path)
        if item_id in known_ids:
            item_id = f"{item_id}-{abs(hash(key)) % 1000}"

        # Verify reachability (HTTP 200) before accepting
        title_en = hint_title.strip()
        if not title_en:
            title_en = fetch_page_title(web_url)
            if not title_en:
                return
        else:
            try:
                probe = http_fetch(raw_url or web_url, timeout=12, retries=2)
                if probe["status_code"] != 200:
                    return
            except Exception:
                return

        known_keys.add(key)
        known_ids.add(item_id)
        candidates.append(
            {
                "id": item_id,
                "cat": "09-auto-discovered",
                "title_zh": f"[自动发现] {title_en}",
                "title_en": title_en,
                "web_url": web_url,
                "raw_url": raw_url,
                "ext": ext,
                "discovered_at": date.today().isoformat(),
            }
        )

    print("Scanning official Google indexes for newly published prompt optimization resources...")

    # Source 1: Google AI Studio official `llms.txt` index
    try:
        txt = http_fetch("https://aistudio.google.com/llms.txt", timeout=15)["body"].decode("utf-8", errors="replace")
        for m in re.finditer(r"^- \[([^\]]+)\]\((https://aistudio\.google\.com/docs/[^)\s]+)\)", txt, flags=re.MULTILINE):
            title, md_url = m.group(1).strip(), m.group(2).strip()
            if PROMPT_KEYWORDS_STRICT.search(md_url) or PROMPT_KEYWORDS_STRICT.search(title):
                web_u = re.sub(r"\.md$", "", md_url)
                _propose("auto-aistudio", web_u, md_url if md_url.endswith(".md") else f"{web_u}.md", "md", title)
    except Exception as e:
        print(f"  [Discovery warn] AI Studio llms.txt: {e}")

    # Source 2: Google Cloud Gemini Enterprise Agent Platform `/models/prompts/` & `/optimize/`
    for seed_url in (
        "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer",
        "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent",
        "https://docs.cloud.google.com/gemini/docs/discover/write-prompts",
    ):
        try:
            html_str = http_fetch(seed_url, timeout=15)["body"].decode("utf-8", errors="replace")
            for m in re.finditer(r'href="(/(?:gemini-enterprise-agent-platform|gemini/docs)/[^"#?]+)"', html_str):
                path = m.group(1).rstrip("/")
                if "/models/prompts/" in path or "/optimize/example-store/" in path or PROMPT_KEYWORDS_STRICT.search(path):
                    web_u = f"https://docs.cloud.google.com{path}"
                    _propose("auto-cloud", web_u, f"{web_u}.md.txt", "md")
        except Exception as e:
            print(f"  [Discovery warn] Cloud seed {seed_url}: {e}")

    # Source 3: ADK (`adk.dev/sitemap.xml`)
    try:
        sm = http_fetch("https://adk.dev/sitemap.xml", timeout=15)["body"].decode("utf-8", errors="replace")
        for m in re.finditer(r"<loc>(https://adk\.dev/[^<]+)</loc>", sm):
            u = m.group(1).strip()
            if "/optimize/" in u or PROMPT_KEYWORDS_STRICT.search(u):
                rel = urllib.parse.urlparse(u).path.strip("/")
                raw_u = f"https://raw.githubusercontent.com/google/adk-docs/main/docs/{rel}/index.md"
                _propose("auto-adk", u, raw_u, "md")
    except Exception as e:
        print(f"  [Discovery warn] ADK sitemap: {e}")

    # Source 4: Antigravity (`antigravity.google`) & Gemini CLI (`geminicli.com`)
    for prefix, seed, domain in (
        ("auto-antigravity", "https://antigravity.google/docs/learn/prompting/", "https://antigravity.google"),
        ("auto-geminicli", "https://geminicli.com/docs/cli/gemini-md/", "https://geminicli.com"),
    ):
        try:
            html_str = http_fetch(seed, timeout=15)["body"].decode("utf-8", errors="replace")
            for m in re.finditer(r'href="(/docs/[^"#?]+)"', html_str):
                path = m.group(1)
                if PROMPT_KEYWORDS_STRICT.search(path):
                    web_u = f"{domain}{path}"
                    raw_u = None
                    if "geminicli.com" in domain:
                        sub = path.replace("/docs/", "").strip("/")
                        raw_u = f"https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/{sub}.md"
                    _propose(prefix, web_u, raw_u, "md")
        except Exception as e:
            print(f"  [Discovery warn] {domain}: {e}")

    # Source 5: Official GitHub Prompting & Prompt Optimizer Notebook Directories
    gh_dirs = [
        (
            "auto-nb-optimizer",
            "https://api.github.com/repos/GoogleCloudPlatform/generative-ai/contents/gemini/prompts/prompt_optimizer",
        ),
        (
            "auto-nb-gcp-prompts",
            "https://api.github.com/repos/GoogleCloudPlatform/generative-ai/contents/gemini/prompts",
        ),
        (
            "auto-nb-cookbook",
            "https://api.github.com/repos/google-gemini/cookbook/contents/examples/prompting",
        ),
    ]
    for prefix, api_url in gh_dirs:
        try:
            entries = json.loads(http_fetch(api_url, timeout=15)["body"].decode("utf-8"))
            if isinstance(entries, list):
                for entry in entries:
                    if entry.get("type") == "file" and str(entry.get("name", "")).endswith(".ipynb"):
                        html_u = entry["html_url"]
                        dl_u = entry["download_url"]
                        nb_title = entry["name"].replace(".ipynb", "").replace("_", " ")
                        _propose(prefix, html_u, dl_u, "ipynb", nb_title)
        except Exception as e:
            print(f"  [Discovery warn] GitHub {api_url}: {e}")

    return candidates


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync & auto-discover official Gemini prompt optimization docs.")
    ap.add_argument("--discover", action="store_true", help="Scan official sitemaps/indexes/repos for newly published prompt docs")
    ap.add_argument("--force", action="store_true", help="Bypass HTTP ETag/Last-Modified cache headers and re-fetch all sources")
    ap.add_argument("--dry-run", action="store_true", help="Preview discovery without writing changes to disk")
    ap.add_argument("--workers", type=int, default=10, help="Concurrent worker threads (default: 10)")
    args = ap.parse_args()

    if not SOURCES_PATH.exists():
        print(f"ERROR: Missing {SOURCES_PATH}", file=sys.stderr)
        return 1

    sources_data = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    curated = sources_data.get("curated_resources", [])
    discovered = sources_data.get("discovered_resources", [])
    portal_only = sources_data.get("portal_only_links", [])

    prev_catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8")) if CATALOG_PATH.exists() else {}
    prev_map = {r["id"]: r for r in prev_catalog.get("resources", [])}

    newly_found: list[dict] = []
    if args.discover:
        newly_found = discover_new_resources(curated + discovered, portal_only)
        if newly_found:
            print(f"\n[DISCOVERY] Found {len(newly_found)} brand-new official resource(s):")
            for nf in newly_found:
                print(f"  + {nf['id']}: {nf['title_en']} -> {nf['web_url']}")
            if not args.dry_run:
                discovered.extend(newly_found)
                sources_data["discovered_resources"] = discovered
                SOURCES_PATH.write_text(json.dumps(sources_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        else:
            print("[DISCOVERY] 0 new unindexed pages found — catalog is 100% up to date.")

    if args.dry_run:
        return 0

    all_resources = curated + discovered
    today = date.today().isoformat()
    print(f"\nSyncing {len(all_resources)} downloadable official resources (force={args.force}, workers={args.workers})...")

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        fut_map = {
            pool.submit(sync_one, item, prev_map.get(item["id"]), force=args.force, today=today): item
            for item in all_resources
        }
        for fut in as_completed(fut_map):
            r = fut.result()
            results.append(r)
            print(f"[{r['status'].upper():4s} | {r['sync_action']:20s}] {r['id']} ({r['bytes']} bytes)")

    order_map = {item["id"]: idx for idx, item in enumerate(all_resources)}
    results.sort(key=lambda x: order_map[x["id"]])

    stats = {
        "created": sum(1 for r in results if r["sync_action"] == "created"),
        "updated": sum(1 for r in results if r["sync_action"] == "updated"),
        "not_modified_304": sum(1 for r in results if r["sync_action"] == "not_modified_304"),
        "unchanged_hash": sum(1 for r in results if r["sync_action"] == "unchanged_hash"),
        "kept_cached_on_error": sum(1 for r in results if r["sync_action"] == "kept_cached_on_error"),
        "failed": sum(1 for r in results if r["status"] != "ok"),
    }

    # Preserve catalog `last_content_updated_at` if no content changed so scheduled CI runs produce 0 noisy git diffs!
    any_content_change = bool(newly_found) or stats["created"] > 0 or stats["updated"] > 0
    last_updated = today if any_content_change else prev_catalog.get("last_content_updated_at", prev_catalog.get("generated_at", today))

    # Strip transient sync_action before saving deterministic catalog.json
    clean_records = []
    for r in results:
        rec = {k: v for k, v in r.items() if k not in ("sync_action", "raw_err", "web_err")}
        clean_records.append(rec)

    catalog = {
        "last_content_updated_at": last_updated,
        "total_mirrored_files": sum(1 for r in clean_records if r["status"] == "ok"),
        "total_portal_links": len(portal_only),
        "total_entries": len(clean_records) + len(portal_only),
        "resources": clean_records,
        "portal_only_links": portal_only,
    }
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Automatically re-render README.md and data/catalog.csv
    from render_readme import render_all
    render_all(ROOT)

    print(
        f"\nSYNC SUMMARY: total={len(results)} | created={stats['created']} | updated={stats['updated']} | "
        f"304_not_modified={stats['not_modified_304']} | unchanged_hash={stats['unchanged_hash']} | "
        f"cached_fallback={stats['kept_cached_on_error']} | failed={stats['failed']}"
    )
    return 1 if stats["failed"] == len(results) else 0


if __name__ == "__main__":
    sys.exit(main())
