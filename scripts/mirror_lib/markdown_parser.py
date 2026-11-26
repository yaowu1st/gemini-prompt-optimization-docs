"""
High-fidelity DOM container extractor, HTML-to-Markdown state machine, native Markdown URL
resolver, and anti-corruption / soft-404 / meta-refresh / CAPTCHA / shrinkage guards.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from html.parser import HTMLParser

VOID_HTML_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)

DEVSITE_DOMAINS = frozenset(
    {
        "docs.cloud.google.com",
        "firebase.google.com",
        "developer.chrome.com",
        "developer.android.com",
        "developers.google.com",
        "gemma.ai",
    }
)

CLOUD_DEVSITE_PREFIXES = (
    "/vertex-ai/",
    "/gemini-enterprise",
    "/gemini/",
    "/bigquery/",
    "/alloydb/",
    "/apigee/",
    "/dialogflow/",
    "/model-armor/",
    "/python/docs/reference/",
)

LANG_ALIASES = {
    "py": "python",
    "python3": "python",
    "js": "javascript",
    "mjs": "javascript",
    "cjs": "javascript",
    "ts": "typescript",
    "sh": "bash",
    "shell": "bash",
    "zsh": "bash",
    "console": "bash",
    "terminal": "bash",
    "devsite-terminal": "bash",
    "yml": "yaml",
    "md": "markdown",
    "c++": "cpp",
    "objc": "objectivec",
    "golang": "go",
    "plaintext": "text",
    "none": "",
    "default": "",
}


def candidate_native_markdown_urls(web_url: str) -> list[str]:
    """
    Generate prioritized candidate native Markdown URLs (`.md.txt` / `.md` / raw GitHub)
    for known Google documentation platforms.
    """
    parsed = urllib.parse.urlsplit(web_url.strip())
    host = (parsed.hostname or "").lower()
    path = parsed.path or "/"
    clean_path = path.rstrip("/")
    if not clean_path:
        return []

    base_no_query = urllib.parse.urlunsplit((parsed.scheme or "https", host, clean_path, "", ""))
    candidates: list[str] = []

    def _add(u: str) -> None:
        if u and u not in candidates:
            candidates.append(u)

    if host in DEVSITE_DOMAINS or (host == "cloud.google.com" and path.startswith(CLOUD_DEVSITE_PREFIXES)):
        target_host = "docs.cloud.google.com" if host == "cloud.google.com" else host
        rebuilt = urllib.parse.urlunsplit(("https", target_host, clean_path, "", ""))
        if rebuilt.endswith(".html"):
            _add(rebuilt[:-5] + ".md.txt")
        elif not rebuilt.endswith((".md.txt", ".md")):
            _add(rebuilt + ".md.txt")
    elif host in ("aistudio.google.com", "ai.google.dev"):
        norm_path = clean_path.replace("/gemini-api/docs/", "/docs/")
        if norm_path.startswith("/docs/"):
            base_ai = f"https://aistudio.google.com{norm_path}"
            _add(base_ai if base_ai.endswith(".md") else f"{base_ai}.md")
    elif host in ("antigravity.google", "genkit.dev"):
        if not base_no_query.endswith(".md"):
            _add(f"{base_no_query}.md")
    elif host == "geminicli.com" and clean_path.startswith("/docs/"):
        rel = clean_path[len("/docs/") :].strip("/")
        if rel:
            _add(f"https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/{rel}.md")
            _add(f"https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/{rel}/index.md")
    elif host == "adk.dev":
        rel = clean_path.strip("/")
        if rel:
            _add(f"https://raw.githubusercontent.com/google/adk-docs/main/docs/{rel}.md")
            _add(f"https://raw.githubusercontent.com/google/adk-docs/main/docs/{rel}/index.md")
    elif host == "github.com" and "/blob/" in clean_path:
        raw_path = clean_path.replace("/blob/", "/", 1).lstrip("/")
        _add(f"https://raw.githubusercontent.com/{raw_path}")

    return candidates


class _ContainerExtractor(HTMLParser):
    """Tag-depth-counting DOM container slicer immune to nested `<div>` premature regex truncation."""

    def __init__(self, html_source: str) -> None:
        super().__init__(convert_charrefs=False)
        self.source = html_source
        self.line_offsets: list[int] = [0]
        idx = 0
        while True:
            nl = html_source.find("\n", idx)
            if nl == -1:
                break
            self.line_offsets.append(nl + 1)
            idx = nl + 1

        self._active: list[dict] = []
        self.captured: list[tuple[int, str]] = []  # (priority_tier, inner_html)

    def _abs_offset(self) -> int:
        lineno, col = self.getpos()
        return self.line_offsets[lineno - 1] + col

    @staticmethod
    def _classify_container(tag: str, attrs_dict: dict[str, str]) -> int | None:
        cls_tokens = set(attrs_dict.get("class", "").lower().split())
        role = attrs_dict.get("role", "").lower()
        itemprop = attrs_dict.get("itemprop", "").lower()

        if cls_tokens & {"devsite-article-body", "sl-markdown-content", "article-content", "markdown-body"}:
            return 1
        if itemprop == "articlebody":
            return 1
        if tag == "article":
            return 2
        if tag == "main" or role == "main":
            return 3
        if tag == "body":
            return 4
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in VOID_HTML_TAGS:
            return
        for ctx in self._active:
            if ctx["tag"] == t:
                ctx["depth"] += 1

        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        tier = self._classify_container(t, attrs_dict)
        if tier is not None:
            raw_tag = self.get_starttag_text() or ""
            start_pos = self._abs_offset() + len(raw_tag)
            self._active.append({"tag": t, "tier": tier, "depth": 1, "start": start_pos})

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in VOID_HTML_TAGS:
            return
        end_pos = self._abs_offset()
        remaining: list[dict] = []
        for ctx in self._active:
            if ctx["tag"] == t:
                ctx["depth"] -= 1
                if ctx["depth"] == 0:
                    inner = self.source[ctx["start"] : end_pos]
                    self.captured.append((ctx["tier"], inner))
                    continue
            remaining.append(ctx)
        self._active = remaining


def extract_article_html(html_str: str) -> str:
    """Extract the primary article DOM container accurately using nested tag-depth counting."""
    extractor = _ContainerExtractor(html_str)
    try:
        extractor.feed(html_str)
    except Exception:
        return html_str

    if not extractor.captured:
        return html_str

    # Sort by best priority tier (lowest number), then longest substantive slice
    valid = [(tier, seg) for tier, seg in extractor.captured if len(seg.strip()) >= 120]
    if not valid:
        valid = extractor.captured
    valid.sort(key=lambda pair: (pair[0], -len(pair[1])))
    return valid[0][1]


def _detect_code_lang(attrs_dict: dict[str, str]) -> str:
    for attr_key in ("language", "data-language", "data-lang", "lang"):
        val = attrs_dict.get(attr_key, "").strip().lower()
        if val and val not in ("en", "zh", "zh-cn", "ja"):
            return LANG_ALIASES.get(val, re.sub(r"[^a-z0-9_+#-]", "", val))

    cls = attrs_dict.get("class", "")
    for m in re.finditer(r"(?:^|\s)(?:language-|lang-|highlight-source-)([a-zA-Z0-9_+#-]+)", cls):
        raw_lang = m.group(1).lower()
        return LANG_ALIASES.get(raw_lang, raw_lang)

    if "devsite-terminal" in cls.lower():
        return "bash"
    return ""


def _classify_callout(tag: str, attrs_dict: dict[str, str]) -> str | None:
    cls = attrs_dict.get("class", "").lower()
    cls_tokens = set(cls.split())
    aria = attrs_dict.get("aria-label", "").lower()

    if tag == "blockquote":
        return ""

    callout_map = [
        ({"caution", "danger", "error", "starlight-aside--danger"}, "CAUTION"),
        ({"warning", "attention", "starlight-aside--caution"}, "WARNING"),
        ({"important", "key-point", "special"}, "IMPORTANT"),
        ({"tip", "success", "best-practice", "starlight-aside--tip"}, "TIP"),
        ({"note", "dogfood", "beta", "preview", "starlight-aside", "starlight-aside--note", "callout"}, "NOTE"),
    ]
    if tag in ("aside", "div", "section"):
        if cls_tokens & {"toc", "sidebar", "right-sidebar"} or "on this page" in aria or "table of contents" in aria:
            return None
        for keys, alert_kind in callout_map:
            if cls_tokens & keys:
                return alert_kind
        if tag == "aside":
            return "NOTE"
    return None


def clean_markdown_artifacts(md_text: str) -> str:
    """
    Losslessly clean residual DevSite/Jinja anchor attributes (`{: #id }`, `{#id}`),
    empty HTML anchor tags (`<a id="..."></a>`), and empty Markdown links `[](#...)`.
    """
    text = md_text.replace("\r\n", "\n").replace("\r", "\n")
    # Strip empty HTML anchor stubs `<a id="foo"></a>` or `<a name="bar"></a>`
    text = re.sub(r"<a\b[^>]*(?:id|name)\s*=\s*[^>]*>\s*</a>", "", text, flags=re.IGNORECASE)
    # Strip Kramdown / DevSite trailing heading ID annotations `{: #heading-id }` or `{#heading-id}`
    text = re.sub(r"(?m)(^#{1,6}\s+[^\n]+?)[ \t]+\{:?[ \t]*#[a-zA-Z0-9_.:-]+[ \t]*\}[ \t]*$", r"\1", text)
    # Strip empty Markdown links `[ ](...)`
    text = re.sub(r"\[\s*\]\([^)]*\)", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class ArticleHTMLToMarkdown(HTMLParser):
    """
    Production HTML-to-Markdown state machine supporting:
    - Code block language detection (`lang-*`, `language-*`, `devsite-code`), copy-button/gutter stripping & safe fences
    - Nested ordered (`1.`, `2.`) and unordered (`-`) lists with multi-paragraph indentation
    - Nested `<dl>/<dt>/<dd>` definition lists (Python/Cloud SDK reference docs)
    - `<details>/<summary>` collapsible GFM blocks
    - Callout/Admonition blocks (`<aside class="note|warning|important|tip|caution">`, `<blockquote>`)
    - Inline `**bold**`, `*italic*`, `~~strikethrough~~`, backtick-safe `` `code` ``, links, and images
    - Buffered GFM tables with column alignment, multi-block `<br>`/bullet cells, and pipe-safe inline code
    - Stack-synchronized noise removal (breadcrumbs, version selectors, ratings, feedback buttons, empty headings)
    """

    ALWAYS_IGNORE_TAGS = frozenset(
        {
            "script",
            "style",
            "noscript",
            "svg",
            "nav",
            "header",
            "footer",
            "button",
            "form",
            "select",
            "option",
            "iframe",
            "template",
            "devsite-toc",
            "devsite-page-rating",
            "devsite-thumbs",
            "devsite-feedback",
            "devsite-hats",
            "devsite-bookmark",
            "devsite-selector",
            "devsite-code-buttons",
            "copy-code-button",
        }
    )

    NOISE_CLASS_SUBSTRINGS = (
        "breadcrumb",
        "devsite-page-rating",
        "devsite-banner",
        "devsite-toc",
        "devsite-nav",
        "devsite-content-footer",
        "devsite-article-meta",
        "devsite-code-button",
        "nocontent",
        "cookie",
        "sr-only",
        "visually-hidden",
        "anchor-link",
        "heading-link",
        "headerlink",
        "line-number",
        "hljs-ln-numbers",
        "linenos",
        "lineno",
        "copy-button",
        "code-copy",
        "clipboard-button",
        "pagination-links",
    )

    SKIP_LINK_LABELS = frozenset(
        {"view markdown", "send feedback", "edit on github", "skip to main content", "¶", "#"}
    )

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url

        # Stack of (tag_name, is_ignored_here, extra_kind)
        self._tag_stack: list[tuple[str, bool, str | None]] = []
        self._ignore_depth = 0

        # Output buffers stack (top of stack receives current text)
        self._buffers: list[list[str]] = [[]]

        # Code block state
        self._in_pre = False
        self._pre_lang = ""
        self._pre_chunks: list[str] = []
        self._devsite_code_lang = ""

        # Inline code state
        self._in_inline_code = False
        self._inline_code_chunks: list[str] = []

        # Heading state
        self._heading_level: int | None = None

        # List state: stack of {"type": "ul"|"ol", "index": int, "li_has_content": bool}
        self._list_stack: list[dict] = []

        # Definition list (`<dl>/<dt>/<dd>`) nesting depth
        self._dl_depth = 0

        # Collapsible `<details>/<summary>` stack
        self._details_stack: list[dict[str, str]] = []

        # Link state: stack of resolved href (or None)
        self._link_stack: list[str | None] = []

        # Callout / blockquote stack of alert_type ("NOTE", "WARNING", "", etc.)
        self._callout_stack: list[str] = []

        # Table state
        self._in_table = False
        self._table_rows: list[tuple[bool, list[str], list[str]]] = []
        self._current_row_cells: list[str] = []
        self._current_row_aligns: list[str] = []
        self._current_row_is_header = False
        self._current_cell_align = ""
        self._in_cell = False

    def _emit(self, text: str) -> None:
        if self._in_pre:
            self._pre_chunks.append(text)
        elif self._in_inline_code:
            self._inline_code_chunks.append(text)
        else:
            self._buffers[-1].append(text)

    def _cell_has_text(self) -> bool:
        if not self._in_cell or not self._buffers:
            return False
        cur = "".join(self._buffers[-1]).strip()
        return bool(cur) and not cur.endswith("<br>")

    def _should_ignore_element(self, tag: str, attrs_dict: dict[str, str]) -> bool:
        if tag in self.ALWAYS_IGNORE_TAGS:
            return True
        if "hidden" in attrs_dict or attrs_dict.get("aria-hidden", "").lower() == "true":
            return True
        cls = attrs_dict.get("class", "").lower()
        if any(sub in cls for sub in self.NOISE_CLASS_SUBSTRINGS):
            return True
        if tag == "aside":
            cls_tokens = set(cls.split())
            aria = attrs_dict.get("aria-label", "").lower()
            if cls_tokens & {"toc", "sidebar", "right-sidebar"} or "on this page" in aria or "table of contents" in aria:
                return True
        return False

    @staticmethod
    def _extract_cell_align(attrs_dict: dict[str, str]) -> str:
        align = attrs_dict.get("align", "").lower().strip()
        style = attrs_dict.get("style", "").lower()
        if not align:
            m = re.search(r"text-align\s*:\s*(left|center|right)", style)
            if m:
                align = m.group(1)
        if align == "center":
            return ":---:"
        if align == "right":
            return "---:"
        if align == "left":
            return ":---"
        return "---"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attrs_dict = {k.lower(): (v or "") for k, v in attrs}

        if t in VOID_HTML_TAGS:
            if self._ignore_depth > 0:
                return
            if t == "br":
                if self._in_pre:
                    self._emit("\n")
                elif self._in_cell:
                    self._emit("<br>")
                else:
                    self._emit("\n")
            elif t == "hr" and not self._in_pre and not self._in_cell:
                self._emit("\n\n---\n\n")
            elif t == "img" and not self._in_pre:
                src = attrs_dict.get("src", "").strip()
                alt = re.sub(r"\s+", " ", attrs_dict.get("alt", "")).strip()
                if src and not src.startswith("data:"):
                    full_src = urllib.parse.urljoin(self.base_url, src)
                    if not alt and any(icon in full_src.lower() for icon in ("icon", "logo-32px", "sprite", "1x1")):
                        return
                    safe_alt = alt.replace("[", "\\[").replace("]", "\\]")
                    self._emit(f"![{safe_alt}]({full_src})")
            return

        ignored_here = self._should_ignore_element(t, attrs_dict)
        if ignored_here:
            self._ignore_depth += 1
            self._tag_stack.append((t, True, None))
            return

        if self._ignore_depth > 0:
            self._tag_stack.append((t, False, None))
            return

        extra_kind: str | None = None

        if t == "devsite-code":
            self._devsite_code_lang = _detect_code_lang(attrs_dict)
            extra_kind = "devsite-code"
        elif t == "pre":
            self._in_pre = True
            self._pre_lang = _detect_code_lang(attrs_dict) or self._devsite_code_lang
            self._pre_chunks = []
            extra_kind = "pre"
        elif t == "code":
            if self._in_pre:
                if not self._pre_lang:
                    self._pre_lang = _detect_code_lang(attrs_dict)
            else:
                self._in_inline_code = True
                self._inline_code_chunks = []
                extra_kind = "inline-code"
        elif not self._in_pre:
            callout_kind = _classify_callout(t, attrs_dict) if not self._in_cell else None
            if callout_kind is not None:
                self._callout_stack.append(callout_kind)
                self._buffers.append([])
                extra_kind = "callout"
            elif t == "details" and not self._in_cell:
                self._details_stack.append({"summary": ""})
                self._buffers.append([])
                extra_kind = "details"
            elif t == "summary" and self._details_stack and not self._in_cell:
                self._buffers.append([])
                extra_kind = "summary"
            elif t == "dl" and not self._in_cell:
                self._dl_depth += 1
                if self._dl_depth == 1:
                    self._emit("\n\n")
                extra_kind = "dl"
            elif t == "dt" and not self._in_cell:
                self._buffers.append([])
                extra_kind = "dt"
            elif t == "dd" and not self._in_cell:
                self._buffers.append([])
                extra_kind = "dd"
            elif t in ("h1", "h2", "h3", "h4", "h5", "h6") and not self._in_cell:
                self._heading_level = int(t[1])
                self._buffers.append([])
                extra_kind = "heading"
            elif t in ("ul", "ol") and not self._in_cell:
                start_raw = attrs_dict.get("start", "1")
                start_num = int(start_raw) - 1 if start_raw.isdigit() else 0
                self._list_stack.append({"type": t, "index": start_num, "li_has_content": False})
                if len(self._list_stack) == 1:
                    self._emit("\n\n")
                extra_kind = "list"
            elif t == "li":
                if self._in_cell:
                    if self._cell_has_text():
                        self._emit("<br>• ")
                    else:
                        self._emit("• ")
                else:
                    if not self._list_stack:
                        self._list_stack.append({"type": "ul", "index": 0, "li_has_content": False})
                    top_list = self._list_stack[-1]
                    indent = "  " * (len(self._list_stack) - 1)
                    if top_list["type"] == "ol":
                        top_list["index"] += 1
                        bullet = f"{top_list['index']}. "
                    else:
                        bullet = "- "
                    top_list["li_has_content"] = False
                    self._emit(f"\n{indent}{bullet}")
                    extra_kind = "li"
            elif t in ("p", "div", "section", "article"):
                if self._in_cell:
                    if t == "p" and self._cell_has_text():
                        self._emit("<br>")
                else:
                    if self._list_stack:
                        top_li = self._list_stack[-1]
                        if top_li.get("li_has_content"):
                            indent = "  " * len(self._list_stack)
                            self._emit(f"\n\n{indent}")
                    else:
                        self._emit("\n\n")
            elif t in ("strong", "b"):
                self._emit("**")
                extra_kind = "bold"
            elif t in ("em", "i"):
                self._emit("*")
                extra_kind = "italic"
            elif t in ("del", "s", "strike"):
                self._emit("~~")
                extra_kind = "strike"
            elif t == "a":
                href = attrs_dict.get("href", "").strip()
                resolved = (
                    urllib.parse.urljoin(self.base_url, href)
                    if (href and not href.startswith(("javascript:", "mailto:", "#")))
                    else (href if href.startswith("#") else None)
                )
                self._link_stack.append(resolved)
                self._buffers.append([])
                extra_kind = "link"
            elif t == "table" and not self._in_table:
                self._in_table = True
                self._table_rows = []
                extra_kind = "table"
            elif t == "tr" and self._in_table:
                self._current_row_cells = []
                self._current_row_aligns = []
                self._current_row_is_header = False
                extra_kind = "tr"
            elif t in ("th", "td") and self._in_table:
                self._in_cell = True
                if t == "th":
                    self._current_row_is_header = True
                self._current_cell_align = self._extract_cell_align(attrs_dict)
                self._buffers.append([])
                extra_kind = "cell"

        self._tag_stack.append((t, False, extra_kind))

    def _flush_inline_code(self) -> None:
        raw_code = "".join(self._inline_code_chunks)
        self._in_inline_code = False
        self._inline_code_chunks = []
        if not raw_code:
            return
        if self._in_cell:
            raw_code = re.sub(r"[\r\n]+", " ", raw_code)
            raw_code = raw_code.replace("|", "\\|")
        runs = [len(m.group(0)) for m in re.finditer(r"`+", raw_code)]
        ticks = "`" * (max(runs, default=0) + 1)
        pad = " " if (raw_code.startswith("`") or raw_code.endswith("`")) else ""
        self._emit(f"{ticks}{pad}{raw_code}{pad}{ticks}")

    def _flush_pre_block(self) -> None:
        code_text = "".join(self._pre_chunks)
        self._in_pre = False
        lang = self._pre_lang
        self._pre_lang = ""
        self._pre_chunks = []

        code_text = code_text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        if not code_text.strip():
            return

        # Inside a GFM table cell, multiline fenced code would break the pipe row
        if self._in_cell:
            parts: list[str] = []
            for ln in code_text.split("\n"):
                s = ln.strip().replace("|", "\\|")
                if not s:
                    continue
                runs = [len(m.group(0)) for m in re.finditer(r"`+", s)]
                ticks = "`" * (max(runs, default=0) + 1)
                pad = " " if (s.startswith("`") or s.endswith("`")) else ""
                parts.append(f"{ticks}{pad}{s}{pad}{ticks}")
            if parts:
                if self._cell_has_text():
                    self._emit("<br>")
                self._emit("<br>".join(parts))
            return

        runs = [len(m.group(0)) for m in re.finditer(r"`{3,}", code_text)]
        fence = "`" * max(3, max(runs, default=2) + 1)
        if self._list_stack:
            indent = "  " * len(self._list_stack)
            indented_code = "\n".join(f"{indent}{line}" if line else "" for line in code_text.split("\n"))
            self._emit(f"\n\n{indent}{fence}{lang}\n{indented_code}\n{indent}{fence}\n\n")
        else:
            self._emit(f"\n\n{fence}{lang}\n{code_text}\n{fence}\n\n")

    def _flush_table(self) -> None:
        self._in_table = False
        rows = self._table_rows
        self._table_rows = []
        if not rows:
            return

        col_count = max(len(r[1]) for r in rows)
        if col_count == 0:
            return

        # Filter out DevSite 1-cell UI provider-selector banners
        if col_count == 1 and len(rows) == 1:
            only_cell = rows[0][1][0].strip().lower()
            if "click your gemini api provider" in only_cell:
                return

        out_lines: list[str] = ["\n\n"]
        aligns = rows[0][2] + ["---"] * max(0, col_count - len(rows[0][2]))
        for idx, (_is_hdr, cells, _row_aligns) in enumerate(rows):
            padded = cells + [""] * (col_count - len(cells))
            out_lines.append("| " + " | ".join(padded) + " |\n")
            if idx == 0:
                out_lines.append("| " + " | ".join(aligns[:col_count]) + " |\n")
        out_lines.append("\n")
        self._emit("".join(out_lines))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in VOID_HTML_TAGS or not self._tag_stack:
            return

        # Find matching tag from top of stack to stay resilient against malformed HTML
        match_idx = None
        for idx in range(len(self._tag_stack) - 1, -1, -1):
            if self._tag_stack[idx][0] == t:
                match_idx = idx
                break
        if match_idx is None:
            return

        while len(self._tag_stack) > match_idx:
            _popped_tag, was_ignored, extra_kind = self._tag_stack.pop()
            if was_ignored:
                if self._ignore_depth > 0:
                    self._ignore_depth -= 1
                continue
            if self._ignore_depth > 0:
                continue

            if extra_kind == "devsite-code":
                self._devsite_code_lang = ""
            elif extra_kind == "pre":
                self._flush_pre_block()
            elif extra_kind == "inline-code":
                self._flush_inline_code()
            elif extra_kind == "heading":
                raw_h = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                raw_h = re.sub(r"Section titled [“\"].*?[”\"]", "", raw_h)
                clean_h = re.sub(r"\s+", " ", raw_h).strip()
                lvl = self._heading_level or 2
                self._heading_level = None
                if clean_h:
                    self._emit(f"\n\n{'#' * lvl} {clean_h}\n\n")
            elif extra_kind == "summary":
                raw_sum = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                clean_sum = re.sub(r"\s+", " ", raw_sum).strip()
                if self._details_stack:
                    self._details_stack[-1]["summary"] = clean_sum
            elif extra_kind == "details":
                info = self._details_stack.pop() if self._details_stack else {"summary": "Details"}
                raw_det = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                clean_det = self._normalize_markdown_block(raw_det)
                summary_txt = html.escape(info["summary"] or "Details", quote=False)
                if clean_det:
                    self._emit(f"\n\n<details>\n<summary>{summary_txt}</summary>\n\n{clean_det}\n\n</details>\n\n")
                elif info["summary"]:
                    self._emit(f"\n\n<details>\n<summary>{summary_txt}</summary>\n</details>\n\n")
            elif extra_kind == "dl":
                if self._dl_depth > 0:
                    self._dl_depth -= 1
                if self._dl_depth == 0:
                    self._emit("\n\n")
            elif extra_kind == "dt":
                raw_dt = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                clean_dt = re.sub(r"\s*¶\s*$", "", re.sub(r"\s+", " ", raw_dt)).strip()
                if clean_dt:
                    indent = "  " * max(0, self._dl_depth - 1)
                    formatted_dt = clean_dt if (clean_dt.startswith("**") and clean_dt.endswith("**")) else f"**{clean_dt}**"
                    self._emit(f"\n\n{indent}{formatted_dt}\n")
            elif extra_kind == "dd":
                raw_dd = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                clean_dd = self._normalize_markdown_block(raw_dd)
                if clean_dd:
                    indent = "  " * max(0, self._dl_depth - 1)
                    dd_lines = clean_dd.split("\n")
                    rendered = [f"{indent}: {dd_lines[0]}"]
                    for sub_ln in dd_lines[1:]:
                        rendered.append(f"{indent}  {sub_ln}" if sub_ln.strip() else "")
                    self._emit("\n" + "\n".join(rendered) + "\n\n")
            elif extra_kind == "callout":
                alert_kind = self._callout_stack.pop() if self._callout_stack else ""
                raw_c = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                clean_c = self._normalize_markdown_block(raw_c)
                if clean_c:
                    q_lines: list[str] = []
                    if alert_kind:
                        q_lines.append(f"> [!{alert_kind}]")
                        clean_c = re.sub(
                            rf"^\*\*{alert_kind.capitalize()}:?\*\*\s*|^(?:Note|Warning|Important|Caution|Tip):\s*",
                            "",
                            clean_c,
                            flags=re.IGNORECASE,
                        )
                    for ln in clean_c.split("\n"):
                        q_lines.append(f"> {ln}" if ln.strip() else ">")
                    self._emit("\n\n" + "\n".join(q_lines) + "\n\n")
            elif extra_kind == "list":
                if self._list_stack:
                    self._list_stack.pop()
                if not self._list_stack:
                    self._emit("\n\n")
            elif extra_kind == "bold":
                self._emit("**")
            elif extra_kind == "italic":
                self._emit("*")
            elif extra_kind == "strike":
                self._emit("~~")
            elif extra_kind == "link":
                href = self._link_stack.pop() if self._link_stack else None
                label = re.sub(r"\s+", " ", "".join(self._buffers.pop()) if len(self._buffers) > 1 else "").strip()
                if label.lower() in self.SKIP_LINK_LABELS:
                    continue
                if label and href:
                    safe_href = href.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
                    self._emit(f"[{label}]({safe_href})")
                elif label:
                    self._emit(label)
            elif extra_kind == "cell":
                raw_cell = "".join(self._buffers.pop()) if len(self._buffers) > 1 else ""
                cell_txt = re.sub(r"\s+", " ", raw_cell).strip()
                cell_txt = re.sub(r"\s*<br>\s*", "<br>", cell_txt)
                cell_txt = re.sub(r"(?:<br>){2,}", "<br>", cell_txt)
                cell_txt = re.sub(r"^(?:<br>)+|(?:<br>)+$", "", cell_txt).strip()
                # Escape any unescaped `|` inside table cells (without double-escaping `\|` from inline code)
                cell_txt = re.sub(r"(?<!\\)\|", r"\\|", cell_txt)
                self._current_row_cells.append(cell_txt)
                self._current_row_aligns.append(self._current_cell_align or "---")
                self._in_cell = False
            elif extra_kind == "tr":
                if any(c.strip() for c in self._current_row_cells):
                    self._table_rows.append(
                        (self._current_row_is_header, list(self._current_row_cells), list(self._current_row_aligns))
                    )
                self._current_row_cells = []
                self._current_row_aligns = []
            elif extra_kind == "table":
                self._flush_table()

    def handle_data(self, data: str) -> None:
        if self._ignore_depth > 0:
            return
        if self._in_pre or self._in_inline_code:
            self._emit(data)
            return

        # Filter Starlight screen-reader heading anchor subtitles
        if re.fullmatch(r"\s*Section titled [“\"].*?[”\"]\s*", data):
            return

        cleaned = re.sub(r"[ \t\r\n]+", " ", data)
        if cleaned.strip() and self._list_stack and not self._in_cell and self._heading_level is None:
            self._list_stack[-1]["li_has_content"] = True
        self._emit(cleaned)

    @staticmethod
    def _normalize_markdown_block(raw: str) -> str:
        text = clean_markdown_artifacts(raw)
        # Fix spaces just inside bold/italic markers where HTML had whitespace inside tags
        text = re.sub(r"\*\*[ \t]+([^\n*]+?)[ \t]*\*\*", r"**\1**", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        # Clean stray spaces right after list markers `-   foo` -> `- foo`
        text = re.sub(r"(?m)^([ ]*(?:-|\d+\.))[ \t]{2,}", r"\1 ", text)
        # Remove empty bullet lines `- \n`
        text = re.sub(r"(?m)^[ ]*(?:-|\d+\.)[ \t]*\n+", "", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def get_markdown(self) -> str:
        while len(self._buffers) > 1:
            tail = "".join(self._buffers.pop())
            self._buffers[-1].append(tail)
        return self._normalize_markdown_block("".join(self._buffers[0]))


def convert_html_to_markdown(html_str: str, *, base_url: str = "") -> str:
    """Extract main article container and convert to clean GitHub-Flavored Markdown."""
    article_html = extract_article_html(html_str)
    parser = ArticleHTMLToMarkdown(base_url=base_url)
    parser.feed(article_html)
    parser.close()
    return parser.get_markdown()


# ============================================================================
# ANTI-CORRUPTION, SOFT-404, META-REFRESH, CAPTCHA, NOTEBOOK & SHRINKAGE GUARDS
# ============================================================================

AUTH_WALL_HOST_PATTERNS = (
    "accounts.google.com",
    "consent.google.com",
    "login.corp.google.com",
    "uberproxy.corp.google.com",
)

AUTH_WALL_PATH_SEGMENTS = (
    "/servicelogin",
    "/signin",
    "/auth/login",
    "/interactive_login",
)

SOFT_404_TITLE_RE = re.compile(
    r"(?:"
    r"^\s*404\b|"
    r"\bpage\s+not\s+found\b|"
    r"sorry,\s+this\s+page\s+can['’]t\s+be\s+found|"
    r"this\s+page\s+cannot\s+be\s+found|"
    r"requested\s+url\s+was\s+not\s+found|"
    r"error\s+404\s*\(not\s+found\)|"
    r"^\s*403\s+forbidden|"
    r"^\s*410\s+gone|"
    r"\baccess\s+denied\b|"
    r"页面不存在|找不到网页|找不到页面|未找到页面|无法找到该页|访问被拒绝|"
    r"ページが見つかりません|お探しのページは見つかりません"
    r")",
    re.IGNORECASE,
)

CAPTCHA_TITLE_RE = re.compile(
    r"(?:just\s+a\s+moment\.\.\.|attention\s+required!\s*\|\s*cloudflare|security\s+check|robot\s+check|verify\s+you\s+are\s+human)",
    re.IGNORECASE,
)

CAPTCHA_BODY_RE = re.compile(
    r"(?:cf-turnstile|g-recaptcha|h-captcha|detected\s+unusual\s+traffic\s+from\s+your\s+computer\s+network|"
    r"enable\s+javascript\s+and\s+cookies\s+to\s+continue|please\s+verify\s+you\s+are\s+a\s+human)",
    re.IGNORECASE,
)

META_REFRESH_RE = re.compile(
    r"<meta\b(?=[^>]*\bhttp-equiv\s*=\s*['\"]?refresh['\"]?)(?=[^>]*\bcontent\s*=\s*['\"][^'\"]*\burl\s*=)[^>]*>",
    re.IGNORECASE,
)


def _visible_html_prose_len(html_str: str) -> int:
    """Estimate visible non-script/non-style prose character count in an HTML document."""
    stripped = re.sub(r"<(script|style|noscript|head)\b[^>]*>.*?</\1>", " ", html_str, flags=re.IGNORECASE | re.DOTALL)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    stripped = html.unescape(re.sub(r"\s+", " ", stripped)).strip()
    return len(stripped)


def detect_url_corruption(final_url: str) -> tuple[bool, str]:
    """Check if a URL redirected onto an authentication, SSO, or consent wall."""
    parsed = urllib.parse.urlsplit(final_url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    if any(pat in host for pat in AUTH_WALL_HOST_PATTERNS) or any(seg in path for seg in AUTH_WALL_PATH_SEGMENTS):
        return False, f"redirected_to_auth_wall ({final_url})"
    return True, "ok"


def validate_notebook_bytes(data: bytes) -> tuple[bool, str]:
    """Ensure `.ipynb` payload is valid UTF-8 JSON conforming to Jupyter Notebook schema."""
    if len(data) < 50:
        return False, "notebook_too_small"
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, f"invalid_notebook_json: {exc}"

    if not isinstance(obj, dict):
        return False, "notebook_root_not_object"
    nbformat = obj.get("nbformat")
    if not isinstance(nbformat, int) or nbformat < 3:
        return False, f"invalid_nbformat: {nbformat!r}"

    cells = obj.get("cells") if nbformat >= 4 else obj.get("worksheets")
    if not isinstance(cells, list) or len(cells) == 0:
        return False, "notebook_missing_or_empty_cells"
    if nbformat >= 4 and not all(isinstance(c, dict) and "cell_type" in c for c in cells):
        return False, "notebook_malformed_cell_entries"
    return True, "ok"


def validate_raw_markdown_bytes(data: bytes, content_type: str = "") -> tuple[bool, str]:
    """Validate that a raw `.md` / `.md.txt` response is genuine Markdown rather than HTML/404."""
    ctype = (content_type or "").lower()
    if "text/html" in ctype or "application/xhtml" in ctype:
        return False, f"unexpected_html_content_type ({ctype})"

    stripped = data.lstrip()
    if len(stripped) < 80:
        return False, f"raw_markdown_too_short ({len(stripped)} bytes)"

    head_lower = stripped[:400].lower()
    if (
        head_lower.startswith((b"<!doctype html", b"<html", b"<head", b"<body", b"<?xml"))
        or b"<html" in head_lower
        or b"<!doctype html" in head_lower
    ):
        return False, "raw_response_contains_html_markup"

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return False, f"invalid_utf8_markdown: {exc}"

    first_heading = ""
    for line in text.splitlines()[:15]:
        s = line.strip()
        if s.startswith("#"):
            first_heading = s.lstrip("#").strip()
            break
    if first_heading and SOFT_404_TITLE_RE.search(first_heading):
        return False, f"soft_404_markdown_heading ({first_heading})"

    return True, "ok"


def detect_html_corruption(html_str: str, final_url: str) -> tuple[bool, str]:
    """Detect login walls, `<meta http-equiv="refresh">` stubs, CAPTCHA gates, or multilingual Soft-404 pages."""
    ok_url, url_reason = detect_url_corruption(final_url)
    if not ok_url:
        return False, url_reason

    head_slice = html_str[:24576]
    m_title = re.search(r"<title[^>]*>(.*?)</title>", head_slice, flags=re.IGNORECASE | re.DOTALL)
    if m_title:
        title_txt = html.unescape(re.sub(r"\s+", " ", m_title.group(1))).strip()
        if SOFT_404_TITLE_RE.search(title_txt):
            return False, f"soft_404_html_title ({title_txt})"
        if CAPTCHA_TITLE_RE.search(title_txt):
            return False, f"anti_bot_challenge_title ({title_txt})"

    if META_REFRESH_RE.search(head_slice):
        if _visible_html_prose_len(html_str) < 280:
            return False, "meta_refresh_redirect_stub"

    if CAPTCHA_BODY_RE.search(html_str[:32768]):
        # Only flag as CAPTCHA wall if page lacks real documentation body (avoids false positives on docs about reCAPTCHA/Turnstile)
        if _visible_html_prose_len(html_str) < 600:
            return False, "anti_bot_captcha_wall"

    return True, "ok"


def validate_extracted_markdown(md_content: str, *, min_substantive_chars: int = 100) -> tuple[bool, str]:
    """Reject empty client-side SPA shells or error stubs after HTML-to-Markdown conversion."""
    prose = re.sub(r"https?://\S+", "", md_content)
    prose = re.sub(r"[\s#*`>|_\-\[\]()!]+", "", prose)
    if len(prose) < min_substantive_chars:
        return False, f"empty_or_stub_extracted_markdown ({len(prose)} substantive chars)"

    first_lines = [ln.lstrip("# ").strip() for ln in md_content.splitlines()[:6] if ln.strip()]
    if first_lines and SOFT_404_TITLE_RE.search(first_lines[0]):
        return False, f"soft_404_extracted_heading ({first_lines[0]})"

    return True, "ok"


def is_suspicious_shrinkage(
    prev_body_bytes: int,
    new_body_bytes: int,
    *,
    same_source_mode: bool,
    ratio_threshold: float = 0.45,
    min_prev_bytes: int = 600,
    min_drop_bytes: int = 400,
) -> bool:
    """
    Return True if new content shrank drastically compared to an existing healthy mirror
    under the same `source_mode`, indicating partial page render or upstream truncation.
    """
    if not same_source_mode:
        return False
    if prev_body_bytes < min_prev_bytes:
        return False
    if (prev_body_bytes - new_body_bytes) < min_drop_bytes:
        return False
    return new_body_bytes < (prev_body_bytes * ratio_threshold)
