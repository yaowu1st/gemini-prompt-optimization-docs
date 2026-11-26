from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.atomic_io import sha256_hex
from mirror_lib.discovery import (
    discover_new_resources,
    infer_category,
    normalize_url_key,
    slugify_id,
)
from mirror_lib.http_client import HttpClient
from mirror_lib.markdown_parser import candidate_native_markdown_urls


class TestDiscoveryAndUrlNormalization(unittest.TestCase):
    def test_cross_domain_alias_normalization(self) -> None:
        # AI Studio <-> ai.google.dev
        self.assertEqual(
            normalize_url_key("https://ai.google.dev/gemini-api/docs/prompting-strategies?hl=zh-cn#intro"),
            normalize_url_key("https://aistudio.google.com/docs/prompting-strategies.md"),
        )
        # Vertex AI legacy prompt path <-> Cloud Gemini Enterprise Agent Platform
        self.assertEqual(
            normalize_url_key("https://cloud.google.com/vertex-ai/generative-ai/docs/learn/prompts/prompt-optimizer"),
            normalize_url_key("https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer.md.txt"),
        )
        # Firebase vertex-ai <-> ai-logic
        self.assertEqual(
            normalize_url_key("https://firebase.google.com/docs/vertex-ai/prompt-design/"),
            normalize_url_key("https://firebase.google.com/docs/ai-logic/prompt-design"),
        )
        # ADK GitHub raw <-> adk.dev
        self.assertEqual(
            normalize_url_key("https://raw.githubusercontent.com/google/adk-docs/main/docs/optimize/index.md"),
            normalize_url_key("https://adk.dev/optimize/"),
        )
        # Gemini CLI raw <-> geminicli.com
        self.assertEqual(
            normalize_url_key("https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md"),
            normalize_url_key("https://geminicli.com/docs/cli/gemini-md/"),
        )
        # GitHub raw notebook <-> GitHub blob notebook
        self.assertEqual(
            normalize_url_key("https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Few_shot_prompting.ipynb"),
            normalize_url_key("https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Few_shot_prompting.ipynb"),
        )

    def test_deterministic_slugify_id_collision_suffix(self) -> None:
        id1 = slugify_id("auto-cloud", "/models/prompts/prompt-optimizer/")
        self.assertEqual(id1, "auto-cloud-prompt-optimizer")

        # Collision key uses deterministic SHA-256 prefix (constant across all Python processes/OSes)
        c1 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/a/overview")
        c2 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/a/overview")
        c3 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/b/overview")
        self.assertEqual(c1, c2)
        self.assertNotEqual(c1, c3)
        self.assertRegex(c1, r"^auto-cloud-overview-[0-9a-f]{8}$")

    def test_candidate_native_markdown_urls_and_category_inference(self) -> None:
        self.assertEqual(
            candidate_native_markdown_urls("https://firebase.google.com/docs/ai-logic/prompt-design"),
            ["https://firebase.google.com/docs/ai-logic/prompt-design.md.txt"],
        )
        self.assertEqual(
            candidate_native_markdown_urls("https://antigravity.google/docs/learn/prompting/"),
            ["https://antigravity.google/docs/learn/prompting.md"],
        )
        self.assertEqual(
            infer_category("https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/zero-shot-optimizer"),
            "01-cloud-prompt-optimizer",
        )
        self.assertEqual(
            infer_category("https://github.com/google-gemini/cookbook/blob/main/examples/prompting/New_Trick.ipynb", "ipynb"),
            "08-notebooks/gemini-cookbook-prompting",
        )

    def test_concurrent_discovery_deduplicates_aliases_and_body_hashes(self) -> None:
        existing_body = b"# Existing Prompt Guide\n" + b"Detailed instructions on few-shot prompting.\n" * 6
        brand_new_md = b"# Brand New Meta Prompting Guide\n" + b"Step-by-step meta-prompt optimization rules.\n" * 6
        brand_new_nb = json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Auto Prompt Tuning"]}],
            }
        ).encode("utf-8")

        existing_items = [
            {
                "id": "aistudio-prompting-strategies",
                "cat": "04-aistudio-gemini-api-docs",
                "title_zh": "既有指南",
                "title_en": "Prompt design strategies",
                "web_url": "https://aistudio.google.com/docs/prompting-strategies",
                "raw_url": "https://aistudio.google.com/docs/prompting-strategies.md",
                "ext": "md",
            }
        ]

        def mock_transport(method: str, url: str, headers: dict[str, str], timeout: float):
            if url == "https://aistudio.google.com/llms.txt":
                body = (
                    "- [Prompt design strategies](https://aistudio.google.com/docs/prompting-strategies.md)\n"
                    "- [Meta Prompting Guide](https://aistudio.google.com/docs/meta-prompt-guide.md)\n"
                    "- [Duplicate Content Alias](https://aistudio.google.com/docs/duplicate-prompt-guide.md)\n"
                    "- [Broken Soft 404](https://aistudio.google.com/docs/missing-prompt-guide.md)\n"
                    "- [Billing & Pricing](https://aistudio.google.com/docs/billing.md)\n"
                ).encode("utf-8")
                return 200, {"Content-Type": "text/plain"}, body
            if url == "https://aistudio.google.com/docs/meta-prompt-guide.md":
                return 200, {"Content-Type": "text/markdown"}, brand_new_md
            if url == "https://aistudio.google.com/docs/duplicate-prompt-guide.md":
                # Different URL, but exact same body SHA-256 as existing_body -> must be deduplicated!
                return 200, {"Content-Type": "text/markdown"}, existing_body
            if url == "https://aistudio.google.com/docs/missing-prompt-guide.md":
                return 200, {"Content-Type": "text/html"}, b"<!DOCTYPE html><html><title>404 Not Found</title></html>"
            if url == "https://aistudio.google.com/docs/missing-prompt-guide":
                return 404, {"Content-Type": "text/html"}, b"Not found"
            if url == "https://api.github.com/repos/google-gemini/cookbook/git/trees/HEAD?recursive=1":
                tree = {
                    "tree": [
                        {"type": "blob", "path": "examples/prompting/Auto_Prompt_Tuning.ipynb"},
                        {"type": "blob", "path": "examples/unrelated/Vision_Demo.ipynb"},
                    ]
                }
                return 200, {"Content-Type": "application/json"}, json.dumps(tree).encode("utf-8")
            if url == "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Auto_Prompt_Tuning.ipynb":
                return 200, {"Content-Type": "application/json"}, brand_new_nb
            return 200, {"Content-Type": "text/plain"}, b""

        with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
            found, _warnings = discover_new_resources(
                client,
                existing_items,
                [],
                existing_body_hashes={sha256_hex(existing_body)},
                workers=4,
                auto_categorize=True,
                today="2026-11-26",
            )

        found_ids = [f["id"] for f in found]
        self.assertEqual(len(found), 2, f"Unexpected discovery results: {found}")
        self.assertIn("auto-aistudio-meta-prompt-guide", found_ids)
        self.assertIn("auto-nb-cookbook-auto-prompt-tuning", found_ids)

        cat_by_id = {f["id"]: f["cat"] for f in found}
        self.assertEqual(cat_by_id["auto-aistudio-meta-prompt-guide"], "04-aistudio-gemini-api-docs")
        self.assertEqual(cat_by_id["auto-nb-cookbook-auto-prompt-tuning"], "08-notebooks/gemini-cookbook-prompting")


if __name__ == "__main__":
    unittest.main()
