from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.discovery import discover_new_resources, normalize_url_key
from mirror_lib.http_client import HttpClient
from mirror_lib.model_lifecycle import (
    ModelLifecycleRegistry,
    canonicalize_model_id,
    extract_subject_models,
)
from render_readme import _active_gemini_generations_label, format_step_summary
from sync_mirrors import run_sync_pipeline
from verify_links import run_link_verification


SAMPLE_AISTUDIO_DEPRECATIONS_MD = """
# Gemini deprecations

## Gemini 4 models
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement

  ---

  * `gemini-4-carbon`
  * November 10, 2026
  * No shutdown date announced
  * 
{% /table %}

## Gemini 3 models
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement

  ---

  * `gemini-3.7-flash`
  * August 13, 2026
  * N/A
  * `gemini-3.8-flash` (the endpoint is not shutting down and automatically routes API requests to `gemini-3.8-flash`)
{% /table %}

## Gemini 2.5 Pro models
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement

  ---

  * `gemini-2.5-pro`
  * June 17, 2025
  * December 1, 2026
  * `gemini-3.8-flash`
{% /table %}

### Deprecated models
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement

  ---

  * `gemini-2.0-flash`
  * February 5, 2025
  * June 1, 2026
  * `gemini-3.6-flash`
{% /table %}
"""

SAMPLE_CLOUD_MODEL_VERSIONS_MD = """
## Latest available models

| Model ID | Release date | Retirement date | Replacement model ID |
|---|---|---|---|
| [`gemini-4-argon`](https://docs.cloud.google.com/m/4-argon) | October 13, 2026 | October 13, 2027 or later |   |
| [`gemini-3.8-flash`](https://docs.cloud.google.com/m/3-8-flash) | September 2, 2026 | September 2, 2027 or later |   |
| [`gemini-live-2.5-flash-native-audio`](https://docs.cloud.google.com/m/live) | December 12, 2025 | December 13, 2026 | `gemini-3.8-live` |

### Retired models

| Model ID | Release date | Retirement date | Recommended upgrade |
|---|---|---|---|
| `gemini-1.5-pro-002` | September 24, 2024 | September 24, 2025 | `gemini-2.5-flash` |
"""


class TestModelLifecycleAndPruning(unittest.TestCase):
    def test_date_boundaries_and_markdoc_cloud_feed_parsing(self) -> None:
        self.assertEqual(canonicalize_model_id("gemini-3-8-flash"), "gemini-3.8-flash")
        self.assertEqual(canonicalize_model_id("gemini_1_5_pro"), "gemini-1.5-pro")
        self.assertEqual(canonicalize_model_id("Gemini 4 Carbon"), "gemini-4-carbon")
        self.assertEqual(
            _active_gemini_generations_label(
                [
                    {
                        "id": "auto-aistudio-whats-new-gemini-3-6",
                        "cat": "09-auto-discovered",
                        "web_url": "https://aistudio.google.com/docs/whats-new-gemini-3.6",
                    }
                ]
            ),
            "Gemini 3.6",
        )

        # Day BEFORE December 1, 2026 -> `gemini-2.5-pro` MUST be `deprecated_upcoming`, NOT retired!
        reg_before = ModelLifecycleRegistry(today="2026-11-30")
        reg_before.parse_aistudio_deprecations_md(SAMPLE_AISTUDIO_DEPRECATIONS_MD)
        reg_before.parse_cloud_model_versions_md(SAMPLE_CLOUD_MODEL_VERSIONS_MD)

        st_25_before, dt_25, repl_25 = reg_before.resolve_model_status("gemini-2.5-pro", platform="aistudio")
        self.assertEqual(st_25_before, "deprecated_upcoming")
        self.assertEqual(dt_25, "2026-12-01")
        self.assertEqual(repl_25, "gemini-3.8-flash")

        # Minimum-SLA ("October 13, 2027 or later") MUST be `active`
        self.assertEqual(reg_before.resolve_model_status("gemini-4-argon", platform="cloud")[0], "active")
        # Auto-routing non-shutting-down endpoint MUST be `deprecated_upcoming`, NOT retired
        self.assertEqual(reg_before.resolve_model_status("gemini-3.7-flash", platform="aistudio")[0], "deprecated_upcoming")
        # Past shutdown date MUST be `retired`
        self.assertEqual(reg_before.resolve_model_status("gemini-2.0-flash", platform="aistudio")[0], "retired")
        self.assertEqual(reg_before.resolve_model_status("gemini-1.5-pro-002", platform="cloud")[0], "retired")

        # ON December 1, 2026 -> `gemini-2.5-pro` crosses boundary into `retired`!
        reg_on_day = ModelLifecycleRegistry(today="2026-12-01")
        reg_on_day.parse_aistudio_deprecations_md(SAMPLE_AISTUDIO_DEPRECATIONS_MD)
        self.assertEqual(reg_on_day.resolve_model_status("gemini-2.5-pro", platform="aistudio")[0], "retired")

    def test_subject_attribution_never_deletes_general_or_migration_docs(self) -> None:
        reg = ModelLifecycleRegistry(today="2026-11-27")

        # 1. Active Gemini 4 Carbon guide containing `## Migrate from Gemini 3.1 Pro` and `gemini-1.5-pro` in body -> MUST KEEP!
        active_with_migration_body = {
            "id": "cloud-guide-gemini-4-carbon",
            "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon",
            "title_en": "Developer's guide to Gemini 4 Carbon",
            "title_zh": "Gemini 4 Carbon 开发者规范与从 Gemini 1.5 Pro 迁移指南",
        }
        body_mentioning_retired = (
            "**Gemini 4 Carbon** is Google's frontier model.\n\n"
            "## Migrate from Gemini 1.5 Pro and Gemini 2.0 Flash\n"
            "`gemini-1.5-pro` was shut down on September 24, 2025. Replace `model='gemini-1.5-pro'` with `gemini-4-carbon`.\n"
        )
        ev1 = reg.evaluate_resource(
            active_with_migration_body,
            h1_title="Migrate from Gemini 1.5 Pro to Gemini 4 Carbon",
            md_body_text=body_mentioning_retired,
        )
        self.assertEqual(ev1.decision, "keep")
        self.assertEqual(ev1.subject_models, ["gemini-4-carbon"])

        # 2. Generic Cookbook Notebook whose code cells still reference `gemini-1.5-flash` -> MUST KEEP!
        generic_nb = {
            "id": "nb-cookbook-cot",
            "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Chain_of_thought_prompting.ipynb",
            "title_en": "Chain-of-thought prompting",
            "title_zh": "思维链提示词",
        }
        self.assertEqual(extract_subject_models(generic_nb, h1_title="Chain of thought prompting"), [])
        self.assertEqual(reg.evaluate_resource(generic_nb, h1_title="Chain of thought prompting").decision, "keep")

        # 3. Multi-model page where ONE model is retired and ONE model is active -> MUST KEEP!
        mixed_multi = {
            "id": "compare-2-0-and-4-hydrogen",
            "web_url": "https://aistudio.google.com/docs/compare-gemini-2.0-flash-and-gemini-4-hydrogen",
            "title_en": "Comparing Gemini 2.0 Flash and Gemini 4 Hydrogen",
            "title_zh": "对比指南",
        }
        ev_mixed = reg.evaluate_resource(mixed_multi)
        self.assertEqual(ev_mixed.decision, "keep")
        self.assertIn("gemini-2.0-flash", ev_mixed.subject_models)
        self.assertIn("gemini-4-hydrogen", ev_mixed.subject_models)

        # 4. ML Kit Gemini Nano with Beta disclaimer ("not subject to any SLA or deprecation policy") -> MUST KEEP!
        nano_item = {
            "id": "mlkit-gemini-nano-prompt",
            "web_url": "https://developers.google.com/ml-kit/genai/prompt/android",
            "title_en": "ML Kit GenAI Prompt API (Gemini Nano)",
            "title_zh": "ML Kit 端侧 Gemini Nano",
        }
        ev_nano = reg.evaluate_resource(
            nano_item,
            md_body_text="This API is offered in beta, and is not subject to any SLA or deprecation policy.",
        )
        self.assertEqual(ev_nano.decision, "keep")

        # 5. Dedicated retired model notebook & guide -> MUST PRUNE (Evidence A & Evidence B)!
        retired_nb = {
            "id": "nb-gemini-1-5-pro-tuning",
            "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/gemini_1_5_pro_prompting.ipynb",
            "title_en": "Gemini 1.5 Pro Prompting",
            "title_zh": "Gemini 1.5 Pro 提示词",
        }
        ev_ret = reg.evaluate_resource(retired_nb)
        self.assertEqual(ev_ret.decision, "prune_retired")
        self.assertEqual(ev_ret.evidence_code, "A:registry_retired")

        # Page-level shutdown banner on Veo 3.1 Preview in AI Studio
        veo_aistudio = {
            "id": "aistudio-veo",
            "web_url": "https://aistudio.google.com/docs/veo#prompt-guide",
            "title_en": "Veo video generation prompt guide",
            "title_zh": "Veo 视频提示词指南",
        }
        veo_md = (
            "# Generate videos with Veo 3.1 in Gemini API\n\n"
            '{% callout type="warning" %}\n'
            "Veo 3.1 Preview (`veo-3.1-generate-preview`) in the Gemini API was [shut down](/docs/deprecations) on **October 22, 2026**.\n"
            "{% /callout %}\n\n## Text to video\nSample..."
        )
        ev_veo = reg.evaluate_resource(veo_aistudio, h1_title="Generate videos with Veo 3.1 in Gemini API", md_body_text=veo_md)
        self.assertEqual(ev_veo.decision, "prune_retired")

    def test_discovery_gate_blocks_retired_candidates_and_allows_future_generations(self) -> None:
        future_gen5_md = b"# What's new in Gemini 5 Titan\n\n" + (b"Gemini 5 Titan frontier prompting guide.\n" * 8)
        imagen_shut_md = (
            b"# Generate images using Imagen\n\n"
            b'{% callout type="warning" %}\nImagen models are shut down. Use Nano Banana.\n{% /callout %}\n'
            + b"Legacy text.\n" * 6
        )

        fetched_urls: list[str] = []

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            fetched_urls.append(url)
            if url == "https://aistudio.google.com/llms.txt":
                body = (
                    "- [Gemini 5 Titan - what's new](https://aistudio.google.com/docs/whats-new-gemini-5-titan.md)\n"
                    "- [Gemini 2.0 Flash - what's new](https://aistudio.google.com/docs/whats-new-gemini-2.0-flash.md)\n"
                    "- [Imagen prompt guide](https://aistudio.google.com/docs/custom-imagen-prompt-guide.md)\n"
                ).encode("utf-8")
                return 200, {"Content-Type": "text/plain"}, body
            if url == "https://aistudio.google.com/docs/whats-new-gemini-5-titan.md":
                return 200, {"Content-Type": "text/markdown"}, future_gen5_md
            if url == "https://aistudio.google.com/docs/custom-imagen-prompt-guide.md":
                return 200, {"Content-Type": "text/markdown"}, imagen_shut_md
            if url == "https://api.github.com/repos/google-gemini/cookbook/git/trees/HEAD?recursive=1":
                tree = {
                    "truncated": False,
                    "tree": [
                        {"type": "blob", "path": "examples/prompting/gemini_1_5_pro_legacy_prompting.ipynb"},
                    ],
                }
                return 200, {"Content-Type": "application/json"}, json.dumps(tree).encode("utf-8")
            if url.startswith("https://api.github.com/"):
                return 200, {"Content-Type": "application/json"}, b'{"truncated": false, "tree": []}'
            return 200, {"Content-Type": "text/plain"}, b""

        reg = ModelLifecycleRegistry(today="2026-11-27")
        skipped: list[dict] = []
        with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
            found, _ = discover_new_resources(
                client,
                [],
                [],
                workers=4,
                today="2026-11-27",
                lifecycle_registry=reg,
                skipped_retired_out=skipped,
            )

        # Future generation `Gemini 5 Titan` MUST be accepted automatically (no hardcoded Gemini 4 limit!)
        self.assertEqual([f["id"] for f in found], ["auto-aistudio-whats-new-gemini-5-titan"])

        # Stage-1 intercepted `gemini-2.0-flash` and `gemini_1_5_pro` WITHOUT even downloading their bodies!
        self.assertNotIn("https://aistudio.google.com/docs/whats-new-gemini-2.0-flash.md", fetched_urls)
        self.assertNotIn(
            "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/gemini_1_5_pro_legacy_prompting.ipynb",
            fetched_urls,
        )
        skipped_urls = {s["web_url"] for s in skipped}
        self.assertIn("https://aistudio.google.com/docs/whats-new-gemini-2.0-flash", skipped_urls)
        self.assertIn(
            "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/gemini_1_5_pro_legacy_prompting.ipynb",
            skipped_urls,
        )
        self.assertIn("https://aistudio.google.com/docs/custom-imagen-prompt-guide", skipped_urls)

    def test_retirement_redirect_beats_fix_redirects_in_sync_and_verify_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)

            carbon_md = b"# Developer's guide to Gemini 4 Carbon\n\n" + (b"Active frontier model conventions.\n" * 10)
            sources = {
                "curated_resources": [
                    {
                        "id": "cloud-guide-gemini-4-carbon",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "Gemini 4 Carbon 指南",
                        "title_en": "Developer's guide to Gemini 4 Carbon",
                        "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon",
                        "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon.md.txt",
                        "ext": "md",
                    },
                    {
                        "id": "legacy-redirect-to-deprecations",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "旧版实验指南",
                        "title_en": "Experimental Model Guide",
                        "web_url": "https://aistudio.google.com/docs/experimental-old-guide",
                        "raw_url": None,
                        "ext": "md",
                    },
                    {
                        "id": "legacy-redirect-to-carbon",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "Gemini 3.9 Beta 指南",
                        "title_en": "Developer's guide to Gemini 3.9 Beta",
                        "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-9-beta",
                        "raw_url": None,
                        "ext": "md",
                    },
                ],
                "portal_only_links": [],
                "discovered_resources": [],
            }
            (root / "data" / "sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")

            deprecations_html = (
                b"<!DOCTYPE html><html><head><title>Deprecations</title></head><body><main><h1>Deprecations</h1><p>"
                + (b"List of deprecated models and shutdown dates across Gemini API. " * 10)
                + b"</p></main></body></html>"
            )
            carbon_html = (
                b"<!DOCTYPE html><html><head><title>Gemini 4 Carbon</title></head><body><main><h1>Gemini 4 Carbon</h1><p>"
                + (b"Active Gemini 4 Carbon guide content for enterprise developers. " * 10)
                + b"</p></main></body></html>"
            )

            def hook(method: str, url: str, headers: dict[str, str], timeout: float):
                if url == "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon.md.txt":
                    return 200, {"Content-Type": "text/markdown"}, carbon_md
                if url == "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon":
                    return 200, {"Content-Type": "text/html"}, carbon_html
                if url == "https://aistudio.google.com/docs/experimental-old-guide":
                    return 301, {"Location": "https://aistudio.google.com/docs/deprecations"}, b""
                if url == "https://aistudio.google.com/docs/deprecations":
                    return 200, {"Content-Type": "text/html"}, deprecations_html
                if url == "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-9-beta":
                    return (
                        308,
                        {"Location": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon"},
                        b"",
                    )
                return 404, {}, b"404"

            reg = ModelLifecycleRegistry(today="2026-11-27")
            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                # First run with `prune_retired=False, fix_redirects=True` -> verify `--fix-redirects` STILL refuses
                # to overwrite retirement redirects onto `/deprecations` or duplicate `gemini-4-carbon`!
                code0, rep0 = run_sync_pipeline(
                    root=root,
                    prune_retired=False,
                    fix_redirects=True,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2026-11-27",
                )
                self.assertEqual(code0, 0)
                self.assertEqual(rep0["healed_redirects"], [])

                # Also verify `verify_links.py --fix-redirects` flags them as `retired_entries` and does NOT heal them!
                v_code, v_rep = run_link_verification(
                    root=root,
                    fix_redirects=True,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                )
                self.assertEqual(v_code, 0)
                self.assertEqual(len(v_rep["retired_entries"]), 2)
                self.assertEqual(v_rep["healed_redirects"], [])

                # Now run normal sync (`prune_retired=True, fix_redirects=True`) -> both redirected retired items are cleanly PRUNED!
                code1, rep1 = run_sync_pipeline(
                    root=root,
                    prune_retired=True,
                    fix_redirects=True,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2026-11-27",
                )
                self.assertEqual(code1, 0)
                self.assertEqual(rep1["stats"]["pruned_retired"], 2)
                self.assertEqual(rep1["healed_redirects"], [])

            surviving = json.loads((root / "data" / "sources.json").read_text(encoding="utf-8"))["curated_resources"]
            self.assertEqual([r["id"] for r in surviving], ["cloud-guide-gemini-4-carbon"])
            chk_code, chk_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_code, 0, f"Integrity check failed: {chk_rep}")

    def test_atomic_pruning_dynamic_readme_evidence_d_and_circuit_breaker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)

            md_g4 = b"# Gemini 4 Carbon Guide\n\n" + (b"Gemini 4 Carbon reasoning rules.\n" * 10)
            md_g38 = b"# Gemini 3.8 Flash Guide\n\n" + (b"Gemini 3.8 Flash workhorse rules.\n" * 10)
            md_g20 = b"# Gemini 2.0 Flash Guide\n\n" + (b"Legacy Gemini 2.0 Flash guide.\n" * 10)
            nb_dead = json.dumps(
                {
                    "nbformat": 4,
                    "nbformat_minor": 5,
                    "metadata": {},
                    "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Soon To Be Deleted Notebook\n" * 8]}],
                }
            ).encode("utf-8")

            sources = {
                "curated_resources": [
                    {
                        "id": "cloud-guide-gemini-4-carbon",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "Gemini 4 Carbon",
                        "title_en": "Gemini 4 Carbon Guide",
                        "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon",
                        "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon.md.txt",
                        "ext": "md",
                    },
                    {
                        "id": "cloud-guide-gemini-3-8-flash",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "Gemini 3.8 Flash",
                        "title_en": "Gemini 3.8 Flash Guide",
                        "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-flash",
                        "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-flash.md.txt",
                        "ext": "md",
                    },
                    {
                        "id": "cloud-guide-gemini-2-0-flash",
                        "cat": "03-cloud-prompt-design-strategies",
                        "title_zh": "Gemini 2.0 Flash",
                        "title_en": "Gemini 2.0 Flash Guide",
                        "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-2-0-flash",
                        "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-2-0-flash.md.txt",
                        "ext": "md",
                    },
                    {
                        "id": "nb-ephemeral",
                        "cat": "08-notebooks/vertex-prompt-optimizer",
                        "title_zh": "即将移除的 Notebook",
                        "title_en": "Ephemeral Prompting Notebook",
                        "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/ephemeral.ipynb",
                        "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/ephemeral.ipynb",
                        "ext": "ipynb",
                    },
                ],
                "portal_only_links": [],
                "discovered_resources": [],
            }
            (root / "data" / "sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")

            nb_404 = {"gone": False}

            def hook(method: str, url: str, headers: dict[str, str], timeout: float):
                if url.endswith("gemini-4-carbon.md.txt"):
                    return 200, {"Content-Type": "text/markdown"}, md_g4
                if url.endswith("gemini-3-8-flash.md.txt"):
                    return 200, {"Content-Type": "text/markdown"}, md_g38
                if url.endswith("gemini-2-0-flash.md.txt"):
                    return 200, {"Content-Type": "text/markdown"}, md_g20
                if url.endswith("ephemeral.ipynb"):
                    if nb_404["gone"]:
                        return 404, {"Content-Type": "text/plain"}, b"404 Not Found"
                    return 200, {"Content-Type": "application/json"}, nb_dead
                return 404, {"Content-Type": "text/plain"}, b"404"

            reg = ModelLifecycleRegistry(today="2026-11-27")

            # Seed initial files with `--no-prune-retired` so `gemini-2-0-flash` & `nb-ephemeral` exist on disk
            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c_seed, _ = run_sync_pipeline(
                    root=root,
                    prune_retired=False,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2026-11-26",
                )
            self.assertEqual(c_seed, 0)
            self.assertTrue((root / "mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-2-0-flash.md").exists())
            readme_initial = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Gemini 4 / 3.8 / 2.0", readme_initial)

            # Turn upstream `ephemeral.ipynb` 404 ON, and enable `prune_retired=True`!
            # Run A: `gemini-2-0-flash` is pruned immediately (Evidence A), while `nb-ephemeral` hits 1st 404 (kept!)
            nb_404["gone"] = True
            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c_a, rep_a = run_sync_pipeline(
                    root=root,
                    prune_retired=True,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2026-11-27",
                )
            self.assertEqual(c_a, 0)
            self.assertEqual([p["id"] for p in rep_a["pruned_retired_items"]], ["cloud-guide-gemini-2-0-flash"])
            self.assertFalse((root / "mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-2-0-flash.md").exists())
            self.assertTrue((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-ephemeral.ipynb").exists())

            # README dynamically decoupled `2.0` -> now says `Gemini 4 / 3.8`!
            readme_after_a = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Gemini 4 / 3.8", readme_after_a)
            self.assertNotIn("2.0", readme_after_a)

            # Run B: `nb-ephemeral` hits 2nd consecutive 404 (`>= 2`) AND simulate `3.8` retiring -> both pruned!
            reg.record_observation("gemini-3.8-flash", platform="cloud", status="retired", source="test", shutdown_date="2027-09-02", is_live=True)
            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c_b, rep_b = run_sync_pipeline(
                    root=root,
                    prune_retired=True,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2027-09-03",
                )
            self.assertEqual(c_b, 0)
            pruned_b_ids = {p["id"]: p["evidence"] for p in rep_b["pruned_retired_items"]}
            self.assertEqual(
                pruned_b_ids,
                {
                    "cloud-guide-gemini-3-8-flash": "A:registry_retired",
                    "nb-ephemeral": "D:upstream_permanently_removed",
                },
            )
            self.assertFalse((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-ephemeral.ipynb").exists())

            # README dynamically decoupled `3.8` -> now says `Gemini 4` with zero `3.8` residue, and `--check` has 0 orphans!
            readme_after_b = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Gemini 4 规范", readme_after_b)
            self.assertNotIn("3.8", readme_after_b)
            chk_b_code, chk_b_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_b_code, 0, f"Integrity check failed: {chk_b_rep}")

            # --- BLAST-RADIUS CIRCUIT BREAKER TEST (> max_prune_count=5) ---
            cur_sources = json.loads((root / "data" / "sources.json").read_text(encoding="utf-8"))
            for i in range(6):
                cur_sources["discovered_resources"].append(
                    {
                        "id": f"auto-legacy-1-5-doc-{i}",
                        "cat": "09-auto-discovered",
                        "title_zh": f"旧文档 {i}",
                        "title_en": f"Gemini 1.5 Pro Legacy Doc {i}",
                        "web_url": f"https://aistudio.google.com/docs/gemini-1.5-pro-doc-{i}",
                        "raw_url": f"https://aistudio.google.com/docs/gemini-1.5-pro-doc-{i}.md",
                        "ext": "md",
                    }
                )
            (root / "data" / "sources.json").write_text(json.dumps(cur_sources, indent=2), encoding="utf-8")

            def hook_with_6_legacy(method: str, url: str, headers: dict[str, str], timeout: float):
                if "gemini-1.5-pro-doc-" in url:
                    return 200, {"Content-Type": "text/markdown"}, b"# Gemini 1.5 Pro Legacy\n\n" + (b"Old text.\n" * 10)
                return hook(method, url, headers, timeout)

            # Without `--force-prune`, pruning 6 items (> 5) MUST trip circuit breaker (exit_code == 2) and delete 0 files!
            with HttpClient(allow_gh_cli=False, transport_hook=hook_with_6_legacy) as client:
                cb_code, cb_rep = run_sync_pipeline(
                    root=root,
                    prune_retired=True,
                    force_prune=False,
                    max_prune_count=5,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2027-09-04",
                )
            self.assertEqual(cb_code, 2)
            self.assertTrue(cb_rep["prune_circuit_breaker_tripped"])
            self.assertEqual(len(cb_rep["blocked_prune_candidates"]), 6)
            self.assertEqual(cb_rep["pruned_retired_items"], [])
            self.assertTrue((root / "mirrors/09-auto-discovered/auto-legacy-1-5-doc-0.md").exists())

            step_md = format_step_summary(cb_rep)
            self.assertIn("防灾难熔断已触发", step_md)
            self.assertIn("auto-legacy-1-5-doc-0", step_md)

            # With `force_prune=True`, all 6 retired items are cleanly removed and `--check` passes 100%!
            with HttpClient(allow_gh_cli=False, transport_hook=hook_with_6_legacy) as client:
                fp_code, fp_rep = run_sync_pipeline(
                    root=root,
                    prune_retired=True,
                    force_prune=True,
                    max_prune_count=5,
                    client=client,
                    lifecycle_registry=reg,
                    fetch_live_lifecycle=False,
                    workers=2,
                    today_override="2027-09-04",
                )
            self.assertEqual(fp_code, 0)
            self.assertFalse(fp_rep["prune_circuit_breaker_tripped"])
            self.assertEqual(fp_rep["stats"]["pruned_retired"], 6)
            self.assertFalse((root / "mirrors/09-auto-discovered/auto-legacy-1-5-doc-0.md").exists())
            chk_final, _ = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_final, 0)


if __name__ == "__main__":
    unittest.main()
