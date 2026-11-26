from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.atomic_io import build_frontmatter, escape_markdown_table_cell
from mirror_lib.http_client import HttpClient
from render_readme import format_step_summary
from sync_mirrors import run_sync_pipeline


class TestSyncIdempotencyGuardsAndRender(unittest.TestCase):
    def test_yaml_and_markdown_table_special_char_escaping(self) -> None:
        tricky_item = {
            "title_zh": '含 "双引号"、反斜杠 C:\\path 与冒号: 测试\n换行',
            "title_en": 'Title with "quotes" | pipe | and \\backslash',
            "web_url": "https://example.com/docs/a(1)",
        }
        fm = build_frontmatter(tricky_item, "2026-11-26", "official_markdown").decode("utf-8")
        self.assertIn('title_zh: "含 \\"双引号\\"、反斜杠 C:\\\\path 与冒号: 测试\\n换行"', fm)
        self.assertIn('title_en: "Title with \\"quotes\\" | pipe | and \\\\backslash"', fm)

        escaped_cell = escape_markdown_table_cell("Option `a | b`\nand already \\| escaped")
        self.assertEqual(escaped_cell, "Option `a \\| b` and already \\| escaped")

    def test_end_to_end_zero_diff_idempotency_shrinkage_guard_and_partial_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)

            valid_nb = json.dumps(
                {
                    "nbformat": 4,
                    "nbformat_minor": 5,
                    "metadata": {},
                    "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Valid Prompt Optimizer Notebook\n" * 20]}],
                }
            ).encode("utf-8")

            native_md = (
                "# Firebase Prompt Design\n\n"
                + ("Provide clear instructions, XML delimiters, and few-shot examples for Gemini.\n" * 15)
            ).encode("utf-8")

            ssr_html_v1 = (
                "<!DOCTYPE html><html><head><title>Prompt Tips</title></head><body>"
                "<main><h1>Prompt Tips</h1><p>"
                + ("Use P.T.C.F. framework: Persona, Task, Context, and Format for Workspace. " * 15)
                + "</p></main></body></html>"
            ).encode("utf-8")

            sources = {
                "curated_resources": [
                    {
                        "id": "firebase-prompt-design",
                        "cat": "06-firebase-genkit-and-on-device-nano",
                        "title_zh": "Firebase 理解提示词 | 管道符测试",
                        "title_en": 'Understand "prompt" design | Pipe',
                        "web_url": "https://firebase.google.com/docs/ai-logic/prompt-design",
                        "raw_url": None,  # Must auto-probe .md.txt!
                        "ext": "md",
                    },
                    {
                        "id": "workspace-tips",
                        "cat": "07-workspace-consumer-and-guides",
                        "title_zh": "Workspace 提示词技巧",
                        "title_en": "Workspace Prompting Tips",
                        "web_url": "https://workspace.google.com/resources/ai/writing-effective-prompts/",
                        "raw_url": None,
                        "ext": "md",
                    },
                    {
                        "id": "nb-optimizer",
                        "cat": "08-notebooks/vertex-prompt-optimizer",
                        "title_zh": "Prompt Optimizer 实战",
                        "title_en": "Prompt Optimizer Notebook",
                        "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/opt.ipynb",
                        "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/opt.ipynb",
                        "ext": "ipynb",
                    },
                ],
                "portal_only_links": [
                    {
                        "id": "aistudio-gallery",
                        "cat": "04-aistudio-gemini-api-docs",
                        "title_zh": "AI Studio 画廊",
                        "title_en": "AI Studio Gallery",
                        "web_url": "https://aistudio.google.com/gallery",
                    }
                ],
                "discovered_resources": [],
            }
            (root / "data" / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")

            weak_etag_counter = {"n": 0}
            corrupt_mode = {"active": False}

            def mock_transport(method: str, url: str, headers: dict[str, str], timeout: float):
                # 1. Native .md.txt auto-probe endpoint for Firebase
                if url == "https://firebase.google.com/docs/ai-logic/prompt-design.md.txt":
                    if headers.get("If-None-Match") == '"fb-v1"':
                        return 304, {"ETag": '"fb-v1"'}, b""
                    return 200, {"ETag": '"fb-v1"', "Content-Type": "text/plain; charset=utf-8"}, native_md

                # 2. SSR HTML endpoint with dynamic per-request weak ETag (`W/"nonce-..."`)
                if url == "https://workspace.google.com/resources/ai/writing-effective-prompts/":
                    weak_etag_counter["n"] += 1
                    if corrupt_mode["active"]:
                        # Shrinks drastically from ~1200B to ~160B -> must trigger shrinkage guard!
                        tiny = (
                            "<html><head><title>Prompt Tips</title></head><body><main><p>"
                            + ("Short stub text only twenty words long but over hundred chars. " * 2)
                            + "</p></main></body></html>"
                        ).encode("utf-8")
                        return 200, {"ETag": f'W/"nonce-{weak_etag_counter["n"]}"', "Content-Type": "text/html"}, tiny
                    return 200, {"ETag": f'W/"nonce-{weak_etag_counter["n"]}"', "Content-Type": "text/html"}, ssr_html_v1

                # 3. Jupyter Notebook endpoint
                if url == "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/opt.ipynb":
                    if corrupt_mode["active"]:
                        return 200, {"Content-Type": "application/json"}, b'{"corrupted_truncated_json": true'
                    if headers.get("If-None-Match") == '"nb-v1"':
                        return 304, {"ETag": '"nb-v1"'}, b""
                    return 200, {"ETag": '"nb-v1"', "Content-Type": "application/json"}, valid_nb

                return 404, {"Content-Type": "text/plain"}, b"404 Not Found"

            # --- RUN 1: Initial creation on 2026-11-26 ---
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code1, rep1 = run_sync_pipeline(root=root, client=client, workers=3, today_override="2026-11-26")
            self.assertEqual(code1, 0)
            self.assertEqual(rep1["stats"]["created"], 3)

            # Verify Firebase auto-probed `.md.txt` into `raw_markdown_or_ipynb`!
            cat_snap_1 = (root / "data" / "catalog.json").read_bytes()
            csv_snap_1 = (root / "data" / "catalog.csv").read_bytes()
            readme_snap_1 = (root / "README.md").read_bytes()
            fb_snap_1 = (root / "mirrors/06-firebase-genkit-and-on-device-nano/firebase-prompt-design.md").read_bytes()
            ws_snap_1 = (root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes()
            nb_snap_1 = (root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes()

            cat_obj = json.loads(cat_snap_1.decode("utf-8"))
            fb_entry = next(r for r in cat_obj["resources"] if r["id"] == "firebase-prompt-design")
            self.assertEqual(fb_entry["source_mode"], "raw_markdown_or_ipynb")
            self.assertEqual(fb_entry["archived_at"], "2026-11-26")

            # Verify README escaped `|` in table cells properly
            readme_txt = readme_snap_1.decode("utf-8")
            self.assertIn("Firebase 理解提示词 \\| 管道符测试", readme_txt)
            self.assertIn('Understand "prompt" design \\| Pipe', readme_txt)

            # --- RUN 2: Next day (2026-11-27), upstream content UNCHANGED (304 + dynamic weak ETag 200) ---
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code2, rep2 = run_sync_pipeline(root=root, client=client, workers=3, today_override="2026-11-27")
            self.assertEqual(code2, 0)
            self.assertEqual(rep2["stats"]["not_modified_304"], 2)
            self.assertEqual(rep2["stats"]["unchanged_hash"], 1)
            self.assertEqual(rep2["stats"]["updated"], 0)

            # ZERO-DIFF INVARIANT: Every single byte of catalog.json, catalog.csv, README.md, and mirrors MUST be identical!
            self.assertEqual((root / "data" / "catalog.json").read_bytes(), cat_snap_1)
            self.assertEqual((root / "data" / "catalog.csv").read_bytes(), csv_snap_1)
            self.assertEqual((root / "README.md").read_bytes(), readme_snap_1)
            self.assertEqual((root / "mirrors/06-firebase-genkit-and-on-device-nano/firebase-prompt-design.md").read_bytes(), fb_snap_1)
            self.assertEqual((root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes(), ws_snap_1)
            self.assertEqual((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes(), nb_snap_1)

            # --- RUN 3: Upstream returns shrunk HTML & truncated `.ipynb` -> Anti-Corruption Guards block overwrite! ---
            corrupt_mode["active"] = True
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code3, rep3 = run_sync_pipeline(root=root, client=client, workers=3, force=False, today_override="2026-11-28")
            self.assertEqual(code3, 0)
            self.assertEqual(rep3["stats"]["shrunk_guarded"], 1)
            self.assertEqual(rep3["stats"]["kept_cached_on_error"], 1)
            # Healthy mirrors on disk remain 100% intact!
            self.assertEqual((root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes(), ws_snap_1)
            self.assertEqual((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes(), nb_snap_1)

            # Verify Step Summary Markdown formatter renders alerts cleanly
            summary_md = format_step_summary(rep3)
            self.assertIn("Anti-Shrinkage Guarded", summary_md)
            self.assertIn("workspace-tips", summary_md)

            # --- RUN 4: Partial `--only firebase` preserves all 3 resources in catalog.json ---
            corrupt_mode["active"] = False
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code4, rep4 = run_sync_pipeline(
                    root=root, client=client, only_filter="firebase", workers=2, today_override="2026-11-28"
                )
            self.assertEqual(code4, 0)
            self.assertEqual(rep4["stats"]["total_synced"], 1)
            self.assertEqual(rep4["stats"]["total_registered"], 3)
            self.assertEqual((root / "data" / "catalog.json").read_bytes(), cat_snap_1)

            # --- RUN 5: Offline `--check` passes when clean, and fails when an orphan file is planted ---
            chk_ok_code, chk_ok_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_ok_code, 0)
            self.assertTrue(chk_ok_rep["ok"])

            orphan_path = root / "mirrors/09-auto-discovered/untracked-orphan.md"
            orphan_path.parent.mkdir(parents=True, exist_ok=True)
            orphan_path.write_text("# Orphan\n", encoding="utf-8")

            chk_fail_code, chk_fail_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_fail_code, 1)
            self.assertIn("mirrors/09-auto-discovered/untracked-orphan.md", chk_fail_rep["orphan_files"])


if __name__ == "__main__":
    unittest.main()
