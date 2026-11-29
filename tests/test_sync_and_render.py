from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.atomic_io import (
    build_frontmatter,
    escape_markdown_table_cell,
    extract_markdown_body_bytes,
    sha256_hex,
)
from mirror_lib.http_client import HttpClient
from render_readme import format_commit_message, format_step_summary, redact_secrets
from render_readme import main as render_main
from sync_mirrors import (
    _delete_mirror_file_cleanly,
    run_sync_pipeline,
    validate_sources_schema,
)
from verify_links import _probe_url, run_link_verification


class TestSyncIdempotencyGuardsAndRender(unittest.TestCase):
    def test_yaml_markdown_escaping_and_leading_newline_body_extraction(self) -> None:
        tricky_item = {
            "title_zh": '含 "双引号"、反斜杠 C:\\path 与冒号: 测试\n换行',
            "title_en": 'Title with "quotes" | pipe | and \\backslash',
            "web_url": "https://example.com/docs/a(1)",
        }
        fm = build_frontmatter(tricky_item, "2026-11-26", "official_markdown")
        fm_txt = fm.decode("utf-8")
        self.assertIn('title_zh: "含 \\"双引号\\"、反斜杠 C:\\\\path 与冒号: 测试\\n换行"', fm_txt)
        self.assertIn('title_en: "Title with \\"quotes\\" | pipe | and \\\\backslash"', fm_txt)

        # Even if upstream Markdown starts with leading blank lines, `extract_markdown_body_bytes` recovers exact bytes!
        upstream_with_leading_newlines = b"\n\n# Heading After Leading Blank Lines\nBody text.\n"
        combined = fm + upstream_with_leading_newlines
        self.assertEqual(extract_markdown_body_bytes(combined), upstream_with_leading_newlines)
        self.assertEqual(sha256_hex(extract_markdown_body_bytes(combined)), sha256_hex(upstream_with_leading_newlines))

        escaped_cell = escape_markdown_table_cell("Option `a | b`\nand already \\| escaped")
        self.assertEqual(escaped_cell, "Option `a \\| b` and already \\| escaped")

    def test_end_to_end_zero_diff_idempotency_shrinkage_guard_backfill_and_telemetry(self) -> None:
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
                "\n# Firebase Prompt Design\n\n"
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
                if url == "https://firebase.google.com/docs/ai-logic/prompt-design.md.txt":
                    if headers.get("If-None-Match") == '"fb-v1"':
                        return 304, {"ETag": '"fb-v1"'}, b""
                    return 200, {"ETag": '"fb-v1"', "Content-Type": "text/plain; charset=utf-8"}, native_md

                if url == "https://workspace.google.com/resources/ai/writing-effective-prompts/":
                    weak_etag_counter["n"] += 1
                    if corrupt_mode["active"]:
                        tiny = (
                            "<html><head><title>Prompt Tips</title></head><body><main><p>"
                            + ("Short stub text only twenty words long but over hundred chars. " * 2)
                            + "</p></main></body></html>"
                        ).encode("utf-8")
                        return 200, {"ETag": f'W/"nonce-{weak_etag_counter["n"]}"', "Content-Type": "text/html"}, tiny
                    return 200, {"ETag": f'W/"nonce-{weak_etag_counter["n"]}"', "Content-Type": "text/html"}, ssr_html_v1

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
            self.assertTrue(len(rep1["domain_telemetry"]) >= 3)

            cat_snap_1 = (root / "data" / "catalog.json").read_bytes()
            csv_snap_1 = (root / "data" / "catalog.csv").read_bytes()
            readme_snap_1 = (root / "README.md").read_bytes()
            fb_snap_1 = (root / "mirrors/06-firebase-genkit-and-on-device-nano/firebase-prompt-design.md").read_bytes()
            ws_snap_1 = (root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes()
            nb_snap_1 = (root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes()

            # --- RUN 2: Next day (2026-11-27), upstream content UNCHANGED -> ZERO-DIFF INVARIANT ---
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code2, rep2 = run_sync_pipeline(root=root, client=client, workers=3, today_override="2026-11-27")
            self.assertEqual(code2, 0)
            self.assertEqual(rep2["stats"]["not_modified_304"], 2)
            self.assertEqual(rep2["stats"]["unchanged_hash"], 1)
            self.assertEqual(rep2["stats"]["updated"], 0)

            self.assertEqual((root / "data" / "catalog.json").read_bytes(), cat_snap_1)
            self.assertEqual((root / "data" / "catalog.csv").read_bytes(), csv_snap_1)
            self.assertEqual((root / "README.md").read_bytes(), readme_snap_1)
            self.assertEqual((root / "mirrors/06-firebase-genkit-and-on-device-nano/firebase-prompt-design.md").read_bytes(), fb_snap_1)
            self.assertEqual((root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes(), ws_snap_1)
            self.assertEqual((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes(), nb_snap_1)

            # --- RUN 3: Upstream shrinkage & corruption blocked ---
            corrupt_mode["active"] = True
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code3, rep3 = run_sync_pipeline(root=root, client=client, workers=3, force=False, today_override="2026-11-28")
            self.assertEqual(code3, 0)
            self.assertEqual(rep3["stats"]["shrunk_guarded"], 1)
            self.assertEqual(rep3["stats"]["kept_cached_on_error"], 1)
            self.assertEqual((root / "mirrors/07-workspace-consumer-and-guides/workspace-tips.md").read_bytes(), ws_snap_1)
            self.assertEqual((root / "mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer.ipynb").read_bytes(), nb_snap_1)

            # Verify Step Summary renders Per-Domain Telemetry & Anti-Shrinkage alerts
            summary_md = format_step_summary(rep3)
            self.assertIn("Per-Domain HTTP & Cache Telemetry", summary_md)
            self.assertIn("firebase.google.com", summary_md)
            self.assertIn("Anti-Shrinkage Guarded", summary_md)

            # --- RUN 4: `--backfill-raw-urls` persists auto-probed `.md.txt` into sources.json ---
            corrupt_mode["active"] = False
            with HttpClient(allow_gh_cli=False, transport_hook=mock_transport) as client:
                code4, rep4 = run_sync_pipeline(
                    root=root,
                    client=client,
                    backfill_raw_urls=True,
                    workers=2,
                    today_override="2026-11-28",
                )
            self.assertEqual(code4, 0)
            self.assertEqual(len(rep4["backfilled_raw_urls"]), 1)
            updated_sources = json.loads((root / "data" / "sources.json").read_text(encoding="utf-8"))
            fb_src = next(r for r in updated_sources["curated_resources"] if r["id"] == "firebase-prompt-design")
            self.assertEqual(fb_src["raw_url"], "https://firebase.google.com/docs/ai-logic/prompt-design.md.txt")

            # --- RUN 5: Strict `--check` passes when clean, and catches tampered body_sha256 & stale README ---
            chk_ok_code, chk_ok_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_ok_code, 0, f"Unexpected check errors: {chk_ok_rep}")

            # 5a. Tamper `body_sha256` in catalog.json -> `--check` MUST catch `body_sha256_mismatch`!
            orig_cat_bytes = (root / "data" / "catalog.json").read_bytes()
            tampered_cat = json.loads(orig_cat_bytes.decode("utf-8"))
            tampered_cat["resources"][0]["body_sha256"] = "0" * 64
            (root / "data" / "catalog.json").write_text(json.dumps(tampered_cat, indent=2), encoding="utf-8")
            bad_body_code, bad_body_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(bad_body_code, 1)
            self.assertTrue(any("body_sha256_mismatch" in e["issue"] for e in bad_body_rep["errors"]))
            (root / "data" / "catalog.json").write_bytes(orig_cat_bytes)

            # 5b. Desync `README.md` manually -> `--check` MUST catch `readme_out_of_sync_with_catalog_json`!
            orig_readme_bytes = (root / "README.md").read_bytes()
            (root / "README.md").write_text("# Manually Edited Stale README\n", encoding="utf-8")
            bad_rm_code, bad_rm_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(bad_rm_code, 1)
            self.assertTrue(any("readme_out_of_sync" in e["issue"] for e in bad_rm_rep["errors"]))
            (root / "README.md").write_bytes(orig_readme_bytes)

            # 5c. Plant orphan file -> `--check` MUST catch orphan!
            orphan_path = root / "mirrors/09-auto-discovered/untracked-orphan.md"
            orphan_path.parent.mkdir(parents=True, exist_ok=True)
            orphan_path.write_text("# Orphan\n", encoding="utf-8")
            chk_fail_code, chk_fail_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_fail_code, 1)
            self.assertIn("mirrors/09-auto-discovered/untracked-orphan.md", chk_fail_rep["orphan_files"])

    def test_sources_schema_validation_catches_duplicates_invalid_cat_and_traversal(self) -> None:
        bad_sources = {
            "curated_resources": [
                {
                    "id": "dup-id",
                    "cat": "01-cloud-prompt-optimizer",
                    "title_zh": "A",
                    "title_en": "A",
                    "web_url": "https://ai.google.dev/gemini-api/docs/thinking",
                    "ext": "md",
                },
                {
                    "id": "dup-id",  # Duplicate ID + cross-domain duplicate normalized URL!
                    "cat": "99-non-existent-category",  # Invalid category!
                    "title_zh": "B",
                    "title_en": "B",
                    "web_url": "https://aistudio.google.com/docs/thinking.md",
                    "ext": "md",
                },
                {
                    "id": "../evil",  # Path traversal!
                    "cat": "01-cloud-prompt-optimizer",
                    "title_zh": "C",
                    "title_en": "C",
                    "web_url": "https://example.com/unique",
                    "ext": "exe",  # Invalid extension!
                },
            ],
            "discovered_resources": [],
            "portal_only_links": [],
        }
        errs = validate_sources_schema(bad_sources)
        issues = " | ".join(e["issue"] for e in errs)
        self.assertIn("duplicate_id", issues)
        self.assertIn("invalid_category", issues)
        self.assertIn("duplicate_normalized_web_url", issues)
        self.assertIn("invalid_ext", issues)
        self.assertIn("unsafe_mirror_path", issues)

    def test_verify_links_eliminates_head_200_blind_spot_and_heals_permanent_redirects(self) -> None:
        def blind_spot_hook(method: str, url: str, headers: dict[str, str], timeout: float):
            # Trap: Server returns 200 OK to HEAD for ALL URLs, hiding Soft-404 / meta-refresh / login wall!
            if method == "HEAD":
                if url.endswith("login.pdf"):
                    return 302, {"Location": "https://accounts.google.com/ServiceLogin"}, b""
                if url.endswith("soft404.pdf"):
                    return 200, {"Content-Type": "text/html"}, b""
                if url.endswith("valid.pdf"):
                    return 200, {"Content-Type": "application/pdf"}, b""
                return 200, {"Content-Type": "text/html"}, b""

            # GET responses expose actual page contents
            if url == "https://support.google.com/soft-404":
                return 200, {"Content-Type": "text/html"}, b"<html><head><title>404 Page Not Found</title></head></html>"
            if url == "https://support.google.com/meta-stub":
                return (
                    200,
                    {"Content-Type": "text/html"},
                    b'<html><head><meta http-equiv="refresh" content="0;url=https://x.com"></head><body>Wait</body></html>',
                )
            if url == "https://docs.cloud.google.com/fake-raw.md.txt":
                return 200, {"Content-Type": "text/plain"}, b"<!DOCTYPE html><html><body> disguised HTML </body></html>"
            if url == "https://docs.cloud.google.com/soft404.pdf":
                return 200, {"Content-Type": "text/html"}, b"<html><head><title>Error 404 (Not Found)</title></head></html>"
            return 200, {"Content-Type": "text/html"}, b"<html><head><title>Healthy Guide</title></head><body>Valid content</body></html>"

        with HttpClient(allow_gh_cli=False, transport_hook=blind_spot_hook) as client:
            # 1. Soft-404 HTML page (even though server would return 200 to HEAD!)
            r_s404 = _probe_url(client, "https://support.google.com/soft-404", channel="web")
            self.assertFalse(r_s404["ok"])
            self.assertIn("soft_404", r_s404["error"])

            # 2. <meta http-equiv="refresh"> stub page
            r_meta = _probe_url(client, "https://support.google.com/meta-stub", channel="web")
            self.assertFalse(r_meta["ok"])
            self.assertEqual(r_meta["error"], "meta_refresh_redirect_stub")

            # 3. Raw endpoint returning HTML disguised with text/plain header
            r_raw_html = _probe_url(client, "https://docs.cloud.google.com/fake-raw.md.txt", channel="raw")
            self.assertFalse(r_raw_html["ok"])
            self.assertIn("raw_endpoint_returned_html", r_raw_html["error"])

            # 4. Binary .pdf redirecting to Google Login on HEAD
            r_pdf_login = _probe_url(client, "https://docs.cloud.google.com/login.pdf", channel="web")
            self.assertFalse(r_pdf_login["ok"])
            self.assertIn("auth_wall", r_pdf_login["error"])

            # 5. Binary .pdf returning 200 text/html Soft-404 on HEAD -> upgrades to GET and catches Soft-404!
            r_pdf_s404 = _probe_url(client, "https://docs.cloud.google.com/soft404.pdf", channel="web")
            self.assertFalse(r_pdf_s404["ok"])
            self.assertIn("soft_404", r_pdf_s404["error"])

            # 6. Genuine binary .pdf passes via lightweight HEAD without body download
            r_pdf_ok = _probe_url(client, "https://docs.cloud.google.com/valid.pdf", channel="web")
            self.assertTrue(r_pdf_ok["ok"])

        # End-to-end `--fix-redirects` self-healing verification
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)
            md_body = b"# Migrated Guide\n\n" + (b"Detailed Gemini prompt engineering instructions.\n" * 10)
            sources = {
                "curated_resources": [
                    {
                        "id": "migrated-doc",
                        "cat": "04-aistudio-gemini-api-docs",
                        "title_zh": "迁移文档",
                        "title_en": "Migrated Guide",
                        "web_url": "https://aistudio.google.com/docs/legacy-prompt-url",
                        "raw_url": "https://aistudio.google.com/docs/new-prompt-url.md",
                        "ext": "md",
                    }
                ],
                "portal_only_links": [],
                "discovered_resources": [],
            }
            (root / "data" / "sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")

            def redirect_hook(method: str, url: str, headers: dict[str, str], timeout: float):
                if url == "https://aistudio.google.com/docs/legacy-prompt-url":
                    return 301, {"Location": "https://aistudio.google.com/docs/new-prompt-url"}, b""
                if url == "https://aistudio.google.com/docs/new-prompt-url":
                    return 200, {"Content-Type": "text/html"}, b"<html><head><title>Migrated Guide</title></head><body>OK</body></html>"
                if url == "https://aistudio.google.com/docs/new-prompt-url.md":
                    return 200, {"Content-Type": "text/markdown"}, md_body
                return 404, {}, b""

            with HttpClient(allow_gh_cli=False, transport_hook=redirect_hook) as client:
                sync_code, _ = run_sync_pipeline(root=root, client=client, workers=2, today_override="2026-11-26")
                self.assertEqual(sync_code, 0)

                ver_code, ver_rep = run_link_verification(root=root, fix_redirects=True, client=client, workers=2)
                self.assertEqual(ver_code, 0)
                self.assertEqual(len(ver_rep["healed_redirects"]), 1)
                self.assertEqual(ver_rep["healed_redirects"][0]["to"], "https://aistudio.google.com/docs/new-prompt-url")

            healed_sources = json.loads((root / "data" / "sources.json").read_text(encoding="utf-8"))
            self.assertEqual(
                healed_sources["curated_resources"][0]["web_url"],
                "https://aistudio.google.com/docs/new-prompt-url",
            )
            # And `sync_mirrors.py --check` MUST pass 100% after `--fix-redirects`!
            chk_code, chk_rep = run_sync_pipeline(root=root, check_only=True)
            self.assertEqual(chk_code, 0, f"Post-heal check failed: {chk_rep}")

    def test_commit_msg_cli_and_corrupt_report_fallback(self) -> None:
        rep = {"stats": {"newly_discovered": 3, "updated": 3, "pruned_retired": 2}}
        self.assertEqual(
            format_commit_message(rep, commit_date="2026-11-29", fallback_files=8),
            "chore(sync): auto-sync Gemini prompt docs (2026-11-29: +3 new, ~3 updated, -2 retired)",
        )
        self.assertEqual(
            format_commit_message(None, commit_date="2026-11-29", fallback_files=5),
            "chore(sync): auto-sync Gemini prompt docs (2026-11-29: 5 files)",
        )
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "corrupt.json"
            bad_json.write_text("{truncated", encoding="utf-8")
            self.assertEqual(
                render_main(["--commit-msg-from", str(bad_json), "--commit-date", "2026-11-29", "--fallback-count", "4"]),
                0,
            )

    def test_http_validator_cache_upgrades_weak_etag_to_304_with_zero_catalog_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)
            cache_file = root / "ext-cache" / "http-validators.json"
            nb_bytes = json.dumps(
                {
                    "nbformat": 4,
                    "nbformat_minor": 5,
                    "metadata": {},
                    "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Valid\n" * 15]}],
                }
            ).encode("utf-8")
            sources = {
                "curated_resources": [
                    {
                        "id": "nb-fastly",
                        "cat": "08-notebooks/vertex-prompt-optimizer",
                        "title_zh": "测试 Notebook",
                        "title_en": "Test Notebook",
                        "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/t.ipynb",
                        "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/t.ipynb",
                        "ext": "ipynb",
                    }
                ],
                "portal_only_links": [],
                "discovered_resources": [],
            }
            (root / "data" / "sources.json").write_text(json.dumps(sources), encoding="utf-8")

            mode = {"gzip_era": False}

            def hook(method: str, url: str, headers: dict[str, str], timeout: float):
                if not mode["gzip_era"]:
                    return 200, {"ETag": '"legacy-strong-etag"', "Content-Type": "application/json"}, nb_bytes
                if headers.get("If-None-Match") == 'W/"fastly-gzip-etag"':
                    return 304, {"ETag": 'W/"fastly-gzip-etag"'}, b""
                return 200, {"ETag": 'W/"fastly-gzip-etag"', "Content-Type": "application/json"}, nb_bytes

            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c0, _ = run_sync_pipeline(root=root, client=client, workers=1, fetch_live_lifecycle=False, today_override="2026-11-26")
            self.assertEqual(c0, 0)
            cat_snap = (root / "data" / "catalog.json").read_bytes()

            mode["gzip_era"] = True
            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c1, r1 = run_sync_pipeline(root=root, client=client, http_cache_path=cache_file, workers=1, fetch_live_lifecycle=False, today_override="2026-11-27")
            self.assertEqual(c1, 0)
            self.assertEqual(r1["stats"]["unchanged_hash"], 1)
            self.assertEqual((root / "data" / "catalog.json").read_bytes(), cat_snap)

            with HttpClient(allow_gh_cli=False, transport_hook=hook) as client:
                c2, r2 = run_sync_pipeline(root=root, client=client, http_cache_path=cache_file, workers=1, fetch_live_lifecycle=False, today_override="2026-11-28")
            self.assertEqual(c2, 0)
            self.assertEqual(r2["stats"]["not_modified_304"], 1)
            self.assertEqual((root / "data" / "catalog.json").read_bytes(), cat_snap)

    def test_preflight_schema_fast_fail_secret_redaction_and_total_outage(self) -> None:
        redacted = redact_secrets("Authorization: Bearer gho_1234567890abcdefghij")
        self.assertNotIn("gho_1234567890abcdefghij", redacted)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir(parents=True)
            (root / "data" / "sources.json").write_text(
                '{"curated_resources": [{"id": "../bad", "cat": "bad", "title_zh": "a", "title_en": "b", "web_url": "https://e.com", "ext": "md"}]}',
                encoding="utf-8",
            )
            http_called = {"n": 0}

            def boom_hook(m: str, u: str, h: dict[str, str], t: float):
                http_called["n"] += 1
                return 200, {}, b""

            with HttpClient(allow_gh_cli=False, transport_hook=boom_hook) as client:
                code, _ = run_sync_pipeline(root=root, client=client, fetch_live_lifecycle=False)
            self.assertEqual(code, 1)
            self.assertEqual(http_called["n"], 0)

            outside = root / "outside.md"
            outside.write_text("keep me", encoding="utf-8")
            _delete_mirror_file_cleanly(root, {"id": "outside", "cat": "..", "ext": "md"})
            self.assertTrue(outside.exists())

            (root / "data" / "catalog.json").write_text(
                json.dumps(
                    {
                        "resources": [
                            {
                                "id": "a",
                                "cat": "01-cloud-prompt-optimizer",
                                "title_zh": "a",
                                "title_en": "a",
                                "web_url": "https://e.com/a",
                                "ext": "md",
                            }
                        ],
                        "portal_only_links": [],
                    }
                ),
                encoding="utf-8",
            )
            with HttpClient(allow_gh_cli=False, max_retries=1, transport_hook=lambda m, u, h, t: (503, {}, b"down")) as client:
                v_code, _ = run_link_verification(root=root, client=client, fetch_live_lifecycle=False, workers=1)
            self.assertEqual(v_code, 1)


if __name__ == "__main__":
    unittest.main()
