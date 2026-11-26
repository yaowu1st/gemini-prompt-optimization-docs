"""
Authoritative Google Gemini (and legacy PaLM / Codey / Imagen / Veo / LearnLM) model lifecycle
registry, live official deprecation-table parser, strict subject-level model attribution, and
four-tier retirement evidence evaluator (`A:registry`, `B:page_notice`, `C:redirect`, `D:404_gone`).
"""

from __future__ import annotations

import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from .http_client import HttpClient

OFFICIAL_LIFECYCLE_FEEDS: tuple[tuple[str, str, str], ...] = (
    ("aistudio", "aistudio:deprecations.md", "https://aistudio.google.com/docs/deprecations.md"),
    ("aistudio", "aistudio:models.md", "https://aistudio.google.com/docs/models.md"),
    ("aistudio", "aistudio:llms.txt", "https://aistudio.google.com/llms.txt"),
    (
        "cloud",
        "cloud:agent-platform-model-versions",
        "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions.md.txt",
    ),
    (
        "cloud",
        "cloud:vertex-model-versions",
        "https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions.md.txt",
    ),
    (
        "cloud",
        "cloud:google-models",
        "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/google-models.md.txt",
    ),
)

MONTH_MAP = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

# Verified baseline of historically retired models (with official shutdown ISO dates & replacements).
# Evaluated relative to `today` so unit tests with historical dates also behave deterministically!
BUILTIN_RETIRED_BASELINE: dict[str, tuple[str, str, tuple[str, ...]]] = {
    # Legacy PaLM 2 / Codey / Gecko
    "text-bison": ("2025-04-21", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "chat-bison": ("2025-04-21", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "code-bison": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "codechat-bison": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "code-gecko": ("2025-04-21", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "palm-2": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "codey": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "textembedding-gecko": ("2025-05-24", "gemini-embedding-2", ("aistudio", "cloud")),
    "embedding-gecko-001": ("2025-10-30", "gemini-embedding-2", ("aistudio", "cloud")),
    "embedding-001": ("2025-10-30", "gemini-embedding-2", ("aistudio", "cloud")),
    "imagetext": ("2025-09-24", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagegeneration": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    # Gemini 1.0 family
    "gemini-1": ("2025-09-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-pro": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-pro-001": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-pro-002": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-pro-vision": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-pro-vision-001": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.0-ultra": ("2025-04-21", "gemini-4-carbon", ("aistudio", "cloud")),
    "gemini-pro-vision": ("2025-04-21", "gemini-3.8-flash", ("aistudio", "cloud")),
    # Gemini 1.5 family & standalone LearnLM
    "gemini-1.5": ("2025-09-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.5-pro": ("2025-09-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.5-pro-001": ("2025-05-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.5-pro-002": ("2025-09-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-1.5-flash": ("2025-09-24", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "gemini-1.5-flash-001": ("2025-05-24", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "gemini-1.5-flash-002": ("2025-09-24", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "gemini-1.5-flash-8b": ("2025-09-24", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "gemini-1.5-flash-8b-001": ("2025-09-24", "gemini-3.5-flash-lite", ("aistudio", "cloud")),
    "learnlm": ("2025-09-24", "gemini-3.8-flash", ("aistudio",)),
    "learnlm-1.5-pro-experimental": ("2025-09-24", "gemini-3.8-flash", ("aistudio", "cloud")),
    "learnlm-2.0-flash-experimental": ("2026-06-01", "gemini-3.8-flash", ("aistudio", "cloud")),
    # Gemini 2.0 family
    "gemini-2.0": ("2026-06-01", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.0-flash": ("2026-06-01", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.0-flash-001": ("2026-06-01", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.0-flash-exp": ("2026-06-01", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.0-flash-lite": ("2026-06-01", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.0-flash-lite-001": ("2026-06-01", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.0-flash-lite-preview": ("2025-12-09", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.0-flash-lite-preview-02-05": ("2025-12-09", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.0-flash-live-001": ("2025-12-09", "gemini-3.8-live", ("aistudio", "cloud")),
    "gemini-2.0-flash-thinking-exp": ("2025-12-09", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-2.0-pro-exp": ("2025-12-09", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-2.0-flash-preview-image-generation": ("2025-11-14", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    # Imagen 1-4 hosted models
    "imagen": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-2": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-3": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-3.0-generate-001": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-3.0-generate-002": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-3.0-fast-generate-001": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-3.0-capability-001": ("2026-06-30", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-generate": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-generate-001": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-fast-generate-001": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-ultra-generate-001": ("2026-08-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-generate-preview-06-06": ("2026-02-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "imagen-4.0-ultra-generate-preview-06-06": ("2026-02-17", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    # Veo retired versions (note: `veo-3.1-generate-001` & `veo-3.1-fast-generate-001` remain active GA on Cloud!)
    "veo-2": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-2.0": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-2.0-generate-001": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.0": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.0-generate-001": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.0-fast-generate-001": ("2026-06-30", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.0-generate-preview": ("2025-11-12", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.0-fast-generate-preview": ("2025-11-12", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "veo-3.1-generate-preview": ("2026-10-22", "gemini-omni-1.2-flash", ("aistudio",)),
    "veo-3.1-fast-generate-preview": ("2026-10-22", "gemini-omni-1.2-flash", ("aistudio",)),
    "veo-3.1-lite-generate-preview": ("2026-10-22", "gemini-omni-1.2-flash", ("aistudio",)),
    # Retired 2.5 / 3.0 / 3.1 / Omni / Robotics / Agent previews
    "gemini-2.5-pro-preview-03-25": ("2025-12-02", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-2.5-pro-preview-05-06": ("2025-12-02", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-2.5-pro-preview-06-05": ("2025-12-02", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-2.5-flash-preview-04-17": ("2025-11-18", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.5-flash-preview-05-20": ("2025-11-18", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.5-flash-preview-09-2025": ("2026-02-17", "gemini-3.6-flash", ("aistudio", "cloud")),
    "gemini-2.5-flash-lite-preview-06-17": ("2026-03-31", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.5-flash-lite-preview-09-2025": ("2026-03-31", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-2.5-flash-image-preview": ("2026-01-15", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "gemini-live-2.5-flash-preview": ("2025-12-09", "gemini-3.8-live", ("aistudio", "cloud")),
    "gemini-2.5-computer-use-preview-10-2025": ("2026-07-28", "gemini-3.8-flash", ("aistudio", "cloud")),
    "gemini-3-pro-preview": ("2026-03-09", "gemini-3.1-pro-preview", ("aistudio", "cloud")),
    "gemini-3-pro-image-preview": ("2026-06-25", "gemini-3-pro-image", ("aistudio", "cloud")),
    "gemini-3.1-flash-lite-preview": ("2026-05-25", "gemini-3.1-flash-lite", ("aistudio", "cloud")),
    "gemini-3.1-flash-image-preview": ("2026-06-25", "gemini-nano-banana-2.1", ("aistudio", "cloud")),
    "gemini-embedding-exp": ("2025-10-30", "gemini-embedding-2", ("aistudio", "cloud")),
    "gemini-embedding-exp-03-07": ("2025-10-30", "gemini-embedding-2", ("aistudio", "cloud")),
    "gemini-embedding-2-preview": ("2026-11-06", "gemini-embedding-2", ("aistudio", "cloud")),
    "gemini-omni-flash-preview": ("2026-10-22", "gemini-omni-1.2-flash", ("aistudio", "cloud")),
    "gemini-robotics-er-1.5-preview": ("2026-04-30", "gemini-robotics-er-2-preview", ("aistudio", "cloud")),
    "gemini-robotics-er-1.6-preview": ("2026-08-31", "gemini-robotics-er-2-preview", ("aistudio", "cloud")),
    "deep-research-pro-preview-12-2025": ("2026-10-23", "deep-research-preview-04-2026", ("aistudio",)),
    "antigravity-preview-05-2026": ("2026-10-05", "antigravity-preview-09-2026", ("aistudio",)),
}

# Verified currently in-service models & evergreen on-device / open-weights families (fallback safety net)
BUILTIN_ACTIVE_BASELINE: dict[str, tuple[str, ...]] = {
    "gemini-4": ("aistudio", "cloud"),
    "gemini-4-carbon": ("aistudio", "cloud"),
    "gemini-4-carbon-cyber-permissive": ("cloud",),
    "gemini-4-argon": ("aistudio", "cloud"),
    "gemini-4-argon-cyber-permissive": ("cloud",),
    "gemini-4-neon": ("aistudio", "cloud"),
    "gemini-4-hydrogen": ("aistudio", "cloud"),
    "gemini-3.8": ("aistudio", "cloud"),
    "gemini-3.8-flash": ("aistudio", "cloud"),
    "gemini-3.8-flash-cyber": ("cloud",),
    "gemini-3.8-live": ("aistudio", "cloud"),
    "gemini-3.8-live-extended-thinking": ("aistudio",),
    "gemini-3.8-flash-tts": ("aistudio", "cloud"),
    "gemini-3.8-flash-lite-tts": ("aistudio", "cloud"),
    "gemini-3.6": ("aistudio",),
    "gemini-3.6-flash": ("aistudio",),
    "gemini-3.5-flash": ("aistudio", "cloud"),
    "gemini-3.5-flash-lite": ("aistudio", "cloud"),
    "gemini-3.5-transcribe": ("aistudio",),
    "gemini-3.5-transcribe-live": ("aistudio",),
    "gemini-3.5-live-translate-preview": ("aistudio",),
    "gemini-3.1-pro": ("aistudio", "cloud"),
    "gemini-3.1-pro-preview": ("aistudio", "cloud"),
    "gemini-3.1-flash-lite": ("aistudio", "cloud"),
    "gemini-3.1-flash-image": ("aistudio", "cloud"),
    "gemini-3.1-flash-lite-image": ("aistudio", "cloud"),
    "gemini-3.1-flash-live-preview": ("aistudio",),
    "gemini-3-pro-image": ("aistudio", "cloud"),
    "gemini-3-flash": ("aistudio", "cloud"),
    "gemini-3-flash-preview": ("aistudio", "cloud"),
    "gemini-2.5-flash-lite": ("aistudio",),
    "gemini-2.5-flash-image": ("aistudio", "cloud"),
    "gemini-nano-banana-2.1": ("aistudio", "cloud"),
    "nano-banana": ("aistudio", "cloud"),
    "gemini-nano": ("aistudio", "cloud", "ondevice"),
    "gemini-omni-flash": ("aistudio", "cloud"),
    "gemini-omni-1.2-flash": ("aistudio", "cloud"),
    "genie-4": ("aistudio",),
    "veo-3.1": ("cloud",),  # GA active on Cloud; Preview shut down on AI Studio Oct 22, 2026!
    "veo-3.1-generate-001": ("cloud",),
    "veo-3.1-fast-generate-001": ("cloud",),
    "lyria": ("aistudio", "cloud"),
    "lyria-3.5": ("aistudio",),
    "lyria-3-clip-preview": ("aistudio", "cloud"),
    "lyria-3-pro-preview": ("aistudio", "cloud"),
    "lyria-realtime-exp": ("aistudio",),
    "lyria-2": ("cloud",),
    "gemini-decision-1": ("aistudio",),
    "gemini-embedding-2": ("aistudio", "cloud"),
    "gemini-embedding-001": ("aistudio", "cloud"),
    "gemini-robotics-er-2-preview": ("aistudio", "cloud"),
    "gemini-robotics-er-2-streaming-preview": ("aistudio",),
    "deep-research-preview-04-2026": ("aistudio",),
    "deep-research-max-preview-04-2026": ("aistudio",),
    "antigravity-preview-09-2026": ("aistudio",),
    # Open-weights downloadable model families (never hosted-API retired)
    "gemma": ("aistudio", "cloud", "open"),
    "gemma-1": ("open",),
    "gemma-2": ("open", "cloud"),
    "gemma-3": ("open", "cloud"),
    "gemma-3n": ("open", "cloud"),
    "gemma-4": ("open", "cloud"),
}

# Models with announced upcoming deprecation/transition dates as of baseline
BUILTIN_UPCOMING_DEPRECATIONS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "gemini-2.5-pro": ("2026-12-01", "gemini-3.8-flash", ("aistudio",)),
    "gemini-2.5-flash": ("2026-12-01", "gemini-3.5-flash-lite", ("aistudio",)),
    "gemini-omni-1.1-flash": ("2026-12-03", "gemini-omni-1.2-flash", ("aistudio",)),
    "gemini-live-2.5-flash-native-audio": ("2026-12-13", "gemini-3.8-live", ("cloud",)),
    "gemini-3.1-flash-tts-preview": ("2026-12-18", "gemini-3.8-flash-tts", ("aistudio",)),
    "gemini-2.5-flash-preview-tts": ("2026-12-18", "gemini-3.8-flash-tts", ("aistudio",)),
    "gemini-2.5-pro-preview-tts": ("2026-12-18", "gemini-3.8-flash-tts", ("aistudio",)),
    "gemini-3.7-flash": ("2027-01-28", "gemini-3.8-flash", ("cloud",)),
}


@dataclass(slots=True)
class ModelLifecycleEntry:
    model_id: str
    platforms: dict[str, str] = field(default_factory=dict)  # platform -> "active" | "deprecated_upcoming" | "retired"
    shutdown_dates: dict[str, str] = field(default_factory=dict)  # platform -> "YYYY-MM-DD"
    replacement: str | None = None
    sources: set[str] = field(default_factory=set)

    def status_for_platform(self, platform: str | None = None) -> tuple[str, str | None]:
        """
        Resolve model lifecycle status for a specific doc platform (`aistudio` / `cloud`)
        or globally across all platforms:
        - Platform-specific doc: prefer that platform's authoritative status if known.
        - Global / cross-platform doc: `retired` ONLY if retired on ALL known platforms and
          not `active` / `deprecated_upcoming` anywhere!
        """
        if platform and platform in self.platforms:
            st = self.platforms[platform]
            return st, self.shutdown_dates.get(platform)

        statuses = set(self.platforms.values())
        if not statuses:
            return "unknown", None
        if "active" in statuses:
            return "active", None
        if "deprecated_upcoming" in statuses:
            upcoming_dates = sorted(
                d for p, d in self.shutdown_dates.items() if self.platforms.get(p) == "deprecated_upcoming" and d
            )
            return "deprecated_upcoming", (upcoming_dates[0] if upcoming_dates else None)
        if statuses == {"retired"}:
            ret_dates = sorted(self.shutdown_dates.values())
            return "retired", (ret_dates[-1] if ret_dates else None)
        return "active", None


@dataclass(slots=True)
class LifecycleEvaluation:
    item_id: str
    decision: str  # "keep" | "deprecated_upcoming" | "prune_retired"
    subject_models: list[str] = field(default_factory=list)
    evidence_code: str | None = None
    reason: str = ""
    shutdown_date: str | None = None
    replacement: str | None = None


def parse_official_date(raw_text: str) -> str | None:
    """
    Parse concrete official shutdown/retirement dates into ISO `YYYY-MM-DD`.
    Explicitly ignores minimum-SLA phrases (`or later`, `no sooner than`, `not before`, `N/A`, `No shutdown`).
    """
    if not raw_text:
        return None
    low = re.sub(r"\s+", " ", raw_text.strip().lower())
    if any(
        skip in low
        for skip in (
            "no shutdown",
            "no retirement",
            "or later",
            "no sooner than",
            "not before",
            "until further notice",
            "n/a",
            "tbd",
            "none",
        )
    ):
        return None

    m_iso = re.search(r"\b(20\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b", low)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"

    m_en = re.search(
        r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
        r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"\.?\s+(\d{1,2}),?\s+(20\d{2})\b",
        low,
    )
    if m_en:
        month = MONTH_MAP[m_en.group(1)]
        day = int(m_en.group(2))
        year = int(m_en.group(3))
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return None
    return None


def canonicalize_model_id(raw: str) -> str:
    """Normalize diverse model strings (`gemini-3-8-flash`, `gemini_1_5_pro`, `Gemini 4 Carbon`) to one canonical ID."""
    s = raw.strip().lower()
    s = re.sub(r"[`*'\"\\]+", "", s)
    s = re.sub(r"@[0-9]+$", lambda m: f"-{m.group(0)[1:]}", s)
    s = re.sub(r"[\s_]+", "-", s)
    s = s.strip("-./")

    # Convert hyphenated major-minor versions: gemini-3-8-flash -> gemini-3.8-flash, veo-3-1 -> veo-3.1
    s = re.sub(r"^(gemini|gemma|veo|imagen|lyria|genie)-(\d)-(\d)(?=-|$)", r"\1-\2.\3", s)
    s = re.sub(r"^gemini-omni-(\d)-(\d)(?=-|$)", r"gemini-omni-\1.\2", s)
    s = re.sub(r"^(?:gemini-)?nano-banana-(\d)-(\d)(?=-|$)", r"gemini-nano-banana-\1.\2", s)
    s = re.sub(r"^gemini-robotics-er-(\d)-(\d)(?=-|$)", r"gemini-robotics-er-\1.\2", s)

    # Normalize bare Cloud shorthand slugs
    if re.match(r"^4-(?:carbon|argon|neon|hydrogen)\b", s):
        s = f"gemini-{s}"
    elif re.match(r"^[123]\.\d-(?:pro|flash|live)\b", s):
        s = f"gemini-{s}"
    elif re.match(r"^omni-\d\.\d-flash$", s):
        s = f"gemini-{s}"

    if s in ("imagegeneration-002", "imagegeneration-003", "imagegeneration-004", "imagegeneration-005", "imagegeneration-006"):
        return "imagegeneration"
    if s.startswith("textembedding-gecko"):
        return "textembedding-gecko"
    if s in ("gemini-pro",):
        return "gemini-1.0-pro"

    return s


def infer_platform_from_url(url: str) -> str | None:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host in ("aistudio.google.com", "ai.google.dev"):
        return "aistudio"
    if host in ("docs.cloud.google.com", "cloud.google.com"):
        return "cloud"
    return None


def _strip_migration_source_clauses(title_text: str) -> str:
    """
    Strip legacy source clauses in migration titles such as:
    - "Migrate to Gemini 4 Carbon from Gemini 3.1 Pro" -> "Migrate to Gemini 4 Carbon"
    - "Upgrade from Gemini 1.5 Pro to Gemini 3.8 Flash" -> "to Gemini 3.8 Flash"
    so the migration *source* is never misattributed as the document's primary subject!
    """
    txt = title_text
    # Pattern 1: "Migrate/Upgrade from <OLD> to <NEW>" -> keep "to <NEW>"
    txt = re.sub(
        r"\b(?:migrat(?:e|ing|ion)|upgrad(?:e|ing)|mov(?:e|ing)|switch(?:ing)?)\s+from\s+[^,;|—]+?\s+(?=to\s+(?:gemini|gemma|veo|nano|omni|genie|lyria)\b)",
        "",
        txt,
        flags=re.IGNORECASE,
    )
    # Pattern 2: "Migrate to <NEW> from <OLD>" -> strip trailing "from <OLD>"
    txt = re.sub(
        r"(\b(?:migrat(?:e|ing|ion)|upgrad(?:e|ing))\s+to\s+[^,;|—]+?)\s+from\s+(?:gemini|palm|codey|bison|imagen|veo|learnlm)[a-z0-9._\-\s]*$",
        r"\1",
        txt,
        flags=re.IGNORECASE,
    )
    # Pattern 3: Chinese "从 <OLD> 迁移/升级"
    txt = re.sub(
        r"从\s*(?:gemini|palm|codey|bison|imagen|veo|learnlm)[a-z0-9._\-\s]*?(?:迁移|升级)",
        "",
        txt,
        flags=re.IGNORECASE,
    )
    return txt


# Ordered specific-to-general patterns for extracting subject models from URL slugs, IDs, and titles
_SUBJECT_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Gemini 4 named & versioned models (e.g., gemini-4-carbon, gemini-4.5-pro, gemini-4)
    re.compile(
        r"\bgemini[-_\s]+4(?:\.\d+)?(?:[-_\s]+(?:carbon|argon|neon|hydrogen|pro|flash|ultra|live)(?:[-_\s]+(?:lite|cyber[-_\s]*permissive|preview))?)?\b",
        re.IGNORECASE,
    ),
    # Gemini Omni versioned / family
    re.compile(r"\bgemini[-_\s]+omni(?:[-_\s]+\d+[._-]\d+)?[-_\s]+flash(?:[-_\s]+preview)?\b", re.IGNORECASE),
    # Gemini Nano Banana versioned
    re.compile(r"\b(?:gemini[-_\s]+)?nano[-_\s]+banana(?:[-_\s]+\d+[._-]\d+|[-_\s]+2(?:\s+lite)?|[-_\s]+pro)?\b", re.IGNORECASE),
    # Gemini Robotics ER
    re.compile(r"\bgemini[-_\s]+robotics[-_\s]+er[-_\s]+\d+(?:[._-]\d+)?(?:[-_\s]+streaming)?(?:[-_\s]+preview)?\b", re.IGNORECASE),
    # Gemini Embedding / Decision
    re.compile(r"\bgemini[-_\s]+embedding[-_\s]+(?:2(?:[-_\s]+preview)?|001|exp(?:[-_\s]+03[-_\s]+07)?)\b", re.IGNORECASE),
    re.compile(r"\bgemini[-_\s]+decision[-_\s]+\d+\b", re.IGNORECASE),
    # Gemini Live 2.5 prefix variant
    re.compile(r"\bgemini[-_\s]+live[-_\s]+2[._-]5[-_\s]+flash(?:[-_\s]+native[-_\s]+audio|[-_\s]+preview)?\b", re.IGNORECASE),
    # Versioned Gemini 1.x / 2.x / 3.x / 5.x+ (e.g., gemini-1.5-pro, gemini_2_0_flash_lite, gemini-3-8-live-extended-thinking)
    re.compile(
        r"\bgemini[-_\s]+[12356789](?:[._-]\d+)?(?:[-_\s]+(?:pro|flash|ultra|live|nano|computer[-_\s]+use|transcribe)"
        r"(?:[-_\s]+(?:lite|8b|vision|image|tts|translate|native[-_\s]+audio|extended[-_\s]+thinking|cyber|preview|exp|\d{2,4}))*)*\b",
        re.IGNORECASE,
    ),
    # On-device Gemini Nano (without Banana)
    re.compile(r"\bgemini[-_\s]+nano(?!\s*[-_]?\s*banana)\b", re.IGNORECASE),
    # Legacy Gemini Pro Vision / PaLM 2 / Bison / Codey / LearnLM
    re.compile(r"\bgemini[-_\s]+pro[-_\s]+vision\b", re.IGNORECASE),
    re.compile(r"\b(?:text|chat|code|codechat)[-_\s]+bison(?:[-_@]\d{3})?\b", re.IGNORECASE),
    re.compile(r"\bcode[-_\s]+gecko(?:[-_@]\d{3})?\b", re.IGNORECASE),
    re.compile(r"\bpalm[-_\s]*2\b", re.IGNORECASE),
    re.compile(r"\blearnlm(?:[-_\s]+\d+[._-]\d+[-_\s]+(?:pro|flash)[-_\s]+experimental)?\b", re.IGNORECASE),
    # Imagen / Veo / Genie / Lyria / Gemma
    re.compile(r"\bimagen(?:[-_\s]+\d+(?:\.\d+)?(?:[-_\s]+(?:ultra|fast))?(?:[-_\s]+generate)?(?:[-_\s]+(?:preview|\d{3}))?)?\b", re.IGNORECASE),
    re.compile(r"\bveo[-_\s]+\d+(?:[._-]\d+)?(?:[-_\s]+(?:fast|lite))?(?:[-_\s]+generate)?(?:[-_\s]+(?:preview|\d{3}))?\b", re.IGNORECASE),
    re.compile(r"\bgenie[-_\s]+\d+(?:\.\d+)?\b", re.IGNORECASE),
    re.compile(r"\blyria(?:[-_\s]+\d+(?:\.\d+)?(?:[-_\s]+(?:clip|pro)(?:[-_\s]+preview)?)?|[-_\s]+realtime(?:[-_\s]+exp)?)?\b", re.IGNORECASE),
    re.compile(r"\bgemma(?:[-_\s]+[1234]n?)?\b", re.IGNORECASE),
)

# Compound shorthand like "Gemini 3.6 & 3.5 Flash-Lite" or "Gemini 3.6 Flash and 3.5 Flash-Lite"
_COMPOUND_GEMINI_RE = re.compile(
    r"\bgemini\s+(\d+\.\d+)(?:\s+(?:pro|flash(?:-lite)?))?\s*(?:&|and)\s*(\d+\.\d+)\s+(pro|flash(?:-lite)?)\b",
    re.IGNORECASE,
)


def extract_H1_from_markdown_or_notebook(raw_bytes: bytes, ext: str) -> str:
    """Extract ONLY the single top-level H1 heading (`# ...`) from a `.md` body or `.ipynb` lead cell."""
    if ext == "ipynb":
        try:
            nb = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            for cell in nb.get("cells", [])[:3]:
                if isinstance(cell, dict) and cell.get("cell_type") == "markdown":
                    src = cell.get("source", "")
                    text = "".join(src) if isinstance(src, list) else str(src)
                    for ln in text.splitlines():
                        s = ln.strip()
                        if s.startswith("# ") and not s.startswith("## "):
                            return re.sub(r"\{%.*?%\}", "", s[2:]).strip()
        except Exception:
            return ""
        return ""

    text = raw_bytes.decode("utf-8", errors="replace")
    in_quote_ctx = False
    for ln in text.splitlines()[:45]:
        s = ln.strip()
        if s.startswith("> ## AI Agent Context"):
            in_quote_ctx = True
            continue
        if in_quote_ctx:
            if s.startswith(">"):
                continue
            in_quote_ctx = False
        if s.startswith("# ") and not s.startswith("## "):
            cleaned = re.sub(r"\{%.*?%\}|\{:?\s*#[^}]+\}", "", s[2:]).strip()
            return cleaned
    return ""


def extract_lead_section_before_h2(md_body_text: str) -> str:
    """
    Extract ONLY the page-top lead / callout zone BEFORE the first `## ` H2 section
    (skipping `> ## AI Agent Context` header comments and any fenced code blocks).
    """
    lines: list[str] = []
    in_fence = False
    for ln in md_body_text.splitlines()[:80]:
        s = ln.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if s.startswith(">") and ("AI Agent Context" in s or "Full documentation index:" in s or "MCP server" in s or "Coding agent skills" in s):
            continue
        if s.startswith("> 原文官方链接："):
            continue
        if s.startswith("## "):
            break
        lines.append(ln)
        if sum(len(x) for x in lines) > 1500:
            break
    return "\n".join(lines).strip()


def extract_subject_models(
    item: dict[str, Any],
    *,
    h1_title: str = "",
) -> list[str]:
    """
    Strictly determine which specific model(s), if any, this resource is DEDICATED to.
    Inspects ONLY `id`, `web_url` path/slug, `title_en`, `title_zh`, and top `# H1` heading —
    NEVER body paragraphs, `## Migrate from ...` sections, or code snippets!
    """
    web_url = str(item.get("web_url", ""))
    parsed = urllib.parse.urlsplit(web_url)
    url_path = parsed.path or ""

    # Check explicit URL slugs like `/docs/veo` or `/docs/imagen` or `/docs/learnlm` on AI Studio
    found: list[str] = []

    def _add(raw_m: str) -> None:
        cid = canonicalize_model_id(raw_m)
        if not cid or cid in ("gemini", "veo", "models"):
            return
        if cid not in found:
            found.append(cid)

    clean_title_en = _strip_migration_source_clauses(str(item.get("title_en", "")))
    clean_title_zh = _strip_migration_source_clauses(str(item.get("title_zh", "")))
    clean_h1 = _strip_migration_source_clauses(h1_title or "")

    # Expand compound titles like "Gemini 3.6 & 3.5 Flash-Lite"
    for text_src in (clean_title_en, clean_h1):
        for cm in _COMPOUND_GEMINI_RE.finditer(text_src):
            v1, v2, tier = cm.group(1), cm.group(2), cm.group(3)
            # If first version didn't specify Pro/Flash, check if title had "3.6 Flash and 3.5 Flash-Lite"
            m_first_tier = re.search(rf"gemini\s+{re.escape(v1)}\s+(pro|flash(?:-lite)?)", text_src, flags=re.I)
            t1 = m_first_tier.group(1) if m_first_tier else tier.split("-")[0]
            _add(f"gemini-{v1}-{t1}")
            _add(f"gemini-{v2}-{tier}")

    # Scan URL path, ID, cleaned titles, and cleaned H1
    probe_texts = [url_path, str(item.get("id", "")), clean_title_en, clean_title_zh, clean_h1]
    for src in probe_texts:
        if not src:
            continue
        # Convert path separators and underscores (`_`) to hyphens/spaces so `\b` matches inside snake_case `.ipynb` names!
        norm_src = (
            src.replace("/", " ")
            .replace("_", "-")
            .replace(".ipynb", " ")
            .replace(".md.txt", " ")
            .replace(".md", " ")
            .replace(".html", " ")
        )
        for pat in _SUBJECT_PATTERNS:
            for m in pat.finditer(norm_src):
                _add(m.group(0))

    # Special case: if both a family/major token (e.g. `gemini-4`, `gemini-1`, `imagen`, `lyria`, `gemma`)
    # AND a more specific member (`gemini-4-carbon`, `gemini-1.5-pro`, `imagen-3`, `lyria-3.5`, `gemma-4`)
    # were extracted from the same item, keep ONLY the specific versioned member(s)!
    pruned_specific: list[str] = []
    for m in found:
        if any(other != m and (other.startswith(f"{m}-") or other.startswith(f"{m}.")) for other in found):
            continue
        pruned_specific.append(m)

    return pruned_specific


# Explicit page-level shutdown banner patterns (Evidence B)
_PAGE_SHUTDOWN_CALLOUT_RE = re.compile(
    r"(?<!not\s)(?<!isn't\s)(?<!aren't\s)(?<!will\sbe\s)"
    r"\b(?:was|were|has\s+been|have\s+been|is\s+now|are\s+now|is|are)\s+"
    r"(?:\[?shut\s+down\]?(?:\([^)]*\))?|retired|discontinued|permanently\s+deactivated|no\s+longer\s+available(?!\s+to\s+select|\s+in\s+google\s+ai\s+studio\s*[;(]))",
    re.IGNORECASE,
)

_TOMBSTONE_INTEGRATED_RE = re.compile(
    r"\bno\s+longer\s+a\s+separate\s+listing\b.*?\bintegrated\s+into\s+gemini\b",
    re.IGNORECASE | re.DOTALL,
)

_RETIREMENT_REDIRECT_PATH_RE = re.compile(
    r"(?:/deprecations(?:\.md(?:\.txt)?)?$|/release-notes(?:\.md(?:\.txt)?)?$|/changelog(?:\.md(?:\.txt)?)?$|"
    r"^/(?:docs/)?models(?:\.md(?:\.txt)?)?$|^/gemini-enterprise-agent-platform/models(?:/google-models)?(?:\.md\.txt)?$)",
    re.IGNORECASE,
)


def detect_page_level_retirement_notice(
    md_body_text: str,
    *,
    subject_models: list[str],
    today_iso: str,
) -> tuple[bool, str]:
    """
    Evidence B: Check if a model-specific document's top lead/callout explicitly announces
    that the page's subject model has ALREADY been shut down / retired.
    Strictly immune to Beta disclaimers ("not subject to any deprecation policy"),
    UI-picker notices ("no longer available to select in AI Studio; effective <future>"),
    and future-tense schedules ("will be shut down on <future>").
    """
    if not subject_models or not md_body_text:
        return False, ""

    lead = extract_lead_section_before_h2(md_body_text)
    if not lead:
        return False, ""

    if "not subject to any sla or deprecation policy" in lead.lower():
        return False, ""

    # Case B1: Short tombstone stub page (e.g., standalone LearnLM retired listing)
    has_h2 = bool(re.search(r"(?m)^##\s+(?!AI Agent Context)", md_body_text))
    if not has_h2 and len(md_body_text.strip()) < 600 and _TOMBSTONE_INTEGRATED_RE.search(lead):
        return True, "Page-top tombstone states standalone model listing is retired and integrated into newer Gemini series"

    # Case B2: Explicit shutdown callout/banner in lead section before first H2
    # Split lead into sentences / callout blocks to ensure negation / future dates are checked locally
    blocks = re.split(r"(?:\{% /callout %\}|\n\n)", lead)
    for blk in blocks:
        clean_blk = re.sub(r"\s+", " ", blk).strip()
        if not clean_blk:
            continue
        low_blk = clean_blk.lower()
        if "endpoint is not shutting down" in low_blk or "will be shut down" in low_blk or "scheduled for shutdown" in low_blk:
            continue
        m = _PAGE_SHUTDOWN_CALLOUT_RE.search(clean_blk)
        if not m:
            continue
        # Verify at least one subject model (or its family name like veo / imagen / gemini 1.5) is mentioned in this notice block!
        family_tokens = {sm.split("-")[0] if not sm.startswith("gemini-") else "-".join(sm.split("-")[:2]) for sm in subject_models}
        if not any(tok in low_blk for tok in family_tokens):
            continue
        # If the block mentions an explicit date ("shut down on Month Day, Year"), confirm date <= today!
        m_on_date = re.search(
            r"(?:shut\s+down|retired|discontinued).*?\bon\s+\*{0,2}([A-Za-z]+\s+\d{1,2},?\s+20\d{2}|20\d{2}-\d{2}-\d{2})\*{0,2}",
            clean_blk,
            flags=re.IGNORECASE,
        )
        if m_on_date:
            parsed_d = parse_official_date(m_on_date.group(1))
            if parsed_d and parsed_d > today_iso:
                continue
        snippet = clean_blk[:180]
        return True, f"Page-top shutdown notice: {snippet}"

    return False, ""


class ModelLifecycleRegistry:
    """
    Aggregates official live Google lifecycle feeds (`aistudio` + `cloud`) on top of
    a verified historical baseline, resolving exact per-platform and global retirement states.
    """

    def __init__(self, *, today: str | None = None) -> None:
        self.today = today or datetime.now(timezone.utc).date().isoformat()
        self.models: dict[str, ModelLifecycleEntry] = {}
        self.warnings: list[str] = []
        self.live_sources_loaded: list[str] = []
        self._load_builtin_baseline()

    def _get_or_create(self, model_id: str) -> ModelLifecycleEntry:
        cid = canonicalize_model_id(model_id)
        entry = self.models.get(cid)
        if entry is None:
            entry = ModelLifecycleEntry(model_id=cid)
            self.models[cid] = entry
        return entry

    def record_observation(
        self,
        model_id: str,
        *,
        platform: str,
        status: str,
        source: str,
        shutdown_date: str | None = None,
        replacement: str | None = None,
        is_live: bool = False,
    ) -> None:
        cid = canonicalize_model_id(model_id)
        if not cid:
            return
        entry = self._get_or_create(cid)
        entry.sources.add(source)
        if replacement and (is_live or not entry.replacement):
            entry.replacement = replacement

        prev_status = entry.platforms.get(platform)
        # Live authoritative feeds override builtin baseline; within live feeds, explicit `retired` or `deprecated_upcoming`
        # from `deprecations.md` / `Retired models` takes precedence over generic listing in `models.md`.
        if is_live:
            if prev_status in ("retired", "deprecated_upcoming") and status == "active" and any(
                "deprecations" in s or "model-versions" in s for s in entry.sources
            ):
                return
            entry.platforms[platform] = status
            if shutdown_date:
                entry.shutdown_dates[platform] = shutdown_date
            elif status == "active":
                entry.shutdown_dates.pop(platform, None)
        else:
            if prev_status is None:
                entry.platforms[platform] = status
                if shutdown_date:
                    entry.shutdown_dates[platform] = shutdown_date

    def _load_builtin_baseline(self) -> None:
        for mid, platforms in BUILTIN_ACTIVE_BASELINE.items():
            for plat in platforms:
                self.record_observation(mid, platform=plat, status="active", source="builtin_baseline")

        for mid, (s_date, repl, platforms) in BUILTIN_UPCOMING_DEPRECATIONS.items():
            eff_status = "retired" if s_date <= self.today else "deprecated_upcoming"
            for plat in platforms:
                self.models.get(canonicalize_model_id(mid), ModelLifecycleEntry(mid))
                entry = self._get_or_create(mid)
                entry.platforms[plat] = eff_status
                entry.shutdown_dates[plat] = s_date
                entry.replacement = repl
                entry.sources.add("builtin_baseline")

        for mid, (s_date, repl, platforms) in BUILTIN_RETIRED_BASELINE.items():
            eff_status = "retired" if s_date <= self.today else "deprecated_upcoming"
            entry = self._get_or_create(mid)
            for plat in platforms:
                entry.platforms[plat] = eff_status
                entry.shutdown_dates[plat] = s_date
            entry.replacement = repl
            entry.sources.add("builtin_baseline")

    def parse_aistudio_deprecations_md(self, text: str, *, source: str = "aistudio:deprecations.md") -> int:
        """Parse Markdoc `{% table %}` blocks and heading sections in `aistudio.google.com/docs/deprecations.md`."""
        count = 0
        # Walk headings and `{% table %}...{% /table %}` blocks in document order
        token_re = re.compile(
            r"(?m)^(###?\s+[^\n]+)|(\{%\s*table\b[^%]*%\}(.*?)\{%\s*/table\s*%\})",
            re.DOTALL,
        )
        in_deprecated_section = False
        for m in token_re.finditer(text):
            heading = m.group(1)
            table_inner = m.group(3)
            if heading:
                h_low = heading.lower()
                in_deprecated_section = "deprecated" in h_low or "retired" in h_low or "shut down" in h_low
                continue
            if not table_inner:
                continue

            row_blocks = re.split(r"\n\s*---\s*\n", table_inner.strip())
            if len(row_blocks) < 2:
                continue

            for r_blk in row_blocks[1:]:
                # Extract top-level `* cell` bullets inside Markdoc table row
                cells: list[str] = []
                for line in r_blk.splitlines():
                    s = line.strip()
                    if s.startswith("*"):
                        cells.append(s[1:].strip())
                    elif cells:
                        cells[-1] = f"{cells[-1]} {s}".strip()
                if len(cells) < 3:
                    continue

                raw_model_cell, _rel_cell, shut_cell = cells[0], cells[1], cells[2]
                repl_cell = cells[3] if len(cells) >= 4 else ""

                # Extract model ID from backticks or `[id](/docs/...)`
                m_ids = re.findall(r"`([^`]+)`|\[`?([a-zA-Z0-9._-]+)`?\]\(", raw_model_cell)
                extracted_ids = [a or b for a, b in m_ids if (a or b)]
                if not extracted_ids:
                    continue

                shut_date = parse_official_date(shut_date_raw := shut_cell)
                repl_match = re.search(r"`([a-zA-Z0-9._-]+)`", repl_cell)
                repl_id = repl_match.group(1) if repl_match else None
                not_shutting_down = "endpoint is not shutting down" in repl_cell.lower()

                for mid in extracted_ids:
                    if not_shutting_down:
                        st = "deprecated_upcoming"
                    elif shut_date:
                        st = "retired" if shut_date <= self.today else "deprecated_upcoming"
                    elif in_deprecated_section and "no shutdown" not in shut_date_raw.lower():
                        st = "retired"
                    else:
                        st = "active"

                    self.record_observation(
                        mid,
                        platform="aistudio",
                        status=st,
                        source=source,
                        shutdown_date=shut_date,
                        replacement=repl_id,
                        is_live=True,
                    )
                    count += 1
        return count

    def parse_aistudio_models_md(self, text: str, *, source: str = "aistudio:models.md") -> int:
        """Parse Markdoc model tables and `(Shut down)` markers in `aistudio.google.com/docs/models.md`."""
        count = 0
        for m in re.finditer(r"\{%\s*table\b[^%]*%\}(.*?)\{%\s*/table\s*%\}", text, flags=re.DOTALL):
            row_blocks = re.split(r"\n\s*---\s*\n", m.group(1).strip())
            for r_blk in row_blocks[1:]:
                is_shut = bool(re.search(r"\(\s*shut\s*down\s*\)", r_blk, flags=re.IGNORECASE))
                endpoints = re.findall(r"`([a-z0-9][a-z0-9._-]+)`", r_blk, flags=re.IGNORECASE)
                for ep in endpoints:
                    self.record_observation(
                        ep,
                        platform="aistudio",
                        status="retired" if is_shut else "active",
                        source=source,
                        is_live=True,
                    )
                    count += 1
                if is_shut and "imagen 4" in r_blk.lower():
                    self.record_observation("imagen-4", platform="aistudio", status="retired", source=source, is_live=True)
        return count

    def parse_aistudio_llms_txt(self, text: str, *, source: str = "aistudio:llms.txt") -> int:
        """Detect explicit `are shut down` entries in `aistudio.google.com/llms.txt`."""
        count = 0
        for ln in text.splitlines():
            if re.search(r"\b(?:are|is)\s+shut\s+down\b", ln, flags=re.IGNORECASE):
                m_link = re.search(r"-\s*\[([^\]]+)\]\(([^)]+)\)", ln)
                if m_link:
                    label = m_link.group(1).strip()
                    self.record_observation(label, platform="aistudio", status="retired", source=source, is_live=True)
                    count += 1
        return count

    def parse_cloud_model_versions_md(self, text: str, *, source: str = "cloud:model-versions") -> int:
        """Parse GFM pipe tables in Google Cloud / Vertex AI `model-versions.md.txt`."""
        count = 0
        in_retired_section = False
        for raw_ln in text.splitlines():
            s = raw_ln.strip()
            if s.startswith("#"):
                h_low = s.lower()
                in_retired_section = "retired models" in h_low
                continue
            if not (s.startswith("|") and s.endswith("|")):
                continue
            cols = [c.strip() for c in s.strip("|").split("|")]
            if len(cols) < 3:
                continue
            c0_low = cols[0].lower()
            if c0_low in ("model id", "model", "auto-updated alias", "feature", "---") or set(c0_low) <= {"-", ":"}:
                continue
            # Skip auto-updated alias mapping 2-column tables
            if len(cols) == 2:
                continue

            m_ids = re.findall(r"`([^`]+)`", cols[0])
            if not m_ids:
                continue
            ret_raw = cols[2]
            repl_raw = cols[3] if len(cols) >= 4 else ""
            ret_date = parse_official_date(ret_raw)
            repl_m = re.search(r"`([^`]+)`", repl_raw)
            repl_id = repl_m.group(1) if repl_m else None

            for mid in m_ids:
                if in_retired_section:
                    st = "retired"
                elif ret_date:
                    if ret_date <= self.today:
                        st = "retired"
                    elif repl_id:
                        st = "deprecated_upcoming"
                    else:
                        st = "active"
                else:
                    st = "active"

                self.record_observation(
                    mid,
                    platform="cloud",
                    status=st,
                    source=source,
                    shutdown_date=ret_date,
                    replacement=repl_id,
                    is_live=True,
                )
                count += 1
        return count

    def parse_cloud_google_models_md(self, text: str, *, source: str = "cloud:google-models") -> int:
        """Extract active GA & Preview model slugs from `docs.cloud.google.com/.../models/google-models.md.txt`."""
        count = 0
        for m in re.finditer(
            r"https://docs\.cloud\.google\.com/gemini-enterprise-agent-platform/models/(gemini|veo|lyria)/([a-z0-9._-]+?)(?:\.md\.txt)?(?:[)#]|$)",
            text,
            flags=re.IGNORECASE,
        ):
            fam, slug = m.group(1).lower(), m.group(2).lower()
            if slug in ("overview", "start"):
                continue
            cid = canonicalize_model_id(f"{fam}-{slug}" if not slug.startswith(fam) else slug)
            self.record_observation(cid, platform="cloud", status="active", source=source, is_live=True)
            count += 1
        return count

    @classmethod
    def from_official_feeds(
        cls,
        client: HttpClient | None,
        *,
        today: str | None = None,
        fetch_live: bool = True,
    ) -> ModelLifecycleRegistry:
        """Build registry from builtin baseline + concurrent live official Google documentation feeds."""
        reg = cls(today=today)
        if not fetch_live or client is None:
            return reg

        def _fetch_one(plat: str, tag: str, url: str) -> tuple[str, str, str]:
            resp = client.fetch(url, timeout=12.0, retries=2)
            return plat, tag, resp.body.decode("utf-8", errors="replace")

        fetched: list[tuple[str, str, str]] = []
        with ThreadPoolExecutor(max_workers=len(OFFICIAL_LIFECYCLE_FEEDS)) as pool:
            futs = {pool.submit(_fetch_one, plat, tag, u): tag for plat, tag, u in OFFICIAL_LIFECYCLE_FEEDS}
            for fut in as_completed(futs):
                tag = futs[fut]
                try:
                    fetched.append(fut.result())
                except Exception as exc:
                    reg.warnings.append(f"Lifecycle feed {tag} unreachable (using verified baseline): {exc}")

        # Apply feeds in deterministic order: models lists first, then authoritative deprecations/versions tables
        order_rank = {
            "aistudio:models.md": 1,
            "cloud:google-models": 2,
            "aistudio:llms.txt": 3,
            "cloud:vertex-model-versions": 4,
            "cloud:agent-platform-model-versions": 5,
            "aistudio:deprecations.md": 6,
        }
        fetched.sort(key=lambda item: order_rank.get(item[1], 99))

        for _plat, tag, content in fetched:
            parsed_n = 0
            if tag == "aistudio:deprecations.md":
                parsed_n = reg.parse_aistudio_deprecations_md(content, source=tag)
            elif tag == "aistudio:models.md":
                parsed_n = reg.parse_aistudio_models_md(content, source=tag)
            elif tag == "aistudio:llms.txt":
                parsed_n = reg.parse_aistudio_llms_txt(content, source=tag)
            elif "model-versions" in tag:
                parsed_n = reg.parse_cloud_model_versions_md(content, source=tag)
            elif tag == "cloud:google-models":
                parsed_n = reg.parse_cloud_google_models_md(content, source=tag)
            if parsed_n > 0:
                reg.live_sources_loaded.append(f"{tag}({parsed_n})")

        return reg

    def resolve_model_status(self, model_id: str, *, platform: str | None = None) -> tuple[str, str | None, str | None]:
        """
        Return `(status, shutdown_date, replacement)` for `model_id`.
        Supports exact lookup, `-001`/`-preview` family fallback, and major-generation family rollups (`gemini-4`).
        """
        cid = canonicalize_model_id(model_id)
        direct = self.models.get(cid)
        if direct is not None:
            st, sdate = direct.status_for_platform(platform)
            if st != "unknown":
                return st, sdate, direct.replacement

        # Prefix family rollup (e.g., `gemini-4` is active as long as any `gemini-4-*` model is active;
        # `veo-3.1` on `aistudio` checks `veo-3.1-*` on `aistudio`, where all 3 previews shut down Oct 22, 2026!)
        prefix = f"{cid}-"
        members = [e for k, e in self.models.items() if k.startswith(prefix)]
        if members:
            member_states = [m.status_for_platform(platform) for m in members]
            known_states = [(st, dt, m.replacement) for (st, dt), m in zip(member_states, members) if st != "unknown"]
            if known_states:
                if any(st == "active" for st, _, _ in known_states):
                    return "active", None, None
                if any(st == "deprecated_upcoming" for st, _, _ in known_states):
                    up = next((dt, rep) for st, dt, rep in known_states if st == "deprecated_upcoming")
                    return "deprecated_upcoming", up[0], up[1]
                if all(st == "retired" for st, _, _ in known_states):
                    dates = sorted(dt for _, dt, _ in known_states if dt)
                    reps = [rep for _, _, rep in known_states if rep]
                    return "retired", (dates[-1] if dates else None), (reps[0] if reps else None)

        return "unknown", None, None

    def evaluate_resource(
        self,
        item: dict[str, Any],
        *,
        h1_title: str = "",
        md_body_text: str = "",
        had_permanent_redirect: bool = False,
        redirect_final_url: str | None = None,
        other_known_norm_urls: set[str] | None = None,
        normalize_url_fn: Any = None,
        consecutive_permanent_failures: int = 0,
        permanent_failure_threshold: int = 2,
        confirmed_github_tree_missing: bool = False,
    ) -> LifecycleEvaluation:
        """
        Evaluate a documentation resource or notebook across the Four-Tier Retirement Evidence Chain:
        - Evidence C (checked before `--fix-redirects`): permanent redirect onto `/deprecations`, `/changelog`,
          generic `/models` index, or onto an already-indexed replacement model guide.
        - Evidence A: ALL subject models attributed to this resource are confirmed `retired` (`shutdown_date <= today`).
        - Evidence B: Model-specific page's top callout/tombstone explicitly declares its subject model is shut down.
        - Evidence D: Upstream `404`/`410` permanent removal confirmed across `>= permanent_failure_threshold` runs
          (or confirmed absent from GitHub `HEAD` tree alongside `404`).
        """
        item_id = str(item.get("id", ""))
        web_url = str(item.get("web_url", ""))
        platform = infer_platform_from_url(web_url)
        subjects = extract_subject_models(item, h1_title=h1_title)

        # --------------------------------------------------------------------
        # EVIDENCE C: Retirement Convergence Redirect (must run BEFORE --fix-redirects!)
        # --------------------------------------------------------------------
        if had_permanent_redirect and redirect_final_url:
            orig_path = (urllib.parse.urlsplit(web_url).path or "").rstrip("/")
            dest_parsed = urllib.parse.urlsplit(redirect_final_url)
            dest_path = (dest_parsed.path or "").rstrip("/")
            if orig_path != dest_path and _RETIREMENT_REDIRECT_PATH_RE.search(dest_path):
                return LifecycleEvaluation(
                    item_id=item_id,
                    decision="prune_retired",
                    subject_models=subjects,
                    evidence_code="C:retirement_redirect",
                    reason=f"Permanent redirect converged onto deprecation/index page ({redirect_final_url})",
                )
            if subjects and other_known_norm_urls and normalize_url_fn is not None:
                dest_norm = normalize_url_fn(redirect_final_url)
                orig_norm = normalize_url_fn(web_url)
                if dest_norm != orig_norm and dest_norm in other_known_norm_urls:
                    return LifecycleEvaluation(
                        item_id=item_id,
                        decision="prune_retired",
                        subject_models=subjects,
                        evidence_code="C:retirement_redirect",
                        reason=f"Model-specific page redirected onto existing replacement guide ({redirect_final_url})",
                    )

        # --------------------------------------------------------------------
        # EVIDENCE A: Authoritative Model Registry Retirement (strictly ALL subject models retired)
        # --------------------------------------------------------------------
        if subjects:
            resolved = [(sm, *self.resolve_model_status(sm, platform=platform)) for sm in subjects]
            if all(st == "retired" for _, st, _, _ in resolved):
                dates = sorted(dt for _, _, dt, _ in resolved if dt)
                reps = [rep for _, _, _, rep in resolved if rep]
                s_date = dates[-1] if dates else None
                repl = reps[0] if reps else None
                date_note = f" (shut down {s_date})" if s_date else ""
                repl_note = f"; replace with {repl}" if repl else ""
                return LifecycleEvaluation(
                    item_id=item_id,
                    decision="prune_retired",
                    subject_models=subjects,
                    evidence_code="A:registry_retired",
                    reason=f"Dedicated subject model(s) {', '.join(subjects)} retired{date_note}{repl_note}",
                    shutdown_date=s_date,
                    replacement=repl,
                )

            # ----------------------------------------------------------------
            # EVIDENCE B: Page-Level Top Shutdown Notice / Retired Listing Tombstone
            # ----------------------------------------------------------------
            if md_body_text:
                is_page_retired, notice_reason = detect_page_level_retirement_notice(
                    md_body_text,
                    subject_models=subjects,
                    today_iso=self.today,
                )
                if is_page_retired:
                    return LifecycleEvaluation(
                        item_id=item_id,
                        decision="prune_retired",
                        subject_models=subjects,
                        evidence_code="B:page_retirement_notice",
                        reason=notice_reason,
                    )

        # --------------------------------------------------------------------
        # EVIDENCE D: Confirmed Permanent Upstream Removal (404/410 threshold or GitHub tree deletion)
        # --------------------------------------------------------------------
        if consecutive_permanent_failures >= permanent_failure_threshold or (
            consecutive_permanent_failures >= 1 and confirmed_github_tree_missing
        ):
            why = (
                "Removed from GitHub HEAD tree and returned permanent 404/410"
                if confirmed_github_tree_missing
                else f"Upstream returned permanent 404/410 for {consecutive_permanent_failures} consecutive sync runs"
            )
            return LifecycleEvaluation(
                item_id=item_id,
                decision="prune_retired",
                subject_models=subjects,
                evidence_code="D:upstream_permanently_removed",
                reason=why,
            )

        # --------------------------------------------------------------------
        # UPCOMING DEPRECATION WARNING (do NOT prune before shutdown_date!)
        # --------------------------------------------------------------------
        if subjects:
            resolved = [(sm, *self.resolve_model_status(sm, platform=platform)) for sm in subjects]
            upcoming = [(sm, dt, rep) for sm, st, dt, rep in resolved if st == "deprecated_upcoming"]
            if upcoming and not any(st == "active" for _, st, _, _ in resolved):
                sm0, dt0, rep0 = upcoming[0]
                return LifecycleEvaluation(
                    item_id=item_id,
                    decision="deprecated_upcoming",
                    subject_models=subjects,
                    evidence_code="upcoming_deprecation",
                    reason=f"Subject model {sm0} is deprecated (scheduled shutdown/auto-route: {dt0 or 'announced'})",
                    shutdown_date=dt0,
                    replacement=rep0,
                )

        return LifecycleEvaluation(item_id=item_id, decision="keep", subject_models=subjects)
