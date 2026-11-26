from __future__ import annotations

import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.atomic_io import is_safe_relative_mirror_path, sha256_hex
from mirror_lib.discovery import (
    _collect_sitemap_proposals,
    discover_new_resources,
    infer_category,
    normalize_url_key,
    slugify_id,
)
from mirror_lib.http_client import HttpClient
from mirror_lib.markdown_parser import candidate_native_markdown_urls
from sync_mirrors import run_sync_pipeline


class TestDiscoveryAndUrlNormalization(unittest.TestCase):
    def test_cross_domain_alias_and_semantic_query_param_normalization(self) -> None:
        # AI Studio <-> ai.google.dev
        self.assertEqual(
            normalize_url_key("https://ai.google.dev/gemini-api/docs/prompting-strategies?hl=zh-cn#intro"),
            normalize_url_key("https://aistudio.google.com/docs/prompting-strategies.md"),
        )
        # Vertex AI legacy prompt path <-> Cloud Gemini Enterprise Agent Platform
        self.assertEqual(
            normalize_url_key("https://cloud.google.com/vertex-ai/generative-ai/docs/learn/prompts/prompt-optimizer"),
            normalize_url_key(
                "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer.md.txt"
            ),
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
            normalize_url_key(
                "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Few_shot_prompting.ipynb"
            ),
            normalize_url_key(
                "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Few_shot_prompting.ipynb"
            ),
        )

        # Semantic query params (`answer`, `id`, `p`) MUST NOT collide, while `hl` & `utm_*` are stripped!
        k_ans_1 = normalize_url_key("https://support.google.com/gemini?answer=15146780&hl=zh-cn&utm_source=docs")
        k_ans_1_alt = normalize_url_key("https://support.google.com/gemini?utm_medium=web&answer=15146780&hl=en")
        k_ans_2 = normalize_url_key("https://support.google.com/gemini?answer=99999999&hl=en")
        self.assertEqual(k_ans_1, "https://support.google.com/gemini?answer=15146780")
        self.assertEqual(k_ans_1, k_ans_1_alt)
        self.assertNotEqual(k_ans_1, k_ans_2)

        self.assertEqual(
            normalize_url_key("https://skills.google/paths?p=2&id=prompt-lab&fbclid=xyz"),
            normalize_url_key("https://skills.google/paths?id=prompt-lab&p=2"),
        )

    def test_deterministic_slugify_id_and_windows_reserved_path_guards(self) -> None:
        id1 = slugify_id("auto-cloud", "/models/prompts/prompt-optimizer/")
        self.assertEqual(id1, "auto-cloud-prompt-optimizer")

        c1 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/a/overview")
        c2 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/a/overview")
        c3 = slugify_id("auto-cloud", "/models/prompts/overview", collision_key="https://docs.cloud.google.com/b/overview")
        self.assertEqual(c1, c2)
        self.assertNotEqual(c1, c3)
        self.assertRegex(c1, r"^auto-cloud-overview-[0-9a-f]{8}$")

        # Empty prefix + Windows reserved stem `CON` / `NUL` must be sanitized
        self.assertEqual(slugify_id("", "/docs/con.md"), "doc-con")
        self.assertEqual(slugify_id("", "/docs/nul.md"), "doc-nul")

        self.assertFalse(is_safe_relative_mirror_path("mirrors/../etc/passwd")[0])
        self.assertFalse(is_safe_relative_mirror_path("mirrors/01-cloud-prompt-optimizer/CON.md")[0])
        self.assertFalse(is_safe_relative_mirror_path("mirrors\\01\\doc.md")[0])
        self.assertTrue(is_safe_relative_mirror_path("mirrors/01-cloud-prompt-optimizer/valid-doc.md")[0])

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

    def test_sitemapindex_recursion_and_xml_gz_decompression(self) -> None:
        sitemap_index_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<sitemapindex>"
            "<sitemap><loc>https://adk.dev/sitemap-part1.xml.gz</loc></sitemap>"
            "<sitemap><loc>https://adk.dev/sitemap-part2.xml</loc></sitemap>"
            "<sitemap><loc>https://adk.dev/sitemap.xml</loc></sitemap>"  # Cycle back to root!
            "</sitemapindex>"
        ).encode("utf-8")

        part1_gz = gzip.compress(
            b'<?xml version="1.0" encoding="UTF-8"?><urlset>'
            b"<url><loc>https://adk.dev/optimize/gepa-prompt-tuning</loc></url>"
            b"<url><loc>https://adk.dev/billing/pricing</loc></url>"
            b"</urlset>"
        )
        part2_plain = (
            b'<?xml version="1.0" encoding="UTF-8"?><urlset>'
            b"<url><loc>https://adk.dev/guides/system-instruction-design</loc></url>"
            b"</urlset>"
        )

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            if url == "https://adk.dev/sitemap.xml":
                return 200, {"Content-Type": "application/xml"}, sitemap_index_xml
            if url == "https://adk.dev/sitemap-part1.xml.gz":
                return 200, {"Content-Type": "application/x-gzip"}, part1_gz
            if url == "https://adk.dev/sitemap-part2.xml":
                return 200, {"Content-Type": "application/xml"}, part2_plain
            return 404, {}, b""

        with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
            props = _collect_sitemap_proposals(client, sitemap_url="https://adk.dev/sitemap.xml", prefix="auto-adk")

        urls = [p["web_url"] for p in props]
        self.assertEqual(
            urls,
            [
                "https://adk.dev/optimize/gepa-prompt-tuning",
                "https://adk.dev/guides/system-instruction-design",
            ],
        )

    def test_truncated_github_tree_fallback_and_zero_duplicate_download_in_sync(self) -> None:
        brand_new_md = b"# Brand New Meta Prompting Guide\n" + b"Step-by-step meta-prompt optimization rules.\n" * 6
        brand_new_nb = json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Truncated Tree Recovered Notebook\n" * 10]}],
            }
        ).encode("utf-8")

        fetch_counts: dict[str, int] = {}

        def mock_transport(method: str, url: str, headers: dict[str, str], timeout: float):
            fetch_counts[url] = fetch_counts.get(url, 0) + 1

            if url == "https://aistudio.google.com/llms.txt":
                body = b"- [Meta Prompting Guide](https://aistudio.google.com/docs/meta-prompt-guide.md)\n"
                return 200, {"Content-Type": "text/plain"}, body
            if url == "https://aistudio.google.com/docs/meta-prompt-guide.md":
                return 200, {"ETag": '"m1"', "Content-Type": "text/markdown"}, brand_new_md

            # Simulate huge repository returning `truncated: true` and omitting `Recovered_Prompting.ipynb`!
            if url == "https://api.github.com/repos/google-gemini/cookbook/git/trees/HEAD?recursive=1":
                return 200, {"Content-Type": "application/json"}, json.dumps({"truncated": True, "tree": []}).encode("utf-8")
            if url == "https://api.github.com/repos/google-gemini/cookbook/contents/examples/prompting":
                items = [{"type": "file", "path": "examples/prompting/Recovered_Prompting.ipynb"}]
                return 200, {"Content-Type": "application/json"}, json.dumps(items).encode("utf-8")
            if url == "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Recovered_Prompting.ipynb":
                return 200, {"ETag": '"nb1"', "Content-Type": "application/json"}, brand_new_nb

            if url.startswith("https://api.github.com/"):
                return 200, {"Content-Type": "application/json"}, b'{"truncated": false, "tree": []}'
            return 200, {"Content-Type": "text/plain"}, b""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)
            sources = {"curated_resources": [], "portal_only_links": [], "discovered_resources": []}
            (root / "data" / "sources.json").write_text(json.dumps(sources), encoding="utf-8")

            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code, rep = run_sync_pipeline(
                    root=root,
                    discover=True,
                    auto_categorize=True,
                    client=client,
                    workers=4,
                    today_override="2026-11-26",
                )

            self.assertEqual(code, 0)
            self.assertEqual(rep["stats"]["newly_discovered"], 2)
            self.assertEqual(rep["stats"]["created"], 2)
            # Truncated GitHub tree warning must be surfaced
            self.assertTrue(any("truncated=true" in w for w in rep["discovery_warnings"]))

            # CRITICAL: Prefetched response reuse MUST guarantee each new document was downloaded ONLY ONCE!
            self.assertEqual(fetch_counts["https://aistudio.google.com/docs/meta-prompt-guide.md"], 1)
            self.assertEqual(
                fetch_counts[
                    "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Recovered_Prompting.ipynb"
                ],
                1,
            )

            # And strict `--check` must pass 100% on the materialized repo!
            chk_code, chk_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_code, 0, f"Integrity check failed: {chk_rep}")

    def test_concurrent_discovery_deduplicates_aliases_and_body_hashes(self) -> None:
        existing_body = b"# Existing Prompt Guide\n" + b"Detailed instructions on few-shot prompting.\n" * 6
        brand_new_md = b"# Brand New Meta Prompting Guide\n" + b"Step-by-step meta-prompt optimization rules.\n" * 6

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
                ).encode("utf-8")
                return 200, {"Content-Type": "text/plain"}, body
            if url == "https://aistudio.google.com/docs/meta-prompt-guide.md":
                return 200, {"Content-Type": "text/markdown"}, brand_new_md
            if url == "https://aistudio.google.com/docs/duplicate-prompt-guide.md":
                return 200, {"Content-Type": "text/markdown"}, existing_body
            if url == "https://aistudio.google.com/docs/missing-prompt-guide.md":
                return 200, {"Content-Type": "text/html"}, b"<!DOCTYPE html><html><title>404 Not Found</title></html>"
            if url == "https://aistudio.google.com/docs/missing-prompt-guide":
                return 404, {"Content-Type": "text/html"}, b"Not found"
            if url.startswith("https://api.github.com/"):
                return 200, {"Content-Type": "application/json"}, b'{"tree": []}'
            return 200, {"Content-Type": "text/plain"}, b""

        with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
            found, _ = discover_new_resources(
                client,
                existing_items,
                [],
                existing_body_hashes={sha256_hex(existing_body)},
                workers=4,
                auto_categorize=True,
                today="2026-11-26",
            )

        self.assertEqual([f["id"] for f in found], ["auto-aistudio-meta-prompt-guide"])


if __name__ == "__main__":
    unittest.main()
