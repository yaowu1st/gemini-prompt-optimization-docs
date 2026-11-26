from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.markdown_parser import (
    clean_markdown_artifacts,
    convert_html_to_markdown,
    detect_html_corruption,
    extract_article_html,
    is_suspicious_shrinkage,
    validate_extracted_markdown,
    validate_notebook_bytes,
    validate_raw_markdown_bytes,
)


COMPLEX_DEVSITE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Prompt Optimization Guide | Google Cloud</title></head>
<body>
  <header>Global Top Navigation Noise</header>
  <nav class="devsite-breadcrumb-list">Home &gt; Docs &gt; Prompts</nav>
  <article>
    <div class="devsite-banner">Announcement banner noise</div>
    <div class="devsite-article-body">
      <devsite-selector>1.153.1 (latest) 1.153.0 1.152.0</devsite-selector>
      <a href="/docs/page.md">View Markdown</a>
      <h1>Prompt Optimization Guide</h1>
      <p>Section titled “Prompt Optimization Guide”</p>
      <h2></h2>
      <div class="nested-wrapper">
        <div class="deep-inner">
          <p>Use <strong>structured</strong>, <em>concise</em>, and <del>ambiguous</del> instructions with <code>XML</code> tags.</p>
        </div>
      </div>

      <aside class="note">
        <p><strong>Note:</strong> Keep system instructions modular and testable.</p>
      </aside>

      <aside class="warning">
        <p>Warning: Avoid hardcoding secrets inside prompts.</p>
      </aside>

      <aside class="toc" aria-label="On this page">
        <ul><li>Should be ignored TOC item</li></ul>
      </aside>

      <ol start="3">
        <li>
          <p>First numbered step without detached bullet newline.</p>
          <p>Second paragraph inside step 3.</p>
          <ul>
            <li>Nested bullet item A</li>
            <li>Nested bullet item B with <code>inline `backtick` code</code></li>
          </ul>
        </li>
        <li>Fourth numbered step.</li>
      </ol>

      <devsite-code language="py">
        <devsite-code-buttons><button>Copy</button></devsite-code-buttons>
        <pre><button class="copy-button">Copy code</button><span class="line-number">1</span><span class="hljs-ln-numbers">1</span>def optimize(prompt: str) -&gt; str:
    return f"&lt;task&gt;{prompt}&lt;/task&gt;"</pre>
      </devsite-code>

      <table>
        <thead>
          <tr>
            <th align="left">Parameter</th>
            <th style="text-align: center">Syntax</th>
            <th align="right">Default</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Union Type</td>
            <td><code>str | None</code></td>
            <td>1.0</td>
          </tr>
        </tbody>
      </table>

      <button>Send feedback</button>
    </div>
    <devsite-page-rating>Was this helpful?</devsite-page-rating>
  </article>
  <footer>Copyright Footer Noise</footer>
</body>
</html>
"""


SDK_DL_DETAILS_COMPLEX_TABLE_HTML = """
<article class="markdown-body">
  <h1>SDK Reference {: #sdk-ref }</h1>
  <a id="legacy-anchor"></a>
  <dl class="py method">
    <dt><code>PromptOptimizer.optimize(prompt, config=None)</code><a class="headerlink" href="#opt">¶</a></dt>
    <dd>
      <p>Runs automated zero-shot or data-driven prompt optimization.</p>
      <dl class="field-list">
        <dt>Parameters</dt>
        <dd>
          <ul>
            <li><strong>prompt</strong> – Raw template string.</li>
            <li><strong>config</strong> – Optional tuning configuration.</li>
          </ul>
        </dd>
      </dl>
    </dd>
  </dl>

  <details>
    <summary>Show advanced system instruction template</summary>
    <p>Always wrap constraints inside <code>&lt;constraints&gt;</code> tags.</p>
  </details>

  <table>
    <tr><th>Mode</th><th>Details</th></tr>
    <tr>
      <td>Data-Driven</td>
      <td>
        <p>First paragraph in cell.</p>
        <p>Second paragraph in cell.</p>
        <ul><li>Metric A</li><li>Metric B</li></ul>
        <pre>mode = "apo" | "zero_shot"</pre>
      </td>
    </tr>
  </table>
</article>
"""


class TestMarkdownParserAndGuards(unittest.TestCase):
    def test_nested_div_depth_extraction_does_not_truncate(self) -> None:
        extracted = extract_article_html(COMPLEX_DEVSITE_HTML)
        self.assertIn("Prompt Optimization Guide", extracted)
        self.assertIn("Union Type", extracted)
        self.assertNotIn("Global Top Navigation Noise", extracted)
        self.assertNotIn("Was this helpful?", extracted)

    def test_complex_devsite_html_to_markdown_fidelity(self) -> None:
        md = convert_html_to_markdown(COMPLEX_DEVSITE_HTML, base_url="https://docs.cloud.google.com/docs/page")

        # Noise stripped (including lowercase <devsite-selector> and inline code copy buttons!)
        self.assertNotIn("Global Top Navigation Noise", md)
        self.assertNotIn("Announcement banner noise", md)
        self.assertNotIn("1.153.1 (latest)", md)
        self.assertNotIn("Copy code", md)
        self.assertNotIn("Should be ignored TOC item", md)
        self.assertNotIn("View Markdown", md)
        self.assertNotIn("Send feedback", md)
        self.assertNotIn("Section titled", md)
        self.assertNotRegex(md, r"(?m)^##\s*$")

        self.assertIn("**structured**, *concise*, and ~~ambiguous~~ instructions with `XML` tags.", md)
        self.assertIn("> [!NOTE]\n> Keep system instructions modular and testable.", md)
        self.assertIn("> [!WARNING]\n> Avoid hardcoding secrets inside prompts.", md)

        self.assertIn("3. First numbered step without detached bullet newline.", md)
        self.assertIn("  - Nested bullet item A", md)
        self.assertIn("  - Nested bullet item B with ``inline `backtick` code``", md)
        self.assertIn("4. Fourth numbered step.", md)

        self.assertIn("```python\ndef optimize(prompt: str) -> str:\n    return f\"<task>{prompt}</task>\"\n```", md)

        self.assertIn("| Parameter | Syntax | Default |", md)
        self.assertIn("| :--- | :---: | ---: |", md)
        self.assertIn("| Union Type | `str \\| None` | 1.0 |", md)

    def test_definition_lists_details_summary_complex_table_cells_and_anchor_cleanup(self) -> None:
        md = convert_html_to_markdown(SDK_DL_DETAILS_COMPLEX_TABLE_HTML, base_url="https://docs.cloud.google.com/sdk")

        # Kramdown {: #sdk-ref } & empty <a id="legacy-anchor"></a> stripped cleanly
        self.assertIn("# SDK Reference", md)
        self.assertNotIn("{: #sdk-ref }", md)
        self.assertNotIn("legacy-anchor", md)
        self.assertNotIn("¶", md)

        # Definition lists (<dl>/<dt>/<dd>) rendered cleanly including nested field-list
        self.assertIn("**`PromptOptimizer.optimize(prompt, config=None)`**", md)
        self.assertIn(": Runs automated zero-shot or data-driven prompt optimization.", md)
        self.assertIn("**Parameters**", md)
        self.assertIn("- **prompt** – Raw template string.", md)

        # <details>/<summary> preserved as valid GFM collapsible block
        self.assertIn(
            "<details>\n<summary>Show advanced system instruction template</summary>\n\n"
            "Always wrap constraints inside `<constraints>` tags.\n\n</details>",
            md,
        )

        # Complex multi-block table cell stays on a single GFM row with <br>, bullets, and escaped pipe
        table_lines = [ln for ln in md.splitlines() if ln.startswith("| Data-Driven |")]
        self.assertEqual(len(table_lines), 1)
        row = table_lines[0]
        self.assertIn("First paragraph in cell.<br>Second paragraph in cell.", row)
        self.assertIn("• Metric A<br>• Metric B", row)
        self.assertIn('`mode = "apo" \\| "zero_shot"`', row)

        cleaned = clean_markdown_artifacts("## Heading {#my-id}\n\n<a name=\"top\"></a>Text [ ](#empty)")
        self.assertEqual(cleaned, "## Heading\n\nText")

    def test_notebook_validation_guard(self) -> None:
        valid_nb = json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Prompting"]}],
            }
        ).encode("utf-8")
        ok, reason = validate_notebook_bytes(valid_nb)
        self.assertTrue(ok, reason)

        for bad_payload in (
            b"not json at all" * 10,
            b'{"error": "rate limit exceeded", "code": 429}' + b" " * 60,
            b'{"nbformat": 4, "cells": []}' + b" " * 60,
            b'{"nbformat": 4, "cells": [{"bad": 1}]}' + b" " * 60,
        ):
            ok, _ = validate_notebook_bytes(bad_payload)
            self.assertFalse(ok)

    def test_soft_404_meta_refresh_captcha_and_multilingual_guards(self) -> None:
        ok, reason = validate_raw_markdown_bytes(b"<!DOCTYPE html><html><body>Page</body></html>" * 5, "text/plain")
        self.assertFalse(ok)
        self.assertIn("html", reason)

        ok, reason = validate_raw_markdown_bytes(
            b"# 404 Page Not Found\nSorry, the requested URL was not found on this server." * 2
        )
        self.assertFalse(ok)
        self.assertIn("soft_404", reason)

        # Auth wall redirect detection
        ok, reason = detect_html_corruption(
            "<html><title>Sign in</title></html>", "https://accounts.google.com/ServiceLogin?continue=x"
        )
        self.assertFalse(ok)
        self.assertIn("auth_wall", reason)

        # Multilingual Soft-404 HTML titles (EN / ZH / JA)
        for bad_title in (
            "Sorry, this page can't be found. - Help",
            "找不到页面 - Google Help",
            "お探しのページは見つかりません | Google",
        ):
            ok, reason = detect_html_corruption(
                f"<html><head><title>{bad_title}</title></head><body>Stub</body></html>",
                "https://support.google.com/x",
            )
            self.assertFalse(ok, f"Failed to flag Soft-404 title: {bad_title}")
            self.assertIn("soft_404", reason)

        # <meta http-equiv="refresh"> client-side redirect stub
        meta_stub = (
            '<html><head><meta content="0; url=https://aistudio.google.com/prompts" http-equiv="refresh"></head>'
            "<body>Redirecting...</body></html>"
        )
        ok, reason = detect_html_corruption(meta_stub, "https://ai.google.dev/old")
        self.assertFalse(ok)
        self.assertEqual(reason, "meta_refresh_redirect_stub")

        # Anti-bot / CAPTCHA challenge wall vs genuine documentation mentioning Turnstile
        captcha_wall = (
            "<html><head><title>Just a moment...</title></head>"
            '<body><div class="cf-turnstile"></div>Enable JavaScript and cookies to continue</body></html>'
        )
        ok, reason = detect_html_corruption(captcha_wall, "https://example.com/doc")
        self.assertFalse(ok)
        self.assertIn("anti_bot", reason)

        legit_doc_mentioning_captcha = (
            "<html><head><title>Prompt Security Guide</title></head><body><article>"
            + ("Combine Model Armor prompt injection filters with g-recaptcha or cf-turnstile at the edge. " * 15)
            + "</article></body></html>"
        )
        ok_legit, _ = detect_html_corruption(legit_doc_mentioning_captcha, "https://docs.cloud.google.com/sec")
        self.assertTrue(ok_legit)

        # Empty SPA shell detection
        spa_md = convert_html_to_markdown("<html><body><div id='root'></div></body></html>")
        ok, _ = validate_extracted_markdown(spa_md)
        self.assertFalse(ok)

    def test_shrinkage_guard_thresholds(self) -> None:
        self.assertTrue(is_suspicious_shrinkage(5000, 1000, same_source_mode=True))
        self.assertFalse(is_suspicious_shrinkage(5000, 4200, same_source_mode=True))
        self.assertFalse(is_suspicious_shrinkage(5000, 1800, same_source_mode=False))
        self.assertFalse(is_suspicious_shrinkage(400, 150, same_source_mode=True))


if __name__ == "__main__":
    unittest.main()
