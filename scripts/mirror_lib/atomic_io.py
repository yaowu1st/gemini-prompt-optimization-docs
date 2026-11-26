"""Atomic file I/O, cryptographic hashing, and safe YAML/Markdown escaping utilities."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


def sha256_hex(payload: bytes) -> str:
    """Compute hex-encoded SHA-256 digest of raw bytes."""
    return hashlib.sha256(payload).hexdigest()


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Atomically write bytes to `path` via a same-directory temporary file + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_text(path: Path, text: str, *, encoding: str = "utf-8", normalize_lf: bool = True) -> None:
    """Atomically write UTF-8 text with deterministic LF line endings."""
    if normalize_lf:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    atomic_write_bytes(path, text.encode(encoding))


def atomic_write_json(path: Path, obj: Any) -> None:
    """Atomically serialize deterministic UTF-8 JSON with trailing LF."""
    rendered = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(path, rendered, encoding="utf-8", normalize_lf=True)


def escape_yaml_double_quoted(value: str) -> str:
    """Escape a string safely for inclusion inside YAML double-quoted scalar `"..."`."""
    cleaned = value.replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    for ch in cleaned:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32:
            out.append(f"\\x{ord(ch):02x}")
        else:
            out.append(ch)
    return "".join(out)


def build_frontmatter(
    item: dict[str, Any],
    archived_at: str,
    source_type: str,
    *,
    raw_source_url: str | None = None,
) -> bytes:
    """Build deterministic YAML frontmatter header for archived Markdown files."""
    lines = [
        "---",
        f'title_zh: "{escape_yaml_double_quoted(str(item["title_zh"]))}"',
        f'title_en: "{escape_yaml_double_quoted(str(item["title_en"]))}"',
        f'official_url: "{escape_yaml_double_quoted(str(item["web_url"]))}"',
    ]
    if raw_source_url:
        lines.append(f'raw_source_url: "{escape_yaml_double_quoted(raw_source_url)}"')
    lines.extend(
        [
            f'archived_at: "{escape_yaml_double_quoted(archived_at)}"',
            f'source_type: "{escape_yaml_double_quoted(source_type)}"',
            "---",
            "",
            "",
        ]
    )
    return "\n".join(lines).encode("utf-8")


def escape_markdown_table_cell(value: str) -> str:
    """Sanitize text for safe embedding inside a GFM pipe-table cell `| ... |`."""
    collapsed = re.sub(r"[\r\n\t]+", " ", str(value)).strip()
    # Escape any unescaped pipe character `|` -> `\|`
    return re.sub(r"(?<!\\)\|", r"\\|", collapsed)


def escape_markdown_link_url(url: str) -> str:
    """Encode parentheses/spaces in URLs so `[label](url)` never breaks Markdown syntax."""
    clean = str(url).strip().replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    return clean
