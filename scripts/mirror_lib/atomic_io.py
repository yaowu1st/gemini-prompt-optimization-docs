"""Atomic file I/O, cryptographic hashing, path safety guards, and safe YAML/Markdown escaping utilities."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

WINDOWS_RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)


def sha256_hex(payload: bytes) -> str:
    """Compute hex-encoded SHA-256 digest of raw bytes."""
    return hashlib.sha256(payload).hexdigest()


def sanitize_filename_stem(stem: str) -> str:
    """Prevent Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1..9`, `LPT1..9`) and trailing dots."""
    cleaned = stem.strip().rstrip(".")
    if not cleaned:
        return "doc"
    base = cleaned.split(".")[0].lower()
    if base in WINDOWS_RESERVED_NAMES:
        return f"doc-{cleaned}"
    return cleaned


def is_safe_relative_mirror_path(rel_path: str, *, max_length: int = 220) -> tuple[bool, str]:
    """Validate that a relative mirror path cannot traverse directories or violate cross-OS filename rules."""
    if not rel_path or not isinstance(rel_path, str):
        return False, "empty_relative_path"
    if len(rel_path) > max_length:
        return False, f"path_too_long ({len(rel_path)} > {max_length})"
    if "\\" in rel_path or rel_path.startswith("/") or ":" in rel_path:
        return False, f"invalid_path_separator_or_drive ({rel_path})"
    if any(ord(ch) < 32 for ch in rel_path):
        return False, "control_character_in_path"

    parts = rel_path.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            return False, f"unsafe_path_segment ({rel_path})"
        if part.endswith((" ", ".")):
            return False, f"trailing_dot_or_space_in_segment ({part})"
        stem = part.split(".")[0].lower()
        if stem in WINDOWS_RESERVED_NAMES:
            return False, f"windows_reserved_filename ({part})"

    return True, "ok"


def extract_markdown_body_bytes(disk_bytes: bytes) -> bytes:
    """
    Extract exact body payload bytes after our deterministic YAML frontmatter (`---\\n...\\n---\\n\\n`).
    Preserves leading newlines in raw upstream Markdown byte-for-byte so `body_sha256` matches 100%.
    """
    if disk_bytes.startswith(b"---\n"):
        exact_idx = disk_bytes.find(b"\n---\n\n", 4)
        if exact_idx != -1:
            return disk_bytes[exact_idx + 6 :]
        fallback_idx = disk_bytes.find(b"\n---\n", 4)
        if fallback_idx != -1:
            return disk_bytes[fallback_idx + 5 :]
    return disk_bytes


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
